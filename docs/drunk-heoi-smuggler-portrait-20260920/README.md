# Drunk Heoi Smuggler portrait revision, 20 September 2026

Completed: new model-based portrait selected in Voice Lab and installed in the local game. Prior portraits, candidate approvals and user notes are preserved. The new candidate remains unreviewed by the user.

## Direction and result

User note on `name_drunkheoismuggler_7ba8b9c3.png`: "needs to look a lot more like the model".

The recovered `HongKong:HKPoor/HumanMalePoorCivilian3` model supplies the likeness and clothing: weathered angular face, swept-back black hair, full gray beard, dark brown coat, green fringed scarf and blue-teal shirt. The generated portrait uses a restrained painted finish and blurred Heoi street background. The paired scene actor association is documented in the existing portrait brief. No original game portrait exists for this character.

## Generation and validation

Magnific website Unlimited, Google Nano Banana 2, 2K Fast, 3:4, one reference and one image. The UI, request guard and server ledger confirmed Unlimited and zero paid credits. Actual output: 1792 x 2400. `prompt.txt`, `source-notes.json`, and `generation-1/` retain the recipe and receipts.

Visual review confirmed the key likeness and clothing details. An isolated run of the real portrait builder produced 424 x 556. Both exact dialogue keys match the existing workspace and installed runtime indexes. Browser checks passed for the selected image, custom portrait in the voice picker, model reference, correction notes and intercepted retake payload. No generation was submitted during validation. The owned test browser was closed.

`installation.json` records the installed backup and matching validated, workspace and installed hashes. Only this character's packed image was replaced. The game was not restarted, so live in-game rendering remains to be checked after restart.

## Inspect

Open http://localhost:3719/lab/lab.html?game=srr-hk#name_drunkheoismuggler and reload. Inspect the selected portrait, then Browse voices to see it in the picker. The portrait generator contains the updated prompt and model reference.

If the Lab is stopped, run `yarn dev` from `/home/mmo/dev/voices`, then open that URL. Restart Shadowrun Hong Kong when convenient and revisit the drunk smugglers in Heoi to inspect the in-game portrait.
