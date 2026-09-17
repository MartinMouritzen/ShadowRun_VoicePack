# Portrait identity review

Open Voice Lab → **Portrait identities** (`#portrait-identities`). The comparison view displays the selected result at large and game size, available source model renders, actual generation references and their earlier-round ancestry, narration, design choices, and other results sharing reference portraits. Use the contact sheet and **Group by reference** to inspect the cast together. Original game portraits are available in the contact sheet’s expandable comparison gallery.

**Looks like reference**, **Looks like another character**, **Minor change needed**, **Looks good**, and **Not reviewed** are user verdicts. Notes and verdicts save together; Save notes preserves the current verdict. They are keyed by design AND image filename in `portrait_identity_reviews.json`. A replacement gets a fresh verdict; earlier reviews remain visible. Feedback does not change a selected portrait, unlock voices, generate images, or install anything.

**Suggested checks** are agent findings in `portrait_identity_findings.json`, separate from user verdicts and bound to the inspected filename. **Your correction queue** contains the user's flagged current images. Open correction draft transfers the note (or the proposed correction) into the existing generator for editing. Reference selection remains visible there and must be checked for the particular correction.

## Screening and limits

The initial contact-sheet pass inspected 217 selected designs against their primary ancestral portrait reference, grouped to expose repeated faces. It flagged 38 designs for closer comparison. `screening.json` records each inspected image and `inventory.json` provides the sheet order. This is triage, not a claim that the remaining portraits have passed full-size comparison against every other face. Some repeated faces may be reused game actors; verify their ownership before redesigning them. Hidden helmet faces are not automatically duplicate identities.

## Correction workflow

1. Compare the current result with every historical portrait reference, neighboring faces and relevant original characters, at full size and game size. Read narration and inspect the actual actor model if available.
2. Record the specific resemblance and a concrete proposed correction. Keep source facts separate from invented facial design choices. Never silently change metatype, gender, source clothing or required accessories just to make a face different.
3. For identity changes, specify a distinct combination of jaw, cheekbones, nose, brow, eyes and hairline. Use suitable face-free painting/clothing crops as reference inputs where practical. Do not feed the copied face back as the sole reference and expect “different person” to solve the problem. Model renders guide costume and anatomy; do not copy low-poly distortions. Troll horns should be a matched pair unless explicit evidence supports an asymmetry.
4. For minor corrections, use the existing successful portrait as edit target and preserve identity. User-requested overrides such as removal of Kitchen Worker's tag persist.
5. Generate through the existing journaled pipeline, inspect the output, compare it against the cast again and retake failures. Save full-resolution review copies into the Windows workspace. Keep prior files and reviews.
6. Select approved replacements via the Lab, verify packed pixels and installed files, and run the portrait audit. Technical validation is separate from the user's identity verdict.

Validation: `PYTHONPATH=lab python3 -m unittest lab/test_portrait_identity.py`; `python3 lab/tools/check_portrait_identity_ui.py`. The browser test intercepts all review writes; it never records fake user approvals or purchases generation. Contact sheets can be rebuilt with `python3 games/shadowrun/tools/build_identity_contact_sheets.py`.

## Completed reference pass and alternatives

A subsequent individual pass compared all 217 selected designs against their recorded ancestral portrait references and other repeated results. `full-reference-pass/review.json` records the assessments; `recommendations.json` records final alternatives. The outcome is **190 keep recommendations and 27 replacement recommendations**. Eleven first attempts needed targeted refinements for tag removal, expression, hair, horns, complexion or uniform, yielding 38 generated images and 27 recommended final alternatives. Timed-out provider jobs were recovered by their existing IDs rather than repurchased.

The identities page now has **Recommended replacements**, a prominent recommendation banner, a current/new comparison, and **Use recommended portrait**. Original reference faces remain available for comparison even after choosing a replacement. Selection uses the existing per-design portrait-pick endpoint and normal local sync. No alternative was automatically selected by the agent. Historical images and user reviews remain intact.

The recommendation badge tracks the exact source/recommended image; a later unrelated replacement does not inherit this assessment. Source metatype and narrative overrides remain in force (including narrated male guards with reused female models, Kowloon Local's yellow tie and suit, and Kitchen Worker's removed tag). Portrait generation briefs retain each new individual facial design and references. Face-free costume crops prevent transferring the original face; model-guided retakes preserve the newly designed face while correcting source details.

`python3 lab/tools/check_portrait_recommendations.py` tests all 27 selection payloads in a browser with intercepted writes, then invokes the real pack builder using temporary selections and output. It verifies each alternative's packed pixels and runtime index entry without changing the user's actual choices or installed game files. `recommendation-validation.json` records the result. The ordinary portrait audit separately checks the live selected pack.
