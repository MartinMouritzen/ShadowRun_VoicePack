# Template-variable variants

Shadowrun authors a line once and shows it several ways. "Greetings, young `$(l.race)`." is one
node that displays as human, elf, dwarf, ork or troll; "`$(l.he)` is right" is one node that
displays as he or she. Before this existed the lab dodged those: `spoken_overrides.json` rewrote
the sentence so the word never had to be said, which is why an ork player never once heard the
word "ork".

Now the same node is generated once per value and the plugin plays the one that matches the
playthrough.

## What varies, and what never can

A variable is expandable only if its value set is **closed**:

| Variable | Values |
|---|---|
| `l.race`, `l.metatype` | human, elf, dwarf, ork, troll |
| `l.he/him/his/hisher/man/guy/sir/honorific/freund`, `s.he/him/his` | male, female |
| `scene.badfantasy` (Aljernon) | 10 race x gender words: elfling, she-ork, he-troll, madam... |
| `scene.CafeSpecial` | 7 drinks, read out of the scene blobs |
| `scene.str_RedOrGreen` | 2 |
| `scene.numUnreadMessages` (HK computer narration) | 0 through 6, plus an explicit 7+ case |

`$(l.name)` is the player's typed name, and `$(story.date_*)` contains dates. Their rewrite rules
remain separate from the closed variants. HK's unread-message counter has a deliberate boundary:
zero through six are spoken explicitly, with singular "one unread message". Seven or more uses
"unread messages" only through its `#unreadmany` key. This is the user-requested overflow case.

## How it is built

`build_line_segments.py` re-derives every affected line once per value, through the *same*
derivation the generic take uses, and writes `variants.json`:

```json
{"segments": {"<segKey>": {"axes": ["race"], "v": {"human": "...", "elf": "..."}}}}
```

Two deliberate choices:

- **Overrides are bypassed for these lines.** The override *is* the dodge, so honouring it would
  produce five identical clips that all avoid the word.
- **A segment whose text still holds an unbounded variable after substitution is dropped** and
  keeps its generic take. Bypassing the override also discarded whatever dodge it applied to
  `$(l.name)` in the same sentence, and voicing that would read the token aloud. 12 segments.

Set `SRR_CONTENT_PACKS` to the game's `ContentPacks` directory to pick up the scene-string sets;
without it the gender and metatype axes still work, since those are engine constants.

`build_unread_message_variants.py` derives both computer readings in the main and bonus campaigns
from the extracted narrator lines. Run it directly to refresh only this family, preserving other
variants and scene sets. The full segment builder also calls it. The Voice Lab shows eight editable,
previewable rows per reading, with their own generation, retake and keeper controls. Variant edits,
voice overrides and narrator direction prefixes reach the generator. Duplicate campaign nodes
share recordings through the normal duplicate map.

## How it is keyed

- **Dialogue** (`<convoId>_<node>`): variant clips are `<key>#<variantId>`, where the id is the
  axis values joined by `.` in axis order - `elf`, `m`, `m.elf`. The plugin tries most specific
  first. A variable-bearing node ships only explicit variants; a plain key is used for ordinary
  lines. Unread-message IDs are `unread0` through `unread6` and `unreadmany`.
- **Speaker gender**: `$(s.he)` describes whoever is talking, not the player, but its recordings are
  also `#m` / `#f`. `tools/speaker_routes.py` writes a `#variant` route for those nodes so the plugin
  asks the game for `$(s.he)`. Without the route a female player heard "She nods" about a male smuggler.
- **Inspect** (`insp_<md5>`): keyed by the md5 of the **resolved** sentence. The plugin expands the
  raw text and hashes the result, so it needs to know nothing about which variable was involved.

## How the plugin picks

`Variants.cs` asks the game's public `Utilities.TextExpansion` to
expand `$(l.race)` and `$(l.he)` and uses whatever comes back, so the audio follows the same player
values as the words on screen. The game translates those words (`Localize.Strings.T`), so in French
it answers "il" and "elfe" while every clip is keyed in English. The plugin therefore switches
`Localize.Strings.culture` to `NONE` for the duration of its own call and restores it afterwards.
Before 1.10.2 it did not, and every variant was unresolved for players using another language.

It supplies the conversation listener, or the player character outside a
conversation. If the method is unreachable, variable-bearing lines stay silent.

For a pack key with an unread-message family, it expands `$(scene.numUnreadMessages)` afresh on
each lookup. Reading mail can change this counter without closing the conversation. Missing exact
recordings, unresolved variables and negative values stay silent. Only a resolved count above six
selects `#unreadmany`; an old plain-key recording cannot mask a missing variant.

On first resolution the log says which variant is in force:

```
variants: this playthrough is 'f.elf'
```

If it says `(unresolved - variable lines disabled)`, the expander could not be called from where
the plugin asked, and no variant clips will play. Counter playback logs the explicit selected key,
for example `variants: 54dcfec1303031bc0a006c6f_1#unread0`.

**The DLL only loads at game start.** Clips and the manifest hot-reload within ~2s, plugin code
does not - restart the game after installing a new `SRRVoices.dll`.
