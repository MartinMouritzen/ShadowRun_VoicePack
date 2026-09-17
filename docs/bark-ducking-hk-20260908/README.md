# Bark volume during foreground speech

The shared Shadowrun player now gives its main speech channel priority over actor barks. The default bark multiplier is 0.25 while a main sequence is active, including narration, dialogue, inspection and tutorial speech. Existing barks fade down over 120 ms and return over 350 ms. A new overlapping bark starts at the reduced volume. The fade uses real time, so pausing game time does not freeze it. Main-sequence ownership holds through loading and segment gaps; old or cancelled coroutines cannot release a newer sequence. Main completion, cancellation, empty requests and failed loads release ducking. Bark timings, clips, keys and takes are unchanged.

`General.BarkVolumeDuringSpeech` is configurable from 0 to 1. A value of 1 disables ducking and 0 mutes overlapping barks. It multiplies the normal voice volume. The same plugin serves all three Shadowrun games.

The overlap preview controls were removed at the user's request. Voice Lab retains the ordinary per-take previews and a brief note describing the 25% runtime bark level. Existing casting, direction, edits, retakes and keeper controls remain on each line card.

Validation:

- The Windows .NET 3.5/x86 plugin build passes against the existing game references.
- `plugin/tests/run_bark_ducking_tests.sh` passes 42 checks against the actual player lifecycle, per-source volume writes, ducking logic and VoicePack lookup. Audio decoding and Unity's scheduler are simulated. Checks include both Duncan barks alongside narration, segment gaps, natural completion, cancellation, failed loads, live volume/speed, disabled ducking, mute and scene changes.
- `lab/tools/check_loadscreen_ui.py` passes with 89 screen entries, real previews, isolated narrator retakes/keeper selection and actual OGG encoding/index construction.
- `tools/test_bark_pack_pipeline.py` passes the reviewed and qualified keeper-to-runtime-index path.
- The existing Hong Kong pack has 19,897 index entries and 27,973 clips, with no missing/orphan files, duplicate keys or JSON/index mismatch. This run checked pack structure, not a complete audio decode pass.
- The source coverage audit still reports four unvoiced actor keys and two unconfigured player speaker cases; all existing configured narration and explicit variant keys are packed. No generic fallback keys were added. The project rule therefore precludes a deployment handoff question.

The DLL is built locally and differs from the installed DLL. No game files were installed, no production takes were edited and no paid generation was requested. In-game listening remains unverified.
