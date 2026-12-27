#!/usr/bin/env bash
set -euo pipefail
PACK="$(realpath "$1")"
cd "$(dirname "$0")"
STAGE=$(mktemp -d /mnt/c/temp/srr-variable-tests.XXXXXX)
trap 'rm -rf "$STAGE"' EXIT
cp VariablePackTests.cs UnreadMessageTests.cs ../SRRVoices/Variants.cs ../SRRVoices/VoicePack.cs "$STAGE/"
WIN_STAGE=$(wslpath -w "$STAGE")
# Copy the small fixture/pack to a Windows-readable path through the WSL share.
WIN_PACK=$(wslpath -w "$PACK")
cat > "$STAGE/test.bat" <<BAT
@echo off
cd /d $WIN_STAGE
C:\Windows\Microsoft.NET\Framework\v3.5\csc.exe /nologo /target:exe /platform:x86 /reference:System.Core.dll /main:VariablePackTests /out:VariablePackTests.exe VariablePackTests.cs UnreadMessageTests.cs Variants.cs VoicePack.cs
if errorlevel 1 exit /b 1
VariablePackTests.exe "$WIN_PACK"
BAT
cmd.exe /c "$WIN_STAGE\\test.bat"
