using System;
using System.IO;
using System.Collections.Generic;
using SRRVoices;

class NarratorReleaseTests
{
    static void Main(string[] args)
    {
        string root = args[3];
        Directory.CreateDirectory(root);
        Directory.CreateDirectory(Path.Combine(root, "narrator/clips"));
        Directory.CreateDirectory(Path.Combine(root, "clips"));
        File.Copy(args[0], Path.Combine(root, "voicepack.index"), true);
        string overlay = Path.Combine(root, "narrator/narrator.index");
        File.Copy(args[1], overlay, true);
        // Audio bytes are separately decoded, peak-checked and SHA/CRC verified.
        // This isolated fixture tests production runtime routing and path validation.
        foreach (string row in File.ReadAllLines(overlay))
        {
            if (row.Length == 0 || row[0] == '#') continue;
            string[] parts = row.Split('\t');
            for (int i = 3; i < parts.Length; i++)
            {
                string clip = parts[i];
                if (!clip.StartsWith("narrator/clips/") && !clip.StartsWith("clips/")) throw new Exception("Unsafe fixture clip");
                File.WriteAllText(Path.Combine(root, clip), "Verified elsewhere");
            }
        }
        VoicePack pack = VoicePack.Load(root, null);
        int count = 0;
        foreach (string row in File.ReadAllLines(args[2]))
        {
            if (row.Length == 0 || row[0] == '#') continue;
            string[] parts = row.Split('\t'), actual;
            if (!pack.TryGet(parts[0], out actual)) throw new Exception("Missing runtime key " + parts[0]);
            string[] expected = new string[parts.Length - 1];
            Array.Copy(parts, 1, expected, 0, expected.Length);
            if (String.Join("|", actual) != String.Join("|", expected)) throw new Exception("Wrong runtime clips " + parts[0]);
            count++;
        }
        if (count != pack.LineCount) throw new Exception("Unexpected runtime keys");
        File.Delete(overlay);
        if (!pack.IndexChanged()) throw new Exception("Uninstall not detected");
        pack = VoicePack.Load(root, null);
        int restored = 0;
        foreach (string row in File.ReadAllLines(args[0]))
        {
            if (row.Length == 0 || row[0] == '#') continue;
            string[] parts = row.Split('\t'), actual;
            if (!pack.TryGet(parts[0], out actual)) throw new Exception("Default line lost");
            string[] expected = new string[parts.Length - 1];
            Array.Copy(parts, 1, expected, 0, expected.Length);
            if (String.Join("|", actual) != String.Join("|", expected)) throw new Exception("Default narration not restored");
            restored++;
        }
        if (restored != pack.LineCount) throw new Exception("Optional additions survived removal");
        Console.WriteLine("Validated " + count + " installed sequences; restored " + restored + " original sequences after removal.");
    }
}
namespace BepInEx.Logging
{
    public class ManualLogSource
    {
        public void LogInfo(object message) { }
        public void LogWarning(object message) { Console.WriteLine(message); }
    }
}
