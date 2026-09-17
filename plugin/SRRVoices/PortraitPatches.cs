using System;
using System.Collections.Generic;
using System.IO;
using HarmonyLib;
using UnityEngine;
using isogame;

namespace SRRVoices
{
    // Optional AI portraits for characters the game ships without one.
    //
    // This rides the game's OWN portrait pipeline rather than poking at the dialogue UI:
    //   Player.portraitName -> RunManager.getPortraitHelper -> tryCreatePortraitAtlas
    //     -> FileLoader.LoadTexture("portraits", <name>)  -> art/portraits/<name>.png
    // So we only have to do two things: give a speaker a portrait NAME we own, and answer the
    // texture load for that name from our own folder. The engine then builds the atlas, the
    // thumbnail and the frame exactly as it does for shipped portraits — no UI surgery, and it
    // works in every place a portrait is drawn (dialogue, response rows, anywhere else).
    //
    // portraits/portraits.index maps "<normalised actor name>\t<file.png>".
    public static class PortraitPatches
    {
        const string PREFIX = "srrv_";          // portrait names we own

        static readonly Dictionary<string, string> ByActor =
            new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);   // actor -> file
        static readonly Dictionary<string, string> ByPortraitName =
            new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);   // srrv_x -> file
        static readonly Dictionary<string, string> ByConv =
            new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);   // convGuid -> srrv_ name
        static readonly Dictionary<string, string> ByNode =
            new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        static readonly Dictionary<string, string> ByActorId =
            new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        static readonly HashSet<string> NodePortraitNames = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        static string root;
        static readonly Dictionary<Player, string> OriginalPortraits = new Dictionary<Player, string>();

        public static int Count { get { return new HashSet<string>(ByPortraitName.Values, StringComparer.OrdinalIgnoreCase).Count; } }

        // True only when a portrait pack actually loaded. Used to hide the in-game AI-portraits
        // toggle in builds that ship no pack, so there's no dead switch.
        public static bool Available { get { return ByActor.Count > 0 || ByConv.Count > 0 || ByNode.Count > 0 || ByActorId.Count > 0; } }

        public static string Norm(string s)
        {
            if (string.IsNullOrEmpty(s)) return "";
            var sb = new System.Text.StringBuilder(s.Length);
            foreach (char ch in s)
                if (char.IsLetterOrDigit(ch)) sb.Append(char.ToLowerInvariant(ch));
            return sb.ToString();
        }

        public static void Load(string dir)
        {
            root = dir;
            RestoreScene();
            ByActor.Clear(); ByConv.Clear(); ByNode.Clear(); ByActorId.Clear(); ByPortraitName.Clear(); NodePortraitNames.Clear();
            string idx = Path.Combine(dir, "portraits.index");
            if (!File.Exists(idx))
            {
                if (Plugin.Log != null) Plugin.Log.LogInfo("no portraits.index — AI portraits unavailable.");
                return;
            }
            foreach (string raw in File.ReadAllLines(idx))
            {
                if (raw.Length == 0 || raw[0] == '#') continue;
                string[] p = raw.Split('\t');
                if (p.Length < 2) continue;
                string col0 = p[0].Trim(), file = p[1].Trim();
                if (col0.StartsWith("node:") || col0.StartsWith("actor:"))
                {
                    bool isNode = col0.StartsWith("node:");
                    string key = col0.Substring(isNode ? 5 : 6);
                    string pname = PREFIX + (isNode ? "n" : "a") + key;
                    if (isNode) { ByNode[key] = pname; NodePortraitNames.Add(pname); }
                    else ByActorId[key] = pname;
                    ByPortraitName[pname] = file;
                }
                else if (col0.StartsWith("conv:"))
                {
                    // conv:<guid> -> a portrait NAME we own; the file is served by name below.
                    string guid = col0.Substring(5);
                    string pname = PREFIX + "c" + guid;
                    ByConv[guid] = pname;
                    ByPortraitName[pname] = file;
                }
                else
                {
                    ByActor[col0] = file;
                    ByPortraitName[PREFIX + col0] = file;
                }
            }
            if (Plugin.Log != null)
                Plugin.Log.LogInfo("AI portraits: " + ByActor.Count + " characters, "
                    + ByConv.Count + " conversation keys, " + ByNode.Count + " node keys, "
                    + ByActorId.Count + " actor IDs mapped.");
        }

        public static void Apply(Harmony harmony)
        {
            if (!Available) return;
            var asm = typeof(ConversationManager).Assembly;

            // 1) answer texture loads for the portrait names we own
            int hooked = 0;
            foreach (Type t in asm.GetTypes())
            {
                if (t.Name != "ProjectInfo" && t.Name != "FileLoader") continue;
                foreach (var m in t.GetMethods(AccessTools.all))
                {
                    if (m.Name != "LoadTexture") continue;
                    var ps = m.GetParameters();
                    if (ps.Length != 3 || ps[0].ParameterType != typeof(string)
                        || ps[1].ParameterType != typeof(string)) continue;
                    try
                    {
                        harmony.CreateProcessor(m)
                               .AddPrefix(new HarmonyMethod(typeof(PortraitPatches).GetMethod("LoadTexturePrefix")))
                               .Patch();
                        hooked++;
                    }
                    catch (Exception e)
                    {
                        if (Plugin.Log != null) Plugin.Log.LogWarning("portrait texture hook: " + e.Message);
                    }
                }
            }
            if (hooked == 0)
            {
                if (Plugin.Log != null) Plugin.Log.LogWarning("no LoadTexture found — AI portraits disabled.");
                return;
            }

            // 2) a portrait name we own must survive the game's "is this a known portrait?" check
            var rm = asm.GetType("RunManager");
            var final = (rm == null) ? null : AccessTools.Method(rm, "GetFinalPortraitName", new Type[] { typeof(string) }, null);
            if (final != null)
                harmony.CreateProcessor(final)
                       .AddPostfix(new HarmonyMethod(typeof(PortraitPatches).GetMethod("FinalNamePostfix")))
                       .Patch();

            // 3a) the precise path: ShowNodeText knows the node and (via thisConvoDef) the
            //     conversation, so set the SPEAKER's portrait name keyed on the conversation GUID
            //     — robust to the actorName differing from the lab's conversation-derived name.
            _convoField = AccessTools.Field(typeof(ConversationManager), "thisConvoDef");
            foreach (var m in typeof(ConversationManager).GetMethods(AccessTools.all))
            {
                if (m.Name != "ShowNodeText") continue;
                try
                {
                    harmony.CreateProcessor(m)
                           .AddPrefix(new HarmonyMethod(typeof(PortraitPatches).GetMethod("NodeHookPrefix")))
                           .Patch();
                }
                catch (Exception e)
                {
                    if (Plugin.Log != null) Plugin.Log.LogWarning("portrait node hook: " + e.Message);
                }
            }

            // 3b) fallback path for anything not resolved above (barks, response rows): fill in
            //     by scene actorName. Only touches speakers the game leaves blank.
            foreach (string name in new string[] { "ShowResponse" })
            {
                foreach (var m in typeof(ConversationManager).GetMethods(AccessTools.all))
                {
                    if (m.Name != name) continue;
                    bool hasPlayer = false;
                    foreach (var pp in m.GetParameters())
                        if (pp.ParameterType.Name == "Player") hasPlayer = true;
                    if (!hasPlayer) continue;
                    try
                    {
                        harmony.CreateProcessor(m)
                               .AddPrefix(new HarmonyMethod(typeof(PortraitPatches).GetMethod("SpeakerPrefix")))
                               .AddPostfix(new HarmonyMethod(typeof(PortraitPatches).GetMethod("LogSpeaker")))
                               .Patch();
                    }
                    catch (Exception e)
                    {
                        if (Plugin.Log != null) Plugin.Log.LogWarning("portrait speaker hook " + name + ": " + e.Message);
                    }
                }
            }
            if (Plugin.Log != null) Plugin.Log.LogInfo("AI portrait hooks installed (native portrait pipeline).");
        }

        static System.Reflection.FieldInfo _convoField;

        // The installed HarmonyX exposes __args as a snapshot. Replacing an entry
        // does not replace the original method argument; explicitly write node by ref.
        public static void NodeHookPrefix(ref ConversationNode node, object[] __args, ConversationManager __instance)
        {
            NodeArgumentsPrefix(__args, __instance);
            node = __args[0] as ConversationNode;
        }

        // Hong Kong passes a cached conversation-owner speaker as a third argument.
        // ShowNodeText prefers that record over Player.portraitName even when the node
        // has no explicit override. Feed it through the same invocation-local clone
        // path as explicit remote speakers; never mutate the cached owner record.
        // __args also supports Returns' older, two-argument ShowNodeText signature.
        public static void NodeArgumentsPrefix(object[] __args, ConversationManager __instance)
        {
            if (Plugin.CfgPortraits == null || !Plugin.CfgPortraits.Value || !Available) return;
            var node = __args[0] as ConversationNode;
            if (node == null) return;
            try
            {
                if (__args.Length > 2 && __args[2] != null
                    && node.sourceInSceneRef == null && string.IsNullOrEmpty(node.sourceWithTagInScene)
                    && string.IsNullOrEmpty(ReadOptional(node, "speaker_override_id") as string)
                    && ReadOptional(node, "override_speaker") == null)
                {
                    node = (ConversationNode)CloneObject.Invoke(node, null);
                    WriteKnown(node, "override_speaker", __args[2]);
                    var convo = _convoField == null ? null : _convoField.GetValue(__instance) as Conversation;
                    if (convo == null) convo = Patch_StartConversation.LastConvo;
                    var owner = __args[1] as Player;
                    string actorId = owner == null || owner.getIdRef() == null ? null : owner.getIdRef().id;
                    ApplyOverridePortrait(ref node, __instance, convo, actorId);
                    __args[0] = node;
                    return;
                }
                NodePrefix(ref node, __args[1] as Player, __instance);
                __args[0] = node;
            }
            catch (Exception e)
            {
                if (Plugin.Log != null) Plugin.Log.LogWarning("portrait argument prefix: " + e.Message);
            }
        }

        static readonly System.Reflection.MethodInfo CloneObject =
            typeof(object).GetMethod("MemberwiseClone", System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic);

        // The shared plugin compiles against Returns, whose DTO predates remote speakers.
        static object ReadOptional(object obj, string name)
        {
            var type = obj.GetType();
            var field = type.GetField(name, AccessTools.all);
            if (field != null) return field.GetValue(obj);
            var property = type.GetProperty(name, AccessTools.all);
            return property == null ? null : property.GetValue(obj, null);
        }

        static void WriteKnown(object obj, string name, object value)
        {
            var type = obj.GetType();
            var field = type.GetField(name, AccessTools.all);
            if (field != null) field.SetValue(obj, value);
            else type.GetProperty(name, AccessTools.all).SetValue(obj, value, null);
        }

        // Remote callers use a ConversationSpeaker, not the scene owner's Player portrait.
        // Clone only this invocation's node and resolved speaker; registry records and source
        // nodes can be reused elsewhere and must never retain a previous caller's artwork.
        static bool ApplyOverridePortrait(ref ConversationNode node, ConversationManager manager, Conversation convo, string inheritedActorId)
        {
            if (node.sourceInSceneRef != null || !string.IsNullOrEmpty(node.sourceWithTagInScene)) return false;
            string uid = ReadOptional(node, "speaker_override_id") as string;
            object speaker = ReadOptional(node, "override_speaker");
            bool registry = !string.IsNullOrEmpty(uid);
            if (!registry && speaker == null) return false;
            if (registry)
            {
                var resolve = typeof(ConversationManager).GetMethod("GetConversationSpeakerFromID", AccessTools.all);
                speaker = resolve == null || manager == null ? null : resolve.Invoke(manager, new object[] { uid });
            }
            string portrait = null;
            if (speaker == null || !Replaceable(ReadOptional(speaker, "speaker_portrait") as string)
                || convo == null || convo.idRef == null) return true;
            string key = convo.idRef.id + "_" + node.index;
            ByNode.TryGetValue(key, out portrait);
            string qualified;
            if (!string.IsNullOrEmpty(inheritedActorId)
                && ByNode.TryGetValue(key + "@" + inheritedActorId, out qualified)
                && Serveable(qualified)) portrait = qualified;
            if (!Serveable(portrait)) return true;
            object localSpeaker = CloneObject.Invoke(speaker, null);
            WriteKnown(localSpeaker, "speaker_portrait", portrait);
            ConversationNode localNode = (ConversationNode)CloneObject.Invoke(node, null);
            if (registry) WriteKnown(localNode, "speaker_override_id", "");
            WriteKnown(localNode, "override_speaker", localSpeaker);
            node = localNode;
            if (Plugin.Log != null && Plugin.CfgLogLines != null && Plugin.CfgLogLines.Value)
                Plugin.Log.LogInfo("portrait(record): '" + (ReadOptional(speaker, "speaker_name") as string)
                    + "' <- " + portrait + " node=" + key);
            return true;
        }

        static bool Replaceable(string portraitName)
        {
            return string.IsNullOrEmpty(portraitName)
                || portraitName == RunManager.FALLBACK_PORTRAIT_NAME
                || portraitName.StartsWith(PREFIX);
        }

        static void Assign(Player speaker, string portrait)
        {
            if (!OriginalPortraits.ContainsKey(speaker))
                OriginalPortraits[speaker] = speaker.portraitName;
            speaker.portraitName = portrait;
        }

        public static void RestoreScene()
        {
            foreach (var pair in OriginalPortraits)
                if (pair.Key != null && Replaceable(pair.Key.portraitName))
                    pair.Key.portraitName = pair.Value;
            OriginalPortraits.Clear();
        }

        // Precise assignment, placed on the exact Player that ShowNodeText will resolve as the
        // speaker. Mirrors the game's own resolution (by node.sourceInSceneRef, then by tag) so we
        // set the field on the right actor before the original method reads it. Only fills a
        // portrait the game leaves blank.
        //
        // This is the ONLY path that decides a speaking actor's portrait. FixupScene still runs,
        // but it can no longer change the outcome for whoever is talking -- see below.
        public static void NodePrefix(ref ConversationNode node, Player thisSpeaker, ConversationManager __instance)
        {
            if (Plugin.CfgPortraits == null || !Plugin.CfgPortraits.Value) return;
            if (node == null || !Available) return;
            try
            {
                Conversation convo = (_convoField != null) ? _convoField.GetValue(__instance) as Conversation : null;
                if (convo == null) convo = Patch_StartConversation.LastConvo;
                if (ApplyOverridePortrait(ref node, __instance, convo, null)) return;
                string pname = null;
                if (convo != null && convo.idRef != null)
                {
                    // no PNG on disk: leave the game's own art alone
                    if (!ByConv.TryGetValue(convo.idRef.id, out pname) || !Serveable(pname)) pname = null;
                }

                Player speaker = thisSpeaker;
                var rm = RunManager.Instance;
                if (rm != null && rm.grid != null && rm.grid.allPlayers != null)
                {
                    if (node.sourceInSceneRef != null)
                    {
                        foreach (Player p in rm.grid.allPlayers)
                            if (p != null && p.getIdRef().id == node.sourceInSceneRef.id) { speaker = p; break; }
                    }
                    else if (!string.IsNullOrEmpty(node.sourceWithTagInScene))
                    {
                        foreach (Player p in rm.grid.allPlayers)
                        {
                            if (p == null || p.generalTags == null) continue;
                            bool hit = false;
                            foreach (string tag in p.generalTags)
                                if (tag == node.sourceWithTagInScene) { hit = true; break; }
                            if (hit) { speaker = p; break; }
                        }
                    }
                }
                if (speaker == null) return;
                // A terminal or reused conversation owner may have displayed a remote
                // caller on the preceding node. Restore its baseline before resolving
                // this node so that a caller's face never leaks onto unrelated text.
                string original;
                if (!string.IsNullOrEmpty(speaker.portraitName)
                    && NodePortraitNames.Contains(speaker.portraitName)
                    && OriginalPortraits.TryGetValue(speaker, out original))
                    speaker.portraitName = original;
                if (!Replaceable(speaker.portraitName)) return;

                // The game's own actorName is ground truth for WHO this is; the conversation key is
                // a lab-side guess, derived from a conversation FILE NAME that is often descriptive
                // of a role rather than naming the speaker. When we hold art filed under this
                // actor's real name, that art wins and the conversation key stands down -- it
                // exists for the opposite case, an actor whose name we cannot match at all.
                //
                // Without this the two paths fight over the same field, and which one lands is
                // decided by FixupScene's 0.5s throttle: Sister Sally drew a male priest's portrait
                // (filed under "Acolyte", the name of her conversation file) on exactly the nodes
                // where the throttle happened to swallow the correction.
                string akey = Norm(speaker.actorName);
                bool byName = ByActor.ContainsKey(akey) && Serveable(PREFIX + akey);
                if (byName) pname = PREFIX + akey;
                // Reviewed designs can distinguish actors with the same display label. The
                // exact dialogue node also keeps two speakers in one conversation separate.
                string exact;
                if (speaker.getIdRef() != null && ByActorId.TryGetValue(speaker.getIdRef().id, out exact)
                    && Serveable(exact)) pname = exact;
                if (convo != null && convo.idRef != null
                    && ByNode.TryGetValue(convo.idRef.id + "_" + node.index, out exact)
                    && Serveable(exact)) pname = exact;
                if (convo != null && convo.idRef != null && speaker.getIdRef() != null
                    && ByNode.TryGetValue(convo.idRef.id + "_" + node.index + "@" + speaker.getIdRef().id, out exact)
                    && Serveable(exact)) pname = exact;
                if (pname == null) return;
                if (speaker.portraitName == pname) return;
                Assign(speaker, pname);
                if (Plugin.CfgLogLines != null && Plugin.CfgLogLines.Value && Plugin.Log != null)
                    Plugin.Log.LogInfo("portrait(" + (byName ? "name" : "conv") + "): '"
                        + speaker.actorName + "' <- " + pname);
            }
            catch (Exception e)
            {
                if (Plugin.Log != null) Plugin.Log.LogWarning("portrait node prefix: " + e.Message);
            }
        }

        // Fallback for everyone NodePrefix does not reach: barks, response rows, and any actor the
        // game draws without routing through ShowNodeText. It assigns strictly by actorName, which
        // is the same answer NodePrefix now prefers, so the two can no longer disagree and the
        // throttle below can no longer decide a speaking character's portrait.
        //
        // ShowNodeText REASSIGNS its thisSpeaker parameter from the scene grid before reading
        // portraitName, so patching the incoming argument changes an object the method then
        // discards. Instead every Player in the scene is fixed up, so whichever instance the
        // method settles on already carries our name.
        static float _lastFixup = -999f;

        public static void SpeakerPrefix()
        {
            if (Plugin.CfgPortraits == null || !Plugin.CfgPortraits.Value) return;
            if (Time.realtimeSinceStartup - _lastFixup < 0.5f) return;   // once per exchange, not per call
            _lastFixup = Time.realtimeSinceStartup;
            FixupScene();
        }

        public static void FixupScene()
        {
            try
            {
                var players = UnityEngine.Object.FindObjectsOfType(typeof(Player)) as Player[];
                if (players == null) return;
                var dead = new List<Player>();
                foreach (Player saved in OriginalPortraits.Keys) if (saved == null) dead.Add(saved);
                foreach (Player saved in dead) OriginalPortraits.Remove(saved);
                int n = 0;
                foreach (Player p in players)
                {
                    if (p == null) continue;
                    string cur = p.portraitName;
                    // Response rendering must not replace the exact current-node design
                    // with this actor's general portrait. NodePrefix clears it next time.
                    if (!string.IsNullOrEmpty(cur) && NodePortraitNames.Contains(cur)) continue;
                    // never replace a portrait the game already provides
                    if (!string.IsNullOrEmpty(cur)
                        && cur != RunManager.FALLBACK_PORTRAIT_NAME
                        && !cur.StartsWith(PREFIX)) continue;
                    string key = Norm(p.actorName);
                    string file;
                    string pname;
                    if (p.getIdRef() != null && ByActorId.TryGetValue(p.getIdRef().id, out pname))
                        ByPortraitName.TryGetValue(pname, out file);
                    else if (ByActor.TryGetValue(key, out file)) pname = PREFIX + key;
                    else continue;
                    if (cur == pname) continue;
                    if (!Serveable(pname)) continue;
                    Assign(p, pname);
                    n++;
                    if (Plugin.CfgLogLines != null && Plugin.CfgLogLines.Value && Plugin.Log != null)
                        Plugin.Log.LogInfo("portrait: '" + p.actorName + "' -> " + file);
                }
                if (n > 0 && Plugin.Log != null && Plugin.CfgLogLines != null && Plugin.CfgLogLines.Value)
                    Plugin.Log.LogInfo("portrait fixup: " + n + " actor(s) in this scene");
            }
            catch (Exception e)
            {
                if (Plugin.Log != null) Plugin.Log.LogWarning("portrait fixup: " + e.Message);
            }
        }

        // Diagnostic: log every speaker the game shows, so a missing portrait can be traced to
        // the actual actorName rather than guessed at.
        public static void LogSpeaker(Player thisSpeaker)
        {
            if (Plugin.CfgLogLines == null || !Plugin.CfgLogLines.Value || Plugin.Log == null) return;
            try
            {
                if (thisSpeaker == null) { Plugin.Log.LogInfo("portrait: speaker=<null>"); return; }
                string key = Norm(thisSpeaker.actorName);
                Plugin.Log.LogInfo("portrait: speaker='" + thisSpeaker.actorName + "' key='" + key
                    + "' portraitName='" + thisSpeaker.portraitName + "' haveArt=" + ByActor.ContainsKey(key));
            }
            catch (Exception) { }
        }

        // Can we actually put pixels on screen for this name? Being in the index is not enough --
        // the PNG has to be on disk. Claiming a name we cannot serve is worse than not claiming it:
        // the game accepts the name, asks its own loader for a portrait it has never heard of, and
        // renders the resulting garbage texture as grey noise, with the character's real art lost.
        // That happens whenever the pack is updated underneath a running game, and to anyone whose
        // pack is missing a file.
        static bool Serveable(string pname)
        {
            string file;
            if (string.IsNullOrEmpty(pname) || !ByPortraitName.TryGetValue(pname, out file)) return false;
            try { return File.Exists(Path.Combine(root, file)); }
            catch (Exception) { return false; }
        }

        public static void FinalNamePostfix(string basePortraitName, ref string __result)
        {
            if (!string.IsNullOrEmpty(basePortraitName) && basePortraitName.StartsWith(PREFIX)
                && Serveable(basePortraitName))
                __result = basePortraitName;      // ours is valid even though the game never listed it
        }

        // Serve art/portraits/srrv_<x>.png from the plugin folder instead of the content pack.
        public static bool LoadTexturePrefix(string searchDirectory, string filename, ref Texture2D __result)
        {
            if (Plugin.CfgPortraits == null || !Plugin.CfgPortraits.Value) return true;
            try
            {
                if (searchDirectory != "portraits" || string.IsNullOrEmpty(filename)
                    || !filename.StartsWith(PREFIX)) return true;
                string file;
                if (!ByPortraitName.TryGetValue(filename, out file)) return true;
                string full = Path.Combine(root, file);
                if (!File.Exists(full)) return true;
                Texture2D tex = new Texture2D(0, 0);
                tex.LoadImage(File.ReadAllBytes(full));
                tex.filterMode = FilterMode.Bilinear;
                tex.mipMapBias = 0f;
                __result = tex;
                return false;                      // handled — skip the original
            }
            catch (Exception e)
            {
                if (Plugin.Log != null) Plugin.Log.LogWarning("portrait load " + filename + ": " + e.Message);
                return true;
            }
        }
    }
}
