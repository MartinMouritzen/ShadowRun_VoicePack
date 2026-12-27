using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Threading;
using UnityEngine;

namespace SRRVoices
{
    // Persistent MonoBehaviour that streams OGG clips from disk (Unity 4 WWW) and plays a line's
    // segments in order (narrator clip, then character clip, etc). One AudioSource, 2D.
    public class VoicePlayer : MonoBehaviour
    {
        AudioSource src;
        readonly BarkDucking barkDucking = new BarkDucking();
        float lastDuckUpdate;
        // Unity 4's WWW.GetAudioClip decodes an OGG into native memory. These games are 32-bit
        // process, so retaining every clip heard (and every branch preloaded) eventually exhausts
        // its address space. Keep a deliberately small LRU and Destroy evicted Unity objects: just
        // removing a managed dictionary entry does not release their native/FMOD allocations.
        sealed class CacheEntry
        {
            public AudioClip clip;
            public long bytes;
            public long touched;
        }
        readonly Dictionary<string, CacheEntry> cache = new Dictionary<string, CacheEntry>();
        readonly Dictionary<string, int> cachePins = new Dictionary<string, int>();
        readonly Dictionary<string, List<Action<AudioClip>>> loading =
            new Dictionary<string, List<Action<AudioClip>>>();
        const int MaxCacheClips = 48;
        const long MaxCacheBytes = 64L * 1024L * 1024L;
        const int MaxPreloadClips = 12;
        long cacheBytes = 0;
        long cacheClock = 0;
        int cacheEvictions = 0;
        int preloadToken = 0;
        int playToken = 0;                 // bump to cancel any in-flight sequence
        string root = "";

        // Pitch-preserving speed: clips time-stretched via WSOLA, keyed by rel path, all baked
        // at one speed (stretchedAtSpeed); a speed change flushes them. currentClipFactor is the
        // speed baked into the clip assigned to src (1 = unstretched), so the effective pitch to
        // reach the configured speed is Speed()/currentClipFactor.
        readonly Dictionary<string, AudioClip> stretched = new Dictionary<string, AudioClip>();
        float stretchedAtSpeed = 1f;
        float currentClipFactor = 1f;
        bool stretchBroken = false;        // set if clip PCM turns out to be unreadable
        bool stretchLogged = false;        // one positive log line proving the stretch path ran

        void Awake()
        {
            src = gameObject.AddComponent<AudioSource>();
            src.playOnAwake = false;
            src.loop = false;
            src.ignoreListenerPause = true;
            src.panLevel = 0f;             // Unity 4: 0 = 2D (no 3D spatialization)
            src.volume = Vol();
            lastDuckUpdate = Time.realtimeSinceStartup;
        }

        public void SetRoot(string r) { root = r; }

        // Swap in a freshly synced manifest without restarting the game. The swap is a single
        // reference assignment, which is atomic, so a patch reading Plugin.Pack mid-swap gets
        // either the whole old pack or the whole new one, never a half-built dictionary. The
        // decoded-clip cache is left alone on purpose: clips are named by content hash, so a
        // re-picked take is a new name and nothing cached can be wrong, only unused.
        void ReloadPackIfChanged()
        {
            VoicePack cur = Plugin.Pack;
            if (cur == null || !cur.IndexChanged()) return;
            VoicePack next = VoicePack.Load(cur.Root, Plugin.Log);
            if (next == null) return;                 // mid-copy or unreadable; try again in 2s
            Plugin.Pack = next;
            if (Plugin.Log != null)
                Plugin.Log.LogInfo("Voicepack reloaded: " + next.LineCount + " voiced nodes (was "
                                   + cur.LineCount + ") - picked up a sync, no restart needed.");
        }

        // Shift+Plus / Shift+Minus: live playback-speed adjustment. Persists via the config entry
        // (BepInEx saves on set). A small OSD confirms the new value for a moment.
        float osdUntil = 0f;
        string osdText = "";

        // Watch for the lab syncing a new manifest under the running game (see VoicePack
        // .IndexChanged). Stat'ing one file every couple of seconds is free next to a frame.
        float nextPackCheck = 0f;

        // The one hard boundary for barks. A bark belongs to an actor standing on a map; when the
        // map goes, so does he. Everything else (conversation end, popup close, a node with no VO)
        // only stops the main channel now (see StopVoice). Initialised on the first frame so the
        // plugin loading does not count as a scene change.
        int lastLevel = -1;

        void Update()
        {
            UpdateBarkVolume();
            int lvl = Application.loadedLevel;
            if (lastLevel < 0) lastLevel = lvl;
            else if (lvl != lastLevel) { lastLevel = lvl; preloadToken++; StopBarks(); }
            // Stretched clips that were flushed while still audible get destroyed here once
            // their source lets go of them (see FlushStretched).
            if (deferredDestroy.Count > 0) SweepDeferred();
            if (cache.Count > MaxCacheClips || cacheBytes > MaxCacheBytes) TrimCache(null);
            if (Time.realtimeSinceStartup >= nextPackCheck)
            {
                nextPackCheck = Time.realtimeSinceStartup + 2f;
                ReloadPackIfChanged();
            }
            if (Plugin.CfgSpeed == null) return;
            bool shift = Input.GetKey(KeyCode.LeftShift) || Input.GetKey(KeyCode.RightShift);
            if (!shift) return;
            float delta = 0f;
            if (Input.GetKeyDown(KeyCode.Equals) || Input.GetKeyDown(KeyCode.Plus) || Input.GetKeyDown(KeyCode.KeypadPlus)) delta = 0.05f;
            else if (Input.GetKeyDown(KeyCode.Minus) || Input.GetKeyDown(KeyCode.KeypadMinus)) delta = -0.05f;
            if (delta == 0f) return;
            float v = Mathf.Clamp(Plugin.CfgSpeed.Value + delta, 0.5f, 2f);
            v = Mathf.Round(v * 100f) / 100f;      // keep the cfg value tidy (1.05, 1.1, ...)
            Plugin.CfgSpeed.Value = v;
            ApplyLive();                                       // apply to the line playing right now
            osdText = "Voice speed: " + v.ToString("0.00") + "x";
            osdUntil = Time.realtimeSinceStartup + 2f;
            if (Plugin.Log != null) Plugin.Log.LogInfo(osdText);
        }

        static Texture2D white;   // Unity 4.2 has no Texture2D.whiteTexture

        void OnGUI()
        {
            if (Time.realtimeSinceStartup > osdUntil) return;
            if (white == null)
            {
                white = new Texture2D(1, 1);
                white.SetPixel(0, 0, Color.white);
                white.Apply();
            }
            GUIStyle st = new GUIStyle(GUI.skin.label);
            st.fontSize = 18;
            st.fontStyle = FontStyle.Bold;
            st.normal.textColor = Color.white;
            GUI.color = new Color(0f, 0f, 0f, 0.75f);
            GUI.DrawTexture(new Rect(18f, 14f, 220f, 34f), white);
            GUI.color = Color.white;
            GUI.Label(new Rect(28f, 20f, 210f, 26f), osdText, st);
        }

        static float Vol()
        {
            return (Plugin.CfgVolume != null) ? Mathf.Clamp01(Plugin.CfgVolume.Value) : 1f;
        }

        static float Speed()
        {
            return (Plugin.CfgSpeed != null) ? Mathf.Clamp(Plugin.CfgSpeed.Value, 0.5f, 2f) : 1f;
        }

        static float DuckLevel()
        {
            return Plugin.CfgBarkDuckVolume != null ? BarkDucking.Clamp(Plugin.CfgBarkDuckVolume.Value) : BarkDucking.DefaultLevel;
        }

        void UpdateBarkVolume()
        {
            float now = Time.realtimeSinceStartup;
            float elapsed = now - lastDuckUpdate;
            lastDuckUpdate = now;
            if (barkSrcs == null) return;
            for (int i = 0; i < barkSrcs.Length; i++)
                if (barkSrcs[i] != null)
                {
                    barkGain[i] = barkDucking.Advance(barkGain[i], elapsed, DuckLevel());
                    barkSrcs[i].volume = Vol() * barkGain[i];
                }
        }

        // Identifies the current playback request; used to stop loadscreen narration when the
        // loading screen closes without killing whatever line may have started since.
        public int CurrentToken() { return playToken; }

        static bool PreservePitch()
        {
            return Plugin.CfgPreservePitch == null || Plugin.CfgPreservePitch.Value;
        }

        // Re-read volume/speed config and apply to whatever is playing right now (options sliders).
        // A clip already playing keeps whatever stretch it was baked with; the residual pitch
        // covers the difference until the next line starts (which stretches at the new speed).
        public void ApplyLive()
        {
            if (src == null) return;
            src.volume = Vol();
            src.pitch = Speed() / currentClipFactor;
            if (barkSrcs != null)
                for (int i = 0; i < barkSrcs.Length; i++)
                    if (barkSrcs[i] != null)
                    {
                        barkSrcs[i].volume = Vol() * barkGain[i];
                        barkSrcs[i].pitch = Speed() / barkFactor[i];
                    }
        }

        // Stop whatever is on the MAIN channel (dialogue / narration / inspect), leaving the bark
        // channel alone. This is what every "the thing I was voicing is over" hook wants: a
        // conversation ending, a node with no VO, a popup or loadscreen closing. None of those are
        // reasons to silence an actor shouting somewhere on the map.
        //
        // Killing barks here was a real bug, not a theoretical one. Petting Dante in the Haven runs
        // the Global_PetDog trigger, which draws "Woof!" over him AND closes his conversation in the
        // same beat. PlayBark starts a coroutine that must stream and decode the OGG before it can
        // call Play(), so the clip is never audible in the frame it was requested, and
        // EndConversation's old StopAll bumped barkGen a frame later, cancelling it every single time.
        // The bark was voiced, found, and dispatched (the log says so), and never made a sound.
        public void StopVoice()
        {
            StopVoice("unnamed");
        }

        // `why` names the hook that cancelled, so the log says which one silenced a line rather
        // than leaving four candidates and no way to tell them apart.
        public void StopVoice(string why)
        {
            bool live = (src != null && src.isPlaying);
            playToken++;
            barkDucking.Stop();
            if (src != null) { src.Stop(); src.clip = null; }
            TrimCache(null);
            if (Plugin.CfgLogLines != null && Plugin.CfgLogLines.Value && Plugin.Log != null)
                Plugin.Log.LogInfo("StopVoice(" + why + ") token now " + playToken
                                   + (live ? " — cut a clip that was audible" : " — nothing was audible yet"));
        }

        public void PlaySequence(string[] relPaths)
        {
            playToken++;
            int myToken = playToken;
            if (src != null) { src.Stop(); src.clip = null; }
            if (relPaths == null || relPaths.Length == 0) { barkDucking.Stop(); return; }
            barkDucking.Begin(myToken);
            // Barks are deliberately NOT stopped here. Combat-end reaction barks (e.g. Paco's "They
            // won't attack us anymore." / Coyote's "Gino? Gino!") fire the same beat a post-combat
            // conversation auto-opens; stopping barks on every dialogue line cut them off a frame
            // after they fired, before they were ever audible. Preserve their bubble timing, but
            // duck them throughout the main sequence so the foreground line stays intelligible.
            // They are only cleared on a scene change (Update's level watch).
            StartCoroutine(PlaySeq(relPaths, myToken));
        }

        // Narration and inspect text carry the same Wait, but they share the one voice channel with
        // conversation VO, so a scheduled line gives way instead of talking over whatever started
        // while it was waiting. (Barks have their own channel and no such rule.)
        public void PlaySequenceDelayed(string[] relPaths, float wait)
        {
            if (relPaths == null || relPaths.Length == 0) return;
            if (wait <= 0.01f) { PlaySequence(relPaths); return; }
            StartCoroutine(SequenceAfter(relPaths, wait, Application.loadedLevel));
        }

        IEnumerator SequenceAfter(string[] relPaths, float wait, int level)
        {
            float t = 0f;
            while (t < wait)
            {
                if (Application.loadedLevel != level) yield break;
                t += Time.deltaTime;
                yield return null;
            }
            if (Application.loadedLevel != level) yield break;
            if (src != null && src.isPlaying) yield break;
            PlaySequence(relPaths);
        }

        // ---- combat barks -------------------------------------------------------
        // Barks play on their own small pool of AudioSources so a new bark never truncates one
        // already playing: two actors shouting at once overlap, the same way their text bubbles
        // do on screen. Barks never preempt the main channel either. Per-line dialogue/inspect
        // playback (PlaySequence) does NOT silence barks, and neither does a conversation ending or
        // a popup closing; the one thing that clears them is a scene change (Update's level watch).
        AudioSource[] barkSrcs;
        bool[] barkBusy;
        string[] barkRel;     // first clip of the bark each slot is voicing (echo suppression)
        float[] barkFactor;   // stretch factor baked into the clip each slot is playing
        float[] barkGain;     // separate fade for existing barks and newly started quiet barks
        int barkGen = 0;      // bump to cancel all in-flight bark sequences

        int FreeBarkSlot()
        {
            if (barkSrcs == null)
            {
                barkSrcs = new AudioSource[3];
                barkBusy = new bool[3];
                barkRel = new string[3];
                barkFactor = new float[] { 1f, 1f, 1f };
                barkGain = new float[] { 1f, 1f, 1f };
                for (int i = 0; i < barkSrcs.Length; i++)
                {
                    AudioSource s = gameObject.AddComponent<AudioSource>();
                    s.playOnAwake = false;
                    s.loop = false;
                    s.ignoreListenerPause = true;
                    s.panLevel = 0f;
                    barkSrcs[i] = s;
                }
            }
            for (int i = 0; i < barkSrcs.Length; i++)
                if (!barkBusy[i]) return i;
            return -1;
        }

        // A floating-text action can hold its own bubble back. The scene author gives it a Wait, and
        // the engine builds the bubble immediately but keeps it hidden until that many seconds have
        // passed (SpeechBubble.delayTime counts down in Update, then shows it). One Dragonfall
        // trigger outside the Haven fires Glory's "Let's get inside." with Wait 1 and Dietrich's
        // reply with Wait 6: speaking both when the action ran shouted them over each other, five
        // seconds before Dietrich's bubble existed on screen. 78 triggers across the three packs
        // fire two or more barks at once, 60 of them with different waits.
        //
        // So a bark with a wait is scheduled rather than played, and it does NOT hold a bark slot
        // while it waits - the slot is claimed when it actually speaks, or three staggered barks
        // from one trigger would occupy the whole pool for six seconds of silence.
        public void PlayBark(string[] relPaths)
        {
            PlayBark(relPaths, 0f);
        }

        public void PlayBark(string[] relPaths, float wait)
        {
            if (relPaths == null || relPaths.Length == 0) return;
            if (wait > 0.01f)
            {
                StartCoroutine(BarkAfter(relPaths, wait, Application.loadedLevel));
                return;
            }
            PlayBarkNow(relPaths);
        }

        IEnumerator BarkAfter(string[] relPaths, float wait, int level)
        {
            // Scaled time (Time.deltaTime), because the engine's own countdown is scaled: whatever
            // holds the bubble back has to hold the voice back by exactly as much.
            //
            // Deliberately NOT cancelled by barkGen. A conversation opening mid-wait bumps that, and
            // the bubble this bark belongs to is still going to appear on screen regardless - the
            // post-combat reaction barks this channel exists for fire the same beat a conversation
            // auto-opens. A scene change is the one event that means the speaker is gone.
            float t = 0f;
            while (t < wait)
            {
                if (Application.loadedLevel != level) yield break;
                t += Time.deltaTime;
                yield return null;
            }
            if (Application.loadedLevel != level) yield break;
            PlayBarkNow(relPaths);
        }

        void PlayBarkNow(string[] relPaths)
        {
            if (relPaths == null || relPaths.Length == 0) return;
            bool log = Plugin.CfgLogLines != null && Plugin.CfgLogLines.Value && Plugin.Log != null;
            // Bark clips are keyed by text, so a repeat of the SAME line while it's still in the
            // air would layer the identical waveform over its own tail (echo/phasing). Drop it;
            // the line is literally already being shouted.
            if (barkRel != null)
                for (int i = 0; i < barkRel.Length; i++)
                    if (barkBusy[i] && barkRel[i] == relPaths[0])
                    {
                        if (log) Plugin.Log.LogInfo("bark dropped (same line already playing)");
                        return;
                    }
            int slot = FreeBarkSlot();
            if (slot < 0)
            {
                // three actors already shouting; dropping the fourth beats cutting one off
                if (log) Plugin.Log.LogInfo("bark dropped (all bark sources busy)");
                return;
            }
            barkBusy[slot] = true;
            barkRel[slot] = relPaths[0];
            StartCoroutine(PlayBarkSeq(slot, relPaths, barkGen));
        }

        public void StopBarks()
        {
            barkGen++;
            if (barkSrcs == null) return;
            for (int i = 0; i < barkSrcs.Length; i++)
                if (barkSrcs[i] != null) { barkSrcs[i].Stop(); barkSrcs[i].clip = null; }
            TrimCache(null);
        }

        IEnumerator PlayBarkSeq(int slot, string[] relPaths, int myGen)
        {
            VoicePack playbackPack = Plugin.Pack;
            // A bark can never be audible in the frame it was requested: the clip has to be streamed
            // and decoded first. So "cancelled before it played" is the failure mode to watch for -
            // it means something bumped barkGen in that window and the bark was silent despite being
            // found and dispatched. That is exactly how the Haven "Woof!" went missing.
            bool played = false;
            try
            {
                AudioSource s = barkSrcs[slot];
                for (int i = 0; i < relPaths.Length; i++)
                {
                    if (myGen != barkGen) yield break;
                    string rel = relPaths[i];
                    Pin(rel);
                    AudioClip clip = null;
                    try
                    {
                        if (!TryCached(rel, out clip))
                            yield return StartCoroutine(LoadClip(rel, delegate(AudioClip c) { clip = c; }));
                        if (myGen != barkGen) yield break;
                        if (clip == null) continue;
                        AudioClip toPlay = clip;
                        // token -1: reuse the stretch cache without touching currentClipFactor
                        yield return StartCoroutine(StretchAsync(rel, clip, -1,
                            delegate(AudioClip c) { toPlay = c; }));
                        if (myGen != barkGen || s == null) yield break;
                        float factor = (toPlay != clip) ? Speed() : 1f;
                        barkFactor[slot] = factor;
                        barkGain[slot] = barkDucking.StartingGain(DuckLevel());
                        s.volume = Vol() * barkGain[slot];
                        s.clip = toPlay;
                        s.pitch = Speed() / factor;
                        s.Play();
                        if (s.isPlaying && playbackPack != null) playbackPack.RecordPlayed(relPaths, i);
                        played = true;
                        while (myGen == barkGen && s != null && s.isPlaying)
                            yield return null;
                        if (myGen != barkGen) yield break;
                    }
                    finally
                    {
                        Unpin(rel);
                    }
                    if (i < relPaths.Length - 1)
                    {
                        float gap = (Plugin.CfgSegmentGap != null) ? Mathf.Max(0f, Plugin.CfgSegmentGap.Value) : 0.3f;
                        float t0 = Time.realtimeSinceStartup;
                        while (myGen == barkGen && (Time.realtimeSinceStartup - t0) < gap)
                            yield return null;
                        if (myGen != barkGen) yield break;
                    }
                }
            }
            finally
            {
                if (barkSrcs != null && slot >= 0 && slot < barkSrcs.Length && barkSrcs[slot] != null)
                    barkSrcs[slot].clip = null;
                barkBusy[slot] = false;
                TrimCache(null);
                if (!played && myGen != barkGen && Plugin.CfgLogLines != null && Plugin.CfgLogLines.Value
                    && Plugin.Log != null)
                    Plugin.Log.LogInfo("bark cancelled before it played: " + relPaths[0]);
            }
        }

        // A cancelled sequence used to be completely silent in the log: every abort below is a bare
        // `yield break`, so "dispatched but never audible" and "played fine" produce identical
        // logs. That is not a theoretical gap - it is the shape of the Dante "Woof!" bug, and it
        // cost a whole session of looking at take records and voice pitch to establish that the
        // clip which never sounded was the right clip all along. PlaySequence cannot make a sound
        // in the frame it is called (the OGG has to be streamed and decoded first), so ANY main
        // channel cancel in the frames that follow kills it before src.Play() is ever reached.
        // Say so, with the stage it died at, so the next one of these is one log line instead of
        // an investigation.
        void CancelLog(string[] rel, int i, string stage, int myToken)
        {
            if (Plugin.CfgLogLines == null || !Plugin.CfgLogLines.Value || Plugin.Log == null) return;
            Plugin.Log.LogInfo("narration CANCELLED " + stage + " (segment " + (i + 1) + "/" + rel.Length
                               + ", token " + myToken + " -> " + playToken + ") " + rel[i]);
        }

        IEnumerator PlaySeq(string[] relPaths, int myToken)
        {
            try
            {
                yield return StartCoroutine(PlayMainSegments(relPaths, myToken));
            }
            finally
            {
                barkDucking.End(myToken);
            }
        }

        IEnumerator PlayMainSegments(string[] relPaths, int myToken)
        {
            VoicePack playbackPack = Plugin.Pack;
            for (int i = 0; i < relPaths.Length; i++)
            {
                if (myToken != playToken) { CancelLog(relPaths, i, "before load", myToken); yield break; }
                string rel = relPaths[i];
                Pin(rel);
                AudioClip clip = null;
                try
                {
                    if (!TryCached(rel, out clip))
                        yield return StartCoroutine(LoadClip(rel, delegate(AudioClip c) { clip = c; }));
                    if (myToken != playToken) { CancelLog(relPaths, i, "while loading the clip", myToken); yield break; }
                    if (clip == null) continue;      // failed load -> skip this segment, keep going
                    AudioClip toPlay = clip;
                    yield return StartCoroutine(StretchAsync(rel, clip, myToken,
                        delegate(AudioClip c) { toPlay = c; }));
                    if (myToken != playToken) { CancelLog(relPaths, i, "while time-stretching", myToken); yield break; }
                    src.volume = Vol();
                    src.clip = toPlay;
                    src.pitch = Speed() / currentClipFactor;
                    src.Play();
                    if (src.isPlaying && playbackPack != null) playbackPack.RecordPlayed(relPaths, i);
                    // The other way a segment goes silent without a word in the log: Play() on a clip
                    // the streamer has not finished decoding is a no-op, isPlaying stays false, the
                    // wait below falls straight through and the sequence "completes" in one frame.
                    if (Plugin.CfgLogLines != null && Plugin.CfgLogLines.Value && Plugin.Log != null
                        && (src == null || !src.isPlaying))
                        Plugin.Log.LogWarning("narration SILENT: Play() left the source stopped (segment "
                                              + (i + 1) + "/" + relPaths.Length + ", vol=" + src.volume
                                              + ", ready=" + (toPlay != null && toPlay.isReadyToPlay)
                                              + ") " + rel);
                    // Wait until this clip finishes or we get preempted (Unity 4 has no WaitWhile).
                    while (myToken == playToken && src != null && src.isPlaying)
                        yield return null;
                    if (myToken != playToken) { CancelLog(relPaths, i, "mid-clip", myToken); yield break; }
                }
                finally
                {
                    Unpin(rel);
                }
                // Natural beat between segments (narrator -> character, etc.) so the voice swap
                // doesn't feel abrupt. Not before the first clip or after the last.
                if (i < relPaths.Length - 1)
                {
                    float gap = (Plugin.CfgSegmentGap != null) ? Mathf.Max(0f, Plugin.CfgSegmentGap.Value) : 0.3f;
                    float t0 = Time.realtimeSinceStartup;
                    while (myToken == playToken && (Time.realtimeSinceStartup - t0) < gap)
                        yield return null;
                    if (myToken != playToken) yield break;
                }
            }
            if (myToken == playToken && src != null) src.clip = null;
            TrimCache(null);
        }

        // ---- pitch-preserving time-stretch (WSOLA) ------------------------------
        // AudioSource.pitch alone is a tape-style speedup: 2x speed = +1 octave (Mickey Mouse).
        // Instead, when PreservePitch is on, bake the tempo change into the samples with a
        // waveform-similarity overlap-add stretch and play the result at its natural pitch.

        // Hands `done` the clip to actually play (stretched when possible, the original otherwise)
        // and sets currentClipFactor to the speed baked into it. The sample crunching runs on a
        // background thread: typical clips take a few ms, but minute-long narration would freeze
        // the main thread for a second or more on the game's old Mono runtime.
        IEnumerator StretchAsync(string rel, AudioClip clip, int token, Action<AudioClip> done)
        {
            float speed = Speed();
            if (stretchBroken || !PreservePitch() || Mathf.Abs(speed - 1f) < 0.025f)
            {
                if (stretched.Count > 0) FlushStretched();   // back to 1x / feature off: free the PCM
                if (playToken == token) currentClipFactor = 1f;
                done(clip); yield break;
            }
            if (!clip.isReadyToPlay)
            {
                // still decoding (LoadClip's ready-wait can time out on a slow disk); play it raw
                // this once rather than concluding the PCM is unreadable for the whole session
                if (playToken == token) currentClipFactor = 1f;
                done(clip); yield break;
            }
            if (Mathf.Abs(stretchedAtSpeed - speed) > 0.001f) FlushStretched();
            stretchedAtSpeed = speed;

            AudioClip hit;
            if (stretched.TryGetValue(rel, out hit) && hit != null)
            {
                if (playToken == token) currentClipFactor = speed;
                done(hit); yield break;
            }

            int channels = clip.channels;
            int freqHz = clip.frequency;
            float[] data = null;
            try
            {
                data = new float[clip.samples * channels];
                clip.GetData(data, 0);
            }
            catch (Exception e)
            {
                if (Plugin.Log != null) Plugin.Log.LogWarning("preserve-pitch: GetData failed: " + e.Message);
                data = null;
            }
            if (data == null || AllZero(data))
            {
                // WWW-loaded clip refused to hand over PCM; without samples there is nothing
                // to stretch, so fall back to tape-style speed for the rest of the session.
                stretchBroken = true;
                if (Plugin.Log != null)
                    Plugin.Log.LogWarning("preserve-pitch: clip PCM not readable; falling back to tape-style speed (pitch will shift).");
                if (playToken == token) currentClipFactor = 1f;
                done(clip); yield break;
            }

            StretchJob job = new StretchJob(data, channels, freqHz, speed);
            Thread worker = new Thread(job.Run);
            worker.IsBackground = true;
            worker.Start();
            while (!job.done) yield return null;

            // null = clip too short to stretch; a moved stretchedAtSpeed means the user changed
            // speed while we crunched, so this result no longer matches the cache's speed.
            AudioClip sc = null;
            if (job.output != null && Mathf.Abs(stretchedAtSpeed - speed) <= 0.001f)
            {
                try
                {
                    sc = AudioClip.Create(rel + "@" + speed.ToString("0.00"),
                                          job.output.Length / channels, channels, freqHz, false, false);
                    sc.SetData(job.output, 0);
                }
                catch (Exception e)
                {
                    if (Plugin.Log != null) Plugin.Log.LogWarning("preserve-pitch stretch failed: " + e.Message);
                    sc = null;
                }
            }
            if (sc == null)
            {
                if (playToken == token) currentClipFactor = 1f;
                done(clip); yield break;
            }
            if (!stretchLogged)
            {
                stretchLogged = true;
                if (Plugin.Log != null)
                    Plugin.Log.LogInfo("preserve-pitch: time-stretch active, first clip baked at " + speed.ToString("0.00") + "x.");
            }
            // a concurrent stretch (preload vs. playback) may have cached this clip already
            AudioClip existing;
            if (stretched.TryGetValue(rel, out existing) && existing != null)
            {
                Destroy(sc);
                sc = existing;
            }
            else
            {
                if (stretched.Count > 32) FlushStretched();   // bound uncompressed-PCM memory
                stretched[rel] = sc;
            }
            if (playToken == token) currentClipFactor = speed;
            done(sc);
        }

        class StretchJob
        {
            readonly float[] input;
            readonly int channels;
            readonly int freq;
            readonly float speed;
            public volatile bool done;
            public float[] output;

            public StretchJob(float[] input, int channels, int freq, float speed)
            {
                this.input = input; this.channels = channels; this.freq = freq; this.speed = speed;
            }

            public void Run()
            {
                try { output = Wsola(input, channels, freq, speed); }
                catch (Exception) { output = null; }
                done = true;
            }
        }

        // With the bark channel, a flush can hit while another source is mid-clip (speed change
        // during a bark, cache cap with two barks in the air), so destroying everything outright
        // would truncate audible playback. In-use clips go to deferredDestroy and are reaped by
        // Update once their source releases them.
        readonly List<AudioClip> deferredDestroy = new List<AudioClip>();

        bool ClipInUse(AudioClip c)
        {
            if (src != null && src.clip == c && src.isPlaying) return true;
            if (barkSrcs != null)
                for (int i = 0; i < barkSrcs.Length; i++)
                    if (barkSrcs[i] != null && barkSrcs[i].clip == c && barkSrcs[i].isPlaying) return true;
            return false;
        }

        void SweepDeferred()
        {
            for (int i = deferredDestroy.Count - 1; i >= 0; i--)
            {
                AudioClip c = deferredDestroy[i];
                if (c != null && ClipInUse(c)) continue;
                if (c != null) Destroy(c);
                deferredDestroy.RemoveAt(i);
            }
        }

        void FlushStretched()
        {
            foreach (AudioClip c in stretched.Values)
            {
                if (c == null) continue;
                if (ClipInUse(c)) deferredDestroy.Add(c);
                else Destroy(c);
            }
            stretched.Clear();
        }

        static bool AllZero(float[] data)
        {
            for (int i = 0; i < data.Length; i++)
                if (data[i] != 0f) return false;
            return true;
        }

        // Time-stretch interleaved PCM by `speed` (2.0 -> half as long, same pitch). 40ms Hann
        // windows, 50% overlap-add; each analysis frame is picked within +-8ms of its nominal
        // position by waveform similarity against the natural continuation of the previous frame,
        // which is what avoids the metallic phasing of naive overlap-add. Offsets are searched on
        // a mono mixdown and applied to all channels. Returns null if the clip is too short.
        static float[] Wsola(float[] input, int channels, int freq, float speed)
        {
            int inFrames = input.Length / channels;
            int win = Mathf.Clamp((int)(freq * 0.040f) & ~1, 256, 8192);
            int hop = win / 2;
            int search = Mathf.Max(16, (int)(freq * 0.008f));
            int outFrames = (int)(inFrames / speed);
            if (inFrames < win * 2 || outFrames < win) return null;

            float[] mono;
            if (channels == 1) mono = input;
            else
            {
                mono = new float[inFrames];
                for (int i = 0; i < inFrames; i++)
                {
                    float s = 0f;
                    for (int c = 0; c < channels; c++) s += input[i * channels + c];
                    mono[i] = s / channels;
                }
            }

            float[] hann = new float[win];
            for (int j = 0; j < win; j++)
                hann[j] = 0.5f * (1f - Mathf.Cos(2f * Mathf.PI * j / (win - 1)));

            float[] output = new float[outFrames * channels];
            int prevStart = 0;
            for (int k = 0; ; k++)
            {
                int outPos = k * hop;
                if (outPos >= outFrames) break;
                // final windows write partially instead of stopping a full window early,
                // which would drop the clip's last word-ending at speeds > 1
                int writeLen = Mathf.Min(win, outFrames - outPos);
                int start = 0;
                if (k > 0)
                {
                    int ideal = (int)(outPos * speed);
                    int lo = Mathf.Max(0, ideal - search);
                    int hi = Mathf.Min(inFrames - win, ideal + search);
                    int natural = Mathf.Min(prevStart + hop, inFrames - win);
                    start = (hi <= lo) ? Mathf.Clamp(ideal, 0, inFrames - win)
                                       : BestOffset(mono, natural, lo, hi, hop);
                }
                prevStart = start;
                for (int j = 0; j < writeLen; j++)
                {
                    float w = hann[j];
                    int inIdx = (start + j) * channels;
                    int outIdx = (outPos + j) * channels;
                    for (int c = 0; c < channels; c++)
                        output[outIdx + c] += input[inIdx + c] * w;
                }
            }
            return output;
        }

        // Coarse-then-fine cross-correlation argmax: candidate starts in [lo, hi] scored against
        // the reference at `natural`, comparing `len` samples. Decimated taps keep this cheap
        // enough for the game's old Mono runtime.
        static int BestOffset(float[] mono, int natural, int lo, int hi, int len)
        {
            int best = lo;
            float bestScore = float.MinValue;
            for (int s = lo; s <= hi; s += 4)
            {
                float score = Corr(mono, s, natural, len);
                if (score > bestScore) { bestScore = score; best = s; }
            }
            int lo2 = Mathf.Max(lo, best - 3), hi2 = Mathf.Min(hi, best + 3);
            for (int s = lo2; s <= hi2; s++)
            {
                if (s == best) continue;
                float score = Corr(mono, s, natural, len);
                if (score > bestScore) { bestScore = score; best = s; }
            }
            return best;
        }

        static float Corr(float[] mono, int a, int b, int len)
        {
            float sum = 0f;
            for (int j = 0; j < len; j += 4)
                sum += mono[a + j] * mono[b + j];
            return sum;
        }

        public string CachePolicyDescription()
        {
            return "decoded-audio cache: " + MaxCacheClips + " clips / "
                + (MaxCacheBytes / (1024L * 1024L)) + " MiB LRU; conversation preload: "
                + MaxPreloadClips + " clips";
        }

        static long ClipBytes(AudioClip clip)
        {
            if (clip == null) return 0;
            // Unity exposes decoded sample frames. Four bytes/sample is the managed PCM shape and
            // a useful conservative budget even when FMOD happens to retain a 16-bit backing store.
            return (long)Mathf.Max(0, clip.samples) * (long)Mathf.Max(1, clip.channels) * 4L;
        }

        bool TryCached(string rel, out AudioClip clip)
        {
            CacheEntry e;
            if (cache.TryGetValue(rel, out e) && e != null && e.clip != null)
            {
                e.touched = ++cacheClock;
                clip = e.clip;
                return true;
            }
            clip = null;
            return false;
        }

        void Pin(string rel)
        {
            int n;
            cachePins.TryGetValue(rel, out n);
            cachePins[rel] = n + 1;
        }

        void Unpin(string rel)
        {
            int n;
            if (!cachePins.TryGetValue(rel, out n)) return;
            if (n <= 1) cachePins.Remove(rel); else cachePins[rel] = n - 1;
            TrimCache(null);
        }

        bool Pinned(string rel)
        {
            int n;
            return cachePins.TryGetValue(rel, out n) && n > 0;
        }

        void CacheClip(string rel, AudioClip clip)
        {
            if (clip == null) return;
            CacheEntry old;
            if (cache.TryGetValue(rel, out old) && old != null)
            {
                if (old.clip == clip) { old.touched = ++cacheClock; return; }
                cacheBytes -= old.bytes;
                if (old.clip != null && !ClipInUse(old.clip)) Destroy(old.clip);
            }
            CacheEntry e = new CacheEntry();
            e.clip = clip;
            e.bytes = ClipBytes(clip);
            e.touched = ++cacheClock;
            cache[rel] = e;
            cacheBytes += e.bytes;
            TrimCache(rel);
        }

        void TrimCache(string protectRel)
        {
            while (cache.Count > MaxCacheClips || cacheBytes > MaxCacheBytes)
            {
                string victim = null;
                CacheEntry oldest = null;
                foreach (KeyValuePair<string, CacheEntry> kv in cache)
                {
                    if (kv.Key == protectRel || Pinned(kv.Key) || kv.Value == null
                        || kv.Value.clip == null || ClipInUse(kv.Value.clip)) continue;
                    if (oldest == null || kv.Value.touched < oldest.touched)
                    {
                        victim = kv.Key;
                        oldest = kv.Value;
                    }
                }
                if (victim == null) break;       // all excess entries are momentarily in use
                cache.Remove(victim);
                cacheBytes -= oldest.bytes;
                if (oldest.clip != null) Destroy(oldest.clip);
                cacheEvictions++;
                if (Plugin.CfgLogLines != null && Plugin.CfgLogLines.Value && Plugin.Log != null
                    && (cacheEvictions == 1 || cacheEvictions % 100 == 0))
                    Plugin.Log.LogInfo("audio cache: " + cacheEvictions + " clip(s) evicted; holding "
                        + cache.Count + " / " + (cacheBytes / (1024L * 1024L)) + " MiB");
            }
            if (cacheBytes < 0) cacheBytes = 0;
        }

        void CompleteLoad(string rel, AudioClip clip, Action<AudioClip> ownerDone)
        {
            if (clip != null) CacheClip(rel, clip);
            List<Action<AudioClip>> waiters;
            if (loading.TryGetValue(rel, out waiters))
            {
                loading.Remove(rel);
                for (int i = 0; i < waiters.Count; i++) waiters[i](clip);
            }
            if (ownerDone != null) ownerDone(clip);
        }

        // Load one OGG clip from disk into the cache. Concurrent playback + preload requests for
        // the same path share one WWW decode; without this, the losing AudioClip was overwritten in
        // the dictionary but its native Unity object remained allocated forever.
        public IEnumerator LoadClip(string rel, Action<AudioClip> done)
        {
            AudioClip existing;
            if (TryCached(rel, out existing))
            {
                if (done != null) done(existing);
                yield break;
            }
            List<Action<AudioClip>> waiters;
            if (loading.TryGetValue(rel, out waiters))
            {
                bool finished = false;
                AudioClip joined = null;
                waiters.Add(delegate(AudioClip c) { joined = c; finished = true; });
                while (!finished) yield return null;
                if (done != null) done(joined);
                yield break;
            }
            loading[rel] = new List<Action<AudioClip>>();
            string full = Path.Combine(root, rel);
            string url;
            try { url = new Uri(full).AbsoluteUri; }        // file:///C:/...%20... handles spaces
            catch (Exception e)
            {
                if (Plugin.Log != null) Plugin.Log.LogWarning("bad path " + full + ": " + e.Message);
                CompleteLoad(rel, null, done);
                yield break;
            }
            WWW w = null;
            try { w = new WWW(url); }
            catch (Exception e)
            {
                if (Plugin.Log != null) Plugin.Log.LogWarning("load failed " + rel + ": " + e.Message);
                CompleteLoad(rel, null, done);
                yield break;
            }
            yield return w;
            if (!string.IsNullOrEmpty(w.error))
            {
                if (Plugin.Log != null) Plugin.Log.LogWarning("load failed " + rel + ": " + w.error);
                try { w.Dispose(); } catch (Exception) { }
                CompleteLoad(rel, null, done);
                yield break;
            }
            AudioClip clip = null;
            try { clip = w.GetAudioClip(false, false, AudioType.OGGVORBIS); }
            catch (Exception e)
            {
                if (Plugin.Log != null) Plugin.Log.LogWarning("decode failed " + rel + ": " + e.Message);
            }
            float start = Time.realtimeSinceStartup;   // Unity 4 has no unscaledDeltaTime
            while (clip != null && !clip.isReadyToPlay && (Time.realtimeSinceStartup - start) < 8f)
                yield return null;
            try { w.Dispose(); } catch (Exception) { }
            CompleteLoad(rel, clip, done);
        }

        // Preload a conversation's clips one at a time (avoid a burst of simultaneous WWW loads).
        public void Preload(List<string> rels)
        {
            preloadToken++;
            StartCoroutine(PreloadSeq(rels, preloadToken, Application.loadedLevel));
        }

        IEnumerator PreloadSeq(List<string> rels, int myPreloadToken, int level)
        {
            int limit = Mathf.Min(rels.Count, MaxPreloadClips);
            for (int i = 0; i < limit; i++)
            {
                if (myPreloadToken != preloadToken || Application.loadedLevel != level) yield break;
                string rel = rels[i];
                Pin(rel);
                AudioClip clip;
                try
                {
                    if (!TryCached(rel, out clip))
                    {
                        AudioClip loaded = null;
                        yield return StartCoroutine(LoadClip(rel, delegate(AudioClip c) { loaded = c; }));
                        clip = loaded;
                    }
                    if (myPreloadToken != preloadToken || Application.loadedLevel != level) yield break;
                    // Warm the time-stretch cache too, so line start doesn't pay the stretch latency.
                    // token -1 never matches playToken, so this can't touch currentClipFactor.
                    if (clip != null && !stretchBroken && PreservePitch() && Mathf.Abs(Speed() - 1f) >= 0.025f)
                        yield return StartCoroutine(StretchAsync(rel, clip, -1, delegate(AudioClip c) { }));
                }
                finally
                {
                    Unpin(rel);
                }
            }
        }

        // One-time warm-up during the load screen: decode and silently play a single clip so the
        // OGG/Vorbis decoder and the audio pipeline are already initialized before the first real
        // line. Without this, the FIRST voiced conversation of the session pays that init cost as a
        // noticeable hitch (the plugin loads very early via the Camera entrypoint, so we wait for the
        // game's audio system to come up first). Aborts cleanly if a real line preempts us.
        public void Warmup()
        {
            StartCoroutine(WarmupSeq());
        }

        IEnumerator WarmupSeq()
        {
            float t0 = Time.realtimeSinceStartup;
            while (Time.realtimeSinceStartup - t0 < 1.5f) yield return null;   // let audio system init
            string rel = null;
            try
            {
                string clipsDir = Path.Combine(root, "clips");
                if (Directory.Exists(clipsDir))
                {
                    string[] files = Directory.GetFiles(clipsDir, "*.ogg");
                    if (files.Length > 0) rel = "clips/" + Path.GetFileName(files[0]);
                }
            }
            catch (Exception) { }
            if (rel == null) yield break;
            int myToken = playToken;
            Pin(rel);
            AudioClip clip = null;
            try
            {
                yield return StartCoroutine(LoadClip(rel, delegate(AudioClip c) { clip = c; }));
                if (clip == null || src == null || playToken != myToken) yield break;   // preempted -> leave it alone
                float vol = src.volume;
                src.volume = 0f;
                src.clip = clip;
                src.Play();
                float p0 = Time.realtimeSinceStartup;
                while (playToken == myToken && src != null && src.isPlaying && (Time.realtimeSinceStartup - p0) < 0.2f)
                    yield return null;
                if (playToken == myToken && src != null)
                {
                    src.Stop();
                    src.clip = null;
                    src.volume = vol;
                }
            }
            finally
            {
                Unpin(rel);
            }
            if (Plugin.Log != null) Plugin.Log.LogInfo("audio pipeline warmed up.");
        }
    }
}
