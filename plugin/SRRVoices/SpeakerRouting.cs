namespace SRRVoices
{
    // Actor IDs distinguish different people whose display names are identical. Name-qualified
    // party speakers remain compatible with existing packs and characters spawned in many scenes.
    public static class SpeakerRouting
    {
        public delegate bool Lookup(string key, out string[] clips);

        public static bool TryQualified(string node, string actorId, string actorName,
                                        Lookup lookup, out string key, out string[] clips)
        {
            key = null; clips = null;
            if (!string.IsNullOrEmpty(actorId))
            {
                key = node + "@" + actorId;
                if (lookup(key, out clips)) return true;
            }
            if (!string.IsNullOrEmpty(actorName))
            {
                key = node + "@" + actorName;
                if (lookup(key, out clips)) return true;
            }
            key = null; clips = null;
            return false;
        }
    }
}
