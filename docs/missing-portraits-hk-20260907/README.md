# Missing Hong Kong portraits — 2026-09-07

Yang (Lawyer) was the only missing eligible portrait found across all **496 character profiles**. He is the newly separated Handsome Elf registry speaker in Spider Shen’s video call. Generated one individually researched image through the connected Magnific `gpt-2` pipeline (100 credits), inspected it against both root references, and registered it as **unreviewed** for the user.

The narrator specifies a tremendously handsome male elf, an immaculate expensive custom suit, and a head tilt with a mischievous grin. The suit palette, grooming and individual face are recorded as design choices, not invented source facts. There is no verified Yang 3D model. The four conversation-owner records refer to Spider Shen; those models were deliberately excluded.

- Portrait: `games/srr-hk/portraits_ai/name_yanglawyer_7c7a40a3.png`.
- Exact prompt, reference roles and source text: `reviewed-prompts.json`; also visible in Voice Lab.
- Root references: original HK Haldor Zaake-Hertling and Chris Dietsch portraits; painting technique only, without copying either identity.
- Review: `http://localhost:3719/lab/lab.html?game=srr-hk#portrait-identities`, **Not reviewed**, search **Yang**.
- Profile: `http://localhost:3719/lab/lab.html?game=srr-hk#name_yanglawyer`.

## Full inventory

`coverage.json` inventories every profile: 131 retain native portraits, 139 have generated designs, 59 have no dialogue portrait, 159 are written correspondence/BBS identities, six are devices, one is a mixed-source technical bucket with native portraits on the two actual speakers, and one is the non-humanoid servitor chorus. All active generated designs have usable files and all of their dialogue nodes have portrait scopes. 434 distinct artwork/reference files were decoded successfully. No eligible portrait remains missing. This is a portrait audit, not a claim of complete voice coverage or a replacement for the user’s outstanding portrait reviews.

## Runtime correction

The existing loader changed a scene Player’s portrait. Hong Kong’s `ShowNodeText` instead reads a separate `ConversationSpeaker` record for video callers such as Yang, so a generated image alone would not have appeared. `PortraitPatches.NodePrefix` now resolves the active registry or embedded speaker using the game’s source precedence, then clones only that invocation’s node and speaker to insert its exact-node portrait. The registry, source node, speaker name and scene owner are never rewritten. Native artwork remains protected.

The reflection bridge preserves compilation against Returns, whose older API lacks these HK fields. The plugin builds successfully and 32 routing/restoration/native-art checks pass, including the actual Yang node/registry IDs, registry-over-embedded precedence, source actor/tag precedence, absent registry records, fallback/embedded callers, missing image files and the disabled setting. The tests exercise DTO-style properties. No running Unity/game instance was interrupted.

## Validation and handoff

`lab-validation.json` verifies the unreviewed queue, reload position, image drawer, exact root references and prompt, and the correct brief/prompt/model/reference/selection payloads. Browser POSTs were intercepted; no extra generation or user approval was submitted. Existing portrait selections, casting and review decisions were preserved.

`pack-validation.json` verifies a complete isolated pack build, exact resized image pixels and exactly one Yang mapping: `node:54d55f873030311411003a6c_42`. No whole-conversation, actor-name or Spider Shen mapping was added. The ordinary local portrait pack was also rebuilt. The compiled loader and local portrait pack are ready; the installed game was not modified by this task. The new loader must be synchronized and the game restarted before testing this remote-caller change in gameplay.
