using System;
using System.Reflection;
using System.Collections.Generic;
using System.Globalization;
using HarmonyLib;

namespace SRRVoices
{
    // Template-variable variants.
    //
    // Shadowrun authors a line once and displays it several ways: "Greetings, young $(l.race)."
    // becomes human/elf/dwarf/ork/troll, "$(l.he)" becomes he or she. The pack ships a clip per
    // value under "<key>#<variantId>"; this class works out which id THIS playthrough is, so the
    // right one plays.
    //
    // The values are not guessed from the player object. The game already owns a substitution
    // routine, and asking it to expand "$(l.race)" returns the word the English on-screen text
    // uses, so the audio follows the same player values as what is written. If that method cannot be found the resolver reports
    // "no variant"; variable-bearing nodes then stay silent rather than playing mismatched words.
    //
    // WHICH routine matters, and so does what it is handed. This bound to the private
    // ParseTextExpansion(text, startIndex, listener, speaker, type, storyVars) and filled every
    // parameter after the text with a default — null for the two Players. But "l." in $(l.race)
    // MEANS the listener, and the engine's first act is `player = listener`, so a null listener
    // expands nothing: every probe came back unchanged, Current() was null, and the pack used
    // generic clips for the entire playthrough. The variant clips were built, shipped, and never
    // once played. So bind to the PUBLIC entry point the game itself calls,
    // Utilities.TextExpansion(text, listener, speaker[, storyVars]), and hand it a real listener.
    public static class Variants
    {
        static MethodInfo _expand;
        static bool _looked;
        static string _cached;          // "<gender>.<race>", e.g. "m.elf"
        static int _cachedFrame = -1;
        static string _announced = "";
        static FieldInfo _culture;
        static bool _cultureLooked;

        static MethodInfo Expander()
        {
            if (_looked) return _expand;
            _looked = true;
            foreach (Type t in AccessTools.AllTypes())
            {
                MethodInfo m;
                try
                {
                    m = t.GetMethod("TextExpansion",
                        BindingFlags.Public | BindingFlags.NonPublic |
                        BindingFlags.Static | BindingFlags.Instance);
                }
                catch { continue; }
                if (m == null) continue;
                ParameterInfo[] ps = m.GetParameters();
                // (string text, Player listener, Player speaker, ...) — the two Players are the
                // whole point, so a candidate without them is not the method we want.
                if (m.ReturnType == typeof(string) && ps.Length >= 3
                    && ps[0].ParameterType == typeof(string)
                    && !ps[1].ParameterType.IsValueType
                    && ps[1].ParameterType == ps[2].ParameterType)
                {
                    _expand = m;
                    if (Plugin.Log != null)
                        Plugin.Log.LogInfo("variants: using " + t.FullName + ".TextExpansion");
                    break;
                }
            }
            if (_expand == null && Plugin.Log != null)
                Plugin.Log.LogWarning("variants: TextExpansion not found — variable-bearing lines cannot play");
            return _expand;
        }

        /// The player $(l....) refers to: whoever is being spoken TO.
        static object Listener()
        {
            // During a conversation, the manager's own listener — the exact player the words on
            // screen were expanded with, so the clip cannot disagree with the text.
            try
            {
                ConversationManager cm =
                    UnityEngine.Object.FindObjectOfType(typeof(ConversationManager)) as ConversationManager;
                if (cm != null)
                {
                    object p = cm.GetThisPlayer();
                    if (p != null) return p;
                }
            }
            catch { }
            // Outside a conversation (inspects, barks, load screens) there is no listener, but
            // $(l.race) still means the player character. TurnDirector owns it; PlayerZero is the
            // PC, FocusedPlayer is whoever is selected, which in combat can be a crew member.
            try
            {
                Type td = AccessTools.TypeByName("TurnDirector");
                if (td != null)
                {
                    object inst = UnityEngine.Object.FindObjectOfType(td);
                    if (inst != null)
                    {
                        PropertyInfo pz = td.GetProperty("PlayerZero") ?? td.GetProperty("FocusedPlayer");
                        if (pz != null)
                        {
                            object p = pz.GetValue(inst, null);
                            if (p != null) return p;
                        }
                    }
                }
            }
            catch { }
            return null;
        }

        // The game's display language (Localize.Strings.culture), or null if this build has none.
        static FieldInfo CultureField()
        {
            if (_cultureLooked) return _culture;
            _cultureLooked = true;
            Type t = AccessTools.TypeByName("Localize.Strings");
            FieldInfo f = t != null ? t.GetField("culture", BindingFlags.Public | BindingFlags.Static) : null;
            if (f != null && f.FieldType.IsEnum) _culture = f;
            return _culture;
        }

        static object Invoke(MethodInfo m, string text, object listener, object speaker, object overrideSpeaker)
        {
            ParameterInfo[] ps = m.GetParameters();
            object[] args = new object[ps.Length];
            args[0] = text;
            args[1] = listener;
            args[2] = speaker;       // The actual conversation actor, never the listener.
            for (int i = 3; i < ps.Length; i++)
                args[i] = ps[i].Name == "overrideSpeaker" && overrideSpeaker != null
                    && ps[i].ParameterType.IsInstanceOfType(overrideSpeaker) ? overrideSpeaker
                    : ps[i].ParameterType.IsValueType ? Activator.CreateInstance(ps[i].ParameterType) : null;
            object inst = null;
            if (!m.IsStatic)
            {
                // An instance method needs the live manager; the scene owns exactly one.
                inst = UnityEngine.Object.FindObjectOfType(m.DeclaringType);
                if (inst == null) return null;
            }
            // The game passes the words it substitutes through its translation table: in French
            // $(l.he) is "il" and $(l.race) is "elfe". Every recording is English, so expand with
            // translation off (Culture.NONE = 0) and put the display language straight back.
            // Without this no variant ever resolved for anyone playing in another language.
            FieldInfo culture = CultureField();
            if (culture == null) return m.Invoke(inst, args);
            object displayed = culture.GetValue(null);
            try
            {
                culture.SetValue(null, Enum.ToObject(culture.FieldType, 0));
                return m.Invoke(inst, args);
            }
            finally { culture.SetValue(null, displayed); }
        }

        static string Expand(string probe)
        {
            MethodInfo m = Expander();
            if (m == null) return null;
            try
            {
                object listener = Listener();
                if (listener == null) return null;      // nothing to expand against
                string s = Invoke(m, probe, listener, null, null) as string;
                if (string.IsNullOrEmpty(s) || s == probe) return null;
                return s.Trim().ToLowerInvariant();
            }
            catch { return null; }
        }

        /// The game's own substitution applied to arbitrary text, or null when unavailable.
        /// Used by the text-hashed surfaces, which key their variants by the hash of the sentence
        /// as displayed rather than by a variant id.
        public static string ExpandText(string raw)
        {
            return ExpandText(raw, null, null);
        }

        static string ExpandText(string raw, object speaker, object overrideSpeaker)
        {
            if (raw != null && raw.IndexOf("$(s.", StringComparison.OrdinalIgnoreCase) >= 0
                && speaker == null && overrideSpeaker == null)
                return null;
            MethodInfo m = Expander();
            if (m == null || string.IsNullOrEmpty(raw)) return null;
            try
            {
                return Invoke(m, raw, Listener(), speaker, overrideSpeaker) as string;
            }
            catch { return null; }
        }

        /// "<gender>.<race>" for this playthrough, or null when it cannot be determined.
        /// Recomputed at most once per frame: a metatype cannot change mid-conversation, but the
        /// player can start a new game without the plugin reloading.
        public static string Current()
        {
            int frame = UnityEngine.Time.frameCount;
            if (frame == _cachedFrame) return _cached;
            _cachedFrame = frame;

            string race = Expand("$(l.race)");
            string he = Expand("$(l.he)");
            string g = he == null ? null : (he == "she" ? "f" : (he == "he" ? "m" : null));
            if (race != null && race.Length > 0 && !IsMetatype(race)) race = null;
            if (g == null && race == null) _cached = null;
            else if (g == null) _cached = race;
            else if (race == null) _cached = g;
            else _cached = g + "." + race;
            // Log the first resolution (and any later change) once. Whether the game's expander is
            // reachable from outside a conversation is the one thing that cannot be checked short
            // of running it, so say plainly which variant is in force.
            if (_cached != _announced)
            {
                _announced = _cached;
                if (Plugin.Log != null)
                    Plugin.Log.LogInfo("variants: this playthrough is '" +
                        (_cached ?? "(unresolved - variable lines disabled)") + "'");
            }
            return _cached;
        }

        static bool IsMetatype(string s)
        {
            return s == "human" || s == "elf" || s == "dwarf" || s == "ork" || s == "troll";
        }

        // The counter can change while the computer conversation stays open. Resolve it on
        // every lookup with the same scene-variable expansion used by the displayed text.
        // Unknown or negative values cannot select the 7+ recording or an old plain-key take.
        public static string UnreadMessageVariant(string expanded)
        {
            int count;
            if (!int.TryParse(expanded, NumberStyles.Integer, CultureInfo.InvariantCulture, out count)
                || count < 0) return null;
            return count <= 6 ? "unread" + count.ToString(CultureInfo.InvariantCulture) : "unreadmany";
        }

        /// The pack lookup for a dialogue key, preferring the most specific variant that exists.
        /// Order matters: a line that varies on both axes ships "m.elf", one that varies on race
        /// alone ships "elf", gender alone ships "m". Variable-bearing nodes do not ship a plain
        /// key; the final lookup serves ordinary non-variable lines only.
        public static bool TryGet(VoicePack pack, string key, out string[] clips)
        {
            return TryGet(pack, key, null, out clips);
        }

        public static bool TryGet(VoicePack pack, string key, object speaker, out string[] clips)
        {
            return TryGet(pack, key, speaker, null, out clips);
        }

        public static bool TryGet(VoicePack pack, string key, object speaker, object overrideSpeaker, out string[] clips)
        {
            clips = null;
            if (pack == null || key == null) return false;
            List<string[]> routes;
            if (pack.TryVariableRoutes(key, out routes))
            {
                // Re-evaluate story/scene values at every line. They can change during
                // a conversation. Missing values never fall through to a generic take.
                var values = new Dictionary<string, string>();
                foreach (string[] route in routes)
                {
                    bool matches = true;
                    for (int i = 3; i < route.Length; i += 2)
                    {
                        string actual;
                        if (!values.TryGetValue(route[i], out actual))
                        {
                            actual = ExpandText(route[i], speaker, overrideSpeaker);
                            values[route[i]] = actual;
                        }
                        string expected = route[i + 1];
                        bool equal = actual != null && string.Equals(actual.Trim(), expected,
                            StringComparison.OrdinalIgnoreCase);
                        // The player's chosen free-text nickname keeps the authorized
                        // Seattle spoken substitute. Fixed boss/killer values stay exact.
                        if (!equal && route[i].ToLowerInvariant() == "$(story.global_gobbet_nickname)"
                            && expected == "Seattle")
                        {
                            string playerName = ExpandText("$(l.name)");
                            equal = !string.IsNullOrEmpty(actual) && playerName != "$(l.name)"
                                && string.Equals(actual, playerName, StringComparison.OrdinalIgnoreCase);
                        }
                        if (!equal) { matches = false; break; }
                    }
                    if (matches) return pack.TryGet(key + "#" + route[2], out clips);
                }
                return false;
            }
            if (pack.HasUnreadMessageVariants(key))
            {
                string countVariant = UnreadMessageVariant(ExpandText("$(scene.numUnreadMessages)"));
                bool found = countVariant != null && pack.TryGet(key + "#" + countVariant, out clips);
                if (Plugin.Log != null)
                    Plugin.Log.LogInfo("variants: " + key + "#" + (countVariant ?? "unresolved")
                        + (found ? "" : " (no audio)"));
                return found;
            }
            string v = Current();
            if (v != null)
            {
                if (pack.TryGet(key + "#" + v, out clips)) return true;
                int dot = v.IndexOf('.');
                if (dot > 0)
                {
                    if (pack.TryGet(key + "#" + v.Substring(dot + 1), out clips)) return true;   // race
                    if (pack.TryGet(key + "#" + v.Substring(0, dot), out clips)) return true;    // gender
                }
            }
            return pack.TryGet(key, out clips);
        }
    }
}
