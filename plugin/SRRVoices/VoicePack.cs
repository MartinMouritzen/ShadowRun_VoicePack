using System;
using System.Collections.Generic;
using System.IO;
using BepInEx.Logging;

namespace SRRVoices
{
    // Loads voicepack.index (TSV: "<convoId>_<nodeIndex>\t<clip1>\t<clip2>...").
    // TSV is used instead of JSON because .NET 3.5 / Unity 4 has no reliable built-in JSON parser.
    public class VoicePack
    {
        readonly Dictionary<string, string[]> lines = new Dictionary<string, string[]>();
        readonly Dictionary<string, List<string[]>> variableRoutes = new Dictionary<string, List<string[]>>();
        readonly HashSet<string> unreadMessageKeys = new HashSet<string>();
        // bark key -> the conversation id(s) that bark is allowed to follow. See voicepack.gates.
        readonly Dictionary<string, string[]> gates = new Dictionary<string, string[]>();
        readonly Dictionary<string[], string> playbackKeys = new Dictionary<string[], string>();
        public string Root;    // absolute dir containing voicepack.index and clips/
        // What the index looked like when this was loaded, so a later sync can be spotted.
        long stampTicks, stampLen;
        bool narratorIndexPresent;
        long narratorStampTicks, narratorStampLen;

        public int LineCount { get { return lines.Count; } }

        public int GateCount { get { return gates.Count; } }

        // Array identity keeps duplicate recordings tied to the node that requested them.
        // Write only after AudioSource confirms playback, never from preload or lookup.
        public void RecordPlayed(string[] clips, int segment)
        {
            string key;
            if (!playbackKeys.TryGetValue(clips, out key)) return;
            try
            {
                string path = Path.Combine(Root, "last-played.tsv");
                string temporary = path + ".tmp";
                File.WriteAllText(temporary, DateTime.UtcNow.Ticks.ToString() + "\t" + key + "\t" + segment.ToString());
                if (File.Exists(path)) File.Replace(temporary, path, null);
                else File.Move(temporary, path);
            }
            catch (Exception) { } // Lab availability must never interrupt the game.
        }

        public bool TryGet(string key, out string[] clips)
        {
            return lines.TryGetValue(key, out clips);
        }

        public bool HasUnreadMessageVariants(string key)
        {
            return unreadMessageKeys.Contains(key);
        }

        public bool TryVariableRoutes(string key, out List<string[]> routes)
        {
            return variableRoutes.TryGetValue(key, out routes);
        }

        // Is this bark only meant to be heard after a particular conversation? Most are not, and
        // this returns false for them.
        public bool TryGetGate(string key, out string[] convoIds)
        {
            return gates.TryGetValue(key, out convoIds);
        }

        public static VoicePack Load(string vpDir, ManualLogSource log)
        {
            string idx = Path.Combine(vpDir, "voicepack.index");
            if (!File.Exists(idx))
            {
                if (log != null) log.LogWarning("voicepack.index not found at " + idx);
                return null;
            }
            var vp = new VoicePack();
            vp.Root = vpDir;
            var fi = new FileInfo(idx);
            vp.stampTicks = fi.LastWriteTimeUtc.Ticks;
            vp.stampLen = fi.Length;
            int bad = 0;
            foreach (string raw in File.ReadAllLines(idx))
            {
                string line = raw;
                if (line.StartsWith("#variant\t", StringComparison.Ordinal))
                {
                    string[] route = line.Split('\t');
                    if (route.Length < 5 || route.Length % 2 != 1) { bad++; continue; }
                    List<string[]> entries;
                    if (!vp.variableRoutes.TryGetValue(route[1], out entries))
                        vp.variableRoutes[route[1]] = entries = new List<string[]>();
                    entries.Add(route);
                    continue;
                }
                if (line.Length == 0 || line[0] == '#') continue;
                string[] parts = line.Split('\t');
                if (parts.Length < 2) { bad++; continue; }
                string key = parts[0];
                var clips = new string[parts.Length - 1];
                Array.Copy(parts, 1, clips, 0, clips.Length);
                vp.lines[key] = clips;
                vp.playbackKeys[clips] = key;
                int variant = key.LastIndexOf("#unread", StringComparison.Ordinal);
                if (variant >= 0)
                {
                    string suffix = key.Substring(variant + 7);
                    if (suffix == "many" || (suffix.Length == 1 && suffix[0] >= '0' && suffix[0] <= '6'))
                        vp.unreadMessageKeys.Add(key.Substring(0, variant));
                }
            }
            if (bad > 0 && log != null) log.LogWarning("voicepack: skipped " + bad + " malformed rows");

            // voicepack.gates (optional): barkKey<TAB>convoId<TAB>convoId...
            //
            // A few vanilla triggers redraw their floating text after EVERY conversation that ends
            // on the map: the engine's "On Conversation Complete" event carries no conversation
            // parameter, so it fires for all of them, and the trigger's own conditions are the only
            // filter. Where those conditions stay true for the rest of an act, the same bubble is
            // drawn again and again. Nobody ever noticed in vanilla, because the bubble is anchored
            // to an actor who is normally off-camera once the conversation UI closes, so it drew
            // off-screen and expired unread. Voiced, it is a line the player hears repeatedly with
            // no bark on screen and no context — which is a regression this mod introduced, not
            // behaviour worth preserving. A gate names the conversation the bark is meant to
            // follow; Patch_FloatingText stays silent for the other firings.
            //
            // Missing file = no gates, which is exactly right for a pack built before this existed.
            string gf = Path.Combine(vpDir, "voicepack.gates");
            if (File.Exists(gf))
            {
                try
                {
                    foreach (string raw in File.ReadAllLines(gf))
                    {
                        if (raw.Length == 0 || raw[0] == '#') continue;
                        string[] parts = raw.Split('\t');
                        if (parts.Length < 2) continue;
                        var ids = new string[parts.Length - 1];
                        Array.Copy(parts, 1, ids, 0, ids.Length);
                        vp.gates[parts[0]] = ids;
                    }
                }
                catch (Exception e)
                {
                    // A broken gate file must not cost the whole pack: worst case we are back to
                    // the un-gated behaviour, which is what shipped before.
                    if (log != null) log.LogWarning("voicepack.gates unreadable: " + e.Message);
                }
            }
            vp.LoadNarratorOverlay(log);
            return vp;
        }

        string NarratorIndexPath()
        {
            return Path.Combine(Path.Combine(Root, "narrator"), "narrator.index");
        }

        // The add-on only supplies replacement narration clips. Every row names the original
        // base clip as well as its node and segment, so an older add-on cannot replace a newly
        // attributed character line after the main pack changes. Nothing modifies the base files.
        void LoadNarratorOverlay(ManualLogSource log)
        {
            try
            {
                string index = NarratorIndexPath();
                var fi = new FileInfo(index);
                narratorIndexPresent = fi.Exists;
                if (!narratorIndexPresent) return;
                narratorStampTicks = fi.LastWriteTimeUtc.Ticks;
                narratorStampLen = fi.Length;

                var replacements = new Dictionary<string, Dictionary<int, string>>();
                var wholeLines = new Dictionary<string, string[]>();
                var additions = new Dictionary<string, string[]>();
                var routes = new Dictionary<string, List<string[]>>();
                var conflicts = new HashSet<string>();
                var conflictedNodes = new HashSet<string>();
                string baseDigest = null;
                var baseClips = new HashSet<string>();
                foreach (string[] sequence in lines.Values)
                    foreach (string clip in sequence) baseClips.Add(clip);
                int skipped = 0;
                // Read and validate all rows before changing any sequence. An unreadable optional
                // index must leave the entire normal pack usable.
                foreach (string raw in File.ReadAllLines(index))
                {
                    if (raw.StartsWith("#variant\t", StringComparison.Ordinal))
                    {
                        string[] route = raw.Split('\t');
                        if (route.Length < 5 || route.Length % 2 != 1) { skipped++; continue; }
                        List<string[]> entries;
                        if (!routes.TryGetValue(route[1], out entries))
                            routes[route[1]] = entries = new List<string[]>();
                        entries.Add(route);
                        continue;
                    }
                    if (raw.Length == 0 || raw[0] == '#') continue;
                    string[] parts = raw.Split('\t');
                    int segment;
                    string[] clips;
                    // New explicit variants can reuse the unchanged character clips of the
                    // released pack. Additions require its exact index, never overwrite a key,
                    // and disappear together with the optional narrator folder.
                    if (parts.Length >= 4 && parts[1] == "+")
                    {
                        if (baseDigest == null)
                        {
                            using (var sha = System.Security.Cryptography.SHA256.Create())
                            using (var stream = File.OpenRead(Path.Combine(Root, "voicepack.index")))
                                baseDigest = BitConverter.ToString(sha.ComputeHash(stream)).Replace("-", "").ToLowerInvariant();
                        }
                        bool valid = parts[0].Length > 0 && !lines.ContainsKey(parts[0]) && parts[2] == baseDigest;
                        var added = new string[parts.Length - 3];
                        Array.Copy(parts, 3, added, 0, added.Length);
                        foreach (string clip in added)
                        {
                            bool original = ClipPathIn(clip, "clips/") && baseClips.Contains(clip);
                            var file = original ? new FileInfo(Path.Combine(Root, clip)) : null;
                            valid &= original ? file.Exists && file.Length > 0 : ReplacementExists(clip);
                        }
                        if (!valid) { skipped++; continue; }
                        string[] previousAddition;
                        if (additions.TryGetValue(parts[0], out previousAddition)
                            && String.Join("|", previousAddition) != String.Join("|", added))
                            conflictedNodes.Add(parts[0]);
                        else additions[parts[0]] = added;
                        continue;
                    }
                    if (parts.Length < 4 || !lines.TryGetValue(parts[0], out clips))
                    {
                        skipped++;
                        continue;
                    }
                    if (parts[1] == "*")
                    {
                        bool valid = String.Join("|", clips) == parts[2];
                        foreach (string clip in clips) valid &= ClipPathIn(clip, "clips/");
                        var replacement = new string[parts.Length - 3];
                        Array.Copy(parts, 3, replacement, 0, replacement.Length);
                        foreach (string clip in replacement) valid &= ReplacementExists(clip);
                        if (!valid) { skipped++; continue; }
                        string[] previousLine;
                        if (wholeLines.TryGetValue(parts[0], out previousLine)
                            && String.Join("|", previousLine) != String.Join("|", replacement))
                        {
                            conflictedNodes.Add(parts[0]);
                            skipped++;
                        }
                        else wholeLines[parts[0]] = replacement;
                        continue;
                    }
                    if (parts.Length != 4 || !int.TryParse(parts[1], out segment)
                        || segment < 0
                        || segment >= clips.Length || clips[segment] != parts[2]
                        || !ClipPathIn(parts[2], "clips/")
                        || !ReplacementExists(parts[3]))
                    {
                        skipped++;
                        continue;
                    }
                    Dictionary<int, string> segments;
                    if (!replacements.TryGetValue(parts[0], out segments))
                        replacements[parts[0]] = segments = new Dictionary<int, string>();
                    string previous;
                    string slot = parts[0] + "\t" + segment;
                    if (conflicts.Contains(slot)) { skipped++; continue; }
                    if (segments.TryGetValue(segment, out previous) && previous != parts[3])
                    {
                        // Conflicting duplicates keep the original, regardless of row ordering.
                        segments.Remove(segment);
                        conflicts.Add(slot);
                        skipped++;
                        continue;
                    }
                    segments[segment] = parts[3];
                }
                int applied = 0;
                foreach (KeyValuePair<string, Dictionary<int, string>> node in replacements)
                {
                    if (wholeLines.ContainsKey(node.Key))
                    {
                        conflictedNodes.Add(node.Key);
                        skipped++;
                    }
                    if (conflictedNodes.Contains(node.Key)) continue;
                    foreach (KeyValuePair<int, string> segment in node.Value)
                    {
                        // Keep array identity for RecordPlayed and normal runtime variant lookup.
                        lines[node.Key][segment.Key] = segment.Value;
                        applied++;
                    }
                }
                foreach (KeyValuePair<string, string[]> node in wholeLines)
                {
                    if (conflictedNodes.Contains(node.Key)) continue;
                    playbackKeys.Remove(lines[node.Key]);
                    lines[node.Key] = node.Value;
                    playbackKeys[node.Value] = node.Key;
                    applied += node.Value.Length;
                }
                foreach (KeyValuePair<string, string[]> node in additions)
                {
                    if (conflictedNodes.Contains(node.Key)) continue;
                    lines[node.Key] = node.Value;
                    playbackKeys[node.Value] = node.Key;
                    applied += node.Value.Length;
                }
                // A main pack published before routes existed picks "She nods" by the player's
                // gender even when the words describe the speaker. The add-on can supply the
                // missing route, but never override one the main pack declares, and never point
                // a line at a sequence that does not exist: a routed line has no plain fallback.
                foreach (KeyValuePair<string, List<string[]>> node in routes)
                {
                    if (variableRoutes.ContainsKey(node.Key)) continue;
                    bool complete = true;
                    foreach (string[] route in node.Value) complete &= lines.ContainsKey(node.Key + "#" + route[2]);
                    if (complete) variableRoutes[node.Key] = node.Value;
                    else skipped++;
                }
                if (log != null)
                {
                    if (applied > 0) log.LogInfo("Optional narrator: " + applied + " replacement segment(s)");
                    if (skipped > 0) log.LogWarning("Optional narrator: skipped " + skipped + " invalid or outdated row(s)");
                }
            }
            catch (Exception e)
            {
                // A transient installer lock should retry on the next normal index poll.
                narratorStampTicks = narratorStampLen = -1;
                if (log != null) log.LogWarning("Optional narrator unavailable: " + e.Message);
            }
        }

        bool ReplacementExists(string path)
        {
            if (!ClipPathIn(path, "narrator/clips/")) return false;
            var audio = new FileInfo(Path.Combine(Root, path));
            return audio.Exists && audio.Length > 0;
        }

        static bool ClipPathIn(string path, string prefix)
        {
            if (String.IsNullOrEmpty(path) || Path.IsPathRooted(path)
                || !path.StartsWith(prefix, StringComparison.Ordinal)
                || !path.EndsWith(".ogg", StringComparison.OrdinalIgnoreCase)) return false;
            string filename = path.Substring(prefix.Length);
            return filename.Length > 4 && filename.IndexOf('/') < 0 && filename.IndexOf('\\') < 0
                && filename.IndexOfAny(Path.GetInvalidFileNameChars()) < 0;
        }

        // Has the manifest been rewritten since this pack was read?
        //
        // The lab syncs itself now, so the file under a live game changes while you play. Before
        // this, the session kept whatever manifest it read at startup: every line voiced since
        // launch logged "no VO" and the mod looked broken, when in fact the clip was sitting on
        // disk two directories away. Only the two indexes are stat'ed. The optional narrator can
        // be installed, updated or removed without rewriting the base pack. Its installer copies
        // clips first and the index last; both packs use immutable clip names.
        public bool IndexChanged()
        {
            try
            {
                var fi = new FileInfo(Path.Combine(Root, "voicepack.index"));
                if (!fi.Exists) return false;
                if (fi.LastWriteTimeUtc.Ticks != stampTicks || fi.Length != stampLen) return true;
                var narrator = new FileInfo(NarratorIndexPath());
                if (narrator.Exists != narratorIndexPresent) return true;
                return narrator.Exists && (narrator.LastWriteTimeUtc.Ticks != narratorStampTicks
                    || narrator.Length != narratorStampLen);
            }
            catch (Exception) { return false; }
        }

        // All unique clip paths referenced by the given node keys (for preloading a conversation).
        public List<string> ClipsForKeys(IEnumerable<string> keys)
        {
            var seen = new HashSet<string>();
            var outp = new List<string>();
            foreach (string k in keys)
            {
                string[] clips;
                if (lines.TryGetValue(k, out clips))
                    foreach (string c in clips)
                        if (seen.Add(c)) outp.Add(c);
            }
            return outp;
        }
    }
}
