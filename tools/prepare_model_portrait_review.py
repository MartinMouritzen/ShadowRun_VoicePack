"""Collect every recovered profile for an individual model/portrait/source review."""
from collections import defaultdict
from pathlib import Path
import json
import re
import shutil
import sys
import textwrap

from PIL import Image, ImageDraw, ImageFont, ImageOps
from character_model_sources import ROOT, DATA, load, save
sys.path.insert(0, str(ROOT/'lab'))
from model_portrait_review import preserve_native

OUT = ROOT / 'games/shadowrun/docs/model-portrait-review-hk-20260908'
MANIFEST = DATA / 'model_portrait_review.json'
PHYSICAL = re.compile(r'\b(hair|bald|beard|stubble|skin|pale|scar\w*|tattoo\w*|cyber\w*|glasses|goggle\w*|horn\w*|tusk\w*|suit|uniform|jacket|coat|leather|apron|dress|clothing|shirt|helmet|armou?r|muscl\w*|rotund|gaunt|thin|tall|broad|old|young|elder\w*|human|troll|ork|elf|dwarf)\b', re.I)


def prepare():
    OUT.mkdir(parents=True, exist_ok=True)
    before = OUT / 'before'
    before.mkdir(exist_ok=True)
    for name in ['portrait_briefs.json', 'portraits_ai.json', 'portrait_picks.json',
                 'portrait_review.json', 'portrait_identity_reviews.json',
                 'portrait_identity_findings.json', 'portrait_generation_jobs.json']:
        if not (before / name).exists():
            shutil.copy2(DATA / name, before / name)
    for name in ['lab.html', 'portrait-identity.js', 'server.py']:
        if not (before / name).exists():
            shutil.copy2(ROOT / 'lab' / name, before / name)
    cast = {c['id']: c for c in load(ROOT / 'games/shadowrun/docs/model-recovery-hk-20260908/lab-cast-before.json')}
    briefs = load(DATA / 'portrait_briefs.json')
    art = load(DATA / 'portraits_ai.json')
    picks = load(DATA / 'portrait_picks.json')
    notes = load(DATA / 'char_notes.json')
    nodes = load(DATA / 'nodes.json')
    narration = defaultdict(list)
    for key, n in nodes.items():
        if n.get('who') == 'narrator':
            narration[n['c']].append({'key': key, 'text': n['t'], 'kind': 'narrator'})
    for ns in narration.values():
        ns.sort(key=lambda n: int(n['key'].rsplit('_', 1)[1]))
    previous = load(MANIFEST) if MANIFEST.exists() else {}
    old = {p['id']: p for p in previous.get('profiles', [])}
    rows = []
    recovered = [r for r in load(DATA / 'character_model_audit.json')['profiles'] if r['status'] == 'recovered']
    for index, r in enumerate(sorted(recovered, key=lambda r: r['name'])):
        cid = r['characterId']
        c = cast[cid]
        own_briefs = [(bid, b) for bid, b in briefs.items() if b.get('characterId', bid.split('@')[0]) == cid]
        bid, brief = own_briefs[0] if own_briefs else (cid, {})
        all_files = art.get(cid, {}).get('files', [])
        files = [f for f in all_files if art[cid].get('details', {}).get(f, {}).get('briefId', cid) == bid]
        selected = picks.get(bid)
        native = c.get('portraitFile')
        if not native and (selected in files or files):
            selected = selected if selected in files else files[0]
            current = 'games/srr-hk/portraits_ai/' + selected
            current_kind = 'generated' if brief.get('eligible') else 'archived-lab-illustration'
        else:
            current = 'games/shadowrun/app/portraits/' + native if native else None
            current_kind = 'original-game-art' if native else 'no-portrait'
        if current:
            assert (ROOT / current).is_file(), current
        evidence = [e for e in brief.get('evidence', []) if e.get('kind') != 'scene-model-candidates']
        for line in c.get('lines', []):
            for text in re.findall(r'\{\{GM\}\}(.*?)\{\{/GM\}\}', line['t'], re.S):
                evidence.append({'key': line['c'] + '_' + str(line['n']), 'text': text, 'kind': 'own-stage-direction'})
        seen_convs = set()
        for line in c.get('lines', []):
            conv = line['c']
            if conv in seen_convs:
                continue
            seen_convs.add(conv)
            ns = narration.get(conv, [])
            evidence.extend([n for n in ns if PHYSICAL.search(n['text'])][:12] or ns[:1])
        unique = {}
        for e in evidence:
            unique.setdefault((e.get('key'), e['text']), e)
        evidence = list(unique.values())
        evidence.sort(key=lambda e: 0 if PHYSICAL.search(e['text']) else 1)
        row = {'id': cid, 'index': index, 'characterId': cid, 'briefId': bid, 'name': r['name'].strip(),
               'current': current, 'currentKind': current_kind, 'currentFile': selected,
               'nativePortrait': 'games/shadowrun/app/portraits/' + native if native else None,
               'models': r['models'], 'modelQualification': r['reason'],
               'bio': notes.get(cid, {}).get('bio') or c.get('bio') or '',
               'canon': brief.get('canon', ''), 'evidence': evidence,
               'lines': c.get('lines', []), 'lineCount': len(c.get('lines', [])),
               'hasDialoguePortrait': bool(c.get('lines')) and brief.get('eligible', True) and brief.get('runtimeScope') != 'lab-only',
               'decision': 'pending', 'decisionReason': '', 'visualFindings': '',
               'recipe': None, 'candidates': []}
        if cid in old:
            for k in ('decision', 'decisionReason', 'visualFindings', 'recipe', 'candidates', 'agentReview'):
                row[k] = old[cid].get(k, row.get(k))
        preserve_native(row)
        rows.append(row)
    save(MANIFEST, {'id': 'hk-recovered-models-20260908', 'title': 'Recovered models · portrait review',
                    'scope': 'All 151 profiles that gained model references in the 8 September model audit.',
                    'profiles': rows})
    save(OUT / 'dossiers.json', rows)
    return rows


def sheets(rows):
    font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 22)
    small = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 17)
    for start in range(0, len(rows), 5):
        chunk = rows[start:start + 5]
        sheet = Image.new('RGB', (1650, 380 * len(chunk)), '#20252c')
        d = ImageDraw.Draw(sheet)
        for j, row in enumerate(chunk):
            y = j * 380
            d.text((12, y + 5), f"{row['index']:03d}  {row['name']} · {row['currentKind']}", font=font, fill='white')
            if row['current']:
                im = Image.open(ROOT / row['current']).convert('RGBA')
                bg = Image.new('RGBA', im.size, '#282e36'); bg.alpha_composite(im)
                im = ImageOps.contain(bg.convert('RGB'), (230, 305))
                sheet.paste(im, (12, y + 44))
            else:
                d.text((12, y + 120), 'No current portrait', font=small, fill='#ccc')
            # Full first model plus detail views of every additional appearance.
            models = row['models']
            first = Image.open(ROOT / models[0]['file']).convert('RGB')
            im = ImageOps.contain(first, (720, 310));sheet.paste(im, (255, y + 42))
            extras = models[1:]
            for k, model in enumerate(extras):
                im = Image.open(ROOT / model['file']).crop((520, 0, 1040, 700))
                width = min(180, 650 // max(1, len(extras)))
                im = ImageOps.contain(im, (width - 4, 285));sheet.paste(im, (985 + k * width, y + 48))
            d.text((255, y + 355), (row['canon'] or row['bio'] or row['modelQualification'])[:140], font=small, fill='#cad1dc')
            d.line((0, y + 378, 1650, y + 378), fill='#55606b')
        sheet.save(OUT / f'comparison-{start//5:02d}.jpg', quality=94)
    print(f'{len(rows)} dossiers and {(len(rows)+4)//5} individual comparison sheets prepared.')


if __name__ == '__main__':
    sheets(prepare())
