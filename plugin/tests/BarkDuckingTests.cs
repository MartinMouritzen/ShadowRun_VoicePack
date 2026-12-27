using System;
using System.Collections;
using System.Collections.Generic;
using System.Reflection;
using SRRVoices;
using UnityEngine;

class BarkDuckingTests
{
    static int checks;
    static void Check(bool ok, string why) { checks++; if (!ok) throw new Exception(why); }
    static void Near(float actual, float expected, string why) { Check(Math.Abs(actual - expected) < 0.015f, why + ": " + actual); }
    static object Field(VoicePlayer p, string name) { return typeof(VoicePlayer).GetField(name, BindingFlags.Instance | BindingFlags.NonPublic).GetValue(p); }
    static void Call(VoicePlayer p, string name) { typeof(VoicePlayer).GetMethod(name, BindingFlags.Instance | BindingFlags.NonPublic).Invoke(p, null); }
    static AudioSource MainSource(VoicePlayer p) { return (AudioSource)Field(p, "src"); }
    static AudioSource[] Barks(VoicePlayer p) { return (AudioSource[])Field(p, "barkSrcs"); }
    static void Frames(VoicePlayer p, int count)
    {
        for (int i = 0; i < count; i++) { Time.realtimeSinceStartup += 1f / 60f; Call(p, "Update"); Coroutine.Tick(); }
    }
    static void Main(string[] args)
    {
        var pack = VoicePack.Load(args[0], Plugin.Log);
        foreach (string key in new string[] { "bark_caaf095ae6ec16c1", "bark_6f41779e37029263", "bark_19f7eb86120b39b8" })
        {
            string[] files;
            Check(pack != null && pack.TryGet(key, out files), "real runtime resolves " + key);
            pack.TryGet(key, out files);
            foreach (string file in files) Check(System.IO.File.Exists(System.IO.Path.Combine(pack.Root, file)), "runtime clip exists: " + file);
        }
        var d = new BarkDucking();
        Near(d.StartingGain(0.25f), 1f, "ordinary bark is full volume");
        d.Begin(1);
        Near(d.Advance(1f, 0.06f, 0.25f), 0.625f, "existing bark fades down over 120ms");
        Near(d.Advance(1f, 0.12f, 0.25f), 0.25f, "attack reaches 25%");
        Near(d.StartingGain(0.25f), 0.25f, "new bark starts quiet");
        d.Begin(2); d.End(1);
        Check(d.Active, "old coroutine cannot release new narration");
        d.End(2);
        Near(d.Advance(0.25f, 0.175f, 0.25f), 0.625f, "release is gradual");
        Near(d.Advance(0.25f, 0.35f, 0.25f), 1f, "release reaches normal volume");
        d.Begin(3);
        Near(d.StartingGain(0), 0, "mute configuration");
        Near(d.StartingGain(1), 1, "ducking can be disabled");
        Near(d.StartingGain(-10), 0, "lower config bound");
        Near(d.StartingGain(10), 1, "upper config bound");
        Near(d.StartingGain(float.NaN), 0.25f, "invalid config uses default");

        var p = new VoicePlayer(); Call(p, "Awake");
        p.PlayBark(new string[] { "duncan-one" }); Frames(p, 8);
        Check(Barks(p)[0].isPlaying, "Duncan's first bark plays");
        Near(Barks(p)[0].volume, 1, "barks alone retain normal volume");
        p.PlaySequence(new string[] { "heoi-one", "heoi-two" });
        Frames(p, 3);
        Check(Barks(p)[0].volume < 1 && Barks(p)[0].volume > 0.25f, "existing bark fades without stopping");
        p.PlayBark(new string[] { "duncan-two" }); Frames(p, 8);
        Check(MainSource(p).isPlaying && Barks(p)[0].isPlaying && Barks(p)[1].isPlaying, "narration and both barks retain their timing");
        Near(Barks(p)[0].volume, 0.25f, "first Duncan bark is ducked");
        Near(Barks(p)[1].volume, 0.25f, "second Duncan bark is ducked");
        Near(MainSource(p).volume, 1, "narration stays full volume");
        Plugin.CfgVolume.Value = 0.6f; Plugin.CfgSpeed.Value = 1.5f; p.ApplyLive();
        Near(Barks(p)[0].volume, 0.15f, "live master volume multiplies the ducking level");
        Near(MainSource(p).volume, 0.6f, "main channel honors master volume");
        Near(Barks(p)[1].pitch, 1.5f, "speed still applies to barks");
        MainSource(p).Stop(); Frames(p, 10);
        Check(!MainSource(p).isPlaying, "fixture is between narration segments");
        Near(Barks(p)[0].volume, 0.15f, "segment gap keeps barks lowered");
        Frames(p, 22); Check(MainSource(p).isPlaying, "next narration segment starts");
        MainSource(p).Stop(); Frames(p, 32);
        Near(Barks(p)[0].volume, 0.6f, "natural completion restores bark volume");
        p.PlaySequence(new string[] { "old-line" }); Frames(p, 2);
        p.PlaySequence(new string[] { "new-line" }); Frames(p, 15);
        Near(Barks(p)[0].volume, 0.15f, "cancelled loading sequence cannot unduck its replacement");
        p.StopVoice("test-close"); Frames(p, 23);
        Check(Barks(p)[0].isPlaying && Barks(p)[1].isPlaying, "closing conversation preserves both barks");
        Near(Barks(p)[0].volume, 0.6f, "conversation close restores volume");
        p.PlaySequence(new string[] { "missing" }); Frames(p, 35);
        Near(Barks(p)[0].volume, 0.6f, "failed load cannot leave ducking stuck");
        p.PlaySequence(new string[] { "valid" }); Frames(p, 10);
        p.PlaySequence(new string[0]); Frames(p, 25);
        Near(Barks(p)[0].volume, 0.6f, "empty replacement releases ducking");
        p.PlaySequence(new string[] { "paused-narration" });
        Time.deltaTime = 0; Frames(p, 15);
        Near(Barks(p)[0].volume, 0.15f, "ducking advances while game time is paused");
        Plugin.CfgBarkDuckVolume.Value = 1; Frames(p, 25);
        Near(Barks(p)[0].volume, 0.6f, "live disable restores active barks");
        Plugin.CfgBarkDuckVolume.Value = 0; Frames(p, 15);
        Near(Barks(p)[0].volume, 0, "live mute silences only overlapping barks");
        Check(MainSource(p).isPlaying, "mute never interrupts narration");
        Application.loadedLevel++; Frames(p, 2);
        Check(!Barks(p)[0].isPlaying && !Barks(p)[1].isPlaying, "scene change still cancels map barks");
        // Runtime reports use the selected node, even if two nodes share identical audio.
        string reportDir = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "srr-playback-" + Guid.NewGuid());
        System.IO.Directory.CreateDirectory(reportDir);
        try
        {
            System.IO.File.WriteAllText(System.IO.Path.Combine(reportDir, "voicepack.index"),
                "scene_1@actor#elf\tsame.ogg\nscene_2\tsame.ogg\nfailed\tmissing\n");
            Plugin.Pack = VoicePack.Load(reportDir, Plugin.Log);
            string report = System.IO.Path.Combine(reportDir, "last-played.tsv");
            string[] clips;
            Plugin.Pack.TryGet("scene_1@actor#elf", out clips);
            p.PlaySequence(clips); p.StopVoice("cancel-before-start"); Frames(p, 15);
            Check(!System.IO.File.Exists(report), "cancelled audio is not reported");
            p.PlaySequence(clips); Frames(p, 15);
            Check(System.IO.File.ReadAllText(report).Split('\t')[1] == "scene_1@actor#elf", "qualified variant reported on actual start");
            string previous = System.IO.File.ReadAllText(report);
            Plugin.Pack.TryGet("failed", out clips); p.PlaySequence(clips); Frames(p, 15);
            Check(System.IO.File.ReadAllText(report) == previous, "failed decoding preserves last played line");
            Plugin.Pack.TryGet("scene_2", out clips); p.PlayBark(clips); Frames(p, 15);
            Check(System.IO.File.ReadAllText(report).Split('\t')[1] == "scene_2", "bark reports requested key, not identical audio's first owner");
        }
        finally { Plugin.Pack = null; System.IO.Directory.Delete(reportDir, true); }
        Console.WriteLine("PASS: " + checks + " bark mix, playback lifecycle and configuration checks");
    }
}

namespace SRRVoices
{
    class Entry<T> { internal T Value; internal Entry(T value) { Value = value; } }
    class Log : BepInEx.Logging.ManualLogSource { }
    static class Plugin
    {
        internal static Entry<float> CfgVolume = new Entry<float>(1), CfgSpeed = new Entry<float>(1),
            CfgSegmentGap = new Entry<float>(0.3f), CfgBarkDuckVolume = new Entry<float>(0.25f);
        internal static Entry<bool> CfgPreservePitch = new Entry<bool>(false), CfgLogLines = new Entry<bool>(false);
        internal static VoicePack Pack;
        internal static Log Log = new Log();
    }
}
namespace BepInEx.Logging
{
    public class ManualLogSource { public void LogInfo(string text) { } public void LogWarning(string text) { } }
}
namespace UnityEngine
{
    public class AudioClip { public bool isReadyToPlay = true; }
    public class AudioSource
    {
        public bool playOnAwake, loop, ignoreListenerPause, isPlaying;
        public float panLevel, volume, pitch; public AudioClip clip;
        public void Play() { isPlaying = clip != null; }
        public void Stop() { isPlaying = false; }
    }
    public class GameObject { public T AddComponent<T>() where T : new() { return new T(); } }
    public class MonoBehaviour
    {
        public GameObject gameObject = new GameObject();
        public Coroutine StartCoroutine(IEnumerator routine) { return Coroutine.Start(routine); }
    }
    public class Coroutine
    {
        static readonly List<Coroutine> running = new List<Coroutine>();
        IEnumerator routine; Coroutine waiting; bool done;
        public static Coroutine Start(IEnumerator e) { var c = new Coroutine { routine = e }; running.Add(c); c.Step(); return c; }
        void Step()
        {
            if (done || (waiting != null && !waiting.done)) return;
            if (!routine.MoveNext()) { done = true; ((IDisposable)routine).Dispose(); }
            else waiting = routine.Current as Coroutine;
        }
        public static void Tick() { foreach (var c in running.ToArray()) c.Step(); running.RemoveAll(delegate(Coroutine c) { return c.done; }); }
    }
    public static class Application { public static int loadedLevel = 1; }
    public static class Time { public static float realtimeSinceStartup, deltaTime = 1f / 60f; }
    public static class Mathf
    {
        public static float Clamp01(float v) { return Clamp(v, 0, 1); }
        public static float Clamp(float v, float lo, float hi) { return Math.Max(lo, Math.Min(hi, v)); }
        public static float Max(float a, float b) { return Math.Max(a, b); }
        public static float Round(float v) { return (float)Math.Round(v); }
    }
    public enum KeyCode { LeftShift, RightShift, Equals, Plus, KeypadPlus, Minus, KeypadMinus }
    public static class Input { public static bool GetKey(KeyCode c) { return false; } public static bool GetKeyDown(KeyCode c) { return false; } }
    public class Texture2D { public Texture2D(int x, int y) { } public void SetPixel(int x, int y, Color c) { } public void Apply() { } }
    public struct Color { public static Color white; public Color(float r, float g, float b, float a) { } }
    public struct Rect { public Rect(float x, float y, float w, float h) { } }
    public enum FontStyle { Bold }
    public class GUIStyleState { public Color textColor; }
    public class GUIStyle { public int fontSize; public FontStyle fontStyle; public GUIStyleState normal = new GUIStyleState(); public GUIStyle(GUIStyle s) { } }
    public class GUISkin { public GUIStyle label; }
    public static class GUI { public static GUISkin skin = new GUISkin(); public static Color color; public static void DrawTexture(Rect r, Texture2D t) { } public static void Label(Rect r, string s, GUIStyle st) { } }
}
