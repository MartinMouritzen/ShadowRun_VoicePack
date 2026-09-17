#!/usr/bin/env python3
"""Audit the full HK cast and the exact ownership/audio contract of reviewed identity splits."""
import hashlib
import json
from pathlib import Path
from datetime import datetime, timezone

ROOT=Path(__file__).resolve().parents[3]
DATA=ROOT/'games/shadowrun/app/data/hk'
OUT=ROOT/'games/shadowrun/docs/identity-review-hk'
EVIDENCE=ROOT/'games/shadowrun/docs/portrait-review-hk'
AUDIO=ROOT/'games/shadowrun/app/audio/hk'
def read(p):return json.loads(p.read_text())
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    plan=read(Path(__file__).with_name('identity_splits_hk.json'))['profiles']
    chars=read(DATA/'characters.json');by={c['id']:c for c in chars['characters']}
    barks=read(DATA/'barks.json');speakers=read(DATA/'bark_speakers.json')['barks']
    takes=read(DATA/'takes.json');original_takes=read(OUT/'before/takes.json')
    review=read(OUT/'before/portrait_review.json');models=read(OUT/'before/character_models.json')
    baseline=read(OUT/'original-cast.json');ui=read(OUT/'ui-validation.json')
    errors=[];groups={};audit=[];line_owners={}
    for c in chars['characters']:
        for l in c.get('lines',[]):
            key=f"{l['c']}_{l['n']}"+('@'+l['runtimeActorId'] if l.get('runtimeActorId') else '')
            line_owners.setdefault(key,[]).append(c['id'])
    for r in plan:
        cid=r['id'];groups.setdefault(r['source'],[]).append(cid)
        if cid not in by:errors.append('Missing character '+cid);continue
        if by[cid].get('gender')!=r['gender']:errors.append('Wrong gender '+cid)
        for key in r['nodeKeys']:
            if line_owners.get(key)!=[cid]:errors.append('Wrong dialogue owner '+key)
        for key in r['barkKeys']:
            base,_,runtime=key.partition('@')
            if runtime:
                expected=base+'@'+r['actorIds'][0]
                found=[c for c in speakers[base]['candidates'] if c['runtimeKey']==r['actorIds'][0] and c['characterId']==cid]
                if len(found)!=1:errors.append('Wrong actor bark owner '+expected)
                if not takes.get('_barks',{}).get(expected,{}).get('selected'):errors.append('Lost bark keeper '+expected)
            elif barks[base].get('characterId')!=cid:errors.append('Wrong fixed bark owner '+base)
    for c in baseline:
        old=review.get('profiles',{}).get(c['id'],{})
        if c['id'] in groups:
            decision='split-reviewed-people';reason='Exact scene actors, dialogue/narration and model evidence distinguish the people listed as successors.'
        elif old.get('status') and old['status']!='eligible':
            decision='no-humanoid-portrait';reason=old.get('reason') or 'Non-person source, written text, tutorial, or non-humanoid object.'
        elif c.get('portrait'):
            decision='retain-existing-identity-and-native-art';reason='Original game portrait retained. Repeated scene spawns, aliases and generic stand-in models do not establish another person. The cross-character source audit found no additional same-label speaking people here.'
        else:
            decision='retain-reviewed-identity';reason='Source-reviewed portrait/model design remains associated with this person; no further distinct same-label speaking actor was identified.'
        audit.append({**c,'decision':decision,'reason':reason,'successors':groups.get(c['id'],[]),'modelEvidence':models.get(c['id'],[]),'priorPortraitReview':old})
    preserved=0;missing=[];copies=0
    for cid,bucket in original_takes.items():
        for key,entry in bucket.items():
            current=takes.get(cid,{}).get(key,{})
            paths={t['file'] for t in current.get('takes',[])}
            for t in entry.get('takes',[]):
                if t['file'] not in paths:errors.append('Lost historical take record '+t['file'])
                if (AUDIO/t['file']).is_file():preserved+=1
                else:missing.append(t['file'])
    for bucket in takes.values():
        for entry in bucket.values():
            for t in entry.get('takes',[]):
                source=t.get('inheritedFrom',{}).get('file')
                if not source:continue
                if not (AUDIO/source).is_file() or not (AUDIO/t['file']).is_file():errors.append('Missing inherited audio '+t['file']);continue
                if digest(AUDIO/source)!=digest(AUDIO/t['file']):errors.append('Altered inherited audio '+t['file'])
                copies+=1
    if ui['javascriptErrors']:errors+=ui['javascriptErrors']
    report={'checkedAtUTC':datetime.now(timezone.utc).isoformat(),'passed':not errors,'originalProfilesAudited':len(baseline),'currentProfiles':ui['effectiveCastCount'],'sharedLabelsSplit':len(groups),'resultingProfiles':len(plan),'newProfiles':len(plan)-2,'knownIdentitiesReused':['Kara Leung','Patrick Lo'],'castingReviewsRequested':sum(r['voiceReview']['unlock'] for r in plan),'preservedHistoricalTakeRecordsWithFiles':preserved,'historicalMissingFiles':missing,'byteIdenticalIndependentTakeCopies':copies,'errors':errors,'profiles':audit,'identityPlan':plan,'limits':['Game playback has not been exercised in a live playthrough.','Generic modular bodies without assembled meshes establish metatype/gender, not exact facial features or clothing.','Existing recordings are retained; unlocked cast choices await the user’s review.']}
    (OUT/'audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('profiles','identityPlan','historicalMissingFiles')},ensure_ascii=False,indent=2))
    if errors:raise SystemExit(1)
if __name__=='__main__':main()
