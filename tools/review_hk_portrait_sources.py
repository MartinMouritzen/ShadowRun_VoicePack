#!/usr/bin/env python3
"""Collect source evidence for manual portrait briefs; never infer appearance or cast voices."""
import collections
import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
DATA = BASE / 'app/data/hk'
OUT = BASE / 'docs/portrait-review-hk'
PHYSICAL = re.compile(r'\b(hair|bald|bob|beard|stubble|moustache|mustache|skin|complexion|pallor|pale|sunken|bloodshot|red-rimmed|scar\w*|tattoo\w*|wrinkl\w*|freckl\w*|cyber\w*|chrom\w*|prosthe\w*|glasses|spectacles|goggle\w*|horn\w*|tusk\w*|suit|uniform|jacket|coat|leather|apron|dress|clothing|garment\w*|shirt|helmet|armou?r|sleeve\w*|muscl\w*|corpulen\w*|rotund|gaunt|plump|thin|fat|squat|diminutive|tall|tower\w*|wiry|broad|round\w*|elder\w*|old|young|middle-aged|youth\w*|teen\w*|child\w*|boy|girl|ork|orc|troll|elf|elven|dwarf|dwarven|human|ghoul|Filipino|Chinese|Japanese)\b', re.I)

def load(path):
    return json.loads(path.read_text())

def main():
    OUT.mkdir(exist_ok=True)
    cast = load(OUT / 'cast-inventory.json')
    nodes = load(DATA / 'nodes.json')
    by_conv = collections.defaultdict(list)
    for k,n in nodes.items():
        if n.get('who') == 'narrator':
            by_conv[n['c']].append({'key':k,'text':n['t'],'kind':'narrator'})
    actors = load(Path('/tmp/hk-source-actors.json'))
    result = {}
    for c in cast:
        if c.get('portraitFile') or c.get('effectivePortrait',{}).get('src'):
            continue
        lines = c.get('lines',[])
        convs = {l['c'] for l in lines}
        narration = [n for conv in convs for n in by_conv[conv]]
        gm = [{'key':l['c']+'_'+str(l['n']),'text':s,'kind':'own-stage-direction'}
              for l in lines for s in re.findall(r'\{\{GM\}\}(.*?)\{\{/GM\}\}', l['t'],re.S)]
        matching = [r for rows in actors.values() for r in rows
                    if (r.get('name') or '').strip().lower() == c['name'].strip().lower()]
        r={'id':c['id'],'name':c['name'],'screenSpeaker':c.get('screenSpeaker'),
           'barksOnly':c.get('barksOnly',False),'conversations':sorted({l.get('cn','') for l in lines}),
           'actorModels':matching,'narration':narration,'stageDirections':gm,
           'dialogue':lines,'barks':c.get('barks',[])}
        r['appearanceCandidates']=[n for n in narration+gm if PHYSICAL.search(n['text'])]
        result[c['id']]=r
    (OUT/'source-dossiers.json').write_text(json.dumps(result,ensure_ascii=False,indent=1))
    print(f'{len(cast)} cast profiles; {len(result)} without portraits; source dossiers saved.')

if __name__ == '__main__':
    main()
