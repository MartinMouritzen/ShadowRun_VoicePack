// Runs the real PortraitPatches code against small game-API stubs, without launching Unity.
using System;
using System.IO;
using System.Collections.Generic;
using System.Reflection;
using SRRVoices;

class PortraitRoutingTests
{
    static string root;
    static int checks;
    static void Equal(string want, string got, string why) {
        checks++; if (want != got) throw new Exception(why + ": expected " + want + ", got " + got);
    }
    static Player Actor(string id, string name, string portrait) {
        return new Player { id = new IdRef(id), actorName = name, portraitName = portrait };
    }
    static void Node(int index, Player owner, string actorId) {
        var node = new ConversationNode { index = index,
            sourceInSceneRef = actorId == null ? null : new IdRef(actorId) };
        PortraitPatches.NodePrefix(ref node, owner, new ConversationManager());
    }
    static void Pack(string rows) {
        File.WriteAllText(Path.Combine(root, "portraits.index"), rows);
        PortraitPatches.Load(root);
    }
    static void Main() {
        root = Path.Combine(Path.GetTempPath(), "srr-portrait-tests-" + Guid.NewGuid());
        Directory.CreateDirectory(root);
        try {
            Plugin.Log = new LogSink();
            foreach (string f in new string[] { "caller.png", "elf.png", "dwarf.png", "base.png", "nate.png" })
                File.WriteAllText(Path.Combine(root, f), "fixture");
            Plugin.CfgPortraits.Value = true;
            Patch_StartConversation.LastConvo = new Conversation { idRef = new IdRef("conversation") };
            Pack("node:conversation_1\tcaller.png\nnode:conversation_2@elf\telf.png\nnode:conversation_2@dwarf\tdwarf.png\nactor:elf\tbase.png\nnate\tnate.png\n");
            var terminal = Actor("terminal", "Terminal", "");
            var elf = Actor("elf", "Resident", "");
            var dwarf = Actor("dwarf", "Resident", "");
            RunManager.Instance = new RunManager();
            RunManager.Instance.grid.allPlayers = new Player[] { terminal, elf, dwarf };
            UnityEngine.Object.Objects = RunManager.Instance.grid.allPlayers;
            Node(1, terminal, null);
            Equal("srrv_nconversation_1", terminal.portraitName, "remote caller exact node");
            Node(3, terminal, null);
            Equal("", terminal.portraitName, "next terminal notice restores blank instead of leaking caller");
            Node(2, terminal, "elf");
            Equal("srrv_nconversation_2@elf", elf.portraitName, "qualified elf wins over actor fallback");
            Node(2, terminal, "dwarf");
            Equal("srrv_nconversation_2@dwarf", dwarf.portraitName, "same-label dwarf gets its own portrait");
            PortraitPatches.FixupScene();
            Equal("srrv_nconversation_2@elf", elf.portraitName, "response fallback preserves exact design");
            Node(3, elf, null);
            Equal("srrv_aelf", elf.portraitName, "later node returns to actor portrait");
            elf.portraitName = "native_portrait";
            Node(2, elf, "elf");
            Equal("native_portrait", elf.portraitName, "native game portrait remains untouched");
            var nate = Actor("nate-id", "Nate", "");
            UnityEngine.Object.Objects = new Player[] { nate };
            PortraitPatches.FixupScene();
            Equal("srrv_nate", nate.portraitName, "legacy name beginning with n is valid");
            nate.actorName = "Resident"; nate.id = new IdRef("elf");
            PortraitPatches.FixupScene();
            Equal("srrv_aelf", nate.portraitName, "legacy n-name is not mistaken for exact node state");
            PortraitPatches.RestoreScene();
            Equal("", nate.portraitName, "toggle off restores original blank");
            Equal("native_portrait", elf.portraitName, "toggle off preserves subsequent native art");
            Equal("", dwarf.portraitName, "toggle off clears qualified portrait");
            Pack("node:conversation_4\tcaller.png\n");
            Equal("True", PortraitPatches.Available.ToString(), "node-only packs activate hooks");
            Equal("1", PortraitPatches.Count.ToString(), "count is distinct artwork, not key count");
            Node(4, terminal, null);
            Equal("srrv_nconversation_4", terminal.portraitName, "node-only assignment works");
            Pack("node:conversation_4\tmissing.png\n");
            Equal("", terminal.portraitName, "pack reload restores previous portrait before clearing maps");
            Node(4, terminal, null);
            Equal("", terminal.portraitName, "missing file never claims a portrait name");
            // Yang's actual source: remote registry speaker beside a native-portrait owner.
            Patch_StartConversation.LastConvo = new Conversation { idRef = new IdRef("54d55f873030311411003a6c") };
            Pack("node:54d55f873030311411003a6c_42\tcaller.png\n");
            var shen = Actor("shen", "Spider Shen", "native_shen");
            var yang = new ConversationSpeaker { speaker_name = "Handsome Elf", speaker_portrait = "", id = "5592d4f1306364442300609c" };
            var stale = new ConversationSpeaker { speaker_name = "Wrong embedded identity", speaker_portrait = "native_wrong" };
            var manager = new ConversationManager(); manager.registry[yang.id] = yang;
            var source = new ConversationNode { index = 42, speaker_override_id = yang.id, override_speaker = stale };
            var shown = source;
            PortraitPatches.NodePrefix(ref shown, shen, manager);
            var resolved = manager.Resolve(shown);
            Equal("srrv_n54d55f873030311411003a6c_42", resolved.speaker_portrait, "registry caller gets the exact-node portrait");
            Equal("Handsome Elf", resolved.speaker_name, "registry identity wins over stale embedded record");
            Equal("native_shen", shen.portraitName, "remote caller never changes the owner");
            Equal("", yang.speaker_portrait, "shared registry record remains unchanged");
            Equal(yang.id, source.speaker_override_id, "source node retains registry ID");
            Equal("True", Object.ReferenceEquals(stale, source.override_speaker).ToString(), "source node retains embedded record");
            var next = new ConversationNode { index = 43, speaker_override_id = yang.id };
            PortraitPatches.NodePrefix(ref next, shen, manager);
            Equal("", manager.Resolve(next).speaker_portrait, "unmapped node never inherits caller art");
            yang.speaker_portrait = "native_yang"; shown = source;
            PortraitPatches.NodePrefix(ref shown, shen, manager);
            Equal("native_yang", manager.Resolve(shown).speaker_portrait, "native registry portrait is protected");
            yang.speaker_portrait = RunManager.FALLBACK_PORTRAIT_NAME;
            shown = new ConversationNode { index = 42, override_speaker = yang };
            PortraitPatches.NodePrefix(ref shown, null, manager);
            Equal("srrv_n54d55f873030311411003a6c_42", manager.Resolve(shown).speaker_portrait, "embedded fallback replaced even with no scene owner");
            Equal(RunManager.FALLBACK_PORTRAIT_NAME, yang.speaker_portrait, "embedded source record is unchanged");
            shown = new ConversationNode { index = 42, sourceInSceneRef = new IdRef("elf"), speaker_override_id = yang.id };
            PortraitPatches.NodePrefix(ref shown, shen, manager);
            Equal(yang.id, shown.speaker_override_id, "explicit scene actor still shadows registry metadata");
            shown = new ConversationNode { index = 42, sourceWithTagInScene = "absent", speaker_override_id = yang.id };
            PortraitPatches.NodePrefix(ref shown, shen, manager);
            Equal(yang.id, shown.speaker_override_id, "source tag still shadows registry metadata");
            shown = new ConversationNode { index = 42, speaker_override_id = "missing", override_speaker = yang };
            PortraitPatches.NodePrefix(ref shown, shen, manager);
            Equal("missing", shown.speaker_override_id, "unresolved registry never falls through to embedded record");
            Pack("node:54d55f873030311411003a6c_42\tmissing.png\n"); shown = source;
            PortraitPatches.NodePrefix(ref shown, shen, manager);
            Equal(RunManager.FALLBACK_PORTRAIT_NAME, manager.Resolve(shown).speaker_portrait, "missing file does not claim a remote portrait");
            Pack("node:54d55f873030311411003a6c_42\tcaller.png\n"); Plugin.CfgPortraits.Value = false; shown = source;
            PortraitPatches.NodePrefix(ref shown, shen, manager);
            Equal("True", Object.ReferenceEquals(source, shown).ToString(), "disabled portraits leave the source untouched");
            // Yellow Lotus Captain: HK snapshots the owner's blank portrait at
            // conversation start, then prefers that third argument over the Player.
            Plugin.CfgPortraits.Value = true;
            Patch_StartConversation.LastConvo = new Conversation { idRef = new IdRef("54d3f034323437f057003738") };
            Pack("node:54d3f034323437f057003738_1\tcaller.png\n");
            var captain = Actor("54d2579f323437e868007ad1", "Yellow Lotus Captain", "");
            var cached = new ConversationSpeaker { speaker_name = captain.actorName, speaker_portrait = "" };
            var captainNode = new ConversationNode { index = 1 };
            object[] args = { captainNode, captain, cached };
            PortraitPatches.NodeArgumentsPrefix(args, manager);
            var displayed = manager.Resolve((ConversationNode)args[0]);
            Equal("srrv_n54d3f034323437f057003738_1", displayed.speaker_portrait, "cached owner portrait reaches HK's preferred display record");
            Equal(captain.actorName, displayed.speaker_name, "owner name is preserved");
            Equal("", cached.speaker_portrait, "cached owner is not mutated");
            Equal("", captain.portraitName, "owner Player is not mutated by cached speaker path");
            Equal("True", (captainNode.override_speaker == null).ToString(), "original node remains reusable");
            args = new object[] { new ConversationNode { index = 0 }, captain, cached };
            PortraitPatches.NodeArgumentsPrefix(args, manager);
            Equal("", manager.Resolve((ConversationNode)args[0]).speaker_portrait, "unmapped narrator node cannot inherit Captain artwork");
            cached.speaker_portrait = "native_captain";
            args = new object[] { captainNode, captain, cached };
            PortraitPatches.NodeArgumentsPrefix(args, manager);
            Equal("native_captain", manager.Resolve((ConversationNode)args[0]).speaker_portrait, "native cached portrait is protected");
            cached.speaker_portrait = RunManager.FALLBACK_PORTRAIT_NAME;
            args = new object[] { captainNode, null, cached };
            PortraitPatches.NodeArgumentsPrefix(args, manager);
            Equal("srrv_n54d3f034323437f057003738_1", manager.Resolve((ConversationNode)args[0]).speaker_portrait, "inherited speaker works without a scene Player");
            cached.speaker_portrait = "";
            Pack("node:54d3f034323437f057003738_1\tmissing.png\n");
            args = new object[] { captainNode, captain, cached };
            PortraitPatches.NodeArgumentsPrefix(args, manager);
            Equal("", manager.Resolve((ConversationNode)args[0]).speaker_portrait, "cached owner with missing PNG stays blank");
            Pack("node:54d3f034323437f057003738_1\tcaller.png\n");
            args = new object[] { new ConversationNode { index = 1, override_speaker = stale }, captain, cached };
            PortraitPatches.NodeArgumentsPrefix(args, manager);
            Equal("native_wrong", manager.Resolve((ConversationNode)args[0]).speaker_portrait, "explicit embedded speaker wins over cached owner");
            args = new object[] { new ConversationNode { index = 1, speaker_override_id = "missing" }, captain, cached };
            PortraitPatches.NodeArgumentsPrefix(args, manager);
            Equal("True", (manager.Resolve((ConversationNode)args[0]) == null).ToString(), "registry resolution still wins over cached owner");
            args = new object[] { new ConversationNode { index = 1, sourceInSceneRef = captain.id }, captain, cached };
            PortraitPatches.NodeArgumentsPrefix(args, manager);
            Equal("True", (((ConversationNode)args[0]).override_speaker == null).ToString(), "explicit scene actor remains authoritative");
            args = new object[] { new ConversationNode { index = 1, sourceWithTagInScene = "captain" }, captain, cached };
            PortraitPatches.NodeArgumentsPrefix(args, manager);
            Equal("True", (((ConversationNode)args[0]).override_speaker == null).ToString(), "scene tag remains authoritative");
            PortraitPatches.RestoreScene();
            args = new object[] { captainNode, captain };
            PortraitPatches.NodeArgumentsPrefix(args, manager);
            Equal("srrv_n54d3f034323437f057003738_1", captain.portraitName, "Returns two-argument signature still routes actor art");
            Pack("node:54d3f034323437f057003738_1\tcaller.png\nnode:54d3f034323437f057003738_1@elf\telf.png\nnode:54d3f034323437f057003738_1@dwarf\tdwarf.png\n");
            args = new object[] { captainNode, elf, cached };
            PortraitPatches.NodeArgumentsPrefix(args, manager);
            Equal("srrv_n54d3f034323437f057003738_1@elf", manager.Resolve((ConversationNode)args[0]).speaker_portrait, "inherited speaker uses qualified elf artwork");
            args = new object[] { captainNode, dwarf, cached };
            PortraitPatches.NodeArgumentsPrefix(args, manager);
            Equal("srrv_n54d3f034323437f057003738_1@dwarf", manager.Resolve((ConversationNode)args[0]).speaker_portrait, "same-label owner uses its own qualified artwork");
            Equal("", cached.speaker_portrait, "shared cached record never retains either actor design");
            args = new object[] { captainNode, captain, null };
            PortraitPatches.NodeArgumentsPrefix(args, manager);
            Equal("srrv_n54d3f034323437f057003738_1", captain.portraitName, "null HK third argument still uses scene Player");
            Plugin.CfgPortraits.Value = false;
            args = new object[] { captainNode, captain, cached };
            PortraitPatches.NodeArgumentsPrefix(args, manager);
            Equal("True", Object.ReferenceEquals(captainNode, args[0]).ToString(), "disabled wrapper leaves arguments untouched");
#if REAL_HARMONY
            Plugin.CfgPortraits.Value = true;
            var harmony = new HarmonyLib.Harmony("srrvoices.tests.portrait-handoff");
            harmony.CreateProcessor(typeof(ConversationManager).GetMethod("ShowNodeText"))
                .AddPrefix(new HarmonyLib.HarmonyMethod(typeof(PortraitPatches).GetMethod("NodeHookPrefix"))).Patch();
            manager.ShowNodeText(captainNode, captain, cached);
            Equal("srrv_n54d3f034323437f057003738_1", manager.displayedPortrait, "real installed Harmony passes replacement node to original method");
            Equal("True", (captainNode.override_speaker == null).ToString(), "real Harmony leaves caller source node unchanged");
            cached.speaker_portrait = "native_captain";
            manager.ShowNodeText(captainNode, captain, cached);
            Equal("native_captain", manager.displayedPortrait, "real Harmony preserves native portrait");
            cached.speaker_portrait = "";
            manager.ShowNodeText(new ConversationNode { index = 0 }, captain, cached);
            Equal("", manager.displayedPortrait, "real Harmony does not leak previous portrait");
            Plugin.CfgPortraits.Value = false;
            manager.ShowNodeText(captainNode, captain, cached);
            Equal("", manager.displayedPortrait, "real Harmony respects disabled portraits");
#endif
            Console.WriteLine("PASS: " + checks + " portrait routing, restoration and native-art checks");
        } finally { Directory.Delete(root, true); }
    }
}

namespace UnityEngine {
    public class Object { public static Object[] Objects; public static Object[] FindObjectsOfType(Type t) { return Objects; } }
    public class Texture2D { public Texture2D(int w, int h) {} public void LoadImage(byte[] b) {} public FilterMode filterMode; public float mipMapBias; }
    public enum FilterMode { Bilinear }
    public static class Time { public static float realtimeSinceStartup; }
}
#if !REAL_HARMONY
namespace HarmonyLib {
    public class Harmony { public Processor CreateProcessor(MethodInfo m) { return new Processor(); } }
    public class Processor { public Processor AddPrefix(HarmonyMethod m) { return this; } public Processor AddPostfix(HarmonyMethod m) { return this; } public void Patch() {} }
    public class HarmonyMethod { public HarmonyMethod(MethodInfo m) {} }
    public static class AccessTools {
        public const BindingFlags all = BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static | BindingFlags.Instance;
        public static FieldInfo Field(Type t, string n) { return t.GetField(n, all); }
        public static MethodInfo Method(Type t, string n, Type[] args, object unused) { return t.GetMethod(n, args); }
    }
}
#endif
namespace isogame { public class NamespaceMarker {} }
public class IdRef { public string id; public IdRef(string s) { id = s; } }
public class Player : UnityEngine.Object { public string portraitName, actorName; public IdRef id; public string[] generalTags; public IdRef getIdRef() { return id; } }
public class Conversation { public IdRef idRef; }
public class ConversationSpeaker { public string id { get; set; } public string speaker_name { get; set; } public string speaker_portrait { get; set; } }
public class ConversationNode { public int index; public IdRef sourceInSceneRef; public string sourceWithTagInScene; public string speaker_override_id { get; set; } public ConversationSpeaker override_speaker { get; set; } }
public class ConversationManager {
    public string displayedPortrait;
    [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)]
    public void ShowNodeText(ConversationNode node, Player thisSpeaker, ConversationSpeaker overrideSpeaker) {
        if (!string.IsNullOrEmpty(node.speaker_override_id)) overrideSpeaker = GetConversationSpeakerFromID(node.speaker_override_id);
        else if (node.override_speaker != null) overrideSpeaker = node.override_speaker;
        displayedPortrait = overrideSpeaker != null ? overrideSpeaker.speaker_portrait : thisSpeaker.portraitName;
    }
    public Conversation thisConvoDef;
    public Dictionary<string, ConversationSpeaker> registry = new Dictionary<string, ConversationSpeaker>();
    public ConversationSpeaker GetConversationSpeakerFromID(string id) { ConversationSpeaker s; registry.TryGetValue(id, out s); return s; }
    // The installed ShowNodeText resolves registry ID before embedded speaker.
    public ConversationSpeaker Resolve(ConversationNode node) { return !string.IsNullOrEmpty(node.speaker_override_id) ? GetConversationSpeakerFromID(node.speaker_override_id) : node.override_speaker; }
}
public class Grid { public Player[] allPlayers; }
public class RunManager { public static RunManager Instance; public const string FALLBACK_PORTRAIT_NAME = "fallback"; public Grid grid = new Grid(); }
namespace SRRVoices {
    public class Flag { public bool Value; }
    public class LogSink { public void LogInfo(string m) {} public void LogWarning(string m) { Console.WriteLine("WARNING: " + m); } }
    public static class Plugin { public static Flag CfgPortraits = new Flag(); public static Flag CfgLogLines = new Flag(); public static LogSink Log; }
    public static class Patch_StartConversation { public static Conversation LastConvo; }
}
