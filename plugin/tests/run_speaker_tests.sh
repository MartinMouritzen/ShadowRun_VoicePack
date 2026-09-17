#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
STAGE=$(mktemp -d /mnt/c/temp/srr-speaker-tests.XXXXXX)
trap 'rm -rf "$STAGE"' EXIT
cp SpeakerRoutingTests.cs ../SRRVoices/SpeakerRouting.cs "$STAGE/"
WIN_STAGE=$(wslpath -w "$STAGE")
cat > "$STAGE/test.bat" <<BAT
@echo off
cd /d $WIN_STAGE
C:\Windows\Microsoft.NET\Framework\v3.5\csc.exe /nologo /target:exe /out:SpeakerTests.exe SpeakerRoutingTests.cs SpeakerRouting.cs
if errorlevel 1 exit /b 1
SpeakerTests.exe
BAT
cmd.exe /c "$WIN_STAGE\\test.bat"
