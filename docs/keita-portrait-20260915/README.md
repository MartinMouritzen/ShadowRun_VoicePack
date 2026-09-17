# Keita portrait correction, 15 September 2026

Generated a new portrait from the recovered scene model's appearance, using Gin's native portrait only for painting technique. Keita has no native portrait. The new portrait replaces the invented cap, hair and apron with a bald head, angular face, gray-blue maintenance coverall, white undershirt and clipped ID badge.

## Result

- Full-resolution master: `../../../srr-hk/portraits_ai/name_keita_model_20260915.png` (864 x 1184).
- Windows preview: `windows-preview/keita-new.png`.
- Generator: original Google Nano Banana through Magnific website Unlimited, one image, creation `4RTuqfo9Aa`, zero paid credits.
- Previous files, reviews and selections are backed up under `before/`. The old portrait remains in Voice Lab's picker. The new portrait's human review is unreviewed; no previous approval was transferred.
- `prompt.txt`, `source-notes.json` and `generation-1/` retain the generation evidence.

## Validation and installation

`voice-lab-validation.json` records the selected portrait loading, model reference loading, corrected brief, prompt, reference order and intercepted retake request. Browser checks used minimized native Windows Chrome with hardware verification, a shared graphics lease, 1280 x 720 viewport, 15 fps budget and bounded cleanup. Validation submitted no generation or data writes. The existing user-owned Lab server was left running.

`pack-validation.json` records the standard portrait builder's isolated Keita build at 424 x 556 and all 23 exact dialogue keys matching both the repository and installed indexes. `installation.json` records the installed portrait, its backup, and matching validated, workspace and installed SHA-256 hashes. No plugin or runtime code changed. Live game rendering was not exercised, and the game was not closed or restarted.

## Review and test

Open [Keita in Voice Lab](http://localhost:3719/lab/lab.html?game=srr-hk#name_keita). Reload an already open Lab tab. Compare the selected portrait with Game model, or open Generate to inspect the corrected brief and prompt.

If Voice Lab is stopped, run `yarn dev` from `/home/mmo/dev/voices`, then open the link above. The validation check can be repeated with `node games/shadowrun/docs/keita-portrait-20260915/validate-ui.mjs` from that directory; its generation request is intercepted.

Restart Shadowrun: Hong Kong, load Whampoa Garden and speak to Keita to see the installed portrait. The prior installed file is backed up under the game's `VoicesBackups/keita-portrait-20260915T135001Z/` directory.
