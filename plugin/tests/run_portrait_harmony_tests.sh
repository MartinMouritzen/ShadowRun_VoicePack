#!/usr/bin/env bash
# Test the argument handoff using the actual installed HarmonyX, without Unity.
set -euo pipefail
cd "$(dirname "$0")"
CORE='/mnt/c/Program Files (x86)/Steam/steamapps/common/Shadowrun Hong Kong/BepInEx/core'
STAGE=$(mktemp -d /mnt/c/temp/srr-portrait-harmony.XXXXXX)
trap 'rm -rf "$STAGE"' EXIT
cp PortraitRoutingTests.cs ../SRRVoices/PortraitPatches.cs "$STAGE/"
# Negative control: this must fail the handoff assertion with the former prefix.
if [[ "${1:-}" == '--old-handoff' ]]; then
    sed -i 's/GetMethod("NodeHookPrefix")/GetMethod("NodeArgumentsPrefix")/' "$STAGE/PortraitRoutingTests.cs"
fi
cp "$CORE"/*.dll "$STAGE/"
WIN_STAGE=$(wslpath -w "$STAGE")
cat > "$STAGE/test.bat" <<BAT
@echo off
cd /d $WIN_STAGE
C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe /nologo /define:REAL_HARMONY /target:exe /platform:x86 /reference:System.Core.dll /reference:0Harmony.dll /out:PortraitTests.exe PortraitRoutingTests.cs PortraitPatches.cs
if errorlevel 1 exit /b 1
PortraitTests.exe
BAT
timeout 60s cmd.exe /c "$WIN_STAGE\\test.bat"
