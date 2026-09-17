"""Render a scene actor using the game's modular body/outfit dressing rules, offscreen."""
import argparse
import re
from functools import lru_cache

import numpy as np
from PIL import Image
import UnityPy

from character_model_sources import ASSETS, OUT, ROOT, appearance_key, load, save
from render_portrait_models import collect_meshes, prefab, render_meshes
RENDERER_VERSION = 2

# Constants.HAIR_COLOR_1..14 (the portrait code color is one-based).
HAIR_COLORS = [
    (43/51, .8156863, .7490196), (.8784314, 66/85, .5803922),
    (.5882353, 38/85, .17254902), (8/51, 10/51, 10/51),
    (.5372549, 19/85, .11764706), (.44313726, .23137255, .101960786),
    (.52156866, 44/85, 44/85), (.4392157, 26/51, .6627451),
    (22/51, .18039216, 31/85), (44/85, .09019608, .101960786),
    (4/15, 16/85, 14/85), (.6745098, .827451, 23/51),
    (.9490196, .47843137, 2/15), (.9490196, .42745098, 25/51),
]


@lru_cache(maxsize=12)
def bundle(path):
    return UnityPy.load(str(path))


def body_part(code, prefix, name, fallback=False):
    match = re.search(prefix + r'(\d+)', code or '')
    if match:
        return name + '_' + match[1] if int(match[1]) > 0 else None
    return name + '_1' if fallback else None


def color(code, prefix):
    match = re.search(prefix + r'\d+c(\d+)', code or '')
    index = int(match[1]) - 1 if match else 0
    return HAIR_COLORS[index] if 0 <= index < len(HAIR_COLORS) else None


def texture(env, name):
    obj = env.container[name.lower()].read()
    if not hasattr(obj, 'image'):
        # AssetBundle.Load(name, typeof(Texture2D)) disambiguates names which
        # UnityPy's untyped container map can resolve to a Mesh instead.
        obj = next(o.read() for o in env.objects if o.type.name == 'Texture2D'
                   and o.read().m_Name.lower() == name.lower())
    return obj.image.convert('RGBA')


def overlay(base, layer):
    """OutfitManager uses Color.Lerp(base, layer, layer.a), including alpha."""
    if base.size != layer.size:
        raise ValueError(f'Runtime body texture dimensions disagree: {base.size}, {layer.size}')
    a, b = np.asarray(base, dtype='f4') / 255, np.asarray(layer, dtype='f4') / 255
    return Image.fromarray(np.clip((a + (b-a)*b[:, :, 3:4])*255, 0, 255).astype('uint8'))


def render_actor(actor):
    match = re.fullmatch(r'(?:Seattle:)?Core/(Human|Elf|Ork|Dwarf|Troll)(Male|Female)',
                         actor['model'], re.I)
    if not match:
        raise ValueError('Not a modular Core actor')
    race, gender = (s.lower() for s in match.groups())
    path = ASSETS / 'Seattle' / f'seattle_characterbase_{race}_{gender}.assetbundle'
    env = bundle(path)
    code = actor.get('appearance') or ''
    skin = body_part(code, 's', 'skin', True)
    # This fallback is explicitly performed by OutfitManager for missing skin textures.
    skin = skin if skin in env.container else 'skin_1'
    tex = texture(env, skin)
    outfits = actor.get('outfits', [])
    if len(outfits) > 1:
        raise ValueError('Multiple equipped outfit candidates need source review')
    outfit = outfits[0] if outfits else {}
    gear_env = None
    sources = [str(path)]
    for side, cyber in actor.get('cyberware', {}).items():
        if cyber and cyber.get('texture'):
            tex = overlay(tex, texture(env, cyber['texture'] + '_' + side))
    if outfit.get('bundle'):
        pack, name = outfit['bundle'].split(':', 1) if ':' in outfit['bundle'] else ('Seattle', outfit['bundle'])
        path = ASSETS / pack / f'{pack.lower()}_gear_{gender}_{name.lower()}.assetbundle'
        gear_env = bundle(path)
        sources.append(str(path))
        if outfit.get('texture'):
            tex = overlay(tex, texture(gear_env, race + '_' + outfit['texture']))
    meshes = collect_meshes(prefab(env, 'body'), texture_override=tex, modular=True)
    parts = {'skin': skin, 'outfit': outfit.get('id')}
    for prefix, name, allowed in [('h', 'hair', not outfit.get('coversHair')),
                                  ('b', 'beard', gender == 'male' and not outfit.get('coversFace')),
                                  ('t', 'horn', not outfit.get('coversHair'))]:
        part = body_part(code, prefix, name) if allowed else None
        parts[name] = part
        if part:
            meshes.extend(collect_meshes(prefab(env, part), tint=color(code, prefix) if prefix != 't' else None, modular=True))
    if outfit.get('prefab'):
        if gear_env is None:
            raise ValueError('Outfit mesh has no bundle')
        meshes.extend(collect_meshes(prefab(gear_env, race + '_' + outfit['prefab'].lower()), modular=True))
    key = appearance_key(actor)
    dest = OUT / 'models' / (key.replace(':', '_') + '.png')
    result = render_meshes(meshes, dest, (actor.get('name') or actor['model'])[:55])
    result.update(file=str(dest.relative_to(ROOT)), model=actor['model'], renderKey=key,
                  appearance=code, appearanceSource=actor.get('appearanceSource'),
                  parts=parts, bundles=sources, rendererVersion=RENDERER_VERSION)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--actors', nargs='*')
    parser.add_argument('--force', action='store_true')
    args = parser.parse_args()
    actors = load(OUT / 'actors.json')
    index_path = OUT / 'models/index.json'
    index = load(index_path) if index_path.exists() else {}
    errors, seen = [], set()
    for actor in actors:
        if args.actors and actor['id'] not in args.actors:
            continue
        if not re.fullmatch(r'(?:Seattle:)?Core/(Human|Elf|Ork|Dwarf|Troll)(Male|Female)', actor['model'] or '', re.I):
            continue
        key = appearance_key(actor)
        if key in seen:
            continue
        seen.add(key)
        if not args.force and index.get(key, {}).get('rendererVersion') == RENDERER_VERSION and index[key].get('file') and (ROOT / index[key]['file']).is_file():
            continue
        try:
            index[key] = render_actor(actor)
            print('RENDERED', actor['name'], key, flush=True)
        except Exception as exc:
            index[key] = {'model': actor['model'], 'actorId': actor['id'], 'error': str(exc)}
            errors.append((actor['id'], str(exc)))
            print('ERROR', actor['name'], actor['id'], str(exc), flush=True)
        save(index_path, index)
    print(f'{sum(bool(x.get("file")) for x in index.values())} appearances rendered; {len(errors)} errors.')
    return bool(errors)


if __name__ == '__main__':
    raise SystemExit(main())
