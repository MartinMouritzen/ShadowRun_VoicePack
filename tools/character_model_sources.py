"""Installed HK actor appearance evidence, including modular bodies and map props.

DTO field numbers and dressing rules are verified against the installed
ShadowrunDTO, OutfitManager and PortraitManager. No dialogue/casting data is edited.
"""
import hashlib
import json
import re
import struct
from pathlib import Path

from extract_bark_speakers import fields, sub, subs, text

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / 'games/shadowrun/app/data/hk'
OUT = ROOT / 'games/shadowrun/docs/model-recovery-hk-20260908'
INSTALL = Path('/mnt/c/Program Files (x86)/Steam/steamapps/common/Shadowrun Hong Kong')
CONTENT = INSTALL / 'SRHK_Data/StreamingAssets/ContentPacks'
ASSETS = INSTALL / 'SRHK_Data/StreamingAssets/standalone'


def load(path):
    return json.loads(path.read_text())


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def number(message, field, default=0):
    return next((v for k, w, v in fields(message) if k == field and w == 0), default)


def norm(value):
    return re.sub(r'[^a-z0-9]', '', (value or '').lower())


def position(prop):
    return [next((struct.unpack('<f', v)[0] for k, w, v in fields(sub(prop, 2) or b'')
                  if k == axis and w == 5), 0) for axis in (1, 2, 3)]


def inventory():
    items, sheets, codes, equipment_sheets = {}, {}, {}, {}
    # Game-specific records take precedence over common/base content.
    paths = sorted(CONTENT.iterdir(), key=lambda p: (p.name in ('HongKong', 'hk_coda'), p.name))
    for pack in paths:
        for path in sorted((pack / 'data/items').glob('*.item.bytes')):
            b = path.read_bytes()
            uid = text(sub(b, 1))
            if not uid:
                continue
            items[uid.lower()] = {
                'id': uid, 'type': number(b, 2), 'bundle': text(sub(b, 121)),
                'texture': text(sub(b, 122)), 'prefab': text(sub(b, 123)),
                'coversArms': bool(number(b, 124)), 'coversHair': bool(number(b, 125)),
                'coversFace': bool(number(b, 126)), 'source': str(path.relative_to(INSTALL)),
                'prerequisites': [text(x) for x in subs(b, 11)],
            }
        for path in sorted((pack / 'data/chars').glob('*.eq_sht.bytes')):
            b = path.read_bytes()
            # LoadEquipmentSheetFromDef loads by filename. Some authored sheets
            # retain a stale internal ID (X-Floh Lv7 still says Lv1).
            uid = path.name.removesuffix('.eq_sht.bytes')
            equipment_sheets[uid.lower()] = [text(sub(x, 1)) for x in subs(b, 2)]
        for path in sorted((pack / 'data/chars').glob('*.ch_sht.bytes')):
            b = path.read_bytes()
            uid = path.name.removesuffix('.ch_sht.bytes')
            if uid:
                sheets[uid.lower().removesuffix('.ch_sht')] = {
                    'name': text(sub(b, 13)), 'model': text(sub(b, 10)),
                    'portrait': text(sub(b, 11, 1)),
                }
        for path in sorted((pack / 'data/portraits').glob('*.pcode.bytes')):
            for row in subs(path.read_bytes(), 1):
                portrait, code = text(sub(row, 1)), text(sub(row, 2))
                if portrait:
                    codes[portrait.lower()] = code
    return items, sheets, codes, equipment_sheets


def extract_actors():
    items, sheets, codes, equipment_sheets = inventory()
    actors, props = [], []
    for pack in ('HongKong', 'hk_coda'):
        for folder, suffix, field in [('scenes', 'srt', 4), ('maps', 'srm', 8)]:
            for path in sorted((CONTENT / pack / 'data' / folder).glob(f'*.{suffix}.bytes')):
                scene = path.name.split('.')[0]
                for ordinal, prop in enumerate(subs(path.read_bytes(), field)):
                    row = {
                        'id': text(sub(prop, 10, 1)), 'scene': scene, 'pack': pack,
                        'file': path.name, 'source': str(path.relative_to(INSTALL)),
                        'prop': text(sub(prop, 1)), 'label': text(sub(prop, 8)),
                        'position': position(prop), 'ordinal': ordinal,
                        'conversation': text(sub(prop, 11, 14, 1)),
                    }
                    ci = sub(prop, 100)
                    if ci is None:
                        properties = {text(sub(x, 2)): text(sub(x, 5)) for x in subs(prop, 4)}
                        row['fxScript'] = properties.get('fxScript')
                        if row['fxScript'] or row['conversation']:
                            props.append(row)
                        continue
                    sheet_id = text(sub(ci, 2)) or ''
                    sheet = sheets.get(sheet_id.lower().removesuffix('.ch_sht'), {})
                    portrait = text(sub(ci, 40, 1)) or sheet.get('portrait')
                    code = text(sub(ci, 42)) or codes.get((portrait or '').lower())
                    equip_ids = [text(x) for x in subs(ci, 3)]
                    inherited = [x for eid in equip_ids for x in equipment_sheets.get((eid or '').lower().removesuffix('.eq_sht'), [])]
                    equipment = inherited + [text(sub(x, 1)) for x in subs(ci, 5)]
                    outfits = [items[x.lower()] for x in equipment if x and x.lower() in items
                               and items[x.lower()]['type'] == 18]
                    # Player.Initialize appends scene equipment after sheet gear;
                    # PlayerInventory.addEquipment replaces the prior outfit.
                    # Preserve every candidate so this choice can be audited.
                    outfit_candidates = outfits
                    outfits = outfits[-1:]
                    row.update(
                        name=text(sub(ci, 8)) or sheet.get('name'), sheet=sheet_id,
                        model=text(sub(ci, 360)) or text(sub(ci, 1)) or sheet.get('model'),
                        portrait=portrait, appearance=code,
                        appearanceSource='scene-override' if text(sub(ci, 42)) else
                            ('portrait-code-table' if code else 'runtime-default-skin-1'),
                        equipment=equipment, outfits=outfits,
                        outfitCandidates=outfit_candidates, equipmentSheets=equip_ids,
                        outfitSelection='last-outfit-in-sheet-then-scene-order',
                        tags=sorted(set(text(x) for x in subs(prop, 7) + subs(ci, 11) if text(x))),
                        cyberware={side: items.get((text(sub(ci, fn)) or '').lower())
                                   for side, fn in [('left', 33), ('right', 34)]},
                    )
                    actors.append(row)
    return actors, props


def appearance_key(actor):
    """A base prefab is not an identity: each outfit/skin/hair combination has its own render."""
    payload = {k: actor.get(k) for k in ('model', 'appearance', 'outfits', 'cyberware')}
    return 'appearance:' + hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:20]


if __name__ == '__main__':
    actors, props = extract_actors()
    save(OUT / 'actors.json', actors)
    save(OUT / 'map-props.json', props)
    import UnityPy
    resources = UnityPy.load(str(INSTALL / 'SRHK_Data/resources.assets'))
    schema = next(o.read() for o in resources.objects
                  if o.type.name == 'TextAsset' and o.read().m_Name == 'charprefabschema')
    script = schema.m_Script
    (OUT / 'charprefabschema.txt').write_text(script.decode() if isinstance(script, bytes) else script)
    print(f'Extracted {len(actors)} actors and {len(props)} effects/interaction props.')
