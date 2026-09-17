#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
STAGE=$(mktemp -d /mnt/c/temp/srr-cleanup-tests.XXXXXX)
trap 'rm -rf "$STAGE"' EXIT
cp CleanupPackTests.cs ../SRRVoices/VoicePack.cs "$STAGE/"
WIN_STAGE=$(wslpath -w "$STAGE")
PACK_WIN=$(wslpath -w "$1")
EXPECTED_WIN=$(wslpath -w "$2")
cat > "$STAGE/test.bat" <<BAT
@echo off
cd /d $WIN_STAGE
C:\Windows\Microsoft.NET\Framework\v3.5\csc.exe /nologo /target:exe /platform:x86 /reference:System.Core.dll /out:CleanupPackTests.exe CleanupPackTests.cs VoicePack.cs
if errorlevel 1 exit /b 1
CleanupPackTests.exe "$PACK_WIN" "$EXPECTED_WIN"
BAT
timeout 60s cmd.exe /c "$WIN_STAGE\\test.bat"
