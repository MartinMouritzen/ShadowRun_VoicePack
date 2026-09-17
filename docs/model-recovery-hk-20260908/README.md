# Hong Kong character model recovery — 8 September 2026

Audited every character record and current Voice Lab profile in Hong Kong and the bonus campaign, including native-portrait characters, split identities, and bark speakers. The union contains **522 profiles**. Installed source inspection covered **1,826 actor placements** and **1,972 effect/interaction props**.

**151 previously missing profiles now have rendered model references.** Together with 194 existing profiles, this gives 345 profiles with 366 model/encounter entries. Forty-one portrait briefs gained a reference; 27 are eligible portrait designs and now select the recovered reference for the next retake. These are references, not new painted portraits. Existing selections and human verdicts are preserved; the 27 designs are marked for another model comparison.

The Voice Lab’s **Character models** page provides search, a previously-missing filter, recovered profiles, all profiles, and the 11 speakers with no physical body. Character pages show enlarged front/detail/back views, appearance components, source notes and scene placements. Group or inferred references are labeled in the audit, model cards, generation source panel, and portrait review page.

## Why models were missed

- Modular `Seattle:Core/...` bodies require the actor’s skin/hair/beard/horns code and equipped outfit. An empty base prefab was previously treated as a missing model.
- Equipment can be inherited from sheets before scene equipment is applied. Runtime loads sheets by filename, even when their internal ID is stale (X-Floh’s Lv7 sheet still says Lv1).
- Modular outfit meshes can carry a separate race/body scale. The renderer now follows `SkinnedMeshTools.ProcessBonedObject` and `SkinnedMeshCombiner` in retaining that scale while resetting position and rotation.
- Scene-variable display names, conversation ownership, renamed identities and companion labels prevented actor matching.
- Some crowds and civilians live inside map VFX/scenery prefabs, outside the CharacterInstance inventory.
- Unqualified prefab names require the runtime `charprefabschema` lookup. Some typed assets also share names with a mesh or texture; untyped loading found the wrong asset.
- Some briefs had no file even though the stock model-render cache already contained it.

Smuggler’s actor is `54c95ab4303031041b003010` in `hk_hub`: appearance `s4h6c4`, outfit `NPC_HK_Tech_RiggerJumpsuit`. The recovered model matches the supplied screenshot: tied-back dark hair, shaved sides, clean-shaven face, dark jumpsuit and straps. The written description explicitly mentions a beard and colorful clothes, conflicting with the visible model. His former portrait followed that prose. The new default recipe uses the game model for appearance and other paintings only for technique.

## Qualified references

These profiles gained useful source references without asserting an unsupported individual face:

- **Old Ship Inhabitant**: The TrashTalk conversation belongs to map interaction 5530558b323431c41a003ff8. Its adjacent fire barrel (55305499323431c41a003ff4), 1.41 map units away, instantiates CrowdBarrelFire. That effect contains two men and a woman. The hooded, grey-bearded male mesh is the age-consistent reference for this speaker. This individual assignment is inferred from the narrated age and the visible group, not an actor-ID binding.
- **Young Ship Inhabitant**: The TrashTalk conversation belongs to map interaction 5530558b323431c41a003ff8. Its adjacent fire barrel (55305499323431c41a003ff4), 1.41 map units away, instantiates CrowdBarrelFire. That effect contains two men and a woman. The short-haired, clean-shaven male mesh is the age-consistent reference for this speaker. This individual assignment is inferred from the narrated age and the visible group, not an actor-ID binding.
- **Wallace Koo**: Encounter-group reference: all three SDU Trap Mage actors in the Station Run trap use the same HumanFemaleSDU prefab. The narration identifies Koo as the male mage in the centre of this group; it does not bind his speaker ID to an individual actor. Use this as the group’s hood/armour reference, not proof of his individual face or gender.
- **Chorus of Servitors**: The narration explicitly identifies the servitor creatures as a chorus. The queen’s chamber places ranged and melee servitor actors using these two original creature models; no single humanoid face represents the chorus.
- **Drunk Heoi Smuggler**: The second member of the paired Transient3_Smuggler1/2 actors is labelled Transient. The dialogue identifies him as the first smuggler’s drunken companion; this association uses the paired scene labels and their adjacent placement.
- **Grendel resident by the fire barrel**: The bark targets map anchor 55270597306364f817002c76 in a2_grendel_s1; the associated effect prop 5522ca55306364340f0016a3 is 1.21 map units away and instantiates CrowdBarrelFire. The source identifies the crowd, but does not identify which member speaks. All people in this effect are available as group references; none is asserted to be the individual speaker.
- **Grendel resident in the large crowd**: The bark targets map anchor 552705ee306364f817002c7d in a2_grendel_s1; the associated effect prop 55c9202e306364c420004b3b is 2.98 map units away and instantiates CrowdUmbrellaLarge. The source identifies the crowd, but does not identify which member speaks. All people in this effect are available as group references; none is asserted to be the individual speaker.
- **Grendel resident in the second small crowd**: The bark targets map anchor 552705bf306364f817002c79 in a2_grendel_s1; the associated effect prop 551dba78306364101f0055ae is 1.00 map units away and instantiates CrowdUmbrellaMed. The source identifies the crowd, but does not identify which member speaks. All people in this effect are available as group references; none is asserted to be the individual speaker.
- **Grendel resident in the first small crowd**: The bark targets map anchor 552705db306364f817002c7b in a2_grendel_s1; the associated effect prop 5522c9c4306364340f0016a2 is 0.85 map units away and instantiates CrowdUmbrellaMed. The source identifies the crowd, but does not identify which member speaks. All people in this effect are available as group references; none is asserted to be the individual speaker.
- **Shangri-La waiting woman**: The bark targets map anchor 55c93f733234315019006e65 in a2_shangrila_s1; the associated effect prop 55c90e51393165a0100075d0 is 1.19 map units away and instantiates CivilianSittingChair3. The nearest seated civilian is a female elf. This association is inferred from the LonelyLady anchor and spatial placement, not an actor-ID binding.

## Speakers without a physical body

Installed campaign scenes, maps, portrait codes and prefab names were checked. These 11 speakers use recordings, screens, communication devices or invisible anchors; assigning an unrelated person’s body would create a false match.

- **Officer on Megaphone**: The explicitly referenced actor is Seattle:Objects/InvisibleActor. No individual officer body is assigned to this megaphone speaker.
- **Johnathan Chou**: Interview subject inside a narrated news video; no physical actor or dedicated prefab in the installed source.
- **Josephine Tsang**: Appears in narrated recordings/broadcasts. No Josephine actor, portrait-code body, or dedicated character prefab exists in the installed scene/map/schema inventory.
- **Mr. Drake**: Speaks through screens and a commlink. The speaker registry supplies an identity, not a scene body; no matching actor or dedicated prefab exists in the installed source.
- **Sunny Cheung**: Newscaster on narrated broadcasts. The dock scene’s Newscaster is an invisible speaker anchor, not a visible body.
- **Mitsuhama Corporate Operator**: Telephone operator heard through the call; no physical actor or dedicated prefab in the installed source.
- **Keung Ha**: Voice transmitted by Reliable Matthew’s hover drone. The drone is the device carrying his voice, not Keung Ha’s body.
- **Meng-kai Seow**: Only depicted in a narrated video message. No physical actor or dedicated prefab was found in either campaign’s scenes/maps or the prefab schema.
- **Chow-sang Tsui**: Interview subject inside a narrated news video; no physical actor or dedicated prefab in the installed source.
- **Yang (Lawyer)**: Seen only through Spider Shen’s narrated video call. The conversation owner is Shen; assigning Shen’s actor to his lawyer would be incorrect.
- **Whistleblower radio control**: Radio replies are attached to communication pylons, with no individual controller body.

Other entries without a model are 159 written sources, two devices, three narrator/empty speaker records, one tutorial record and one runtime-target bucket. There are no unclassified missing profiles in this audit. “Recovered” means a documented source reference is available; it does not mean every speaker has a uniquely identifiable face. Authored placements that supply no clothing are identified as possible undressed/template states in the preview.

## Reproduction and validation

Run from the voices workspace with the Steam installation available at the path configured in `tools/character_model_sources.py`:

```sh
python3 games/shadowrun/tools/character_model_sources.py
python3 games/shadowrun/tools/render_modular_models.py
python3 games/shadowrun/tools/render_scene_models.py
python3 games/shadowrun/tools/build_character_models.py
python3 games/shadowrun/tools/validate_character_models.py
python3 lab/tools/check_character_models_ui.py
```

Stock character renders are retained in `docs/portrait-review-hk/models`. The additional stock prefab list is recorded in `needed-prefabs.json`; `render_portrait_models.py --models ...` can rebuild these. `render-index.json` combines stock, modular and scenery references. The dated before-snapshots preserve the original inventory and portrait recipes. `lab-cast-before.json` is the complete ready Voice Lab cast, including barks; the UI validator checks the current cast is covered.

Extraction follows the installed DTO fields and runtime `Player.Initialize`, `PlayerInventory.LoadEquipmentSheetFromDef`, `PlayerInventory.addEquipment`, `OutfitManager`, `PortraitManager`, `SkinnedMeshTools`, `SkinnedMeshCombiner`, and `Constants` behavior. Scene PropInstances use field 4; map PropInstances use field 8. Actor appearance override is field 42, portrait field 40, equipment-sheet IDs field 3, scene equipment field 5. Outfit texture/prefab and coverage flags are retained with source filenames. Last outfit in sheet-then-scene order wins. Available outfit prerequisites were checked for compatibility with the modular humanoid actors. These previews render the actual mesh/diffuse textures offscreen in bind pose; they are not screenshots of runtime animation or lighting.

`validation.json` records source re-extraction, file decoding, actor/render associations, generation-reference ordering, normal rebuild idempotence, and preserved routing/review fields. `ui-validation.json` covers every recovered profile, model dialogs and notes, filters, portrait-review visibility, and all 27 generation request payloads. Generation requests are intercepted before reaching the server; no generation quota is used.

Portrait picks, generation history, voice picks/takes, review verdicts, and the already-built portrait pack are hashed across validation. Runtime actor/node keys, eligibility and scope are compared with the before-snapshot. No voice data or runtime playback behavior changed. No new painted portraits were generated, selected or deployed. Correcting the 27 painted designs is subsequent portrait work.
