# Hong Kong full voice coverage audit

Audited 2026-09-06 after completing generation for the final cast. Includes the main HongKong campaign and hk_coda.

**Not yet 100% voiced.** Audio is present for **19,867 of 19,871 configured runtime line keys**. Four unresolved source lines remain unvoiced. **Two additional player-character bark cases** lack casting and runtime name mapping. All **459 displayed cast profiles are locked**.

Open **Game coverage** below the cast list in [Voice Lab](http://localhost:3719/lab/lab.html?game=srr-hk#game-coverage). It lists each gap, explains its cause, and opens the corresponding line with its source evidence expanded. The view remains available when both cast filters are enabled. **Refresh coverage** reads the current built pack and local files.

## Generation completed

Generated and selected **72 recordings**, with **zero failures**, using the user's final voice choices:

| Character | Recordings | Voice |
|---|---:|---|
| Waiter | 26 | Michael Botha |
| Elder Ip | 24 | Older Joe — Calm Authoritative Narrator |
| Jivebert | 10 | Jeff — Narrator |
| Security Mage | 5 | Desmond Ashford |
| Security Rigger | 3 | Jack Rawlins |
| Security Captain | 4 | Jack Thornhill |

Estimated generation cost: 4,271 provider credits. No voice assignments changed. Two already voiced profiles, **Grendel resident in the second small crowd** and **Rapid Response Tsang Enforcer**, still had saved lock flags off; those flags were set to match the user's confirmation that all casting was final. The final locked batch has zero generation jobs, zero promotions, zero missing voice assignments, and four attribution blockers.

## Exact remaining voice gaps

| Line | What is wrong | Where to inspect |
|---|---|---|
| You gots the uniforms on now, placeholder. | Explicit developer placeholder aimed at Player 0; its reachability and final dialogue status remain unverified. | Game coverage → Open line on Unknown. |
| Freeze! | Referenced actor `560daac9643661e016004ea5` is absent from the indexed shipped actor definitions. The exact HKPF speaker has not been established. | Game coverage → Open line on Unknown. |
| We have company! | Referenced actor `56a15d776436619405001e32` is absent from the indexed shipped actor definitions. | Game coverage → Open line on Unknown. |
| We got company! | Same unresolved actor reference as the preceding line. | Game coverage → Open line on Unknown. |
| Light and dark balance is key to maintain good Qi. | Gaichû and Gobbet are voiced. The eligible player-character case needs a chosen player voice and runtime name mapping. This support has not been implemented. | Game coverage → Player character case → Open line on Gobbet or Gaichû. |
| It's open! Let's go! | The configured NPC variants are voiced. The eligible player-character case needs player casting and runtime name mapping. | Game coverage → Player character case → open a linked companion line. |

The first four are visible together on **Unknown**: disable **Show only non-locked characters**, enable **Show only incomplete (needs voices)**, and open Unknown. Its assigned Ethan Cole voice and lock do not establish who speaks those source lines. Generation remains blocked until the attribution or reachability decision is resolved.

The two player cases are additional runtime performances, so they are shown explicitly in Game coverage even though their companion profiles are fully voiced. They are implementation/casting gaps rather than a request to relock companions. No player voice was invented or automatically chosen.

## Playback setup completed

On 2026-09-06, the user authorized installation for testing. BepInEx 5.4.23.2 (Windows x86), Doorstop, and the Unity 4 Camera entrypoint configuration are installed. Hong Kong successfully loaded SRR AI Voices 1.9.1 and all 19,880 voice-pack index entries, applied its playback hooks, and completed the Unity audio warm-up. The game reached the main menu and was left running for the user. Voice Lab now shows **Playback files installed**.

This resolves the loader blocker. The six voice gaps above remain, and a full in-game listening/playthrough test has not been performed. See [the runtime setup report](HK_RUNTIME_SETUP_2026-09-06.md).

## Coverage by surface

| Surface | Required runtime keys | Packed |
|---|---:|---:|
| dialogue | 19,285 | 19,285 |
| runtime dialogue | 35 | 35 |
| screen | 21 | 21 |
| actor | 151 | 147 |
| runtime bark | 148 | 148 |
| point | 3 | 3 |
| prop | 35 | 35 |
| loadscreen | 89 | 89 |
| epilogue | 26 | 26 |
| popup | 3 | 3 |
| inspection | 62 | 62 |
| help tutorial | 13 | 13 |

The pack has **19,880 index entries**, including 13 tutorial prefix aliases, referencing **27,950 unique clips**. All 467 explicit text-variant keys are packed. All configured NPC bark variants, loading screens, endings, inspections and help tutorials are covered. The 22 explicit source exclusions are outside the voiceable denominator; excluded and generic fallback keys are absent from the pack.

## Validation and limits

- Every new selected take matches the requested voice and speech-text hash, resolves from its runtime key, and is present in the installed pack. All 72 clips decode successfully and passed timing, peak and signal-level checks. No timing anomalies were flagged.
- The installed index matches the built index byte for byte. Pack checks found no missing or orphan clips, duplicate index keys, or manifest/index mismatch.
- The selected-take audit checked 27,219 selections and found zero known stale text/voice selections or selected generic templates. **184 historical selections lack text hashes**, so this audit cannot establish their exact word match. The new audio checks do not constitute listening to every historical recording.
- Headless Voice Lab validation checked all 459 cast lock states, the four Unknown rows, both player cases, their working source links, filter behavior, refreshed coverage, and the missing loader files. It found no JavaScript errors.
- Coverage, attribution, pack encoding, synchronization, casting lock and coverage-endpoint regression checks passed. Runtime keys and installed files were checked; an in-game playthrough was not performed.

Machine-readable findings and the 72 recording records are in [HK_FULL_VOICE_COVERAGE.json](HK_FULL_VOICE_COVERAGE.json). The [six-entry source-exclusion recheck](HK_SOURCE_EXCLUSIONS_RECHECK.md) documents the earlier correction of Tutorial messages and removal of the false cast profile.

## Re-running

```sh
python3 tools/gen_batch.py srr-hk --locked --dry-run --report-json /tmp/hk-locked-queue.json
python3 tools/audit_coverage.py hk --output /tmp/hk-coverage.json
python3 tools/audit_voicepack.py hk --skip-audio --json
```

A zero-length generation queue does not mean 100% game coverage. The source-based audit remains incomplete until the four unresolved lines and both player cases are handled.
