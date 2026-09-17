#!/usr/bin/env python3
"""Publish existing original actor renders for the Voice Lab portrait row."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'games/shadowrun/docs/portrait-review-hk'
DATA=ROOT/'games/shadowrun/app/data/hk'

def main():
    # The complete resolver retains modular appearances and scenery people;
    # the original name-only inventory cannot recreate those references.
    recovery=ROOT/'games/shadowrun/docs/model-recovery-hk-20260908'
    if (recovery/'render-index.json').is_file():
        from recover_character_models import main as recover
        return recover()
    briefs=json.loads((DATA/'portrait_briefs.json').read_text())
    renders=json.loads((OUT/'models/index.json').read_text())
    cast=json.loads((OUT/'cast-inventory.json').read_text())
    nodes=json.loads((OUT/'node-actor-sources.json').read_text())
    originals={}
    for c in cast:
        if not (c.get('portraitFile') or c.get('effectivePortrait',{}).get('src')):continue
        actors=[a for line in c.get('lines',[]) for a in nodes.get(line['c']+'_'+str(line['n']),{}).get('actors',[])
                if a.get('model') and (a.get('name') or '').strip().casefold()==c['name'].strip().casefold()]
        models=sorted({a['model'] for a in actors if a['model']!='Seattle:Objects/InvisibleActor'})
        if models:originals[c['id']]={'name':c['name'],'models':models}
    (OUT/'original-portrait-model-sources.json').write_text(json.dumps(originals,ensure_ascii=False,indent=2)+'\n')
    result={}
    for bid,b in briefs.items():
        cid=b.get('characterId',bid.split('@')[0])
        for m in b.get('sourceModels',[]):
            if m.get('file') and (ROOT/m['file']).is_file():
                result.setdefault(cid,[]).append(dict(m,briefId=bid,label=b.get('label',b['name']),notes=b.get('modelReview',{}).get('notes','')))
    for cid,c in originals.items():
        if cid in result:continue
        for name in c['models']:
            render=renders.get(name,{})
            if not render.get('file') or not (ROOT/render['file']).is_file():continue
            result.setdefault(cid,[]).append({'model':name,'file':render['file'],'label':c['name'],
                'provenance':'dialogue-speaker-and-actor-name','notes':'This model is linked by an explicit dialogue speaker reference and matching scene actor name. These are original game meshes and textures in bind pose.'})
    (DATA/'character_models.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(f'Model previews for {len(result)} character profiles, {sum(len(v) for v in result.values())} model/encounter entries.')
if __name__=='__main__':main()
