# Hong Kong locked voice coverage — 2026-09-06

Gaichû has **23/23 barks voiced**, including “Light and dark balance is key to maintain good Qi.”
This run generated his 21 missing barks in his locked Zayn voice. The Qi recording was already selected.

Across the locked cast, this run generated and selected **175 recordings**: 37 fixed barks,
116 explicit runtime speaker barks, 10 dialogue segments and 12 narrator segments.
It also selected eight suitable existing takes without generating duplicates.
The final audit has **zero generatable missing keys and zero pending promotions**.

## Remaining blockers

| Character | Locked voice no longer available | Missing segments |
|---|---|---:|
| Waiter | Henry Carter | 33 |
| Elder Ip | Sipho Dlamini | 26 |
| Jivebert | Noah Jackson | 11 |
| Producer | Selene Vex | 8 |
| Exec | Grace O’Neil | 1 |

These five exact voices were absent by both name and ID from the live Magnific catalog,
including the account’s private voices. Their casting has been preserved for replacement review.
Four Unknown barks also remain blocked by unresolved source attribution; see
[the line-by-line source review](HK_UNKNOWN_BARK_REVIEW.md).
This is **not** a claim of complete game coverage.

Eight newly recorded narrator segments are selected in Voice Lab but are held out of the pack
because their mixed dialogue nodes still need Elder Ip or Producer recordings. Their exact keys
and missing companion segments are listed in [the audit data](HK_LOCKED_VOICE_COVERAGE.json).

## Fix and verification

Character batches now automatically include fixed barks and qualified runtime barks.
`--locked` traverses all locked character surfaces, checks the assigned voice, script hash and
existing selected file, reuses suitable takes and reports attribution/provider blockers.
Bark-only characters use their assigned voice; an uncast speaker does not inherit the narrator.
Per-speaker runtime edits and direction prefixes match Voice Lab.

Voice Lab now includes barks in its incomplete-character filter. Auditions without a selected
take no longer count as voiced, and duplicate dialogue requires its canonical variants to be voiced.

All 153 generated bark rows were checked against Voice Lab for speaker, text and selected state.
All 175 selected source recordings decoded successfully; the 167 recordings eligible for packing
also had valid local installed OGG files. Every generated bark was present under its correct runtime
key, and generic keys for runtime speaker variants were absent. Fresh browser checks confirmed
Gaichû’s 23/23 count and the Qi row; intercepted retake requests confirmed correct fixed/qualified
keys and voice without purchasing more audio. The 23 targeted regression checks passed.

To rerun:

```sh
python3 games/shadowrun/tools/gen_batch.py srr-hk --locked --workers 4
python3 games/shadowrun/tools/gen_batch.py srr-hk --locked --dry-run --report-json /tmp/hk-coverage.json
```

The JSON report records the audit snapshot, exact blockers, selected files and installed clip keys.
