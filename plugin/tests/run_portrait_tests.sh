#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
STAGE=$(mktemp -d /mnt/c/temp/srr-portrait-tests.XXXXXX)
trap 'rm -rf "$STAGE"' EXIT
cp PortraitRoutingTests.cs ../SRRVoices/PortraitPatches.cs "$STAGE/"
WIN_STAGE=$(wslpath -w "$STAGE")
cat > "$STAGE/test.bat" <<BAT
@echo off
cd /d $WIN_STAGE
C:\Windows\Microsoft.NET\Framework\v3.5\csc.exe /nologo /target:exe /platform:x86 /reference:System.Core.dll /out:PortraitTests.exe PortraitRoutingTests.cs PortraitPatches.cs
if errorlevel 1 exit /b 1
PortraitTests.exe
BAT
cmd.exe /c "$WIN_STAGE\\test.bat"
