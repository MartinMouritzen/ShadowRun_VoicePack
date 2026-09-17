# Keita portrait and Voice Lab fixes, 15 September 2026

## Portrait

Keita has no original game portrait. The selected custom portrait now has a visibly fuller face and neck and a broader upper body, against a blurred rainy neon street. His face and scalp have softer highlights while the character stays in focus. The setting follows the user's screenshot: steel exterior stairs, dark industrial frontage, cyan snack cart and magenta lighting. A bust portrait cannot demonstrate height.

The previous portrait's bald head, dark eyebrows, friendly manner and maintenance uniform informed the new design. The fuller-character text-only generation changes the precise facial geometry and pose. The subsequent blur and highlight edit preserves that character. Its exact image remains unreviewed by the user. Earlier portraits and review records are retained.

- Accepted master: `generation-7/imagen-nano-banana-unlimited.png`.
- Installed selection: `name_keita_neon_blur_20260915.png`.
- Fuller-character prompt: `prompt.txt`, original Google Nano Banana, 3:4, no uploaded references.
- Final blur and highlight edit: `prompt-blurred-background.txt`, original Google Nano Banana, 3:4, using generation 5 as its single image reference.
- Voice Lab retake recipe: `retake-prompt.txt`, using the new selected portrait as its likeness and build reference. Each generation record retains its actual inputs.
- Source screenshot: `street-reference.png`.
- Source interpretation: `source-notes.json`.
- Unlimited receipts and hashes are saved with each generation. All submitted jobs consumed zero paid credits. The task-local preparation helper reasserts minimization after the reference-upload UI and retains all original Unlimited guards.
- Generation 2 copied the screenshot's overhead perspective. Generation 3 established a suitable background but remained lean. Generation 4 did not visibly change the build. Generation 5 established the fuller character. Generation 6 was stopped before submission by the minimized-window check. Generation 7 applies the requested background blur and softer highlights and is selected; earlier alternatives are retained.

The normal portrait builder produced a 424 x 556 image. All 23 exact dialogue keys resolve to the same existing runtime filename in both the workspace and installed indexes. `pack-validation.json` records this check. `installation.json` records the installed hash and backup. The running game was not restarted; in-game rendering after restart still requires user verification.

## Custom portraits in the voice picker

The picker now uses `effPortrait`, the same portrait resolver used elsewhere in the Lab. This preserves native portrait precedence and displays the selected custom portrait. Browser checks cover custom selection changes, per-line picking, native portraits and the initials fallback. The current prompt, source information, model and reference selection were checked against an intercepted generation request, without generating through the paid API.

## Audio generation responsiveness

The recorded audio request in `audio-blocking-evidence.json` spent about 47 seconds waiting before the browser sent it. The actual request then completed in milliseconds. Long synchronous audio generation responses were occupying the browser's connections.

The frontend now runs at most three audio generation requests per page. Additional clicks queue in order. Take selection, playback and other API requests bypass that queue. Each queued request retains its clicked text, qualified output key, voice, stability and game. Failures release their slot. Generation labels distinguish running jobs from queued jobs without rebuilding the take controls. Navigation prompts while jobs remain pending, since queued work lives in the page. The limit does not coordinate separate browser tabs.

No server restart or change to the generation provider, take format, keeper semantics or runtime lookup was needed. A newly generated take still preserves an existing selected keeper.

## Validation and manual test

From `/home/mmo/dev/voices`:

```bash
node --test lab/test_take_refresh.cjs lab/test_voicepicker_language.cjs
VOICE_LAB_TEST_DIAGNOSTICS=1 node --test lab/test_take_refresh.cjs
PYTHONPATH=lab python3 -m unittest lab/test_take_state.py
python3 games/shadowrun/tools/test_dynamic_dialogue.py
python3 games/shadowrun/tools/test_bark_pack_pipeline.py
```

The tests cover nonblocking selection and playback, FIFO order, failed jobs, queued payload snapshots, unchanged take controls, game isolation, qualified variants and existing take refresh behavior. All 30 frontend checks and nine backend/pack checks pass, with the 28 take/queue checks also passing with diagnostics enabled. The pack integration encodes synthetic selected takes and verifies the resulting actor-qualified runtime index. It reports existing unclosed-file ResourceWarnings in the pack builder; assertions pass. Browser proof is recorded in `generation-queue-browser.json`; the synthetic server never calls a voice provider or writes game data. In that synthetic browser test, seven jobs were requested; three held connections open while keeper selection completed in 421 ms and audio playback started in 431 ms. All seven jobs subsequently completed, with a maximum of three concurrent requests. These timings include test polling and are not a production benchmark. The temporary server and verification browser were confirmed closed after testing.

Wait for any existing generation jobs to finish, then reload [Voice Lab, Keita](http://localhost:3719/lab/lab.html?game=srr-hk#name_keita). Open Browse voices and confirm the new portrait appears. Start several requested takes, then select and play an existing take while generation continues. Fourth and later pending requests show as queued until a slot becomes available. These manual generation clicks use the normal provider and its normal credits.

If the Lab is stopped, run `yarn dev` from `/home/mmo/dev/voices`, then open the same link. The user's running Lab was left running. Restart Shadowrun Hong Kong when ready to load the updated portrait.
