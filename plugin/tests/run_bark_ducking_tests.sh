#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
STAGE=$(mktemp -d /mnt/c/temp/srr-ducking-tests.XXXXXX)
trap 'rm -rf "$STAGE"' EXIT
cp BarkDuckingTests.cs ../SRRVoices/BarkDucking.cs ../SRRVoices/VoicePack.cs "$STAGE/"
# Exercise the real player lifecycle and volume writes with a deterministic coroutine/audio host.
# The unrelated decoder, cache and time-stretcher are replaced with asynchronous fixtures.
python3 - "$STAGE" <<'PY'
from pathlib import Path
import sys
source = Path('../SRRVoices/VoicePlayer.cs').read_text()
source = source[:source.index('        // ---- pitch-preserving time-stretch')]
source += '''
        readonly List<AudioClip> deferredDestroy = new List<AudioClip>();
        void SweepDeferred() { }
        void TrimCache(string rel) { }
        void Pin(string rel) { }
        void Unpin(string rel) { }
        bool TryCached(string rel, out AudioClip clip) { clip = null; return false; }
        IEnumerator LoadClip(string rel, Action<AudioClip> done) {
            yield return null;
            done(rel == "missing" ? null : new AudioClip());
        }
        IEnumerator StretchAsync(string rel, AudioClip clip, int token, Action<AudioClip> done) {
            yield return null;
            done(clip);
        }
    }
}
'''
(Path(sys.argv[1]) / 'VoicePlayer.cs').write_text(source)
PY
WIN_STAGE=$(wslpath -w "$STAGE")
PACK_WIN=$(wslpath -w "$(realpath ../../voicepack/hk)")
cat > "$STAGE/test.bat" <<BAT
@echo off
cd /d $WIN_STAGE
C:\Windows\Microsoft.NET\Framework\v3.5\csc.exe /nologo /warn:0 /target:exe /platform:x86 /reference:System.Core.dll /out:BarkDuckingTests.exe BarkDuckingTests.cs BarkDucking.cs VoicePlayer.cs VoicePack.cs
if errorlevel 1 exit /b 1
BarkDuckingTests.exe "$PACK_WIN"
BAT
cmd.exe /c "$WIN_STAGE\\test.bat"
