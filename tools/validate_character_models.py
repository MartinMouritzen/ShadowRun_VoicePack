"""Validate recovered source appearances, every published image, and portrait routing.

This does not generate portraits, change picks, build a pack, or deploy anything.
"""
from collections import Counter
from datetime import datetime, timezone
import hashlib

from PIL import Image

from character_model_sources import DATA, OUT, ROOT, appearance_key, extract_actors, load, save
from audit_portraits import model_source_errors
from render_modular_models import body_part, color, HAIR_COLORS, RENDERER_VERSION


def protected_files():
    names = ['picks.json', 'takes.json', 'bark_picks.json', 'voice_locks.json',
             'portrait_picks.json', 'portraits_ai.json', 'portrait_generation_jobs.json',
             'portrait_identity_reviews.json', 'portrait_identity_findings.json']
    paths = [DATA / n for n in names]
    paths += list((ROOT / 'games/shadowrun/portraits_pack/hk').glob('*'))
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in paths if p.is_file()}


def main():
    protected = protected_files()
    actors, props = extract_actors()
    assert actors == load(OUT / 'actors.json'), 'Actor evidence differs from installed source'
    assert props == load(OUT / 'map-props.json'), 'Map evidence differs from installed source'
    by_actor = {(a['id'], a['file']): a for a in actors}
    # Screenshot-confirmed appearance and runtime default/color conventions.
    smuggler = next(a for a in actors if a['id'] == '54c95ab4303031041b003010')
    assert smuggler['appearance'] == 's4h6c4'
    assert smuggler['outfits'][0]['id'] == 'NPC_HK_Tech_RiggerJumpsuit'
    assert body_part(smuggler['appearance'], 'b', 'beard') is None
    assert body_part(smuggler['appearance'], 'h', 'hair') == 'hair_6'
    assert color(smuggler['appearance'], 'h') == HAIR_COLORS[3]
    assert body_part(None, 's', 'skin', True) == 'skin_1'
    # This sheet's internal ID incorrectly says Lv1; runtime loads its Lv7 filename.
    xfloh = next(a for a in actors if 'Supplemental_XFloh_Lv7_Gear' in a['equipmentSheets'])
    assert xfloh['outfits'][0]['id'] == 'XFloh_Armor_Lv3'
    for a in actors:
        assert a['outfits'] == a['outfitCandidates'][-1:], a['id']

    briefs = load(DATA / 'portrait_briefs.json')
    baseline = load(OUT / 'before/portrait_briefs.json')
    allowed = {'sourceModels', 'modelReview', 'modelRecovery', 'prompt', 'refs'}
    assert briefs.keys() == baseline.keys()
    for bid, b in briefs.items():
        assert {k: v for k, v in b.items() if k not in allowed} == {
            k: v for k, v in baseline[bid].items() if k not in allowed}, bid
    assert not model_source_errors(briefs), model_source_errors(briefs)

    models = load(DATA / 'character_models.json')
    renders = load(OUT / 'render-index.json')
    images = set()
    appearances = set()
    entries = 0
    for cid, rows in models.items():
        for m in rows:
            entries += 1
            key = m.get('renderKey', m['model'])
            r = renders[key]
            assert m['file'] == r['file'], (cid, key)
            images.add(m['file'])
            images.add(m.get('referenceFile', m['file']))
            for a in m.get('actors', []):
                source = by_actor.get((a['id'], a['file']))
                assert source, (cid, a['id'])
                expected_model = a.get('model', m['model'])
                assert source['model'].rsplit('/', 1)[-1].lower() == expected_model.rsplit('/', 1)[-1].lower(), (cid, a['id'])
                if key.startswith('appearance:'):
                    assert r.get('rendererVersion') == RENDERER_VERSION, (cid, key)
                    assert appearance_key(source) == key, (cid, key)
                    assert m['parts']['outfit'] == (source['outfits'][0]['id'] if source['outfits'] else None)
                    appearances.add(key)
            if m.get('propId'):
                assert any(p['id'] == m['propId'] and p['scene'] == m['scene'] for p in props), cid
    for file in images:
        with Image.open(ROOT / file) as im:
            assert im.width >= 500 and im.height >= 500, file
            im.verify()

    audit = load(DATA / 'character_model_audit.json')
    union = {c['id'] for c in load(DATA / 'characters.json')['characters']}
    union |= {c['id'] for c in load(OUT / 'lab-cast-before.json')}
    assert {p['characterId'] for p in audit['profiles']} == union
    assert Counter(p['status'] for p in audit['profiles']) == audit['counts']
    assert not any(p['status'] == 'needs-investigation' for p in audit['profiles'])
    generation_briefs = []
    for bid in audit['recoveredBriefs']:
        b = briefs[bid]
        if not b['eligible']:
            continue
        generation_briefs.append(bid)
        refs = [m.get('referenceFile', m['file']) for m in b['sourceModels']]
        assert [r['path'] for r in b['refs']][:len(refs)] == refs, bid
        assert all('@img' + str(i + 1) in b['prompt'] for i in range(len(b['refs']))), bid
        assert b['modelReview']['requiresPortraitReview'], bid

    # The normal rebuild must retain the recovered references and prompt defaults.
    from build_character_models import main as rebuild
    rebuild()
    assert models == load(DATA / 'character_models.json'), 'Rebuild changed the model inventory'
    assert briefs == load(DATA / 'portrait_briefs.json'), 'Rebuild changed portrait defaults'
    assert protected_files() == protected, 'Voice, portrait selection or built pack changed'
    result = {'checkedAtUTC': datetime.now(timezone.utc).isoformat(),
              'profilesAudited': len(union), 'actorsCheckedAgainstInstalledSource': len(actors),
              'modelProfiles': len(models), 'modelEntries': entries,
              'modularAppearancesChecked': len(appearances), 'imagesDecoded': len(images),
              'recoveredEligibleBriefs': generation_briefs, 'counts': audit['counts'],
              'routingAndReviewMetadataUnchanged': True, 'normalRebuildIdempotent': True,
              'protectedFiles': protected, 'errors': []}
    save(OUT / 'validation.json', result)
    print(f'PASS: {len(union)} profiles, {entries} model entries, {len(images)} images; '
          f'{len(generation_briefs)} corrected generation defaults. Routing, picks and packs preserved.')


if __name__ == '__main__':
    main()
