# Hong Kong conversation speaker correction — 2026-09-07

The reported Raymond sentence at `54bd886b323437742d0012df_31` belongs to **Gobbet**.
The game correctly displays its **Young Ork** label and Gobbet portrait. Our extracted ownership
and recording were wrong: they used Husky Troll.

## Cause and scope

Verified against the installed game's `Assembly-CSharp.dll`, `ConversationManager.ShowNodeText`,
and `ShadowrunDTO.dll`, `isogame.ConversationNode`. Node field 14 is an embedded speaker message,
not a boolean enabling field 15. A registry ID in field 15 is active whenever an explicit scene
actor reference or tag does not take precedence. Adjacent node 30 is a useful counterexample:
its explicit Is0bel actor shadows stale Husky Troll registry metadata.

The audit scanned **614 conversations and 20,776 nodes** across `HongKong` and `hk_coda`, including
all **808 active character-dialogue speaker overrides**. All 808 now match reviewed ownership;
zero remain unresolved. This verifies this error class throughout both campaigns, not every
possible unrelated attribution error or full-game voice coverage.

`before.json` contains the initial mechanical audit. `before-reviewed.json` applies the reviewed
aliases and document-author exceptions. `after.json` is the passing source audit. The durable
policy is `tools/speaker_registry_review_hk.json`; exact correction recipes are appended to
`tools/reattributions.json` so earlier broad rules cannot reintroduce these mistakes.

## Corrections and recordings

`changes.json` lists all **15 corrections** with source text, old/new owner and game registry
evidence. They involve Gobbet, Husky Troll, Is0bel, Krait, the old/young ship inhabitants, and
Spider Shen's lawyer Yang. **14 lines / 15 character segments** were regenerated using their
existing locked voices. The one interleaved narrator segment was retained unchanged.

**Yang (Lawyer)** is a newly separated, uncast and unlocked character. The narration describes
a male elf in an immaculate expensive custom suit; Spider Shen calls him Yang and identifies
him as his lawyer. He is distinct from the troll interrogator Mr. Yang. His one character line
is intentionally absent from the pack until the user casts him. His previous Spider Shen
recording remains available in the Lab but cannot silently supply his default casting.

All 16 former character take groups were preserved under their corrected owners with provenance.
No audio files were moved or deleted. All narrator takes, existing casting and portrait choices
were preserved. The five changed old/young ship-inhabitant nodes now use their correct portrait
design keys. Gobbet's native portrait remains unchanged.

## Validation and local availability

- `fresh-extraction-validation.json`: a separate extraction from installed source independently
  resolves all 15 corrections, accounting for the existing Shy Dwarf → Is0bel merge.
- `generation-verified.json`: 15/15 corrected character segments have selected current-voice takes;
  no remaining generation jobs or provider failures in that scope.
- `pack-validation.json`: all 14 voiced runtime keys resolve to the selected sources, installed
  clip bytes match the built pack, and history/narrator preservation checks pass.
- `portrait-key-validation.json`: five old/young node mappings verified.
- `ui-validation.json`: all 15 owners and original game labels visible, correct generation voice
  payloads for 14 cast lines, Yang unlocked with take history and no implicit old-voice casting.
  Browser generation requests were intercepted; this verification bought no recordings.
- Regression tests cover actual wire fields from docks nodes 30–32, embedded field 14, source
  precedence, unresolved sources, and ambiguous reused portraits. Attribution guard tests ensure
  a gender-review override cannot bypass a known game-speaker mismatch.

The corrected pack was synchronized to the local game through the normal Lab workflow. Its
existing plugin reloads the index when the game updates; no plugin change or game restart is
required for these attribution fixes. Actual replay of the corrected line was not forced.

The Lab shows a **Game label** badge beside source attribution, e.g. **Game label: Young Ork**
under Gobbet. Refresh the Lab to see it. Find Yang directly at
`http://localhost:3719/lab/lab.html?game=srr-hk#name_yanglawyer`.

Backups before the data migration are in `originals/`.
