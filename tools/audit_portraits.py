#!/usr/bin/env python3
"""Validate reviewed HK designs through selected source image and exact runtime pack keys."""
import hashlib
import json
from pathlib import Path
from datetime import datetime, timezone
from PIL import Image, ImageOps

ROOT=Path(__file__).resolve().parents[3]
GAME=ROOT/'games/shadowrun'
DATA=GAME/'app/data/hk'
PACK=GAME/'portraits_pack/hk'
OUT=GAME/'docs/portrait-review-hk'

def read(p):return json.loads(p.read_text())

def model_source_errors(briefs):
    """Compare displayed prefabs with explicit scene actors, not descriptive names."""
    nodes=read(OUT/'node-actor-sources.json')
    owners=read(OUT/'conversation-owners.json')
    renders={name.casefold():r for name,r in read(OUT/'models/index.json').items()}
    recovery=ROOT/'games/shadowrun/docs/model-recovery-hk-20260908/render-index.json'
    if recovery.is_file():
        renders.update({name.casefold():r for name,r in read(recovery).items()})
    actors={aid:{a['model'].casefold() for a in rows if a.get('model')}
            for aid,rows in read(OUT/'scene-actors.json').items()}
    for source in list(nodes.values())+[o for entries in owners.values() for o in entries]:
        for actor in source.get('actors',[]):
            if actor.get('id') and actor.get('model'):
                actors.setdefault(actor['id'],set()).add(actor['model'].casefold())
    errors=[]
    for bid,brief in briefs.items():
        if not brief.get('eligible'):continue
        if not brief.get('sourceModels'):continue
        expected=set()
        for aid in brief.get('actorIds',[]):expected.update(actors.get(aid,set()))
        keys=brief.get('nodeKeys',[])
        for key in keys:
            node=nodes.get(key.split('@')[0],{})
            aid=key.split('@',1)[1] if '@' in key else node.get('actorId')
            if aid:expected.update(actors.get(aid,set()))
        if not expected:
            # Model research can identify a companion without adding a broad
            # runtime portrait actor key. Keep that evidence separate from routing.
            for model in brief['sourceModels']:
                if model.get('provenance') in ('reviewed-scene-companion','actor-interaction-conversation'):
                    for actor in model.get('actors',[]):
                        expected.update(actors.get(actor['id'],set()))
        if not expected:
            for convo in {key.split('_')[0] for key in keys}:
                candidates=owners.get(convo,[])
                if len(candidates)==1:expected.update(actors.get(candidates[0]['actorId'],set()))
        displayed={m['model'].casefold() for m in brief['sourceModels']}
        for model in brief['sourceModels']:
            key=model.get('renderKey',model['model']).casefold()
            if model.get('file') and renders.get(key,{}).get('file')!=model['file']:
                errors.append('Displayed image belongs to a different model: '+bid)
        if expected and not expected.issubset(displayed):
            errors.append('Displayed model differs from explicit scene actor: '+bid)
    return errors

def main():
    briefs=read(DATA/'portrait_briefs.json'); art=read(DATA/'portraits_ai.json');picks=read(DATA/'portrait_picks.json');jobs=read(DATA/'portrait_generation_jobs.json');review=read(DATA/'portrait_review.json')
    chars={c['id']:c for c in read(DATA/'characters.json')['characters']}
    mappings={};errors=model_source_errors(briefs);expected={};sources={};lab_only=[]
    if review.get('likenessRecheck',{}).get('status')!='complete':
        errors.append('Individual model likeness recheck is not complete')
    for line in (PACK/'portraits.index').read_text().splitlines():
        if not line or line.startswith('#'):continue
        key,file=line.split('\t')
        if key in mappings:errors.append('Duplicate runtime key: '+key)
        mappings[key]=file
        if not key.startswith(('node:','actor:')):errors.append('HK reviewed pack contains a broad fallback key: '+key)
    for bid,b in briefs.items():
        if not b.get('eligible'):continue
        cid=b.get('characterId',bid.split('@')[0]);entry=art.get(cid,{})
        fs=[f for f in entry.get('files',[]) if entry.get('details',{}).get(f,{}).get('briefId',cid)==bid]
        if not fs:errors.append('No approved option: '+bid);continue
        if b.get('review',{}).get('status')!='visually-reviewed':errors.append('Portrait correction still open: '+bid)
        if set(b.get('review',{}).get('approvedOptions',[]))!=set(fs):errors.append('Brief and Voice Lab options disagree: '+bid)
        if not b.get('evidence') or not b.get('refs') or not b.get('modelReview'):errors.append('Incomplete source review: '+bid)
        for ref in b.get('refs',[]):
            if not (ROOT/ref['path']).is_file():errors.append('Missing prompt reference: '+ref['path'])
        for f in fs:
            if entry['details'][f].get('visualReview')!='approved-option':errors.append('Unreviewed selectable image: '+f)
            if not any(j.get('file')==f and j.get('visualReview')=='approved-option' for j in jobs.values()):errors.append('No visual review in journal: '+f)
            path=ROOT/'games/srr-hk/portraits_ai'/f
            if not path.is_file():errors.append('Missing full-resolution option: '+f)
            else:
                with Image.open(path) as im:im.verify()
        selected=picks[bid] if picks.get(bid) in fs else fs[0]
        if b.get('runtimeScope')=='lab-only':lab_only.append(bid);continue
        if chars.get(cid,{}).get('portraitFile'):errors.append('Attempt to replace native art: '+bid);continue
        file='srrv_design_'+hashlib.sha256(bid.encode()).hexdigest()[:16]+'.png';sources[file]=selected
        keys=b.get('nodeKeys')
        if keys is None:keys=sorted({l['c']+'_'+str(l['n']) for l in chars[cid].get('lines',[])})
        keys=['node:'+k for k in keys]+['actor:'+k for k in b.get('actorIds',[])]
        if not keys:errors.append('In-game design has no runtime keys: '+bid)
        for k in keys:
            if k in expected and expected[k]!=file:errors.append('Conflicting source scope: '+k)
            expected[k]=file
            if mappings.get(k)!=file:errors.append('Wrong selected design at runtime key: '+k)
    if mappings!=expected:errors.append('Built mappings differ from reviewed source scope')
    for file,source in sources.items():
        p=PACK/file
        if not p.exists():errors.append('Missing packed portrait: '+file);continue
        with Image.open(p) as packed,Image.open(ROOT/'games/srr-hk/portraits_ai'/source) as original:
            if packed.size!=(424,556):errors.append('Wrong game portrait dimensions: '+file)
            wanted=ImageOps.fit(original.convert('RGB'),(424,556),method=Image.Resampling.LANCZOS,centering=(0.5,0))
            if packed.convert('RGB').tobytes()!=wanted.tobytes():errors.append('Packed pixels do not match selected image: '+file)
    if {p.name for p in PACK.glob('*.png')}!=set(sources):errors.append('Orphan or missing PNG in packed folder')
    if any(j.get('visualReview')=='pending' or j.get('status')!='completed' for j in jobs.values()):errors.append('Unfinished generation or visual review remains')
    excluded={cid:r for cid,r in review['profiles'].items() if r['status'] not in ('eligible','superseded-identities')}
    for cid in excluded:
        if art.get(cid,{}).get('files') and excluded[cid]['status']!='no-runtime-portrait':errors.append('Portrait generated for excluded source: '+cid)
    result={'checkedAtUTC':datetime.now(timezone.utc).isoformat(),'passed':not errors,'reviewedMissingProfiles':len(review['profiles']),'eligibleProfiles':len({b.get('characterId',bid.split('@')[0]) for bid,b in briefs.items()}),'individualDesigns':len(briefs),'approvedImages':sum(len(v.get('files',[])) for v in art.values()),'generatedImagesInspected':sum(not j.get('inheritedFromJob') for j in jobs.values()),'packedPortraits':len(sources),'exactRuntimeKeys':len(mappings),'originalPortraitProfilesPreserved':review['originalPortraitProfiles'],'labOnlyIllustrations':lab_only,'excludedProfiles':len(excluded),'errors':errors,'selectedImages':sources}
    (OUT/'validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ('selectedImages','labOnlyIllustrations')},indent=2))
    raise SystemExit(0 if result['passed'] else 1)
if __name__=='__main__':main()
