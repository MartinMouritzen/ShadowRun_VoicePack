#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
STAGE=$(mktemp -d /mnt/c/temp/srr-loadscreen-tests.XXXXXX)
trap 'rm -rf "$STAGE"' EXIT
cp LoadScreenTests.cs ../SRRVoices/VoicePack.cs "$STAGE/"
# Compile the real inspect/load-screen hooks unchanged, without the unrelated floating-text hooks.
python3 - "$STAGE" <<'PY'
from pathlib import Path
import json, sys
stage = Path(sys.argv[1])
source = Path('../SRRVoices/InspectPatch.cs').read_text()
(stage / 'InspectPatch.cs').write_text(source[:source.index('    // The inline apartment inspects')] + '}\n')
barks = json.loads(Path('../../app/data/hk/barks.json').read_text())
(stage / 'sinless.txt').write_text(barks['bark_ed8d3a8df9d63e0e']['text'])
defaults = []
for key, entry in barks.items():
    if entry.get('kind') == 'loadscreen' and any('(initial value)' in src for src in entry.get('setIn', [])):
        (stage / (key + '.txt')).write_text(entry['text'])
        defaults.append(key)
(stage / 'defaults.txt').write_text('\n'.join(defaults))
PY
WIN_STAGE=$(wslpath -w "$STAGE")
PACK_WIN=$(wslpath -w "${1:-/mnt/c/Program Files (x86)/Steam/steamapps/common/Shadowrun Hong Kong/BepInEx/plugins/SRRVoices/voicepack}")
cat > "$STAGE/test.bat" <<BAT
@echo off
cd /d $WIN_STAGE
C:\Windows\Microsoft.NET\Framework\v3.5\csc.exe /nologo /target:exe /platform:x86 /reference:System.Core.dll /out:LoadScreenTests.exe LoadScreenTests.cs InspectPatch.cs VoicePack.cs
if errorlevel 1 exit /b 1
LoadScreenTests.exe "$PACK_WIN" sinless.txt defaults.txt
BAT
cmd.exe /c "$WIN_STAGE\\test.bat"
