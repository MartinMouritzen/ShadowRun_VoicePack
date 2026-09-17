#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
STAGE=$(mktemp -d /mnt/c/temp/srr-unread-tests.XXXXXX)
trap 'rm -rf "$STAGE"' EXIT
cp UnreadMessageTests.cs ../SRRVoices/Variants.cs ../SRRVoices/VoicePack.cs "$STAGE/"
WIN_STAGE=$(wslpath -w "$STAGE")
PACK_WIN=""
if [ -n "${1:-}" ]; then PACK_WIN=$(wslpath -w "$1"); fi
cat > "$STAGE/test.bat" <<BAT
@echo off
cd /d $WIN_STAGE
C:\Windows\Microsoft.NET\Framework\v3.5\csc.exe /nologo /target:exe /platform:x86 /reference:System.Core.dll /out:UnreadMessageTests.exe UnreadMessageTests.cs Variants.cs VoicePack.cs
if errorlevel 1 exit /b 1
UnreadMessageTests.exe "$WIN_STAGE" "$PACK_WIN"
BAT
if [ -z "$PACK_WIN" ]; then sed -i 's/ ""$//' "$STAGE/test.bat"; fi
cmd.exe /c "$WIN_STAGE\\test.bat"
