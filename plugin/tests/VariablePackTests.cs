using System;
using System.IO;
using SRRVoices;

class VariablePackTests
{
    static void Main(string[] args)
    {
        VoicePack pack = VoicePack.Load(args[0], null);
        int checkedRoutes = 0, recorded = 0;
        foreach (string row in File.ReadAllLines(Path.Combine(args[0], "voicepack.index")))
        {
            if (!row.StartsWith("#variant\t")) continue;
            string[] parts = row.Split('\t');
            Utilities.Probes.Clear();
            for (int i = 3; i < parts.Length; i += 2) Utilities.Probes[parts[i]] = parts[i + 1];
            string[] expected, actual;
            bool exists = pack.TryGet(parts[1] + "#" + parts[2], out expected);
            bool resolved = Variants.TryGet(pack, parts[1], new Player(), out actual);
            if (exists != resolved || (exists && string.Join("|", expected) != string.Join("|", actual)))
                throw new Exception("Runtime route disagrees: " + parts[1] + "#" + parts[2]);
            if (exists)
            {
                recorded++;
                foreach (string clip in actual)
                    if (!File.Exists(Path.Combine(args[0], clip))) throw new Exception("Missing clip " + clip);
            }
            if (pack.TryGet(parts[1], out actual)) throw new Exception("Generic fallback leaked: " + parts[1]);
            checkedRoutes++;
        }
        if (checkedRoutes == 0 || recorded == 0) throw new Exception("Empty fixture cannot validate routes");
        Console.WriteLine("Passed " + checkedRoutes + " runtime routes; " + recorded + " recorded sequences.");
    }
}
