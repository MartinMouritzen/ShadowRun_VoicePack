using System;

namespace SRRVoices
{
    // Main sequences own priority across loading and segment gaps. An old coroutine finishing
    // after its replacement must not release the replacement's ducking.
    internal sealed class BarkDucking
    {
        internal const float DefaultLevel = 0.25f;
        internal const float AttackSeconds = 0.12f;
        internal const float ReleaseSeconds = 0.35f;
        int owner = -1;
        internal bool Active { get { return owner != -1; } }
        internal void Begin(int token) { owner = token; }
        internal void End(int token) { if (owner == token) owner = -1; }
        internal void Stop() { owner = -1; }

        internal static float Clamp(float value)
        {
            return float.IsNaN(value) ? DefaultLevel : Math.Max(0f, Math.Min(1f, value));
        }

        internal float Advance(float gain, float elapsed, float level)
        {
            level = Clamp(level);
            float target = Active ? level : 1f;
            float seconds = target < gain ? AttackSeconds : ReleaseSeconds;
            float range = level < 1f ? 1f - level : 1f;
            float step = Math.Max(0f, elapsed) * Math.Max(range, Math.Abs(target - gain)) / seconds;
            return target < gain ? Math.Max(target, gain - step) : Math.Min(target, gain + step);
        }

        // A newly started bark has no full-volume tail to fade: avoid a loud first frame.
        internal float StartingGain(float level) { return Active ? Clamp(level) : 1f; }
    }
}
