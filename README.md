# Shadowrun Trilogy: AI Voice Packs

Full AI-generated voice acting for the **Shadowrun Returns trilogy** — three isolated voice packs, one per game:

| Pack | Game | Content packs |
|---|---|---|
| **Dead Man's Switch** | Shadowrun Returns | `dead_man_switch` |
| **Dragonfall** | Shadowrun: Dragonfall — Director's Cut | `DragonfallExtended` |
| **Hong Kong** | Shadowrun: Hong Kong — Extended Edition | `HongKong` + `hk_coda` (bonus campaign) |

A BepInEx plugin plays voiced dialogue, narration, inspect one-liners, terminal readouts, and combat barks in-game. A companion "Voice Lab" web app (a single tabbed shell across all three games) is used to cast voices and generate/audition every line.

Each game is shipped as **its own release / Nexus mod** — same repo, separate distributions.

> Fan project. Not affiliated with Harebrained Schemes or Paradox. Shadowrun is a trademark of its respective owners. This repo contains the tooling, data, and plugin; the generated audio is distributed as separate per-game releases.

## What it does

- **Every cast character speaks**, including the narrator game-wide (all `{{GM}}` narration, even inside un-cast characters' lines).
- **Inspect one-liners** ("examine object" descriptions) are voiced by the narrator.
- **Combat barks** (lines actors shout in a fight) are voiced per speaker, and spoken when the bubble
  actually appears: a scene action that holds its text back by a few seconds holds the voice back too,
  so two characters staged as a back-and-forth are no longer shouted over each other at once.
- **Terminals / machines** use local Windows SAPI voices (David / Zira / Mark) for a synthetic feel, at zero API cost.
- Segmented lines play in order (narrator, then character) with a natural beat between voice swaps.
- Config toggles to enable/disable inspect voicing and combat-bark voicing independently (both default on).
- **Borderless fullscreen (default on)**, so the game stops minimizing every time it loses focus. Toggle it in-game from the options panel, or with `BorderlessFullscreen` in the config. See [docs/BORDERLESS.md](docs/BORDERLESS.md) for all three Shadowrun games and the launch-option fallback.

## Repo layout

| Path | What |
|---|---|
| `plugin/SRRVoices/` | The BepInEx 5 (win_x86) plugin: conversation/inspect/bark Harmony patches, OGG streaming voice player, borderless window. `bin/SRRVoices.dll` is the built plugin (shared across all three games — the ShadowrunDTO schema is identical). |
| `app/` | Shadowrun data and generated audio consumed by the repository-wide integrated Voice Lab at `../../lab/lab.html`. Casting, dialogue, combat barks, take management, and generation live in that single UI. |
| `app/data/<game>/` | Per-game content + casting state: `characters.json`, `barks.json`, `inspect.json`, `scene_actors.json`, `picks.json`, `takes.json`, `line_segments.json`, etc. `<game>` is `dms`, `dragonfall`, or `hk`. |
| `app/data/` (root) | Shared voice catalog + ElevenLabs account state: `el_voices.json`, `magnific_voices.json`, `protected_voices.json`, `voice_slots.json`. |
| `app/audio/<game>/` | Per-game generated take audio (not in git). |
| `tools/` | Extraction (`extract_game.py`, `extract_extras_game.py`, `extract_bark_speakers.py`), per-game voicepack build (`build_voicepack.py <game>`), per-game install (`sync_to_game.sh <game>`, `build_dist.sh <game>`, `install.ps1 -Game <game>`). |
| `voicepack/<game>/` | Per-game `voicepack.index` / `voicepack.json` manifests (the OGG clips ship in each game's Release). |
| `docs/` | Plugin plan and notes. |

## Voice Lab

Run `yarn dev [port]` (default 3717, or `./app/serve.sh` / `python3 app/server.py` directly) and open `lab.html`. The top nav switches between the three games and between the **Characters** and **Combat Barks** views; the active game is carried in the `?game=` query param. The ElevenLabs/Magnific voice catalog is shared across all three games; casting, takes, and generated audio are isolated per game.

In the integrated Voice Lab, the Narrator page also lists inspection descriptions, and the Tutorial
page lists engine help popups. These sections support text edits, explicit variants, voice overrides,
previewing and selecting takes, and generation with the character's direction prefix. Tutorial audio
uses the Tutorial casting even though its historical take-storage bucket is `narrator`.

## Optional Tyranny narrator

Each game has an independent optional narrator project in Voice Lab:
`srr-hk-tyranny-narrator`, `srr-dragonfall-tyranny-narrator`, and
`srr-dms-tyranny-narrator`. They use Tyranny's local Elias Thornwell voice. Their
casting, edits, takes and keepers are separate from the normal packs. Narration,
inspection descriptions, loading screens and endings are included; character
dialogue and the separately cast tutorial voice retain their normal recordings.

From `/home/mmo/dev/voices`, refresh the source snapshots and register the local
generation queue with:

```sh
python3 games/shadowrun/tools/prepare_optional_narrator.py all --enqueue
python3 lab/tools/local_voice.py start 1
```

The existing Voice Lab server on port 3719 must already be running. Review the
projects in [Voice Lab](http://localhost:3719/lab/lab.html?game=srr-hk-tyranny-narrator#narrator)
and manage progress on [Local queue](http://localhost:3719/lab/local-queue.html).
Source refreshes preserve optional takes and manual text edits. After editing
source extraction, refresh the projects again and rebuild the matching main pack.

Check coverage or create a complete optional archive, substituting `dragonfall`
or `dms` for `hk` as needed:

```sh
python3 games/shadowrun/tools/build_optional_narrator.py hk --report
python3 games/shadowrun/tools/build_voicepack.py hk
python3 games/shadowrun/tools/build_optional_narrator.py hk --dist /path/to/hk-tyranny-narrator.zip
```

Archive creation requires every narrator recording, current selected takes,
matching main-pack source metadata, and complete main-game coverage. Builds
resume from verified encoded clips if the bounded audio-processing window ends.
`--allow-partial` builds complete available sequences for local testing only and
cannot be combined with `--dist`. Building does not install or publish the add-on.

Publish each completed archive as an **Optional file** on that game's existing
Nexus page. Its file description should explain the contents and installation:

> Replaces narration with the narrator used by the Tyranny voice pack. Requires
> the matching main voice pack. Includes the compatible plugin. Close the game and
> extract into the game folder after installing the main pack, replacing files when prompted.
> To restore the default narrator, remove only
> BepInEx/plugins/SRRVoices/voicepack/narrator.

The add-on contains its own audio and index under `voicepack/narrator/`. It never
overwrites the default recordings or manifest. The plugin checks the original
clip for each replacement, so changed main-pack lines safely retain the default
narrator until a matching add-on update is installed. Keep version changes in
the Nexus changelog. Upload only after generation and validation are complete.

For an explicitly requested optional release against an already published main file,
use its downloaded `voicepack.json`, `voicepack.index` and `archive-members.json`
(archive paths and uncompressed sizes) as the reference:

```sh
python3 games/shadowrun/tools/release_optional_narrator.py hk \
  --reference /path/to/published-main-metadata --dist /path/to/hk-tyranny-narrator.zip
```

This path requires every optional narrator take and validates the published layout.
It preserves the published character recordings, includes SRRVoices 1.10.2 and does
not replace the main index. Where the published pack keeps a generic clip beside its
gender or metatype variants, the narrator in that clip is replaced too. Lines that
describe the speaker ("She nods") get a route, so they follow the speaker and not the player. Dragonfall's missing explicit variant sequences can use
verified, identical existing character recordings alongside the new narration.
These additions require the exact published index hash and disappear when the add-on
is removed. Existing main-game coverage limitations remain recorded in the release
audit; this does not certify or publish a newly complete main pack. The October 2026
add-ons target Hong Kong 1.0.2, Dragonfall 1.0.2 and Returns 1.8.

## Mapping a game's conversations

```
python3 tools/extract_game.py        "<ContentPacks dir>" app/data/<game> <pack1[,pack2,...]>
python3 tools/extract_extras_game.py "<ContentPacks dir>" app/data/<game> <pack1[,pack2,...]>
python3 tools/extract_bark_speakers.py "<ContentPacks dir>" app/data/<game> <pack1[,pack2,...]> [--apply-fixed]
python3 tools/build_dialogue_context.py "<ContentPacks dir>" app/data/<game> <pack1[,pack2,...]>
```

`extract_game.py` writes `characters.json` (attributed dialogue). `extract_extras_game.py` writes `barks.json`, `inspect.json`, and `scene_actors.json`. `build_dialogue_context.py` writes the `nodes.json` and `context.json` that Voice Lab uses to show the real preceding line, player choice, and following branch; it reads `ConversationLink.nextNodeIndex`, materializes embedded player choices, and collapses silent control nodes. `extract_bark_speakers.py` is the authoritative second pass for actor-targeted barks: it records proven fixed speakers separately from runtime-dependent `Triggering Actor` and numbered Player-party-slot speakers in `bark_speakers.json`. `--apply-fixed` updates only the proven fixed entries in `barks.json`; dynamic candidates come from the reviewed per-game `bark_party_candidates.json`. Char sheets are read from all packs; conversations/scenes only from the listed packs. Example for Hong Kong: `... "<...>/SRHK_Data/StreamingAssets/ContentPacks" app/data/hk HongKong,hk_coda`.

Hong Kong's [line-by-line Unknown review](docs/HK_UNKNOWN_BARK_REVIEW.md) is stored in
`app/data/hk/bark_attribution_reviews.json`. The second pass overlays these audited decisions,
including scene-tag targets, multiple speakers sharing one text, unnamed roles, unresolved actor
references and unspoken captions. With a review file, `--apply-fixed` also applies those statuses
and source evidence to `barks.json`. Voice Lab displays the evidence and every eligible runtime
variant; generation and pack builds exclude generic runtime fallback takes.

### Attribution safety

Actorless conversation nodes are never allowed to borrow a trigger actor from another scene. A
trigger is accepted only when the conversation's `<scene>-<label>` prefix exactly matches the
scene that binds it; ambiguous or cross-scene bindings stay in the top-level `unattributed` bucket.
Voice Lab renders that bucket as **Attribution Review**, with casting and generation disabled.

Speaker attribution is independently checked at every expensive or shippable boundary:

1. `tools/gen_batch.py` removes contradictory or wrong-owner jobs before calculating cost.
2. `lab/server.py` repeats the check before any provider request, covering the browser and direct
   API callers.
3. `tools/build_voicepack.py` refuses selected keepers for the same flagged segments, so historical
   wrong-speaker audio cannot enter a release.

The conservative check compares character gender metadata with speaker-directed `{{GM}}` stage
directions and verifies that the requested take bucket owns the dialogue node. Correct the owner in
the extraction/reattribution data whenever possible. A genuine writing exception may be explicitly
reviewed in `app/data/<game>/attribution_reviews.json` as
`{"<convo>_<node>": {"owner": "<character-id>", "status": "confirmed"}}`; reviews are
owner-specific and stop applying automatically if the line moves.

Dynamic takes use an `@<runtime-actor>` qualifier. For floating barks that is
`bark_<hash>@<actor>`; for conversation nodes sourced from numbered party spawners it is
`<conversation>_<node>@<actor>`. At playback the plugin resolves the actor the game actually put in
that slot and selects the matching qualified take. Conversation nodes deliberately have no generic
fallback: every eligible party member is shown on their own Voice Lab page and must be voiced, so a
single wrong voice cannot silently stand in for several valid party compositions.

All three games are already mapped. Both extractors **refuse to overwrite existing output** (pass `--force` to re-map) so a re-run can't destroy the manual attribution corrections layered onto `app/data/dms/` (Tweaker split, Ghoul→Jake, Player-1, etc.).

Hong Kong's engine help bodies are extracted with `tools/extract_tutorials.py hk <resources.assets>
--write`; the reviewed method and text list is `tools/tutorial_keep_hk.json`. The extractor reads
multiline popup literals from the adjacent `Managed/Assembly-CSharp.dll`. Museum price-label speech
is resolved from the scene's constant integer values by `tools/resolve_museum_prices.py`; the source
evidence is recorded in [docs/HK_MUSEUM_PRICE_SPEECH.json](docs/HK_MUSEUM_PRICE_SPEECH.json).

## Auditing voice coverage

After building a pack, run `python3 tools/audit_coverage.py hk --output coverage.json`. This checks
every extracted runtime key, including characters without voices or takes, explicit speaker/text
variants, loading screens, endings, inspections and help tutorials. It also reports unresolved player
speaker cases and forbidden generic fallback keys, and exits with status 1 while coverage is incomplete.
The locked generation queue alone is insufficient: it deliberately skips unlocked profiles.
The Hong Kong Voice Lab exposes the same audit through **Game coverage** below the cast list.
It includes missing audio files, unconfigured player speaker cases, links to each visible line,
and a separate check for required local mod-loader files.

Use `tools/audit_voicepack.py hk --json` to check the actual audio and manifest integrity separately.
The current Hong Kong findings and exact remaining keys are recorded in
[docs/HK_FULL_VOICE_COVERAGE.md](docs/HK_FULL_VOICE_COVERAGE.md).

## Installing (players)

Distributed as **one self-contained ZIP** (bundles BepInEx). The same file covers both install paths:

1. **Vortex — one click.** Click the green **Mod Manager Download** on Nexus. Works in **stock Vortex with no extra setup** for a game Vortex already manages: the ZIP includes a `dinput8.dll` marker that triggers Vortex's built-in "dinput" installer to deploy everything to the game root (copy-only, so it doesn't rewrite our config or rename the mod). There is a one-time "this mod contains a .dll, continue?" security prompt. No custom Vortex extension is needed for a game with built-in Vortex support (e.g. Shadowrun Returns). See `tools/build_dist.sh` for why the marker matters — do not remove it.
2. **Manual.** Extract the ZIP's contents into the game folder (the one with the game's `.exe`); you end up with `winhttp.dll` + `BepInEx/` next to it.

> **Not distributed on Nexus: a double-click `.exe` installer.** Nexus flags/rejects `.exe` uploads regardless, so the installer is not a Nexus download. The ZIP covers both install paths cleanly, so it isn't needed. (`tools/build_installer.sh <game>` can still build one locally if you ever distribute off-Nexus, e.g. a GitHub release.)

> Note on Dragonfall / Hong Kong: those have **no** built-in Vortex support, so the marker alone can't help — Vortex wouldn't recognise the game. Those would need the game extension in `vortex/` published as a community extension for Vortex to manage them at all; the manual ZIP always works regardless.

## Building & installing a pack (per game)

```
python3 tools/build_voicepack.py <game> # export selected takes -> voicepack/<game>/
bash tools/build_dist.sh      <game>   # assemble dist/<game>/ (BepInEx + plugin + voicepack)
powershell -File tools/install.ps1 -Game <game>   # install into the game folder
```

Or, from the running lab, hit **⇩ Sync to game** — it runs `sync_to_game.sh <game>` for the active game.

`plugin/build.sh` compiles the plugin against the game's managed DLLs + HarmonyX via the Windows `csc.exe`. Output: `plugin/SRRVoices/bin/SRRVoices.dll`.

## Notes

- Voices generated at ElevenLabs `eleven_v3` stability 0 (Creative) for expressiveness, with retakes where needed.
- The generated audio (raw takes + OGG voicepack) is **not** in git; grab it from each game's Release.
- No API keys are included. `server.py` reads a local `.elevenlabs.key` (gitignored).

## License

The original source code, tooling, documentation, and project-authored metadata in this repository
are available under the [MIT License](LICENSE).

This license does not grant rights to Shadowrun game content, trademarks, third-party libraries or
binaries, voice-provider models or services, or generated audio distributed separately from this
repository. Those remain subject to their respective owners' licenses and terms.
