using System;
using System.IO;
using System.Collections.Generic;
using SRRVoices;

class OptionalNarratorTests
{
    static int checks;
    static string root, index;
    static readonly string[] baseRows = new string[] {
        "#variant\tstory_1\telf\t$(l.race)\telf",
        "story_1#elf\tclips/narrator.ogg\tclips/character.ogg\tclips/narrator2.ogg",
        "ordinary_1\tclips/character.ogg", "insp_abc\tclips/inspect.ogg",
        "tut_abc\tclips/tutorial.ogg", "bark_loading\tclips/loading.ogg",
        "bark_ending\tclips/ending1.ogg\tclips/ending2.ogg",
        "computer_1#unread0\tclips/zero.ogg"
    };

    static void Check(bool ok, string why)
    {
        checks++;
        if (!ok) throw new Exception(why);
    }

    static void Clips(VoicePack pack, string key, params string[] expected)
    {
        string[] actual;
        Check(pack.TryGet(key, out actual), "Missing runtime key " + key);
        Check(String.Join("|", actual) == String.Join("|", expected), "Wrong sequence for " + key);
    }

    static void WriteOverlay(params string[] rows)
    {
        File.WriteAllLines(index, rows);
        File.SetLastWriteTimeUtc(index, DateTime.UtcNow.AddSeconds(checks + 1));
    }

    static VoicePack Load()
    {
        VoicePack pack = VoicePack.Load(root, null);
        Check(pack != null && pack.LineCount == 7, "Optional data must preserve base key count");
        return pack;
    }

    static void Main(string[] args)
    {
        root = args[0];
        Directory.CreateDirectory(Path.Combine(root, "clips"));
        Directory.CreateDirectory(Path.Combine(root, "narrator/clips"));
        index = Path.Combine(root, "narrator/narrator.index");
        string baseIndex = Path.Combine(root, "voicepack.index");
        File.WriteAllLines(baseIndex, baseRows);
        File.WriteAllText(Path.Combine(root, "voicepack.gates"), "bark_loading\tintro_conversation\n");
        foreach (string name in new string[] { "new", "new2", "new3" })
            File.WriteAllText(Path.Combine(root, "narrator/clips/" + name + ".ogg"), "OggS fixture");
        File.WriteAllText(Path.Combine(root, "narrator/clips/empty.ogg"), "");
        File.WriteAllText(Path.Combine(root, "outside.ogg"), "OggS outside");

        VoicePack pack = Load();
        Check(!pack.IndexChanged(), "Absent overlay must not cause repeated reloads");
        Clips(pack, "story_1#elf", "clips/narrator.ogg", "clips/character.ogg", "clips/narrator2.ogg");
        WriteOverlay(
            "# Optional narrator fixture",
            "story_1#elf\t0\tclips/narrator.ogg\tnarrator/clips/new.ogg",
            "story_1#elf\t2\tclips/narrator2.ogg\tnarrator/clips/new2.ogg",
            "insp_abc\t0\tclips/inspect.ogg\tnarrator/clips/new.ogg",
            "bark_loading\t*\tclips/loading.ogg\tnarrator/clips/new.ogg\tnarrator/clips/new2.ogg",
            "bark_ending\t*\tclips/ending1.ogg|clips/ending2.ogg\tnarrator/clips/new3.ogg");
        Check(pack.IndexChanged(), "Installing optional index must trigger reload");
        pack = Load();
        Check(!pack.IndexChanged(), "Loaded overlay must not cause repeated reloads");
        Clips(pack, "story_1#elf", "narrator/clips/new.ogg", "clips/character.ogg", "narrator/clips/new2.ogg");
        Clips(pack, "insp_abc", "narrator/clips/new.ogg");
        Clips(pack, "bark_loading", "narrator/clips/new.ogg", "narrator/clips/new2.ogg");
        Clips(pack, "bark_ending", "narrator/clips/new3.ogg");
        Clips(pack, "ordinary_1", "clips/character.ogg");
        Clips(pack, "tut_abc", "clips/tutorial.ogg");
        List<string[]> routes;
        Check(pack.TryVariableRoutes("story_1", out routes) && routes.Count == 1
            && routes[0][2] == "elf", "Explicit variable routes survive overlay");
        Check(pack.HasUnreadMessageVariants("computer_1"), "Unread-message routes survive overlay");
        string[] clips;
        Check(!pack.TryGet("story_1", out clips), "Overlay must not invent a generic variant fallback");
        Check(pack.TryGetGate("bark_loading", out clips) && clips[0] == "intro_conversation",
            "Bark gates survive overlay");
        pack.TryGet("story_1#elf", out clips);
        pack.RecordPlayed(clips, 2);
        Check(File.ReadAllText(Path.Combine(root, "last-played.tsv")).EndsWith("\tstory_1#elf\t2"),
            "Replacement segments retain last-played identity");
        pack.TryGet("bark_loading", out clips);
        pack.RecordPlayed(clips, 1);
        Check(File.ReadAllText(Path.Combine(root, "last-played.tsv")).EndsWith("\tbark_loading\t1"),
            "Replacement whole sequences retain last-played identity");
        List<string> preload = pack.ClipsForKeys(new string[] { "story_1#elf", "bark_loading" });
        Check(preload.Count == 3 && preload.Contains("clips/character.ogg")
            && preload.Contains("narrator/clips/new.ogg"), "Preload uses replacements and unchanged characters");
        Check(String.Join("\n", File.ReadAllLines(baseIndex)) == String.Join("\n", baseRows),
            "Optional loading must never rewrite base index");

        WriteOverlay("insp_abc\t0\tclips/inspect.ogg\tnarrator/clips/new2.ogg");
        Check(pack.IndexChanged(), "Updated optional index must trigger reload");
        pack = Load();
        Clips(pack, "insp_abc", "narrator/clips/new2.ogg");
        File.Delete(index);
        Check(pack.IndexChanged(), "Removing optional index must trigger reload");
        pack = Load();
        Clips(pack, "insp_abc", "clips/inspect.ogg");
        Clips(pack, "bark_loading", "clips/loading.ogg");
        Check(!pack.IndexChanged(), "Removed optional index stays unloaded");

        foreach (string badRow in new string[] {
            "bad", "insp_abc\t-1\tclips/inspect.ogg\tnarrator/clips/new.ogg",
            "insp_abc\t1\tclips/inspect.ogg\tnarrator/clips/new.ogg",
            "insp_abc\t999999999999999\tclips/inspect.ogg\tnarrator/clips/new.ogg",
            "insp_abc\twrong\tclips/inspect.ogg\tnarrator/clips/new.ogg",
            "insp_abc\t0\tclips/stale.ogg\tnarrator/clips/new.ogg",
            "insp_abc\t0\tclips/inspect.ogg\tnarrator/clips/missing.ogg",
            "insp_abc\t0\tclips/inspect.ogg\tnarrator/clips/empty.ogg",
            "insp_abc\t0\tclips/inspect.ogg\tnarrator/clips/../../outside.ogg",
            "insp_abc\t0\tclips/inspect.ogg\tnarrator/clips/..\\..\\outside.ogg",
            "insp_abc\t0\tclips/inspect.ogg\tC:\\outside.ogg",
            "insp_abc\t0\tclips/inspect.ogg\t/outside.ogg",
            "insp_abc\t0\tclips/inspect.ogg\t//server/outside.ogg",
            "insp_abc\t0\tclips/inspect.ogg\tnarrator/clips/new.ogg:alternate.ogg",
            "insp_abc\t0\tclips/inspect.ogg\tnarrator/clips/.ogg",
            "insp_abc\t0\tclips/inspect.ogg\tnarrator/clips/new.ogg\textra",
            "insp_abc\t*\tclips/stale.ogg\tnarrator/clips/new.ogg",
            "insp_abc\t*\tclips/inspect.ogg\tnarrator/clips/new.ogg\tnarrator/clips/missing.ogg",
            "insp_abc\t*\tclips/inspect.ogg\tnarrator/clips/new.ogg\tnarrator/clips/../../outside.ogg",
            "insp_abc\t*\tclips/inspect.ogg",
            "missing_key\t0\tclips/inspect.ogg\tnarrator/clips/new.ogg"
        })
        {
            WriteOverlay(badRow);
            pack = Load();
            Clips(pack, "insp_abc", "clips/inspect.ogg");
            Check(!pack.TryGet("missing_key", out clips), "Malformed overlay must never add runtime keys");
        }
        WriteOverlay("bark_ending\t*\tclips/ending2.ogg|clips/ending1.ogg\tnarrator/clips/new.ogg");
        Clips(Load(), "bark_ending", "clips/ending1.ogg", "clips/ending2.ogg");

        foreach (bool reverse in new bool[] { false, true })
        {
            string one = "insp_abc\t0\tclips/inspect.ogg\tnarrator/clips/new.ogg";
            string two = "insp_abc\t0\tclips/inspect.ogg\tnarrator/clips/new2.ogg";
            WriteOverlay(reverse ? two : one, reverse ? one : two, one);
            Clips(Load(), "insp_abc", "clips/inspect.ogg");
            one = "insp_abc\t*\tclips/inspect.ogg\tnarrator/clips/new.ogg";
            two = "insp_abc\t*\tclips/inspect.ogg\tnarrator/clips/new2.ogg";
            WriteOverlay(reverse ? two : one, reverse ? one : two, one);
            Clips(Load(), "insp_abc", "clips/inspect.ogg");
            two = "insp_abc\t0\tclips/inspect.ogg\tnarrator/clips/new2.ogg";
            WriteOverlay(reverse ? two : one, reverse ? one : two);
            Clips(Load(), "insp_abc", "clips/inspect.ogg");
        }
        string duplicate = "insp_abc\t0\tclips/inspect.ogg\tnarrator/clips/new.ogg";
        WriteOverlay(duplicate, duplicate);
        Clips(Load(), "insp_abc", "narrator/clips/new.ogg");
        duplicate = "insp_abc\t*\tclips/inspect.ogg\tnarrator/clips/new.ogg\tnarrator/clips/new2.ogg";
        WriteOverlay(duplicate, duplicate);
        Clips(Load(), "insp_abc", "narrator/clips/new.ogg", "narrator/clips/new2.ogg");

        using (FileStream locked = new FileStream(index, FileMode.Open, FileAccess.ReadWrite, FileShare.None))
        {
            pack = Load();
            Clips(pack, "insp_abc", "clips/inspect.ogg");
        }
        Check(pack.IndexChanged(), "Transient installer locks must retry after they are released");
        Clips(Load(), "insp_abc", "narrator/clips/new.ogg", "narrator/clips/new2.ogg");

        WriteOverlay("insp_abc\t0\tclips/inspect.ogg\tnarrator/clips/new.ogg");
        pack = Load();
        File.SetLastWriteTimeUtc(index, File.GetLastWriteTimeUtc(index).AddSeconds(5));
        Check(pack.IndexChanged(), "Same-length update must be detected by timestamp");
        pack = Load();
        string[] changedRows = (string[])baseRows.Clone();
        changedRows[3] = "insp_abc\tclips/new-main-narrator.ogg";
        File.WriteAllLines(baseIndex, changedRows);
        Check(pack.IndexChanged(), "Main-pack update must trigger reload");
        Clips(Load(), "insp_abc", "clips/new-main-narrator.ogg");
        File.WriteAllText(Path.Combine(root, "clips/character.ogg"), "Original character audio");
        string digest;
        using (var sha = System.Security.Cryptography.SHA256.Create())
            digest = BitConverter.ToString(sha.ComputeHash(File.ReadAllBytes(baseIndex))).Replace("-", "").ToLowerInvariant();
        string addition = "story_1#human\t+\t" + digest + "\tnarrator/clips/new.ogg\tclips/character.ogg";
        WriteOverlay(addition);
        pack = VoicePack.Load(root, null);
        Check(pack.LineCount == 8, "Complete explicit variant can be added for the exact main pack");
        Clips(pack, "story_1#human", "narrator/clips/new.ogg", "clips/character.ogg");
        pack.TryGet("story_1#human", out clips);
        pack.RecordPlayed(clips, 0);
        Check(File.ReadAllText(Path.Combine(root, "last-played.tsv")).EndsWith("\tstory_1#human\t0"), "Added variant keeps playback identity");
        Check(!pack.TryGet("story_1", out clips), "Added variant must not invent a generic fallback");
        foreach (string bad in new string[] {
            addition.Replace(digest, "outdated"),
            addition.Replace("story_1#human", "ordinary_1"),
            addition.Replace("clips/character.ogg", "clips/unreferenced.ogg"),
            addition.Replace("clips/character.ogg", "clips/../outside.ogg"),
            addition.Replace("narrator/clips/new.ogg", "narrator/clips/empty.ogg")
        })
        {
            WriteOverlay(bad);
            pack = Load();
            Check(!pack.TryGet("story_1#human", out clips), "Invalid addition must not change coverage");
        }
        WriteOverlay(addition, addition.Replace("narrator/clips/new.ogg", "narrator/clips/new2.ogg"));
        Check(!Load().TryGet("story_1#human", out clips), "Conflicting additions must be rejected");
        WriteOverlay(addition);
        pack = VoicePack.Load(root, null);
        File.Delete(index);
        Check(pack.IndexChanged(), "Removing additions triggers reload");
        Check(!Load().TryGet("story_1#human", out clips), "Removing the add-on restores original coverage");

        // Speaker routes: "She nods" follows whoever is talking, not the player.
        List<string[]> routed;
        string route = "#variant\tstory_1\thuman\t$(s.he)\the";
        string onlyAdded = "#variant\tordinary_1\thuman\t$(s.he)\the";
        WriteOverlay(onlyAdded, addition.Replace("story_1#human", "ordinary_1#human"));
        pack = VoicePack.Load(root, null);
        Check(pack.TryVariableRoutes("ordinary_1", out routed) && routed.Count == 1 && routed[0][3] == "$(s.he)", "The add-on can supply a missing route");
        WriteOverlay(onlyAdded);
        Check(!Load().TryVariableRoutes("ordinary_1", out routed), "A route to a missing sequence would silence the line");
        WriteOverlay("#variant\tordinary_1\thuman");
        Check(!Load().TryVariableRoutes("ordinary_1", out routed), "Malformed route is ignored");
        WriteOverlay(route, addition);
        VoicePack.Load(root, null).TryVariableRoutes("story_1", out routed);
        Check(routed.Count == 1 && routed[0][3] == "$(l.race)", "A route declared by the main pack wins");
        File.Delete(index);
        Check(!Load().TryVariableRoutes("ordinary_1", out routed), "Removing the add-on removes its routes");
        Console.WriteLine("Passed " + checks + " optional narrator runtime checks.");
    }
}

namespace BepInEx.Logging
{
    public class ManualLogSource
    {
        public void LogInfo(object message) { }
        public void LogWarning(object message) { }
    }
}
