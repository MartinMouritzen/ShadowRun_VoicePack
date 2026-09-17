# Cached conversation-owner portrait fix

## Follow-up: actual Harmony argument handoff

The first installed correction still failed in-game. The subsequent game log
confirmed `portrait(record)` resolved the Captain's generated name, while Unity's
`output_log.txt` showed the original `ShowNodeText` still reading
`generic_static_blank`. The installed HarmonyX supplies `__args` as a snapshot:
replacing its first entry does not replace the original method's node argument.

`NodeHookPrefix` now explicitly writes that replacement through a
`ref ConversationNode node` argument. This covers inherited and explicit remote
speaker clones, while preserving the original shared source records.

`plugin/tests/run_portrait_harmony_tests.sh` uses the actual installed HarmonyX
DLLs with a small display-method fixture, without launching Unity. All 56 checks
pass. Its `--old-handoff` negative control fails at the display assertion with a
blank portrait, reproducing the reported failure. The .NET 3.5 standalone suite
also passes all 51 checks, and the full plugin rebuild succeeds. The integration
fixture runs under Windows .NET 4; it is not a live Unity rendering test.

The corrected rebuild is installed and hash-verified. `handoff-install.json`
records the new backup and installed hash, superseding the initial installation
details below. A full game restart is required. Live rendering remains unverified.

Reported scene: Yellow Lotus Captain, “You're in the wrong neighborhood,
tourist-boy. You and all your little tourist friends.” Node
`54d3f034323437f057003738_1`.

The installed log recorded the exact-node portrait assignment and voice playback.
The selected image (`name_yellowlotuscaptain_77e5c870.png`) was present in the
Voice Lab; its packed image was byte-identical to the installed PNG. This was
not missing artwork or missing line attribution.

Inspection of the installed Hong Kong `ConversationManager.ShowNodeText` showed
that its third argument is a cached `ConversationSpeaker`. When no scene source,
registry ID or embedded override is specified, the game prefers that cached
record's portrait over `Player.portraitName`. Updating only the Player therefore
leaves the displayed portrait blank. `GetConversationSpeakerFromPlayer` copies
the portrait string; it does not retain a live link to the Player.

`NodeArgumentsPrefix` now routes this inherited record through the existing
invocation-local speaker/node cloning path. It preserves explicit scene, registry
and embedded source precedence, native portraits, the cached record and source
node. Actor-qualified exact-node designs take precedence for shared dialogue.
Returns' two-argument method and HK's null third argument retain Player routing.
Successful record assignments now emit `portrait(record)` diagnostics.

## Scope audit

`audit.json` records a read-only scan of the installed HongKong and hk_coda
conversation protobufs using `decode_node_source`, cross-referenced with the
local portrait index and Voice Lab character ownership.

- 1,430 unqualified mapped nodes across 81 character entries use inherited
  speaker resolution and may be affected when a cached speaker is present.
- A further 10 actor-qualified mappings cover five inherited-source nodes.
- 264 unqualified mapped nodes use explicit scene sources; 157 use registry
  speakers. Those routes remain supported.
- All 1,927 pack rows (1,861 node mappings and 66 actor mappings) reference
  existing image files.

These are potentially affected source routes, not observations of 81 in-game
failures. Voice Lab prompt and selected-image HTTP endpoints both returned 200.
No portrait selection, generation, voice take, keeper or pack metadata changed.
The existing Lab already exposes the correct selected image and exact variants;
the correction is confined to how the runtime consumes them.

## Validation and handoff

- 51 portrait regression checks passed, including the Captain's cached owner,
  no scene owner, native/fallback records, missing files, unmapped next nodes,
  source precedence, shared-record isolation, actor-qualified designs, disabled
  portraits and the older method signature.
- The full .NET 3.5/x86 plugin compiled successfully to
  `plugin/SRRVoices/bin/SRRVoices.dll`.
- No game/editor/browser graphics job was launched. Live in-game display remains
  unverified.
- Following the user's standing authorization to apply fixes to their game, the
  validated DLL was installed into Hong Kong's `BepInEx/plugins/SRRVoices`.
  Installed SHA-256: `3e289d6a186ecb2e70c49ec4db056ade5ef8632c5430ac686789d62775780671`.
  The previous DLL is backed up at
  `BepInEx/backups/portrait-owner-fix-20260909-203659/SRRVoices.dll`.
  A running game must be fully restarted to load the updated plugin.
