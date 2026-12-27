#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p /mnt/c/temp
STAGE=$(mktemp -d /mnt/c/temp/srr-optional-narrator-tests.XXXXXX)
trap 'rm -rf "$STAGE"' EXIT
cp OptionalNarratorTests.cs ../SRRVoices/VoicePack.cs "$STAGE/"
WIN_STAGE=$(wslpath -w "$STAGE")
cat > "$STAGE/test.bat" <<BAT
@echo off
cd /d "$WIN_STAGE"
C:\Windows\Microsoft.NET\Framework\v3.5\csc.exe /nologo /target:exe /platform:x86 /reference:System.Core.dll /out:OptionalNarratorTests.exe OptionalNarratorTests.cs VoicePack.cs
if errorlevel 1 exit /b 1
OptionalNarratorTests.exe "$WIN_STAGE\fixture"
BAT
timeout 60s cmd.exe /c "$WIN_STAGE\\test.bat"
