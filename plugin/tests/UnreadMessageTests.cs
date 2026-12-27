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
            "#variant\tstory_1\tboss.kraken\t$(story.Global_Gobbet_Nickname)\tboss\t$(story.Global_HK_Hub_SafeBoatName)\tKraken",
            "#variant\tstory_1\tseattle.kraken\t$(story.Global_Gobbet_Nickname)\tSeattle\t$(story.Global_HK_Hub_SafeBoatName)\tKraken",
            "story_1#boss.kraken\tboss-kraken.ogg", "story_1#seattle.kraken\tseattle-kraken.ogg",
            "story_1\twrong-generic.ogg",
            "#variant\tspeaker_1\tspeaker-f\t$(s.he)\tshe", "speaker_1#speaker-f\ther.ogg",
            "computer_1#unread0\tzero.ogg", "computer_1#unread1\tone.ogg", "computer_1#unreadmany\tmany.ogg",
            "computer_1\tstale-generic.ogg", "ordinary_1\tordinary.ogg", "race_1#elf\telf.ogg",
            "listener_1#f\tenglish-f.ogg", "listener_1#m\tenglish-m.ogg", "listener_1\told-fallback.ogg" });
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
        Utilities.Nickname = "boss";
        Check(Variants.TryGet(pack, "story_1", out clips) && clips[0] == "boss-kraken.ogg", "combined story values");
        Utilities.Nickname = "Seattle";
        Check(Variants.TryGet(pack, "story_1", out clips) && clips[0] == "seattle-kraken.ogg", "same-frame nickname change");
        Utilities.Nickname = "Custom Player";
        Check(Variants.TryGet(pack, "story_1", out clips) && clips[0] == "seattle-kraken.ogg", "free player name keeps Seattle treatment");
        Utilities.Nickname = "killer";
        Check(!Variants.TryGet(pack, "story_1", out clips), "unrecorded fixed choice cannot use generic");
        Utilities.Nickname = "$(story.Global_Gobbet_Nickname)";
        Check(!Variants.TryGet(pack, "story_1", out clips), "unresolved story variable cannot use generic");
        Utilities.Probes["$(s.he)"] = "she";
        Utilities.Probes["$(l.he)"] = "he";
        Check(!Variants.TryGet(pack, "speaker_1", out clips), "speaker variable cannot borrow player gender");
        Check(Variants.TryGet(pack, "speaker_1", new Player(), out clips) && clips[0] == "her.ogg",
            "speaker gender is independent of male listener");
        Utilities.Probes["$(s.he)"] = "he";
        Check(Variants.TryGet(pack, "speaker_1", null, new ConversationSpeaker(), out clips)
            && clips[0] == "her.ogg", "conversation identity works without a scene actor");
        Check(Variants.TryGet(pack, "speaker_1", new Player(), new ConversationSpeaker(), out clips)
            && clips[0] == "her.ogg", "conversation override takes precedence over scene actor");
        Utilities.Probes.Clear();
        // The game translates $(l.he) and $(l.race), but every recording is English.
        foreach (Localize.Strings.Culture culture in Enum.GetValues(typeof(Localize.Strings.Culture)))
        {
            Localize.Strings.culture = culture;
            UnityEngine.Time.frameCount++;
            Check(Variants.TryGet(pack, "listener_1", out clips) && clips[0] == "english-f.ogg", "gender variant in " + culture);
            Check(Variants.TryGet(pack, "race_1", out clips) && clips[0] == "elf.ogg", "metatype variant in " + culture);
            Check(Variants.ExpandText("$(l.race)") == "elf", "expanded text matches the English recordings in " + culture);
            Check(Localize.Strings.culture == culture, "display language restored after lookup in " + culture);
            Utilities.Throw = true;
            Check(Variants.ExpandText("$(l.race)") == null, "failed expansion reports nothing in " + culture);
            Utilities.Throw = false;
            Check(Localize.Strings.culture == culture, "display language restored after a failure in " + culture);
        }
        Localize.Strings.culture = Localize.Strings.Culture.NONE;
        if (args.Length > 1)
        {
            pack = VoicePack.Load(args[1], null);
            foreach (string c in new string[] { "54dcfec1303031bc0a006c6f", "5601e315626632941e0014eb" })
                foreach (int n in new int[] { 1, 2 })
                {
                    string key = c + "_" + n;
                    Check(!pack.TryGet(key, out clips), "no plain-key counter fallback in pack");
                    for (int count = 0; count <= (pack.HasUnreadMessageVariants(key) ? 8 : 48); count++)
                    {
                        Utilities.Value = count.ToString();
                        Check(Variants.TryGet(pack, key, out clips), "built count resolves " + key + " " + count);
                        string[] expected;
                        Check(pack.TryGet(key + "#" + (pack.HasUnreadMessageVariants(key) ? Variants.UnreadMessageVariant(Utilities.Value) : Utilities.Value), out expected)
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
class ConversationSpeaker { }
class ConversationManager : UnityEngine.Object { public object GetThisPlayer() { return new Player(); } }
static class Utilities
{
    public static string Value;
    public static bool Throw;
    static bool English { get { return Localize.Strings.culture <= Localize.Strings.Culture.EN_US; } }
    public static string Nickname;
    public static Dictionary<string, string> Probes = new Dictionary<string, string>();
    public static string TextExpansion(string text, Player listener, Player speaker, ConversationSpeaker overrideSpeaker, bool extra)
    {
        if (Throw) throw new Exception("expansion failed");
        if (text == "$(s.he)" && overrideSpeaker != null) return "she";
        string probe;
        if (Probes.TryGetValue(text, out probe)) return probe;
        if (text == "$(story.Global_Gobbet_Nickname)") return Nickname;
        if (text == "$(story.Global_HK_Hub_SafeBoatName)") return "Kraken";
        if (text == "$(l.name)") return "Custom Player";
        if (text == "$(scene.numUnreadMessages)") return Value;
        if (text == "$(l.race)") return English ? "elf" : "elfe";
        if (text == "$(l.he)") return English ? "she" : "elle";
        return text;
    }
}
namespace Localize
{
    public class Strings
    {
        public enum Culture { NONE, EN_US, ES, FR, DE, IT, RU, CN }
        public static Culture culture;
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
        public static Type TypeByName(string name) { return name == "Localize.Strings" ? typeof(Localize.Strings) : null; }
    }
}
namespace BepInEx.Logging
{
    public class ManualLogSource { public void LogInfo(object msg) { } public void LogWarning(object msg) { } }
}
namespace SRRVoices { static class Plugin { public static BepInEx.Logging.ManualLogSource Log; } }
