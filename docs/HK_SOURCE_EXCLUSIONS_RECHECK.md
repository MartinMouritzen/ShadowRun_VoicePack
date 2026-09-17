# Hong Kong: recheck of the six “Unspoken source text” entries

Rechecked 2026-09-06. The earlier review incorrectly created a cast member from an exclusion category and put a disabled “Review source” generation button on its lines. That profile has been removed. Each remaining exclusion is available through the working **Source exclusions (4)** button below the Voice Lab cast list, with its own reason and source evidence.

| Exact text | Decision | Evidence and resulting behavior |
|---|---|---|
| STUNNED! | Tutorial; generated | `a3_showdown_s1`, `MidRing_event_CrazedCivilian_TakeDown`: a knockout grenade takes down an actor tagged `CrazedCivilian`, then displays this status notification over that actor. The actor is the message anchor. The locked Tutorial voice now reads it. |
| Select a Decker to Jack In. | Tutorial; generated | A jackpoint instruction reported visible by the player. The extracted occurrence is in `a3_tsangtower_s1`, `Global_Fake_Jackpoints_LEGACY`, displayed over a nearby fake jackpoint prop. That occurrence is disabled; it is insufficient evidence to dismiss the player's observation or exclude the instruction everywhere. The exact message is now recorded under Tutorial. Its live display path still needs an in-game trace. |
| What the hell! Drop 'em! | Disabled guard dialogue | `SubBasement_HostileOnNonHostileJackIn_LEGACY`. Intended for the nearest `isSubBasementGuard`: Tsang Guard, Enforcer or Captain. The trigger cannot pass its normal event conditions. |
| Intruders! | Disabled guard dialogue | `Office_HostileOnNonHostileJackIn_LEGACY`. Intended for the nearest `isOfficeGuard`: Tsang Guard, Enforcer, Captain, Grenadier or Conjurer. The trigger cannot pass its normal event conditions. |
| Call for back up! | Disabled guard dialogue | `MagicLab_HostileOnNonHostileJackIn_LEGACY`. Intended for the nearest `isMagicLabGuard`: Tsang Guard, Enforcer, Captain or Grenadier. The trigger cannot pass its normal event conditions. |
| *ZAPPED* | Electrical sound-effect caption | Conversation `55381b9b3234318c0f004284`, node 14, the power outlet in Gobbet's trust mission. The node deals 10 damage, plays `HongKong:decker / Matrix_DumpShock`, and displays this caption in text style 2. Its description of the electrical injury and pain is already voiced by Narrator; that selected recording and installed clip were verified. |

## Reachability evidence

All four legacy triggers contain `Comparison (bool)` with the same false preset on both sides and `IsOrIsNot` index 0. Inspection of the installed `Assembly-CSharp.dll` established:

- `Shadowrun.Declare` declares index 0 as “is not” with integer value 0, and index 1 as “is” with value 1.
- `Math.BoolComparison` executes inequality for operator 0. Two identical false values therefore fail.
- `TsEnvironment.evaluateConditionList` requires every condition to pass; it exits on the first false result.
- `TsTrigger.ExternalExecuteTrigger` can bypass conditions. Searches across the installed `HongKong` and `hk_coda` data found each affected trigger name and ID only once, in its own definition. No external call referencing those triggers was found.

The four exact trigger IDs are `55a4069b3030311c1d003f38`, `5584e08c303031b4120001bc`, `5595ad57303031d402007886`, and `559b178c3030317c1b006c22`. The three guard lines remain excluded on this source evidence. The Decker instruction remains included because the player has observed it as an interface instruction; the disabled extracted occurrence is explicitly documented separately from that observation.

## Validation

- The durable review and both extracted metadata files agree: two fixed Tutorial messages and four exclusions. All 86 original Unknown reviews are retained.
- Eight bark-attribution tests and twelve Voice Lab attribution, coverage and synchronization checks passed.
- Headless testing of the running Voice Lab verified that exclusions never enter the cast, the separate view opens through both its link and its button, and each Tutorial message shows a selected keeper and enabled retake control. Intercepted retakes verified the exact keys, locked voice, edited text and direction prefix without buying duplicate audio.
- Generated both new Tutorial takes with Rachel Monroe (`mag_503`), using about eight Magnific credits total. Both are selected and match the expected voice and text hashes.
- Both new recordings and the existing outlet narration decode successfully, have non-silent audio, resolve through the built index, and match the installed OGG files byte for byte. The four excluded keys and their qualified variants are absent from the pack.
- The existing floating-text runtime hook supports the Tutorial keys. No new in-game playback test was performed; the observed Decker instruction's actual live trigger has not been captured.

Exact decisions, selected takes, clip durations, audio levels and verification details are in [HK_SOURCE_EXCLUSIONS_RECHECK.json](HK_SOURCE_EXCLUSIONS_RECHECK.json).
