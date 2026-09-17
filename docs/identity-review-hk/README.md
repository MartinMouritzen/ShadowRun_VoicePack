# Hong Kong character identity review

All **461 original effective Voice Lab profiles** were audited against source dialogue, narrator descriptions, scene actor references, and the prior portrait/model review. **28 shared labels** now resolve to **88 independently castable profiles**, including the existing Kara Leung and Patrick Lo identities. The Lab now has **519 effective profiles**.

Security Guard is eight people: four dialogue guards and four ship guards hidden in dynamic barks. The convention’s reused naming variable also incorrectly bundled four human attendees with the ork Bierce; those now have separate profiles and matching portraits.

**25 inherited voice assignments are unlocked for user review.** Existing per-bark choices were promoted into character choices where applicable. Archived parent picks no longer appear as active casting assignments. No voice synthesis was purchased for this change. All **30,324 historical take records and audio files** remain; **409 independent copies** preserve editable take histories under their new owners. Inherited keepers remain selected for continuity. Changing the voice does not replace existing audio: regenerate or retake after recasting.

The Voice Lab’s **Character identities** page lists every split, encounter, assigned voice, and review status. Open a person there to inspect their portrait/model, audition their recordings, recast, and regenerate. Shared sentences use exact actor IDs, so different NPCs with the same name can use different voices at runtime. Mixed narration and dialogue, explicit text variants, text edits, and take selection retain their own keys.

**12 additional portraits** were selected after visual comparison; one invented pair of sunglasses required a corrected generation. There are now **217 reviewed designs**, **209 installed custom portraits**, and **1,996 exact portrait lookup keys**. Native art remains intact for 131 profiles. The two survivor illustrations stay Lab-only because Kara and Patrick already have native portraits. Some separate guards intentionally retain the same reviewed artwork where the game uses the same body; their voices are independent. Modular bodies without assembled meshes do not establish exact facial features or clothing; artistic choices are recorded.

Validation: attribution audit; whole-game coverage audit; portrait/model/packed-pixel audit; actual browser review of all 88 profiles; intercepted generation requests proving qualified bark and mixed dialogue payloads without spending quota; 23 Python tests; 6 C# speaker routing tests; 17 portrait routing tests; idempotent migration preserving later user recasts, locks and keepers; byte-identical inherited audio and installed plugin/manifests/portraits.

Coverage remains **19,884 / 19,888 required runtime lines**. The four pre-existing unresolved barks and two unconfigured player-speaker targets remain documented in `coverage.json`; this change introduces no additional coverage gap. The installed pack contains 19,897 indexed nodes and 27,973 clips, including additional explicit lookup keys. Live gameplay has not been exercised. **Restart the game** to load the updated plugin.

Re-extraction: run `tools/apply_identity_splits.py hk` after source extraction, attribution, bark, segment and portrait metadata builders, and before direction/deduplication/packing. The reviewed plan is `tools/identity_splits_hk.json`. Reapplication preserves subsequent user casting and keeper choices. Original JSON snapshots are retained in `before/`; original audio remains in place.

## Split groups

| Original label | Profiles | Casting reviews |
|---|---:|---:|
| Security Guard | 8 | 7 |
| Tsang Worker | 2 | 2 |
| Receptionist | 2 | 0 |
| HKPF Enforcer | 2 | 2 |
| Resident | 4 | 0 |
| Triad Thug | 2 | 1 |
| Hotel Security Guard | 2 | 1 |
| Frightened Resident | 2 | 1 |
| Ambush Survivor | 2 | 0 |
| Yellow Lotus Guard | 2 | 1 |
| Triad Blue Lantern | 2 | 0 |
| Security Rigger | 2 | 1 |
| Security Enforcer | 3 | 1 |
| New Civilian | 5 | 1 |
| New Actor | 10 | 5 |
| Tsang Guard | 3 | 0 |
| Fuchi Enforcer | 2 | 0 |
| SDU Captain | 5 | 0 |
| Tsang Enforcer | 2 | 0 |
| Rapid Response Tsang Captain | 3 | 0 |
| SDU Mage | 2 | 0 |
| HKPF Captain | 2 | 2 |
| Security Mage | 3 | 0 |
| Security Captain | 3 | 0 |
| Rapid Response Tsang Grenadier | 3 | 0 |
| Rapid Response Tsang Enforcer | 3 | 0 |
| SDU Shock Trooper | 2 | 0 |
| Convention Goer 3 | 5 | 0 |
