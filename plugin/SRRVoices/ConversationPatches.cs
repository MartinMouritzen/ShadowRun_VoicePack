using System.Collections.Generic;
using System.Reflection;
using System.Text;
using HarmonyLib;
using isogame;

namespace SRRVoices
{
    // Play the matching clips when a dialogue node is displayed.
    // ConversationManager.ShowNodeText(ConversationNode node, Player thisSpeaker) is called once per
    // displayed node. Key = <thisConvoDef.idRef.id>_<node.index>.
    [HarmonyPatch(typeof(ConversationManager), "ShowNodeText")]
    public static class Patch_ShowNodeText
    {
        static readonly FieldInfo ConvoField =
            AccessTools.Field(typeof(ConversationManager), "thisConvoDef");

        static object SpeakerDefinition(Player speaker)
        {
            MethodInfo method = typeof(RunManager).GetMethod("GetConversationSpeakerFromPlayer",
                BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static);
            return method != null ? method.Invoke(null, new object[] { speaker }) : null;
        }

        static object SpeakerMember(object node, string name)
        {
            FieldInfo field = AccessTools.Field(node.GetType(), name);
            if (field != null) return field.GetValue(node);
            PropertyInfo property = AccessTools.Property(node.GetType(), name);
            return property != null ? property.GetValue(node, null) : null;
        }

        static Player RuntimeSpeaker(ConversationManager manager, ConversationNode node, Player incoming,
            ref object overrideSpeaker)
        {
            Player speaker = incoming;
            var rm = RunManager.Instance;
            if (rm != null && rm.grid != null && rm.grid.allPlayers != null)
            {
                if (node.sourceInSceneRef != null)
                {
                    foreach (Player p in rm.grid.allPlayers)
                        if (p != null && p.getIdRef().id == node.sourceInSceneRef.id)
                        { speaker = p; overrideSpeaker = SpeakerDefinition(p); break; }
                }
                else if (!string.IsNullOrEmpty(node.sourceWithTagInScene))
                {
                    bool found = false;
                    foreach (Player p in rm.grid.allPlayers)
                    {
                        if (p == null || p.generalTags == null) continue;
                        foreach (string tag in p.generalTags)
                            if (tag == node.sourceWithTagInScene)
                            { speaker = p; overrideSpeaker = SpeakerDefinition(p); found = true; break; }
                        if (found) break;
                    }
                }
            }
            // HK can describe a speaker without a scene actor. Mirror ShowNodeText's
            // override precedence, using reflection to retain older-game compatibility.
            if (node.sourceInSceneRef == null && string.IsNullOrEmpty(node.sourceWithTagInScene))
            {
                string id = SpeakerMember(node, "speaker_override_id") as string;
                if (!string.IsNullOrEmpty(id))
                {
                    MethodInfo method = manager.GetType().GetMethod("GetConversationSpeakerFromID",
                        BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance);
                    if (method != null) overrideSpeaker = method.Invoke(manager, new object[] { id });
                }
                else
                {
                    object value = SpeakerMember(node, "override_speaker");
                    if (value != null) overrideSpeaker = value;
                }
            }
            return speaker;
        }

        static string RuntimeSpeakerKey(Player speaker)
        {
            if (speaker == null || string.IsNullOrEmpty(speaker.actorName)) return null;
            StringBuilder normalized = new StringBuilder();
            foreach (char c in speaker.actorName.ToLowerInvariant())
                if (char.IsLetterOrDigit(c)) normalized.Append(c);
            return normalized.Length > 0 ? normalized.ToString() : null;
        }

        static void Postfix(ConversationManager __instance, ConversationNode node, Player thisSpeaker, object[] __args)
        {
            if (Plugin.CfgEnabled == null || !Plugin.CfgEnabled.Value) return;
            if (Plugin.Pack == null || Plugin.Player == null || node == null) return;

            // Phantom/sentinel nodes (index < 0) fire immediately AFTER the first real node when a
            // conversation opens. Their "no VO" branch would stop playback and cut off the first
            // node's audio a frame after it started (which is exactly why the opening line was silent
            // on first display but played on navigate-back). Ignore them entirely.
            if (node.index < 0) return;

            Conversation convo = ConvoField != null ? ConvoField.GetValue(__instance) as Conversation : null;
            if (convo == null && Patch_StartConversation.LastConvo != null)
                convo = Patch_StartConversation.LastConvo;      // fallback if field read fails
            if (convo == null || convo.idRef == null) return;

            string key = convo.idRef.id + "_" + node.index;
            string[] clips = null;
            object overrideSpeaker = __args != null && __args.Length > 2 ? __args[2] : null;
            Player speaker = RuntimeSpeaker(__instance, node, thisSpeaker, ref overrideSpeaker);
            string runtime = RuntimeSpeakerKey(speaker);
            string actorId = speaker != null && speaker.getIdRef() != null
                ? speaker.getIdRef().id : null;
            string qualified = string.IsNullOrEmpty(runtime) ? null : key + "@" + runtime;
            // Variants first: a line that says $(l.race) has an explicit clip per metatype.
            // Plain keys exist only for lines that do not vary.
            string resolvedKey;
            bool qualifiedFound = SpeakerRouting.TryQualified(key, actorId, runtime,
                delegate(string candidate, out string[] audio) { return Variants.TryGet(Plugin.Pack, candidate, speaker, overrideSpeaker, out audio); },
                out resolvedKey, out clips);
            if (qualifiedFound || Variants.TryGet(Plugin.Pack, key, speaker, overrideSpeaker, out clips))
            {
                string playedKey = qualifiedFound ? resolvedKey : key;
                if (Plugin.CfgLogLines != null && Plugin.CfgLogLines.Value)
                    Plugin.Log.LogInfo("play " + playedKey + " (" + clips.Length + " clips)"
                        + (qualified != null && !qualifiedFound ? " — no " + qualified : ""));
                Plugin.Player.PlaySequence(clips);
            }
            else
            {
                if (Plugin.CfgLogLines != null && Plugin.CfgLogLines.Value)
                    Plugin.Log.LogInfo("no VO " + key);
                // A popup on screen outranks the conversation underneath it (see
                // Patch_PopupClose.OwnsCurrentNarration): silence here means this NODE has no
                // clip, not that the modal narration should stop.
                if (!Patch_PopupClose.OwnsCurrentNarration())
                    Plugin.Player.StopVoice("node has no VO");
            }
        }
    }

    // Which conversation is "in play" right now, for gated barks (see VoicePack.TryGetGate).
    public static class ConvoGate
    {
        public static string LastEnded;    // idRef.id of the conversation that most recently ended

        public static string CurrentId()
        {
            Conversation c = Patch_StartConversation.LastConvo;
            return (c != null && c.idRef != null) ? c.idRef.id : null;
        }

        // Both the running conversation and the one that just ended are accepted, deliberately.
        // A gated bark is drawn by a scene trigger reacting to "On Conversation Complete", and
        // whether ConversationManager.EndConversation has already run by that point decides which
        // of the two holds the id — an ordering inside the engine that we would otherwise have to
        // guess at. Testing both is correct under either order, and the log line records which one
        // matched, so a real playthrough settles it without another build.
        public static bool Allows(string[] wanted)
        {
            if (wanted == null || wanted.Length == 0) return true;
            string cur = CurrentId(), last = LastEnded;
            for (int i = 0; i < wanted.Length; i++)
                if (wanted[i] == cur || wanted[i] == last) return true;
            return false;
        }

        public static string Describe()
        {
            return "current=" + (CurrentId() ?? "-") + " lastEnded=" + (LastEnded ?? "-");
        }
    }

    [HarmonyPatch(typeof(ConversationManager), "EndConversation")]
    public static class Patch_EndConversation
    {
        static void Postfix()
        {
            // Remember what just ended BEFORE LastConvo is cleared below — a bark gated on this
            // conversation may be drawn a moment from now by a scene trigger.
            ConvoGate.LastEnded = ConvoGate.CurrentId();

            // StopVoice, not a full stop: a bark can fire from the same click that closes the
            // conversation (the Haven pet-the-dog trigger draws "Woof!" and ends the convo together),
            // and it is still streaming its clip when we get here. The old StopAll cancelled it every time.
            //
            // ...and the same click can also OPEN a narrated popup, which lands on the main channel
            // and is therefore not saved by that. Confirming a mission ends the travel conversation
            // and raises the Hired Runners popup in one beat; this ran a frame after the popup
            // dispatched its narration and killed it while the clip was still downloading. So the
            // popup's own playback is exempt — it is modal, and it stops when the popup closes.
            if (Plugin.Player != null && !Patch_PopupClose.OwnsCurrentNarration())
                Plugin.Player.StopVoice("conversation ended");
            Patch_StartConversation.LastConvo = null;
        }
    }

    // Warm a small look-ahead set so nearby nodes start instantly. VoicePlayer deliberately caps
    // this: decoding every branch of a large conversation exhausted the games' 32-bit address space.
    [HarmonyPatch(typeof(ConversationManager), "StartConversation")]
    public static class Patch_StartConversation
    {
        public static Conversation LastConvo;    // fallback source of the current convo id

        // Set the current convo BEFORE the method body runs. The game displays the first node
        // (calling ShowNodeText) during StartConversation, before thisConvoDef is readable and
        // before our Postfix would run — so without this the very first node of every conversation
        // couldn't be identified and played silently. The Prefix makes LastConvo available in time.
        static void Prefix(Conversation convoDef)
        {
            LastConvo = convoDef;
        }

        static void Postfix(Conversation convoDef)
        {
            LastConvo = convoDef;
            if (Plugin.CfgEnabled == null || !Plugin.CfgEnabled.Value) return;
            if (Plugin.Pack == null || Plugin.Player == null) return;
            if (convoDef == null || convoDef.idRef == null || convoDef.nodes == null) return;

            var keys = new List<string>();
            string cid = convoDef.idRef.id;
            var nodes = convoDef.nodes;
            for (int i = 0; i < nodes.Count; i++)
            {
                ConversationNode n = nodes[i];
                if (n != null) keys.Add(cid + "_" + n.index);
            }
            List<string> clips = Plugin.Pack.ClipsForKeys(keys);
            if (clips.Count > 0) Plugin.Player.Preload(clips);
        }
    }
}
