# Hong Kong speaker and recording review — 7 September 2026

The user completed the speaker-correction review and requested removal of the temporary page. Its navigation, scripts and styles have been removed; old `#speaker-review` links now open Portrait identities. Corrected ownership, recordings, keepers, casting, saved notes and review decisions remain intact. The review data and read-only audit helper remain available for verification; normal character profiles provide editing and retakes.

The following documents the completed review workflow. The temporary page opened with 24 recent correction entries, covering 41 audio segments. A toggle included 161 earlier voiceable ownership corrections rechecked during this audit. Six blocked source/casting cases were available under **Needs attention** and did not prevent the recording-review queue from finishing.

The source scan covered both installed campaigns: 614 conversations, 20,776 nodes, and 16,976 character-dialogue nodes. All 808 active speaker overrides now match their reviewed voice owners. Another 31 registry values are correctly superseded by explicit scene actor references or tags. The engine's resolution order was checked against the installed game assemblies; details and the original 15 fixes are in `../speaker-registry-review-hk-20260907/`.

The broader pass compared fresh extraction with the current cast, reviewed 171 substantive earlier ownership corrections across 46 groups, checked all 88 reviewed split profiles and their 226 node memberships against explicit actor references, and investigated 17 narration/name/gender flags plus six self-identification candidates. No additional ownership change was justified. Ten of the earlier corrected source rows are intentionally visual-only, so they are documented but excluded from the audio-review queue. This is a source and recording audit, not a claim that every branch was played interactively.

Corrections completed in this pass:

- Kara Leung and Patrick Lo: eight dialogue segments still used the former shared Ambush Survivor voice. Regenerated all eight with the user's locked voices, Ada Okafor (`mag_802`) and Chen Jie (`mag_362`), under their exact actor-qualified keys.
- Yang (Lawyer): generated his missing dialogue segment with provisional Fletcher Ravenscroft (`mag_903`). Source narration establishes a male elf, distinct from Spider Shen and the troll interrogator Mr. Yang. Casting remains unlocked and explicitly marked provisional.
- Three Tsang Enforcer barks: restored the original `[yell, quickly]` user edit lost when splitting identities. Existing recordings already matched those scripts and current voices. The migration now transfers qualified bark direction/text settings, preserves later user changes, and retains old audio.
- Duncan and Carter: selected existing takes matching the current voice and saved delivery directions. No duplicate generation was necessary.
- The other corrected-speaker recordings from the previous pass were already current. All original and superseded takes remain available.

Generation completed successfully: eight recast segments and one provisional Yang segment, approximately 160 Magnific credits. The saved generation reports contain the preflight jobs, not a claim of completion by themselves. `pack-validation.json` verifies the resulting selected files, voice IDs, script hashes, source files, built audio, installed audio, and ordered runtime sequences.

The page uses normal Voice Lab generation, text-edit and keeper-selection APIs. It shows exact character names, old-to-new attribution, original game labels, source evidence, nearby dialogue, narrator beats, explicit variants, editable scripts, review notes, and old/new takes. New recordings, keeper changes, script changes, casting changes and changed source evidence invalidate prior approval. A retake preserves the current keeper until the user selects the new recording. Where an actor-specific keeper coexists with a duplicate alias, the page follows the packer's preference for the actor-specific recording.

Each character link opens the normal editor in another tab. **I'll fix it manually** gives the entry a separate manual status and removes it from both active review filters. That decision persists through reloads, recasting and retakes. Manual entries remain available under **All**, with **Return to review queue** to resume normal review. Their recordings and notes stay intact, and manual entries are counted separately from approved recordings.

Validation passed:

- 41 focused tests across speaker-source parsing, attribution guards, qualified dialogue/bark packing, generation planning, review persistence and identity-direction migration.
- 13 browser scenarios, including 12 intercepted retake requests with exact speaker, voice, script and output keys. These tests wrote only to temporary fixture data and purchased no generation. Approval persistence, notes, playback, returning to the last approved row, keeper selection, explicit variants and the completed-queue state were exercised.
- All 185 reviewable rows / 355 segments match their current casting and script hashes, have valid selected recordings, and resolve to the exact installed clip sequences. Built and installed JSON/index manifests match. No generic variant fallback is shipped.
- Locked-cast preflight has zero regeneration jobs and zero keeper promotions remaining. All-cast recast preflight also has zero jobs or promotions; its seven catalog warnings refer to retired voices with retained, correctly selected recordings, not absent casting or missing audio.

The whole-game audit is **not 100%**: 19,884 of 19,888 enumerable runtime lines are packed, and two protagonist cases have no configured voice mapping. No packed audio files are missing. These six cases are displayed under **Needs attention**:

| Source | Remaining issue |
| --- | --- |
| `bark_8c62b486da2e05da` — “You gots the uniforms on now, placeholder.” | Explicit developer placeholder targeted at Player 0. The source/reachability question is unresolved. |
| `bark_4c1e9077724c18b8` — “Freeze!” | Its trigger requires actor `560daac9643661e016004ea5`, with no corresponding shipped actor definition found. |
| `bark_f75f77dbd768222e` — “We have company!” | Targets absent actor `56a15d776436619405001e32`. |
| `bark_fe13741ffaf90a43` — “We got company!” | Targets the same absent actor. |
| `bark_bd452c22d5791272` — “Light and dark balance is key to maintain good Qi.” | Companion versions are voiced. The protagonist can also be chosen, but no player-voice mapping is configured. |
| `bark_4e2974eac256bbd8` — “It's open! Let's go!” | Same missing protagonist mapping. |

All installed content-pack `.bytes` files were searched for the two absent actor IDs. Hits occur only in the originating scene scripts. The native `GetMapItemActor` returns null when no actor matches; `DisplayTextOverActor` creates no bubble for null; the relevant equality condition also cannot succeed against an absent actor. These are strong indications of stale source references, retained as unresolved rather than silently assigned to a guessed NPC. The uniforms event occurs three times in its scene, so a placeholder label alone does not prove it unreachable.

Evidence is saved alongside this file: `speaker-override-audit.json`, `reviewed-ownership-differences.json`, `raw-to-reviewed-ownership.json`, narration flags, unresolved-trigger and native-code evidence, generation preflights, `whole-game-coverage.json`, `pack-validation.json`, and `ui-validation.json`. Review decisions are stored separately in `app/data/hk/speaker_reviews.json`; generation and keepers remain in the normal take store. The game's process was not restarted or brought to the foreground.

Recheck the retained review data against installed recordings with `python3 tools/verify_speaker_review.py` from the Shadowrun repository. The historical temporary-page browser check (`lab/tools/check_speaker_review_ui.py`) no longer applies after page removal.
