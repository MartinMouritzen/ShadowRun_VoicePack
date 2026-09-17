"""Publish individually written decisions and exact, model-first generation recipes."""
import json
import sys
from collections import Counter
from pathlib import Path
from PIL import Image
from character_model_sources import ROOT, DATA, load, save
sys.path.insert(0, str(ROOT/'lab'))
from model_portrait_review import preserve_native

OUT = ROOT / 'games/shadowrun/docs/model-portrait-review-hk-20260908'

def main():
    manifest = load(DATA / 'model_portrait_review.json')
    rows = manifest['profiles']
    decisions = sum((load(p) for p in sorted(OUT.glob('decisions-*.json'))), [])
    assert len(decisions) == len(rows) == len({d[0] for d in decisions}) == 151
    refs_dir = OUT / 'references'
    refs_dir.mkdir(exist_ok=True)
    corrections_path = OUT / 'candidate-qa-corrections.json'
    corrections = load(corrections_path) if corrections_path.exists() else {}
    overrides_path = OUT / 'recipe-overrides.json'
    overrides = load(overrides_path) if overrides_path.exists() else {}
    painted_path = OUT / 'painted-revision-recipes.json'
    if painted_path.exists():
        overrides.update(load(painted_path))
    for decision in decisions:
        index, action, reason, findings, *target = decision
        row = rows[index]
        assert row['index'] == index
        row.update(decision=action, decisionReason=reason, visualFindings=findings,
                   agentReview='Individually compared current portrait, every recovered model variant and source evidence.')
        if preserve_native(row):
            continue
        if action != 'generate':
            continue
        assert target and row['hasDialoguePortrait']
        row['targetAppearance'] = target[0]
        model = ROOT / row['models'][0]['file']
        image = Image.open(model)
        # Published model renders have three 520px panels. Use the detail panel only.
        assert image.width >= 1560 and image.height >= 700
        ref = refs_dir / (row['id'].replace(':', '_') + '.png')
        image.crop((520, 0, 1040, 700)).save(ref)
        female = index in {7, 10, 21, 63, 79, 82, 85, 86, 124}
        # Human painting references avoid accidentally donating troll horns to elves/humans.
        styles = [64, 101] if female else [52, 3]
        refs = [{'path': str(ref.relative_to(ROOT)), 'role': 'identity-model',
                 'label': row['name'] + ' · recovered model detail'}]
        refs += [{'path': rows[i]['current'], 'role': 'painting-technique-only',
                  'label': rows[i]['name'] + ' · painting technique only'} for i in styles]
        prompt = '\n'.join([
            'Create a single painted head-and-shoulders character portrait for Shadowrun: Hong Kong.',
            f'Subject: {row["name"]}. {target[0]}',
            '@img1 is THIS character\'s recovered 3D model. Use it for face proportions, metatype, hair, skin, horns, clothing and equipment, subject to the specific narrative adjustments above. Translate its coarse geometry into a natural painted face. Do not reproduce a T-pose, a model sheet, flat polygons or a 3D render.',
            '@img2 and @img3 are PAINTING TECHNIQUE references only. Match their brushwork, color treatment, lighting and portrait framing so the new portrait belongs to the same game. This is a COMPLETELY NEW portrait of the character in @img1, not a copy of either painted reference person. Do not borrow their face, hair, horns, outfit or accessories.',
            'One character only, comfortably framed head and shoulders with the complete top of the head and any horns visible. Natural relaxed shoulders, simple subdued background. No text, lettering, logos, labels, signature, border or watermark.'
        ])
        if str(index) in corrections:
            prompt += '\n' + corrections[str(index)]
        row['recipe'] = {'model': 'seedream-4-5', 'aspectRatio': '3:4', 'prompt': prompt, 'refs': refs}
        if row['id'] in overrides:
            row['recipe'] = overrides[row['id']]
    manifest['summary'] = dict(Counter(r['decision'] for r in rows))
    manifest['reviewPolicy'] = 'Original game portraits are always preserved and excluded from replacement. Other portraits are review candidates only; review decisions do not select, install or deploy them.'
    save(DATA / 'model_portrait_review.json', manifest)
    print(manifest['summary'])

if __name__ == '__main__':
    main()
