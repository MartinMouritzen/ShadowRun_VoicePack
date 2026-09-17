using System;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using HarmonyLib;
using UnityEngine;
using isogame;

namespace SRRVoices
{
    // Voice the "click to inspect" one-liners (InteractionBehaviorInspect). These are NOT
    // conversations, so ShowNodeText doesn't see them — they go through
    // InteractableObject.handleInspectInteraction, which reads interactionData.inspectInteraction.inspectText
    // and shows it as floating GM text. We key inspect clips by md5(rawInspectText) (see build_voicepack.py).
    [HarmonyPatch(typeof(InteractableObject), "handleInspectInteraction")]
    public static class Patch_Inspect
    {
        static void Postfix(InteractableObject __instance, bool __result)
        {
            if (Plugin.CfgEnabled == null || !Plugin.CfgEnabled.Value) return;
            if (Plugin.CfgInspect != null && !Plugin.CfgInspect.Value) return;   // inspects disabled in config
            if (Plugin.CfgLogLines != null && Plugin.CfgLogLines.Value)
                Plugin.Log.LogInfo("handleInspectInteraction fired (result=" + __result + ")");   // diagnostic: does it fire at all?
            if (!__result || Plugin.Pack == null || Plugin.Player == null || __instance == null) return;
            try
            {
                InteractionBehaviorRoot data = __instance.interactionData;
                if (data == null || data.inspectInteraction == null) return;
                string raw = data.inspectInteraction.inspectText;
                if (string.IsNullOrEmpty(raw)) return;
                string key = "insp_" + Md5Hex16(raw);
                bool log = Plugin.CfgLogLines != null && Plugin.CfgLogLines.Value;
                string[] clips;
                // An inspect whose text holds a template variable ("The special today is a
                // $(scene.CafeSpecial).") ships one clip per value, keyed by the hash of the
                // SUBSTITUTED sentence. Expanding the raw text through the game's own routine and
                // hashing that finds it; when nothing was substituted the hash is unchanged and
                // this costs one dictionary miss.
                string shown = Variants.ExpandText(raw);
                if (shown != null && shown != raw)
                {
                    string vkey = "insp_" + Md5Hex16(shown);
                    if (Plugin.Pack.TryGet(vkey, out clips))
                    {
                        if (Plugin.InspectDebounced(vkey)) return;
                        if (log) Plugin.Log.LogInfo("play inspect " + vkey + " (variant)");
                        Plugin.Player.PlaySequence(clips);
                        return;
                    }
                }
                if (Plugin.Pack.TryGet(key, out clips))
                {
                    if (Plugin.InspectDebounced(key)) return;
                    if (log) Plugin.Log.LogInfo("play inspect " + key + " (" + clips.Length + " clips)");
                    Plugin.Player.PlaySequence(clips);
                }
                else if (log)
                {
                    // Diagnostic: the hook DID fire but no clip matched. Emit the computed key + the
                    // exact runtime text (quoted, length) so we can reconcile the md5.
                    Plugin.Log.LogInfo("inspect MISS " + key + " len=" + raw.Length + " text=<<" + raw + ">>");
                }
            }
            catch (Exception e)
            {
                if (Plugin.Log != null) Plugin.Log.LogWarning("inspect hook: " + e.Message);
            }
        }

        // Must match Python: hashlib.md5(text.encode('utf-8')).hexdigest()[:16]
        internal static string Md5Hex16(string s)
        {
            MD5 md5 = MD5.Create();
            byte[] h = md5.ComputeHash(Encoding.UTF8.GetBytes(s));
            StringBuilder sb = new StringBuilder();
            for (int i = 0; i < h.Length; i++) sb.Append(h[i].ToString("x2"));
            return sb.ToString().Substring(0, 16);
        }
    }

    // Loading screens: SceneLoader.setupLoadScreenData populates the load-screen UI from
    // sceneDef. The narration text is SceneDef.scene_synopsis (protobuf field 22) — it is scene
    // DATA, not baked into the loadingImage_* art. Key = bark_<md5(EXPANDED synopsis.Trim())>,
    // matching tools/extract_loadscreens.py. Patched manually (isolated try) from Plugin.Awake so a
    // missing method in a sequel can't take down the core patches.
    //
    // "EXPANDED" is load-bearing: several screens store no words at all, only a story-variable
    // reference the game substitutes before drawing (Dragonfall's THE KREUZBASAR is the single
    // token "$(story.Global_HavenLoadingScreen)", and Hong Kong's Heoi hub is
    // "$(story.HK_HubLoadingText)"). The game rewrites those variables at the end of every mission,
    // so ONE synopsis is 22 different screens in Dragonfall and 41 in Hong Kong. Hashing the raw
    // token collapsed them onto one key with one recording, and the Kreuzbasar therefore narrated
    // the first-return text over every later return — 21 of 22 loads reading words that were not
    // on screen. Expanding first gives one key per actual text.
    public static class Patch_LoadScreen
    {
        // token of the narration we started for the current load screen; -1 = none
        internal static int NarrationToken = -1;

        // Narration stashed until the game declares the screen will WAIT for the player.
        // Save-game loads (main menu Continue) never arm the continue button, so their
        // narration must never start - it would just be cut off by the auto-continue.
        static string[] pendingClips = null;
        static string pendingKey = null;

        // Set from Plugin.Awake when the SetRequiresContinueButton hook installed. Without it
        // (a sequel with a different loader?) we keep the old play-immediately behavior.
        internal static bool ContinueGateAvailable = false;

        // Postfixed onto TempLoadScene.SetRequiresContinueButton: this screen waits for the
        // player, so any stashed narration can start now.
        public static void RequireContinuePostfix()
        {
            try
            {
                if (pendingClips == null || Plugin.Player == null) return;
                bool log = Plugin.CfgLogLines != null && Plugin.CfgLogLines.Value;
                if (log && Plugin.Log != null) Plugin.Log.LogInfo("play loadscreen " + pendingKey + " (continue button confirmed)");
                Plugin.Player.PlaySequence(pendingClips);
                NarrationToken = Plugin.Player.CurrentToken();
                pendingClips = null; pendingKey = null;
            }
            catch (Exception e)
            {
                if (Plugin.Log != null) Plugin.Log.LogWarning("loadscreen continue hook: " + e.Message);
            }
        }

        // Postfixed onto TempLoadScene.CurtainsUp/Hide/Cleanup: the loading screen is going away
        // (auto-continue or the player pressed Continue) — stop the narration IF it is still the
        // active playback. A conversation line started after bumps the token, so it survives.
        public static void ClosePostfix()
        {
            try
            {
                if (pendingClips != null)
                {
                    if (Plugin.CfgLogLines != null && Plugin.CfgLogLines.Value && Plugin.Log != null)
                        Plugin.Log.LogInfo("loadscreen closed without continue button — narration skipped.");
                    pendingClips = null; pendingKey = null;
                }
                if (Plugin.Player == null || NarrationToken < 0) return;
                if (Plugin.Player.CurrentToken() == NarrationToken)
                {
                    Plugin.Player.StopVoice("inspect/loadscreen hook");
                    if (Plugin.CfgLogLines != null && Plugin.CfgLogLines.Value && Plugin.Log != null)
                        Plugin.Log.LogInfo("loadscreen closed — narration stopped.");
                }
                NarrationToken = -1;
            }
            catch (Exception e)
            {
                if (Plugin.Log != null) Plugin.Log.LogWarning("loadscreen close hook: " + e.Message);
            }
        }

        // Is the load screen's continue button already armed? (SceneLoader.tempLoadScene
        // .NeedsContinueButton via reflection; false when absent/unknowable.)
        static bool TlsNeedsContinue(object sceneLoader)
        {
            try
            {
                var f = HarmonyLib.AccessTools.Field(sceneLoader.GetType(), "tempLoadScene");
                object tls = (f == null) ? null : f.GetValue(sceneLoader);
                if (tls == null) return false;
                var p = HarmonyLib.AccessTools.Property(tls.GetType(), "NeedsContinueButton");
                return p != null && (bool)p.GetValue(tls, null);
            }
            catch (Exception) { return false; }
        }

        // Resolve a synopsis that stores a story-variable reference instead of words, using the
        // game's OWN resolver: setupLoadScreenData calls Utilities.TextExpansion before writing
        // tempLoadScene.bodyLabel, and that reads RunManager.storyVariables for the active project.
        // For a plain synopsis (no '$') it is the identity, so every key that works today is
        // untouched.
        //
        // Deliberately NOT reading tempLoadScene.bodyLabel.text, which would look more direct: that
        // string has ALSO been through Utilities.HideSymbols, which ASCII-folds ' - ... . Hashing it
        // would change the key of every loading screen whose text contains typographic punctuation
        // and silently unvoice the 30 Dragonfall screens that are correct today.
        static MethodInfo expandMethod;
        static bool expandLookedUp;

        static string Expand(string text)
        {
            if (text == null || text.IndexOf('$') < 0) return text;      // nothing to substitute
            try
            {
                if (!expandLookedUp)
                {
                    expandLookedUp = true;
                    Type u = HarmonyLib.AccessTools.TypeByName("Utilities");
                    if (u != null)
                    {
                        MethodInfo[] all = u.GetMethods(BindingFlags.Public | BindingFlags.Static);
                        for (int i = 0; i < all.Length; i++)
                        {
                            ParameterInfo[] ps = all[i].GetParameters();
                            // Returns/Dragonfall: (text, listener, speaker, storyVars).
                            // Hong Kong adds overrideSpeaker before storyVars. Optional parameters
                            // still count in reflection and Invoke needs a slot for every one.
                            if (all[i].Name != "TextExpansion" || all[i].ReturnType != typeof(string)
                                || (ps.Length != 4 && ps.Length != 5)
                                || ps[0].ParameterType != typeof(string)) continue;
                            bool acceptsNull = true;
                            for (int p = 1; p < ps.Length; p++)
                                if (ps[p].ParameterType.IsValueType || ps[p].ParameterType.IsByRef)
                                    acceptsNull = false;
                            if (!acceptsNull) continue;
                            expandMethod = all[i];
                            break;
                        }
                    }
                    if (expandMethod == null && Plugin.Log != null)
                        Plugin.Log.LogWarning("loadscreen: Utilities.TextExpansion with 4 or 5 arguments not "
                            + "found — story-variable load screens will stay silent.");
                    else if (expandMethod != null && Plugin.Log != null)
                        Plugin.Log.LogInfo("loadscreen: using Utilities.TextExpansion with "
                            + expandMethod.GetParameters().Length + " arguments.");
                }
                if (expandMethod == null) return text;
                // Null storyVars tells the game to use the current RunManager story state.
                // No listener/speaker/override is needed for a scene synopsis.
                object[] args = new object[expandMethod.GetParameters().Length];
                args[0] = text;
                string done = expandMethod.Invoke(null, args) as string;
                return string.IsNullOrEmpty(done) ? text : done;
            }
            catch (Exception e)
            {
                if (Plugin.Log != null) Plugin.Log.LogWarning("loadscreen expand: " + e.Message);
                return text;
            }
        }

        public static void Postfix(object __instance)
        {
            if (Plugin.CfgEnabled == null || !Plugin.CfgEnabled.Value) return;
            if (Plugin.CfgLoadScreens != null && !Plugin.CfgLoadScreens.Value) return;
            if (Plugin.Pack == null || Plugin.Player == null || __instance == null) return;
            try
            {
                var fld = HarmonyLib.AccessTools.Field(__instance.GetType(), "sceneDef");
                if (fld == null) return;
                SceneDef def = fld.GetValue(__instance) as SceneDef;
                if (def == null || string.IsNullOrEmpty(def.scene_synopsis)) return;
                // A story-variable synopsis that fails to resolve stays a literal "$(...)" string,
                // and its key is deliberately no longer in the pack — so it MISSes and the screen
                // is silent, instead of confidently narrating some other mission's text.
                string text = Expand(def.scene_synopsis).Trim();
                if (text.Length < 4) return;
                string key = "bark_" + Patch_Inspect.Md5Hex16(text);
                bool log = Plugin.CfgLogLines != null && Plugin.CfgLogLines.Value;
                string[] clips;
                if (Plugin.Pack.TryGet(key, out clips))
                {
                    if (Plugin.InspectDebounced(key)) return;   // setup can run more than once per load
                    if (!ContinueGateAvailable || TlsNeedsContinue(__instance))
                    {
                        // gate unavailable, or continue button already armed -> play right away
                        if (log) Plugin.Log.LogInfo("play loadscreen " + key + " (" + clips.Length + " clips)");
                        Plugin.Player.PlaySequence(clips);
                        NarrationToken = Plugin.Player.CurrentToken();
                    }
                    else
                    {
                        // wait for SetRequiresContinueButton; a save-load never calls it, and its
                        // auto-continuing screen must stay silent (narration would be cut off).
                        pendingClips = clips; pendingKey = key;
                        if (log) Plugin.Log.LogInfo("loadscreen narration pending " + key + " (waiting for continue-button signal)");
                    }
                }
                else if (log)
                {
                    // Quote the text, as the inspect MISS does: reconciling the md5 by hand is the
                    // only way to tell "never extracted" from "extracted, but the runtime string
                    // differs by a character" — which is exactly how the story-variable bug hid.
                    Plugin.Log.LogInfo("loadscreen MISS " + key + " len=" + text.Length
                                       + " text=<<" + text + ">>");
                }
            }
            catch (Exception e)
            {
                if (Plugin.Log != null) Plugin.Log.LogWarning("loadscreen hook: " + e.Message);
            }
        }
    }

    // The inline apartment inspects (computer, bank slip, trivid disc) are NOT prop
    // inspectInteractions and don't go through handleInspectInteraction. They're scene-script
    // "Display Text over Prop" actions, and the log proved DisplayTextOverProp itself isn't the
    // method the game calls. So we patch the whole family of floating-text methods by reflection.
    // For each call we play the matching narrator inspect clip if one exists (insp_<md5>), so
    // conversations/barks are unaffected; a shared debounce prevents doubling. Logging records
    // which method fired and the exact text so any remaining mismatch is diagnosable in one pass.
    public static class Patch_FloatingText
    {
        static readonly string[] NAMES = {
            "CreateGMText", "DisplayTextOverProp", "DisplayTextAtScreenPoint",
            "DisplayTextOverPoint", "DisplayTextInPopup", "FullscreenGMText", "ShowText",
            "DisplayTextOverActor",  // combat barks (spoken by an actor) -> bark_<md5>
            "OpenLoadScreen"         // DIAGNOSTIC: loading-screen text (object[] args) -> reveal via log
        };

        public static System.Collections.Generic.List<System.Reflection.MethodBase> FindAll()
        {
            var found = new System.Collections.Generic.List<System.Reflection.MethodBase>();
            var flags = System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.NonPublic |
                        System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.Static;
            foreach (var t in typeof(ConversationManager).Assembly.GetTypes())
            {
                System.Reflection.MethodInfo[] ms;
                try { ms = t.GetMethods(flags); } catch (Exception) { continue; }
                foreach (var m in ms)
                {
                    if (Array.IndexOf(NAMES, m.Name) < 0) continue;
                    if (m.IsAbstract || m.ContainsGenericParameters) continue;
                    // Two families carry the text differently: CreateGMText/ShowText take a direct
                    // string param; the DisplayTextOver* family (incl. combat barks via
                    // DisplayTextOverActor) takes (context, object[] args) and puts the text INSIDE
                    // the object[]. Hook both shapes.
                    bool hookable = false;
                    foreach (var p in m.GetParameters())
                        if (p.ParameterType == typeof(string) || p.ParameterType == typeof(object[])) { hookable = true; break; }
                    if (hookable) found.Add(m);
                }
            }
            return found;
        }

        // How long the engine holds this text back before the player can read it. Every
        // 'Display Text ...' scene action takes a Wait; the bubble is built at once but stays hidden
        // until the wait elapses, which is how a single trigger draws two barks seconds apart. We
        // used to ignore it and speak everything the instant the action ran.
        //
        // Two layers can deliver the same text and only the FIRST one through wins the debounce, so
        // both have to know about the wait. Speech bubbles (type 0, i.e. the barks) only reach us at
        // the scene-action layer, where the wait is the last input and is read back through the same
        // TsEnvironment the engine uses - so a wait held in a variable resolves identically. GM text
        // (type 1) reaches us first at GMText.CreateGMText, called BY PopupManager.CreateGMText, and
        // there the wait is already a float parameter.
        static float WaitOf(object[] args, System.Reflection.MethodBase m)
        {
            if (args == null || m == null) return 0f;
            string name = m.Name;
            string owner = (m.DeclaringType != null) ? m.DeclaringType.Name : "";
            float w = 0f;
            if (name.StartsWith("DisplayText"))
            {
                // ...OverActor/OverProp/OverPoint put it at 9; AtScreenPoint carries an extra x,y.
                // DisplayTextInPopup has no wait at all and simply runs short of the index.
                int di = (name == "DisplayTextAtScreenPoint") ? 10 : 9;
                TScript.TsEnvironment env = (args.Length > 0) ? args[0] as TScript.TsEnvironment : null;
                object[] inputs = (args.Length > 1) ? args[1] as object[] : null;
                if (env == null || inputs == null || inputs.Length <= di) return 0f;
                try { w = env.ToFloat(inputs[di]); } catch (Exception) { return 0f; }
            }
            else if (name == "CreateGMText")
            {
                int di = (owner == "GMText") ? 5 : 4;
                if (args.Length <= di || !(args[di] is float)) return 0f;
                w = (float)args[di];
            }
            if (w < 0.05f) return 0f;
            return (w > 60f) ? 60f : w;   // a cue a minute out is a data error, not a stagger
        }

        // DisplayTextOverActor's first scene-action input resolves to the Player whose head owns the
        // bubble. Dynamic party barks use that player at runtime, so a text hash alone is not enough:
        // the same words need a different take for Glory, Eiger, Blitz, etc.
        //
        // Do not try to rediscover this conversion through TsEnvironment.ToType reflection. The
        // shipped Returns, Dragonfall and Hong Kong runtimes expose only the NON-generic
        // ToType(object, TsType), while an earlier version of this hook looked exclusively for a
        // nonexistent ToType<T>(object). The games' own DisplayTextOverActor implementation calls
        // TScript.Ops.Shadowrun.ToPlayer(env, value), so use that exact public helper here too.
        static string RuntimeActorKey(object[] args, System.Reflection.MethodBase method,
                                      out string actorName, out string actorId)
        {
            actorName = null;
            actorId = null;
            if (method == null || method.Name != "DisplayTextOverActor" || args == null) return null;
            try
            {
                object[] inputs = (args.Length > 1) ? args[1] as object[] : null;
                if (inputs == null || inputs.Length == 0) return null;
                object actor = null;
                TScript.TsEnvironment env = (args.Length > 0) ? args[0] as TScript.TsEnvironment : null;
                if (env != null)
                {
                    Player resolved = TScript.Ops.Shadowrun.ToPlayer(env, inputs[0]);
                    if (resolved != null) actor = resolved;
                }
                // Static/test callers can already supply the Actor. Scene actions normally take the
                // ToPlayer path above; retain this fallback without mistaking a failed expression
                // conversion for a successfully resolved actor.
                if (actor == null && inputs[0] is Actor) actor = inputs[0];
                if (actor == null) return null;
                Actor actualActor = actor as Actor;
                if (actualActor != null && actualActor.getIdRef() != null) actorId = actualActor.getIdRef().id;
                Type t = actor.GetType();
                object value = null;
                FieldInfo fi = t.GetField("actorName", BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance);
                if (fi != null) value = fi.GetValue(actor);
                if (value == null)
                {
                    PropertyInfo pi = t.GetProperty("actorName", BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance);
                    if (pi != null) value = pi.GetValue(actor, null);
                }
                actorName = value as string;
                if (string.IsNullOrEmpty(actorName)) return null;
                StringBuilder sb = new StringBuilder();
                foreach (char c in actorName.ToLowerInvariant()) if (char.IsLetterOrDigit(c)) sb.Append(c);
                return sb.Length > 0 ? sb.ToString() : null;
            }
            catch (Exception) { return null; }
        }

        public static void Postfix(object[] __args, System.Reflection.MethodBase __originalMethod)
        {
            if (Plugin.CfgEnabled == null || !Plugin.CfgEnabled.Value) return;
            if (Plugin.Pack == null || Plugin.Player == null || __args == null) return;
            try
            {
                string text = null;
                foreach (var a in __args)
                {
                    string s = a as string;
                    if (s != null && s.Trim().Length > 3) { text = s.Trim(); break; }
                    // barks/DisplayTextOver* pass the text inside an object[] args array
                    object[] arr = a as object[];
                    if (arr != null)
                    {
                        foreach (var o in arr)
                        {
                            string os = o as string;
                            if (os != null && os.Trim().Length > 3) { text = os.Trim(); break; }
                        }
                        if (text != null) break;
                    }
                }
                if (text == null) return;
                bool log = Plugin.CfgLogLines != null && Plugin.CfgLogLines.Value;
                // OpenLoadScreen is hooked for DIAGNOSTIC logging only. Loadscreen narration is
                // owned by Patch_LoadScreen (continue-button gating, NarrationToken stop-on-close);
                // playing its bark_ key here would bypass all of that.
                if (__originalMethod.Name == "OpenLoadScreen")
                {
                    if (log) Plugin.Log.LogInfo("FT[OpenLoadScreen] len=" + text.Length + " (playback owned by loadscreen path)");
                    return;
                }
                string md5 = Patch_Inspect.Md5Hex16(text);
                string[] clips = null;
                string baseKey = "bark_" + md5;
                string key = baseKey;                                          // combat bark?
                string actorName, actorId;
                string actorKey = RuntimeActorKey(__args, __originalMethod, out actorName, out actorId);
                string qualifiedKey = null;
                bool qualifiedFound = false;
                // Speaker-qualified takes are optional. Packs made before this feature, Hong Kong's
                // metadata-only pass, and actors without an appointed voice all fall back to the
                // existing text-only bark without losing audio.
                qualifiedFound = SpeakerRouting.TryQualified(baseKey, actorId, actorKey,
                    delegate(string candidate, out string[] audio) { return Plugin.Pack.TryGet(candidate, out audio); },
                    out qualifiedKey, out clips);
                if (qualifiedFound) key = qualifiedKey;
                // Log the raw game field as well as its normalized pack suffix. The play line below
                // proves which clip won, but without this diagnostic a typo such as "LuckyStrike"
                // versus "Lucky Strike" merely looks like an ordinary base-key fallback.
                if (log && __originalMethod.Name == "DisplayTextOverActor")
                {
                    if (!string.IsNullOrEmpty(actorKey))
                        Plugin.Log.LogInfo("FT runtime actor '" + actorName + "' -> @" + actorKey
                            + "; " + qualifiedKey + (qualifiedFound ? " FOUND" : " MISSING — trying " + baseKey));
                    else
                    {
                        object[] runtimeInputs = (__args.Length > 1) ? __args[1] as object[] : null;
                        object target = (runtimeInputs != null && runtimeInputs.Length > 0) ? runtimeInputs[0] : null;
                        Plugin.Log.LogInfo("FT runtime actor UNRESOLVED (input type "
                            + (target == null ? "null" : target.GetType().FullName) + ") — trying " + baseKey);
                    }
                }
                if (clips == null && !Plugin.Pack.TryGet(baseKey, out clips))
                {
                    key = "insp_" + md5;
                    if (!Plugin.Pack.TryGet(key, out clips)) clips = null;
                }
                if (clips != null && clips.Length > 0)
                {
                    if (key[0] == 'b' && Plugin.CfgBarks != null && !Plugin.CfgBarks.Value) return;      // bark_ disabled
                    if (key[0] == 'i' && Plugin.CfgInspect != null && !Plugin.CfgInspect.Value) return;  // insp_ disabled

                    // Gated bark? A few vanilla triggers redraw their floating text after EVERY
                    // conversation that ends on the map, because "On Conversation Complete" carries
                    // no conversation parameter and the trigger's conditions stay true for the rest
                    // of the act. Dragonfall's Haven is the clearest case: once you have heard
                    // Dietrich's Humanis story, "I'm counting on you, boss." is redrawn every time
                    // any conversation there ends. In vanilla that bubble hangs over Dietrich, who
                    // is off-camera by then, so it expired unread and no player ever met it. Voiced,
                    // it plays over and over with nothing on screen to explain it — an artefact of
                    // adding audio, not part of the game we are voicing. So it is spoken only for
                    // the conversation it was written to follow, and stays silent otherwise.
                    string[] wantConvo;
                    if (Plugin.Pack.TryGetGate(baseKey, out wantConvo) && !ConvoGate.Allows(wantConvo))
                    {
                        if (log) Plugin.Log.LogInfo("gated FT[" + __originalMethod.Name + "] " + key
                                                    + " — wants convo " + string.Join("/", wantConvo)
                                                    + ", saw " + ConvoGate.Describe());
                        return;
                    }

                    // All speaker variants are one on-screen bark. Debounce the text identity so
                    // two Harmony layers cannot play two variants of the same bubble.
                    string debounceKey = key[0] == 'b' ? baseKey : key;
                    if (Plugin.InspectDebounced(debounceKey)) return;
                    float wait = WaitOf(__args, __originalMethod);
                    if (log) Plugin.Log.LogInfo("play FT[" + __originalMethod.Name + "] " + key + " (" + clips.Length + " clips)"
                                                + (wait > 0f ? ", after the bubble's " + wait + "s wait" : ""));
                    // A POPUP is not a bark, even though its text is extracted into barks.json and
                    // therefore carries a bark_ key. It is modal: nothing else is talking, it can run
                    // to several paragraphs, and the player can dismiss it mid-sentence. On the bark
                    // channel it could be dropped outright ("all bark sources busy"), layered under a
                    // combat shout, and — the reason this exists — could not be stopped when the
                    // popup closed, because that channel has no per-playback handle. The main channel
                    // has the play token, so it gets stop-on-close for free.
                    //
                    // DisplayTextInPopup carries no Wait (WaitOf runs short of the index and returns
                    // 0), so this starts now and the token recorded below is exact.
                    if (__originalMethod.Name == "DisplayTextInPopup")
                    {
                        Plugin.Player.PlaySequence(clips);
                        Patch_PopupClose.Started();
                    }
                    // Combat barks go to the bark channel: they never truncate an already-playing
                    // bark (simultaneous shouts overlap) and never preempt dialogue/narration.
                    else if (key[0] == 'b') Plugin.Player.PlayBark(clips, wait);
                    else Plugin.Player.PlaySequenceDelayed(clips, wait);
                }
                else if (log && text.Length > 12 && text.IndexOf(' ') > 0)
                {
                    // inspect-like text that DIDN'T match a clip -> shows the exact runtime text + method
                    Plugin.Log.LogInfo("FT[" + __originalMethod.Name + "] no-match len=" + text.Length + " text=<<" + text + ">>");
                }
            }
            catch (Exception e)
            {
                if (Plugin.Log != null) Plugin.Log.LogWarning("FT hook: " + e.Message);
            }
        }
    }

    // The end-of-campaign epilogue ("The Emerald City Ripper killings are sensationalized for
    // several weeks...") shown after the final scene. PDA.ShowEpilogueScreen builds the screen
    // asynchronously (ShowEpilogueWhenReady is an iterator), so the text is not readable when that
    // call returns; EpilogueScreen.Initialize is the point where the screen actually has its
    // content. Uninitialize is the Continue press.
    //
    // Key = bark_<md5(text.Trim())> like every other narration, hashed off the LIVE label so it
    // cannot drift from what the player is reading. tools/extract_epilogue.py also emits a
    // whitespace-collapsed key, which is tried second: the player reaches this screen once per
    // playthrough, so a stray space is not an acceptable way to lose the ending.
    public static class Patch_Epilogue
    {
        static int NarrationToken = -1;

        // Pull the displayed text off the screen. `epilogueText` is a UI label component in the
        // shipped game, but a string field would work the same way, so both are accepted rather
        // than binding to one engine's label type.
        static string ScreenText(object screen)
        {
            if (screen == null) return null;
            try
            {
                var f = HarmonyLib.AccessTools.Field(screen.GetType(), "epilogueText");
                object v = (f == null) ? null : f.GetValue(screen);
                if (v == null) return null;
                string s = v as string;
                if (s != null) return s;
                var tp = HarmonyLib.AccessTools.Property(v.GetType(), "text");
                if (tp != null) return tp.GetValue(v, null) as string;
                var tf = HarmonyLib.AccessTools.Field(v.GetType(), "text");
                return (tf == null) ? null : tf.GetValue(v) as string;
            }
            catch (Exception) { return null; }   // screen torn down mid-poll
        }

        // Every string this screen is currently showing: the epilogueText label first, then any
        // other component under it that exposes a `text` property. The field is the body label in
        // the shipped game, but the player only reaches this screen once per playthrough, so it is
        // not worth betting the ending on the text living exactly where we expect.
        static System.Collections.Generic.List<string> Candidates(object screen)
        {
            var res = new System.Collections.Generic.List<string>();
            string s = ScreenText(screen);
            if (!string.IsNullOrEmpty(s)) res.Add(s);
            try
            {
                Component c = screen as Component;
                if (c == null) return res;
                Component[] all = c.GetComponentsInChildren(typeof(Component), true) as Component[];
                if (all == null) return res;
                for (int i = 0; i < all.Length; i++)
                {
                    if (all[i] == null) continue;
                    var tp = HarmonyLib.AccessTools.Property(all[i].GetType(), "text");
                    if (tp == null) continue;
                    string t = tp.GetValue(all[i], null) as string;
                    if (!string.IsNullOrEmpty(t) && t.Trim().Length >= 40 && !res.Contains(t)) res.Add(t);
                }
            }
            catch (Exception) { }
            return res;
        }

        // Try to voice whatever the screen currently shows. Returns true once something played.
        static bool TryMatch(object screen, out string seen)
        {
            seen = null;
            var cands = Candidates(screen);
            for (int i = 0; i < cands.Count; i++)
            {
                string text = cands[i].Trim();
                if (text.Length < 40) continue;
                if (seen == null) seen = cands[i];
                string key = "bark_" + Patch_Inspect.Md5Hex16(text);
                string[] clips;
                if (!Plugin.Pack.TryGet(key, out clips))
                {
                    string flat = System.Text.RegularExpressions.Regex.Replace(text, "\\s+", " ").Trim();
                    string alt = "bark_" + Patch_Inspect.Md5Hex16(flat);
                    if (Plugin.Pack.TryGet(alt, out clips)) key = alt;
                }
                if (clips == null) continue;
                if (Plugin.InspectDebounced(key)) return true;   // already voiced this screen
                if (Plugin.Log != null)
                    Plugin.Log.LogInfo("play epilogue " + key + " (" + clips.Length + " clips)");
                Plugin.Player.PlaySequence(clips);
                NarrationToken = Plugin.Player.CurrentToken();
                return true;
            }
            return false;
        }

        public static void InitPostfix(object __instance)
        {
            if (Plugin.CfgEnabled == null || !Plugin.CfgEnabled.Value) return;
            if (Plugin.CfgLoadScreens != null && !Plugin.CfgLoadScreens.Value) return;
            if (Plugin.Pack == null || Plugin.Player == null) return;
            // Initialize returns BEFORE the real epilogue is assigned: the prefab's label still
            // holds NGUI's layout dummy text ("QWERTYUIOPASDFGHJKLZXCVBNM" repeated), which is
            // non-empty, so waiting only on emptiness matched nothing and gave up immediately.
            // Poll instead, and let the pack decide when the text is real -- the first value that
            // resolves to a key we can serve is by definition the actual epilogue. That needs no
            // knowledge of what the placeholder looks like, so it cannot rot if the prefab changes.
            try
            {
                string ignored;
                if (TryMatch(__instance, out ignored)) return;
                Plugin.Player.StartCoroutine(WaitForText(__instance));
            }
            catch (Exception e)
            {
                if (Plugin.Log != null) Plugin.Log.LogWarning("epilogue hook: " + e.Message);
            }
        }

        static System.Collections.IEnumerator WaitForText(object screen)
        {
            string last = null;
            for (int i = 0; i < 300; i++)          // ~5s at 60fps
            {
                yield return null;
                string seen;
                if (TryMatch(screen, out seen)) yield break;
                if (!string.IsNullOrEmpty(seen)) last = seen;
            }
            if (Plugin.Log != null)
            {
                string t = (last ?? "").Trim();
                if (t.Length > 180) t = t.Substring(0, 180) + "...";
                Plugin.Log.LogInfo("epilogue MISS after 5s, len=" + (last ?? "").Trim().Length
                    + " key=bark_" + Patch_Inspect.Md5Hex16((last ?? "").Trim())
                    + " text=<<" + t + ">>");
            }
        }


        // Continue pressed / screen torn down: stop the narration, but only if it is still ours.
        public static void ClosePostfix()
        {
            try
            {
                if (Plugin.Player == null || NarrationToken < 0) return;
                if (Plugin.Player.CurrentToken() == NarrationToken)
                {
                    Plugin.Player.StopVoice("inspect/loadscreen hook");
                    if (Plugin.CfgLogLines != null && Plugin.CfgLogLines.Value && Plugin.Log != null)
                        Plugin.Log.LogInfo("epilogue closed — narration stopped.");
                }
                NarrationToken = -1;
            }
            catch (Exception e)
            {
                if (Plugin.Log != null) Plugin.Log.LogWarning("epilogue close hook: " + e.Message);
            }
        }
    }
}
