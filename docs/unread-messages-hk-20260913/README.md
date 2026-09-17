# Hong Kong computer unread-message narration

The computer notification now has explicit recordings for zero through six unread messages,
including singular "one unread message". The user requested "unread messages" for seven or more.
Both the full notification and the short repeat are covered in Hong Kong and the bonus campaign.
The four source nodes produce 32 runtime keys, sharing 16 recordings in the existing Matt narrator
voice. Fourteen new recordings were generated, two exact-text historical readings were copied into
explicit overflow takes, and the full five-message reading received a clearer retake.

`build_unread_message_variants.py` derives the family from the extracted narrator text and can
refresh only this family. `build_line_segments.py` calls the same function during a complete data
rebuild. Other variants, manual text edits, source text and historical takes are preserved.

The runtime detects count families in the pack and asks Hong Kong's own `Utilities.TextExpansion`
for `$(scene.numUnreadMessages)` each time the node is looked up. Inspection of the installed
assembly confirmed that the on-screen dialogue uses that method, and scene integers come from
`RunManager.Instance.sceneVariables`. There is no cached count. Missing, negative or unresolved
counts stay silent, and missing zero-through-six recordings cannot use the overflow recording.

The Voice Lab shows editable rows labelled 0 messages through 6 messages and 7+ messages. It uses
normal preview, generation, retake and keeper controls. Variant text edits and voice overrides take
precedence, base direction tags transfer, and narrator direction prefixes reach both the UI
request and batch generation. The pack's orphan audit now recognizes narrator-owned variants.

Validation:

- The four extracted texts match the installed campaign conversation blobs.
- All 32 runtime keys are required and covered; plain counter keys are excluded.
- 23 Voice Lab tests passed, including all eight editable variant rows and generation payloads.
- Five batch tests, two coverage tests and two unread-message extraction tests passed.
- All 16 selected scripts have matching text hashes and playable HTTP preview files.
- Local CPU speech recognition checked the count phrases in the built OGG files. One ambiguous
  five-message take was replaced; all 16 final readings passed. See `transcripts.json`.
- The actual `Variants.cs` and `VoicePack.cs` passed 147 checks against game API fixtures and the
  installed pack, including changing counts, missing clips, overflow and ordinary/race lookups.
- The plugin compiled for .NET 3.5/x86. Its DLL, two manifests and 16 relevant clips were installed
  and SHA-256 verified. `installed-files.json` records the result. Replaced files are backed up in
  `before/installed/`. Unrelated installed dialogue entries and portraits were preserved.

The running game was left open. Restart Hong Kong to load the new DLL, then inspect the mission
computer, read mail and inspect it again. The selected count key is written to the plugin log.
This validation did not drive a live in-game conversation after restart.

To review or retake the lines, refresh
[Voice Lab](http://localhost:3719/lab/lab.html?game=srr-hk#narrator), select Narrator and search for
"blinking message" or "unread messages". If the lab is stopped, run `yarn dev` from
`/home/mmo/dev/voices`, then open that URL. The two temporary generation endpoints used here were
closed; the user's existing server was left running.

Re-run the focused checks from `/home/mmo/dev/voices`:

```sh
python3 -m unittest discover -s games/shadowrun/tools -p test_unread_message_variants.py
node --test lab/test_take_refresh.cjs
bash games/shadowrun/plugin/tests/run_unread_message_tests.sh '/mnt/c/Program Files (x86)/Steam/steamapps/common/Shadowrun Hong Kong/BepInEx/plugins/SRRVoices/voicepack'
```
