using System;
using System.IO;
using System.Collections.Generic;
using SRRVoices;

class UnreadMessageTests
{
    static int checks;
    static void Check(bool ok, string why) { checks++; if (!ok) throw new Exception(why); }
    static void Main(string[] args)
    {
        string[] clips;
        for (int i = 0; i <= 20; i++)
            Check(Variants.UnreadMessageVariant(i.ToString()) == (i <= 6 ? "unread" + i : "unreadmany"), "count " + i);
        foreach (string invalid in new string[] { null, "", "-1", "1.5", "$(scene.numUnreadMessages)", "unknown", "999999999999999" })
            Check(Variants.UnreadMessageVariant(invalid) == null, "unresolved count stays silent");
        File.WriteAllLines(Path.Combine(args[0], "voicepack.index"), new string[] {
            "computer_1#unread0\tzero.ogg", "computer_1#unread1\tone.ogg", "computer_1#unreadmany\tmany.ogg",
            "computer_1\tstale-generic.ogg", "ordinary_1\tordinary.ogg", "race_1#elf\telf.ogg" });
        VoicePack pack = VoicePack.Load(args[0], null);
        Utilities.Value = "0";
        Check(Variants.TryGet(pack, "computer_1", out clips) && clips[0] == "zero.ogg", "zero clip");
        Utilities.Value = "1";
        Check(Variants.TryGet(pack, "computer_1", out clips) && clips[0] == "one.ogg", "count changes in the same frame");
        Utilities.Value = "6";
        Check(!Variants.TryGet(pack, "computer_1", out clips), "missing six cannot use 7+ or generic");
        Utilities.Value = "7";
        Check(Variants.TryGet(pack, "computer_1", out clips) && clips[0] == "many.ogg", "overflow clip");
        Utilities.Value = "unknown";
        Check(!Variants.TryGet(pack, "computer_1", out clips), "unresolved cannot use stale plain key");
        Check(Variants.TryGet(pack, "ordinary_1", out clips) && clips[0] == "ordinary.ogg", "ordinary lines unchanged");
        Check(Variants.TryGet(pack, "race_1", out clips) && clips[0] == "elf.ogg", "metatype variants unchanged");
        if (args.Length > 1)
        {
            pack = VoicePack.Load(args[1], null);
            foreach (string c in new string[] { "54dcfec1303031bc0a006c6f", "5601e315626632941e0014eb" })
                foreach (int n in new int[] { 1, 2 })
                {
                    string key = c + "_" + n;
                    Check(!pack.TryGet(key, out clips), "no plain-key counter fallback in pack");
                    for (int count = 0; count <= 8; count++)
                    {
                        Utilities.Value = count.ToString();
                        Check(Variants.TryGet(pack, key, out clips), "built count resolves " + key + " " + count);
                        string[] expected;
                        Check(pack.TryGet(key + "#" + Variants.UnreadMessageVariant(Utilities.Value), out expected)
                            && string.Join("|", expected) == string.Join("|", clips), "correct explicit variant");
                        foreach (string clip in clips)
                            Check(File.Exists(Path.Combine(args[1], clip)), "audio file exists");
                    }
                }
        }
        Console.WriteLine("Passed " + checks + " unread-message runtime checks.");
    }
}

class Player { }
class ConversationManager : UnityEngine.Object { public object GetThisPlayer() { return new Player(); } }
static class Utilities
{
    public static string Value;
    public static string TextExpansion(string text, Player listener, Player speaker, object variables, bool extra)
    {
        if (text == "$(scene.numUnreadMessages)") return Value;
        if (text == "$(l.race)") return "elf";
        if (text == "$(l.he)") return "she";
        return text;
    }
}
namespace UnityEngine
{
    public class Object { public static Object FindObjectOfType(Type t) { return t == typeof(ConversationManager) ? new ConversationManager() : null; } }
    public static class Time { public static int frameCount = 1; }
}
namespace HarmonyLib
{
    public static class AccessTools
    {
        public static IEnumerable<Type> AllTypes() { return new Type[] { typeof(Utilities) }; }
        public static Type TypeByName(string name) { return null; }
    }
}
namespace BepInEx.Logging
{
    public class ManualLogSource { public void LogInfo(object msg) { } public void LogWarning(object msg) { } }
}
namespace SRRVoices { static class Plugin { public static BepInEx.Logging.ManualLogSource Log; } }
