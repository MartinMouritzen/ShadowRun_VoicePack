// Run the actual load-screen hooks and VoicePack against game API fixtures outside Unity.
using System;
using System.IO;
using System.Reflection;
using System.Collections.Generic;
using SRRVoices;

class LoadScreenTests
{
    static int checks;
    static void Check(bool ok, string why) { checks++; if (!ok) throw new Exception(why); }
    static void Reset(Type utilities)
    {
        Type hook = typeof(Patch_LoadScreen);
        foreach (string name in new string[] { "expandMethod", "pendingClips", "pendingKey" })
            hook.GetField(name, BindingFlags.Static | BindingFlags.NonPublic).SetValue(null, null);
        hook.GetField("expandLookedUp", BindingFlags.Static | BindingFlags.NonPublic).SetValue(null, false);
        Patch_LoadScreen.NarrationToken = -1;
        Patch_LoadScreen.ContinueGateAvailable = true;
        HarmonyLib.AccessTools.UtilitiesType = utilities;
        Plugin.Player = new TestPlayer();
        Plugin.CfgEnabled.Value = Plugin.CfgLoadScreens.Value = true;
        ExpansionState.Calls = 0;
        ExpansionState.Fail = false;
    }
    static TestLoader Loader(string text, bool wait)
    {
        return new TestLoader { sceneDef = new SceneDef { scene_synopsis = text },
            tempLoadScene = new TestLoadScene { NeedsContinueButton = wait } };
    }
    static void Main(string[] args)
    {
        Plugin.Pack = VoicePack.Load(args[0], Plugin.Log);
        string synopsis = File.ReadAllText(args[1]);
        string key = "bark_ed8d3a8df9d63e0e";
        string[] clips;
        Check("bark_" + Patch_Inspect.Md5Hex16(synopsis.Trim()) == key, "SINLESS source hashes to its recorded key");
        Check(Plugin.Pack.TryGet(key, out clips) && clips.Length == 3, "installed pack has all three SINLESS beats");
        foreach (string clip in clips) Check(File.Exists(Path.Combine(args[0], clip)), "installed clip exists: " + clip);
        foreach (Type api in new Type[] { typeof(Utilities4), typeof(Utilities5) })
        {
            Reset(api);
            ExpansionState.Text = synopsis;
            TestLoader loader = Loader("$(story.HK_HubLoadingText)", false);
            Patch_LoadScreen.Postfix(loader);
            Check(ExpansionState.Calls == 1, api.Name + " resolves the story variable");
            Check(Plugin.Player.Plays == 0, "narration waits for Continue");
            Patch_LoadScreen.RequireContinuePostfix();
            Check(Plugin.Player.Plays == 1 && string.Join("|", clips) == string.Join("|", Plugin.Player.Clips),
                api.Name + " queues the real SINLESS clips in paragraph order");
            Patch_LoadScreen.RequireContinuePostfix();
            Check(Plugin.Player.Plays == 1, "repeated Continue signal does not restart narration");
            Patch_LoadScreen.ClosePostfix();
            Check(Plugin.Player.Stops == 1, "closing the screen stops its narration");

            // Method discovery is cached, but the story's current value must be read every load.
            ExpansionState.Text = "A later mission's different description.";
            Patch_LoadScreen.Postfix(Loader("$(story.HK_HubLoadingText)", true));
            Check(ExpansionState.Calls == 2 && Plugin.Player.Plays == 1, "later story state cannot replay SINLESS");
            ExpansionState.Text = synopsis;
            Patch_LoadScreen.Postfix(Loader("$(story.HK_HubLoadingText)", true));
            Check(Plugin.Player.Plays == 2, "already-armed Continue starts narration immediately");
            Plugin.Player.PlaySequence(new string[] { "conversation.ogg" });
            Patch_LoadScreen.ClosePostfix();
            Check(Plugin.Player.Stops == 1, "closing the screen preserves a subsequent conversation");

            Reset(api);
            Patch_LoadScreen.Postfix(Loader("$(story.HK_HubLoadingText)", false));
            Patch_LoadScreen.ClosePostfix();
            Patch_LoadScreen.RequireContinuePostfix();
            Check(Plugin.Player.Plays == 0, "automatic save-load clears pending narration");
            Patch_LoadScreen.ContinueGateAvailable = false;
            Patch_LoadScreen.Postfix(Loader("$(story.HK_HubLoadingText)", false));
            Check(Plugin.Player.Plays == 1, "games without a Continue hook can still narrate");

            Reset(api);
            Patch_LoadScreen.Postfix(Loader(synopsis, true));
            Check(ExpansionState.Calls == 0 && Plugin.Player.Plays == 1, "literal descriptions retain their exact keys");
            Plugin.CfgLoadScreens.Value = false;
            Patch_LoadScreen.Postfix(Loader("$(story.HK_HubLoadingText)", true));
            Check(ExpansionState.Calls == 0 && Plugin.Player.Plays == 1, "narration toggle is respected");

            Reset(api);
            ExpansionState.Fail = true;
            Patch_LoadScreen.Postfix(Loader("$(story.HK_HubLoadingText)", true));
            Check(Plugin.Player.Plays == 0, "resolver failure cannot select an unrelated recording");
            ExpansionState.Fail = false;
            ExpansionState.Text = "";
            Patch_LoadScreen.Postfix(Loader("$(story.HK_HubLoadingText)", true));
            Check(Plugin.Player.Plays == 0, "empty expansion stays silent");
        }
        Reset(typeof(UnsupportedUtilities));
        ExpansionState.Text = synopsis;
        Patch_LoadScreen.Postfix(Loader("$(story.HK_HubLoadingText)", true));
        Check(ExpansionState.Calls == 0 && Plugin.Player.Plays == 0, "incompatible overload is not invoked");
        foreach (string initialKey in File.ReadAllLines(args[2]))
        {
            string initialText = File.ReadAllText(initialKey + ".txt");
            Check("bark_" + Patch_Inspect.Md5Hex16(initialText.Trim()) == initialKey,
                "initial story value hashes to its extracted key: " + initialKey);
            Check(Plugin.Pack.TryGet(initialKey, out clips) && clips.Length > 0,
                "installed initial passage is voiced: " + initialKey);
            foreach (string clip in clips)
                Check(File.Exists(Path.Combine(args[0], clip)), "installed initial clip exists: " + clip);
            Reset(typeof(Utilities5));
            ExpansionState.Text = initialText;
            Patch_LoadScreen.Postfix(Loader("$(story.InitialLoadingScreenText)", false));
            Check(Plugin.Player.Plays == 0, "initial passage waits for Continue");
            Patch_LoadScreen.RequireContinuePostfix();
            Check(Plugin.Player.Plays == 1 && string.Join("|", clips) == string.Join("|", Plugin.Player.Clips),
                "initial passage plays its installed clips in paragraph order");
            Patch_LoadScreen.ClosePostfix();
            Check(Plugin.Player.Stops == 1, "initial passage stops when dismissed");
        }
        Console.WriteLine("PASS: " + checks + " load-screen resolver, pack lookup, sequencing and lifecycle checks");
    }
}

static class ExpansionState
{
    public static string Text;
    public static int Calls;
    public static bool Fail;
    public static string Expand(string text, params object[] context)
    {
        Calls++;
        foreach (object value in context) if (value != null) throw new Exception("Unexpected loading-screen context");
        if (Fail) throw new Exception("Fixture expansion failure");
        return Text;
    }
}
class Utilities4
{
    public static string TextExpansion(string text, object listener, object speaker, object storyVars)
    { return ExpansionState.Expand(text, listener, speaker, storyVars); }
}
class Utilities5
{
    public static string TextExpansion(string text, object listener, object speaker, object overrideSpeaker, object storyVars)
    { return ExpansionState.Expand(text, listener, speaker, overrideSpeaker, storyVars); }
}
class UnsupportedUtilities
{
    public static string TextExpansion(int text, object listener, object speaker, object storyVars)
    { return ExpansionState.Expand(text.ToString(), listener, speaker, storyVars); }
}
class SceneDef { public string scene_synopsis; }
class TestLoader { public SceneDef sceneDef; public TestLoadScene tempLoadScene; }
class TestLoadScene { public bool NeedsContinueButton { get; set; } }
class InteractableObject { public InteractionBehaviorRoot interactionData; }
class InteractionBehaviorRoot { public InspectInteraction inspectInteraction; }
class InspectInteraction { public string inspectText; }
namespace UnityEngine { public class NamespaceMarker {} }
namespace isogame { public class NamespaceMarker {} }
namespace HarmonyLib
{
    public class HarmonyPatch : Attribute { public HarmonyPatch(Type t, string n) {} }
    public static class AccessTools
    {
        public static Type UtilitiesType;
        public static Type TypeByName(string name) { return UtilitiesType; }
        public static FieldInfo Field(Type t, string name) { return t.GetField(name); }
        public static PropertyInfo Property(Type t, string name) { return t.GetProperty(name); }
    }
}
namespace BepInEx.Logging
{
    public class ManualLogSource
    {
        public void LogInfo(string text) {}
        public void LogWarning(string text) {}
    }
}
namespace SRRVoices
{
    static class Variants { public static string ExpandText(string text) { return text; } }
    class Config<T> { public T Value; public Config(T value) { Value = value; } }
    class TestPlayer
    {
        public int Plays, Stops, Token;
        public string[] Clips;
        public void PlaySequence(string[] clips) { Plays++; Token++; Clips = clips; }
        public int CurrentToken() { return Token; }
        public void StopVoice(string reason) { Stops++; Token++; }
    }
    static class Plugin
    {
        public static Config<bool> CfgEnabled = new Config<bool>(true), CfgInspect = new Config<bool>(true),
            CfgLogLines = new Config<bool>(true), CfgLoadScreens = new Config<bool>(true);
        public static BepInEx.Logging.ManualLogSource Log = new BepInEx.Logging.ManualLogSource();
        public static VoicePack Pack;
        public static TestPlayer Player;
        public static bool InspectDebounced(string key) { return false; }
    }
}
