"""Validate completed portrait review scope, candidate provenance and unchanged live data."""
from collections import Counter
from datetime import datetime, timezone
import hashlib
import sys
from PIL import Image
from character_model_sources import ROOT, DATA, load, save

OUT = ROOT / 'games/shadowrun/docs/model-portrait-review-hk-20260908'

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    manifest = load(DATA / 'model_portrait_review.json')
    jobs = load(DATA / 'model_portrait_generation_jobs.json')
    profiles = manifest['profiles']
    audit = load(DATA / 'character_model_audit.json')
    recovered = {r['characterId']:r for r in audit['profiles'] if r['status']=='recovered'}
    assert len(profiles) == len({r['id'] for r in profiles}) == 151
    assert {r['id'] for r in profiles} == set(recovered)
    counts = Counter(r['decision'] for r in profiles)
    assert counts == {'generate':24,'keep':104,'not-needed':23}
    native_ids={c['id'] for c in load(DATA/'characters.json')['characters'] if c.get('portraitFile')}
    native_ids.update(r['id'] for r in profiles if r.get('nativePortrait'))
    images = set()
    for r in profiles:
        assert r['decisionReason'] and r['visualFindings'] and r['agentReview']
        assert r['models'] == recovered[r['id']]['models']
        images.update(m['file'] for m in r['models'])
        if r['current']: images.add(r['current'])
        if r['id'] in native_ids:
            assert r['nativeProtected'] and r['decision']=='keep' and not r.get('recipe'), r['name']
            assert r['current']==r['nativePortrait']
        if r['decision']=='generate':
            assert r['hasDialoguePortrait'] and r['recipe']['prompt']
            assert r['recipe']['workflow']=='painted-portrait-correction-v2'
            assert r['recipe']['refs'][0]['role']=='painted-portrait-edit-target'
            base_id=r['recipe'].get('paintingBaseCandidateId')
            if base_id:
                base=jobs[base_id]
                assert base['characterId']==r['id'] and base['status']=='completed'
                assert base['recipe']['workflow']=='painted-portrait-correction-v2'
                assert r['recipe']['refs'][0]['path']==base['file']
                assert digest(ROOT/base['file'])==base['sha256']
            else:
                assert r['recipe']['refs'][0]['path']==r['current']
            assert r['recipe']['appearanceSources']==[{'file':m['file'],'model':m['model']} for m in r['models']]
            painted_roots=[ROOT/'games/shadowrun/app/portraits',ROOT/'games/srr-hk/portraits_ai']
            assert all(any((ROOT/ref['path']).resolve().is_relative_to(p.resolve()) for p in painted_roots)
                       for ref in r['recipe']['refs'][1 if base_id else 0:])
            images.update(f['path'] for f in r['recipe']['refs'])
    candidates = []
    for key,j in jobs.items():
        assert j['characterId'] in recovered
        if j['status']=='failed':
            assert j.get('remoteIds') and j.get('error')
            continue
        assert j['status']=='completed', (key,j['status'])
        assert j['agentQA']['status'] in ('ready','needs-retake','rejected-style','excluded-native-portrait'), key
        if j['characterId'] in native_ids:
            assert j['agentQA']['status']=='excluded-native-portrait', key
        elif j['recipe'].get('workflow')!='painted-portrait-correction-v2':
            assert j['agentQA']['status']=='rejected-style', key
        assert j['agentQA']['notes']
        assert j['sha256']==digest(ROOT/j['file'])
        assert j['costEstimate'] and j['remoteIds'] and j['recipe']['prompt']
        images.add(j['file'])
        images.update(f['path'] for f in j['recipe']['refs'])
        candidates.append(j)
    chosen=[]
    for r in profiles:
        own=sorted([j for j in candidates if j['characterId']==r['id']],key=lambda j:j['createdAt'])
        if r['decision']=='generate':
            assert own and own[-1]['agentQA']['status']=='ready', r['name']
            assert own[-1]['recipe']['workflow']=='painted-portrait-correction-v2'
            chosen.append({'characterId':r['id'],'name':r['name'],'file':own[-1]['file']})
        else:
            assert not own or (r['id'] in native_ids and all(j['agentQA']['status']=='excluded-native-portrait' for j in own))
    for path in images:
        with Image.open(ROOT/path) as im: im.verify()
    before=OUT/'before'
    protected=[]
    for name in ['portrait_briefs.json','portraits_ai.json','portrait_picks.json',
                 'portrait_review.json','portrait_identity_reviews.json',
                 'portrait_identity_findings.json','portrait_generation_jobs.json']:
        assert digest(before/name)==digest(DATA/name), name
        protected.append(str((DATA/name).relative_to(ROOT)))
    earlier=load(ROOT/'games/shadowrun/docs/model-recovery-hk-20260908/validation.json')
    for path, expected in earlier['protectedFiles'].items():
        assert digest(ROOT/path)==expected, path
        if path not in protected:protected.append(path)
    report={'checkedAtUTC':datetime.now(timezone.utc).isoformat(),'profilesReviewed':151,
            'decisions':dict(counts),'successfulCandidates':len(candidates),
            'readyCandidates':len(chosen),'historicalFailedSubmissions':sum(j['status']=='failed' for j in jobs.values()),
            'nativePortraitsProtected':len(set(recovered)&native_ids),
            'nativeCandidatesArchived':sum(j['agentQA']['status']=='excluded-native-portrait' for j in candidates),
            'paintedRevisionCandidates':sum(j['recipe'].get('workflow')=='painted-portrait-correction-v2' for j in candidates),
            'rejectedEarlierFinish':sum(j['agentQA']['status']=='rejected-style' for j in candidates),
            'imagesDecoded':len(images),'protectedFilesUnchanged':protected,
            'latestCandidates':chosen,'errors':[]}
    save(OUT/'validation.json',report)
    print(f'PASS: 151 reviewed profiles; {len(chosen)} ready candidates; {len(set(recovered)&native_ids)} native portraits protected; {len(images)} images decoded; {len(protected)} live files unchanged.')

if __name__=='__main__':main()
