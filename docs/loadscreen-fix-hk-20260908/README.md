# Hong Kong loading-screen narration fix

The SINLESS loading screen was silent even though its three narrator clips were installed.
Hong Kong's `Utilities.TextExpansion` takes five arguments; the loading-screen hook searched
only for the four-argument form used by Returns and Dragonfall. It consequently hashed the
unexpanded `$(story.HK_HubLoadingText)` token and missed the recording.

The resolver now accepts both game signatures and supplies the correct number of null context
arguments, leaving the game to read its current story variables. It preserves the original
punctuation, the per-passage pack keys, and the existing Continue-button playback timing.
The plugin logs which signature it found.

Voice Lab now exposes the story variable, number of story variants, assignment source and
output key for every loading-screen entry. Repeated paragraphs have a shared-recording preview
and can be edited and retaken under the current passage's own key.

Validation completed:

- Read the installed game assemblies: Returns and Dragonfall expose four arguments; Hong Kong
  exposes five, with `overrideSpeaker` before `storyVars`.
- Built the plugin using the existing Windows .NET 3.5 compiler.
- Passed 34 checks of the actual load-screen hook and pack reader against game API fixtures,
  including both signatures, installed SINLESS clips, paragraph order, changing story state,
  Continue gating, close/cancellation, and preserving subsequent conversation playback.
- Checked all 89 loading-screen source hashes, selected audio files and ordered built-pack keys.
- Verified all 89 entries in the browser, including 66 story-variable passages and the 41 Heoi
  variants. Real audio previews worked. Isolated retakes preserved narrator casting, edited text,
  direction prefixes and beat keys; selecting a simulated new keeper produced the expected
  three-clip sequence through the real encoder and pack builder. No paid generation or production
  take changes were made. JavaScript errors: zero.
- Passed the existing bark coverage and background-sync regression checks.
- Installed the rebuilt plugin while Hong Kong was closed, verified its hash, and backed up the
  previous plugin outside BepInEx's plugin directory. The voice-pack index was unchanged.

The full-game audit still lists four unrelated unattributed barks and two unconfigured player
cases. Loading-screen coverage is 89/89, with no missing packed audio files.

In-game listening is the remaining user check. Relaunch Hong Kong and enter Heoi through a
normal scene transition. Narration begins once Continue is available; dismissing the screen
stops it. Automatic save-load screens retain their existing silent behavior. The expected log
contains `loadscreen: using Utilities.TextExpansion with 5 arguments.` followed by playback of
`bark_ed8d3a8df9d63e0e` for SINLESS.

See `runtime-validation.json` for installed hashes and the backup path, and
`ui-pipeline-validation.json` for the isolated retake/selection requests.

To rerun the checks from the voices workspace:

```sh
bash games/shadowrun/plugin/tests/run_loadscreen_tests.sh
python3 lab/tools/check_loadscreen_ui.py
```
