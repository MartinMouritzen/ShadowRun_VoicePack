using System;
using System.IO;
using System.Security.Cryptography;
using SRRVoices;

class CleanupPackTests
{
    static void Main(string[] args)
    {
        VoicePack pack = VoicePack.Load(args[0], null);
        if (pack == null) throw new Exception("Fixture pack did not load");
        int checks = 0;
        foreach (string expected in File.ReadAllLines(args[1]))
        {
            string[] fields = expected.Split('\t');
            string[] clips;
            if (!pack.TryGet(fields[0], out clips)) throw new Exception("Runtime key missing: " + fields[0]);
            bool found = false;
            foreach (string clip in clips)
            {
                if (clip != fields[1]) continue;
                using (SHA256 sha = SHA256.Create())
                using (FileStream stream = File.OpenRead(Path.Combine(args[0], clip)))
                {
                    string hash = BitConverter.ToString(sha.ComputeHash(stream)).Replace("-", "").ToLowerInvariant();
                    if (hash != fields[2]) throw new Exception("Runtime audio differs from preview: " + fields[0]);
                }
                found = true;
            }
            if (!found) throw new Exception("Expected cleanup take not selected for " + fields[0]);
            checks++;
        }
        if (checks == 0) throw new Exception("No cleanup fixtures checked");
        Console.WriteLine("Passed " + checks + " cleanup runtime lookups; delivery hashes match previews.");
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
