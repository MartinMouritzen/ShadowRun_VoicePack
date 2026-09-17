# Recovered model portrait review — 8 September 2026

**Review complete: all 24 replacement candidates approved.** The temporary Voice Lab page and sidebar link have been removed. Its old URL returns to the main Lab, and its review/generation endpoints are retired.

The reusable format is saved in [the portrait review template](../../../../lab/templates/portrait-review/README.md). Final approvals, candidate IDs and image hashes are recorded in [completed-review/completion.json](completed-review/completion.json), alongside the original UI and data snapshots.

All 151 profiles that gained model references were individually compared against their current portrait, every recovered model variant, and source description/stage directions. Decisions: **24 new portraits, 104 keep current, 23 no new individual portrait needed**.

The 24 ready candidates are for: Arms Dealer, Boat Driver, Cherry Ignacio, Drunk Heoi Smuggler, Henry, Irate Resident, Keita, Maintenance Employee, Merchant 2, Mid-Deck Croaker, Mid-Deck Grinner, Mid-Deck Guard, Mid-Deck Sick Woman, Minh Vuong, Old Ship Inhabitant, Producer, Smuggler, Stall Vendor, Steeltooth, Street Doc, Thrill Ganger, Troll Decker, Wuxing Employee, Young Ship Inhabitant.

The archived review format shows the current portrait, each generated take, recovered model variants, the individual decision and its visual findings, source excerpts and model-association qualifications. It supports search, decision/review filters, previous/next and arrow keys, image enlargement, saved notes and verdicts, exact generation references, editable prompts, retakes and resuming saved provider jobs. Reviews are tied to individual candidate IDs and hashes; a retake never inherits approval from an older image.

## Native portrait policy

Original game portraits must never be replaced, regenerated or proposed for replacement. The review manifest, decision publisher, candidate generator, approval/resume endpoints and main Voice Lab enforce this rule. The game pack already skips characters with native portraits. Existing user notes and verdicts are preserved.

## Evidence decisions

- The Smuggler's source prose says thick beard and colorful clothes, but the user-verified game actor is clean-shaven, with shaved sides, a ponytail and a dark rigger jumpsuit. The new candidate follows that verified appearance.
- All 101 native game portraits in this review are protected, regardless of model or description differences. They have no replacement candidates, approval control or generation recipe.
- Frederick Ka Fai was incorrectly proposed for replacement despite having original game artwork. That decision was withdrawn after user correction. His four generated images are archived and excluded; the native portrait remains authoritative.
- Device surrogate bodies, undressed default actors, multi-person crowd effects and mixed-speaker labels do not establish a finished individual portrait. These qualifications are shown in the relevant profile.
- Wallace Koo's recovered SDU group body supplies uniform evidence only. His existing male pockmarked face follows explicit narration and was retained.

## Painted revision after style feedback

The initial 38 successful images were rejected for their finish: they followed low-detail model renders too closely and lacked the painted quality of the existing portraits. Their earlier ready grades were incorrect. They remain visible in version history as **rejected finish**, with their original QA records preserved for traceability.

The replacement workflow uses the existing painted character portrait as the editing base, with original painted game portraits as technique references. Raw 3D renders are never uploaded as generation references in this workflow. Their appearance details are translated into an individually written character brief, while the actual model images remain available alongside the candidate for inspection. Further local corrections can edit a verified, completed painted candidate belonging to the same character; small final edits use only that painting to preserve the face and finish.

The painted revision produced 38 images across the 25 characters, including 13 refinement passes. Frederick was subsequently excluded because his portrait is native game artwork; the remaining 24 latest candidates passed the individual visual check. Every output was checked against the existing painting, recovered model and character description. Additional passes corrected horn silhouettes, clothing coverage and hair while preserving the painted faces. Each latest candidate has its own visual assessment. Earlier attempts, exact prompts, reference roles, provider creation IDs and image hashes remain in candidate history. All requests use the existing Magnific Seedream 4.5 pipeline, with cost estimates before submission and paid IDs saved for recovery.

Sources and original per-character decisions are in `decisions-*.json`. The full review manifest is at `../../app/data/hk/model_portrait_review.json`; authoritative current recipes are in `painted-revision-recipes.json`. Candidate records and individual image assessments are at `../../app/data/hk/model_portrait_generation_jobs.json`. `validation.json` records the final counts, image checks and protected-file hashes.

## User review follow-up

The user reviewed all 24 replacement candidates: 23 were approved and Boat Driver was marked for a correction because her ears protruded through the hood. The exact reviewed images and hashes are recorded in `user-review-20260908.json`. Only Boat Driver receives a new local edit; the 23 approved images and all original review records remain unchanged. The corrected Boat Driver take subsequently received its own approval. All 24 latest candidates are now approved, and the complete review was archived at the user’s request.

## Validation

- 151 profiles have individual decisions; all 24 generation decisions have a completed, visually reviewed latest candidate.
- All current portraits, model references, generation references and candidate images decode successfully; the exact count is in `validation.json`.
- 151 live metadata/selection/voice/pack files match their pre-review hashes. Original portrait briefs, generated-art catalogue, selected portraits and prior review records are unchanged.
- Browser validation inspected all 151 profiles and all model variants, exercised saved notes/reload and approval/navigation, checked narrow-screen layout, and intercepted all 24 retake requests. New-candidate refresh and preservation of a manually selected historical take were also checked. No extra paid requests or live review writes were made by these tests.
- Eleven lifecycle tests cover generation/reference routing, painted-only references, candidate-base ownership, idempotent submission, saved-job recovery without a second charge, delayed provider download URLs, candidate-specific approval, invalid/cross-character reviews, interrupted submissions, native-art exclusions despite stale recipes, cancelled queued work, and native protection on the main Lab generation/pick/adopt routes, and the prevention of writes or generation after a review is archived.

The new images remain review candidates. No portrait was selected, installed or deployed by this work.
