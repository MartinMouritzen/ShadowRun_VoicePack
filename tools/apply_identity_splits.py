#!/usr/bin/env python3
"""Apply reviewed person identities without discarding audio or overwriting later user casting.

Run after extraction/reattribution and before deduplication, packing or Lab review.
Stable source keys stay unchanged unless the same line can be spoken by different actors.
Those keys use the exact scene actor ID, resolved by both dialogue and bark runtime hooks.
"""
import copy
import hashlib
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[3]
GAME = sys.argv[1] if len(sys.argv) > 1 else 'hk'
DATA = ROOT / 'games/shadowrun/app/data' / GAME
AUDIO = ROOT / 'games/shadowrun/app/audio' / GAME
PLAN = Path(__file__).with_name(f'identity_splits_{GAME}.json')

def read(path, default=None):
    return json.loads(path.read_text()) if path.exists() else ({} if default is None else default)

def write(path, doc):
    text = json.dumps(doc, ensure_ascii=False, indent=1) + '\n'
    if not path.exists() or path.read_text() != text:
        path.write_text(text)

def apply():
    if not PLAN.exists(): return
    plan = read(PLAN)['profiles']
    names = ['characters','takes','picks','voice_locks','char_notes','nodes','line_segments',
             'spoken_overrides','directed','directed_prefix','text_edits','seg_overrides',
             'barks','bark_speakers','bark_overrides','dupes','variants','portrait_briefs',
             'portraits_ai','portrait_picks','portrait_review','portrait_generation_jobs','character_models','attribution_reviews']
    docs = {n: read(DATA/(n+'.json')) for n in names}
    original = copy.deepcopy(docs)
    cs = docs['characters']['characters']; by = {c['id']:c for c in cs}
    previous = read(DATA/'identity_splits_applied.json').get('profiles',{})
    applied = dict(previous)
    source_ids = {r['source'] for r in plan}
    oldlines = {cid:{f"{l['c']}_{l['n']}":l for l in by.get(cid,{}).get('lines',[])} for cid in source_ids}
    aliases = original['dupes']

    def copy_take(src, dst, key, newkey):
        bucket = original['takes'].get(src,{})
        entry = bucket.get(key)
        if not entry or not entry.get('selected'):
            base, sep, vid = key.partition('#')
            canonical = aliases.get(src,{}).get(base)
            if canonical:
                inherited = bucket.get(canonical + (sep+vid if sep else ''))
                if inherited:
                    entry = copy.deepcopy(entry or {'takes':[],'selected':None})
                    known={t['file'] for t in entry['takes']}
                    entry['takes'] += [t for t in inherited.get('takes',[]) if t['file'] not in known]
                    entry['selected'] = inherited.get('selected')
        if not entry: return
        cur = docs['takes'].setdefault(dst,{}).setdefault(newkey,{'takes':[],'selected':None})
        for take in entry.get('takes',[]):
            srcfile=take['file']; source=AUDIO/srcfile
            if src==dst and key==newkey: continue
            # Copies give independently editable/deletable histories to both identities.
            filename = hashlib.sha256((newkey+'|'+srcfile).encode()).hexdigest()[:24]+'.mp3'
            rel=f'{dst}/takes/identity_{filename}'; dest=AUDIO/rel
            if source.exists() and not dest.exists():
                dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,dest)
            if not any(t['file']==rel for t in cur['takes']):
                cur['takes'].append({**take,'file':rel,'inheritedFrom':{'characterId':src,'key':key,'file':srcfile}})
            if newkey not in original['takes'].get(dst,{}) and entry.get('selected')==srcfile and source.exists():
                cur['selected']=rel

    for row in plan:
        src,cid=row['source'],row['id']; first=cid not in previous
        if cid not in by:
            c={**copy.deepcopy(by.get(src,{})),'id':cid,'name':row['name'],'lines':[]}
            c.setdefault('portrait',None);c.setdefault('archetype',None)
            if row.get('clearNativePortrait'):
                c['portrait']=None
                c.pop('portraitFile',None)
            cs.append(c);by[cid]=c
        c=by[cid]
        old_review = c.get('identity',{}).get('castingReviewRequired',row['voiceReview']['unlock'])
        c['name']=row['name'];c['identity']={'sourceId':src,'sourceName':row.get('sourceName',src),'label':row['label'],'actorIds':row['actorIds'],'voiceReview':row['voiceReview']['reason']}
        if row.get('gender'):c['gender']=row['gender']
        if first:
            if not row.get('existingIdentity'):
                if src in docs['picks']:docs['picks'].setdefault(cid,copy.deepcopy(docs['picks'][src]))
                notes=copy.deepcopy(docs['char_notes'].get(src,{}))
                notes.update(bio=row['canon'],direction=row.get('direction') or row['canon'],gender=row.get('gender'))
                notes.pop('suggestions',None)
                docs['char_notes'].setdefault(cid,notes)
                if src in docs['directed_prefix']:docs['directed_prefix'].setdefault(cid,docs['directed_prefix'][src])
                locks=docs['voice_locks'].setdefault('locked',[])
                if row['voiceReview']['unlock']:
                    if cid in locks:locks.remove(cid)
                elif docs['voice_locks'].get('all') or src in locks:
                    if cid not in locks:locks.append(cid)
            c['identity']['castingReviewRequired']=row['voiceReview']['unlock']
        else:
            c['identity']['castingReviewRequired']=old_review
        if not previous.get(cid,{}).get('effectiveCastingMigrated'):
            if row.get('promotedBarkPick'):
                docs['picks'][cid]=copy.deepcopy(row['promotedBarkPick'])
                for key in row.get('promotedBarkOverrides',[]):
                    base,_,runtime=key.partition('@')
                    if runtime:
                        for actor in row['actorIds']:docs['bark_overrides'].pop(base+'@'+actor,None)
                    else:docs['bark_overrides'].pop(key,None)
            for key in row.get('retiredSegmentOverrides',[]):docs['seg_overrides'].pop(key,None)
            c['identity']['castingReviewRequired']=row['voiceReview']['unlock']
            locks=docs['voice_locks'].setdefault('locked',[])
            if row['voiceReview']['unlock']:
                if cid in locks:locks.remove(cid)
            elif src in locks and cid not in locks:locks.append(cid)
        for key in row['nodeKeys']:
            base,_,actor=key.partition('@')
            line=oldlines.get(src,{}).get(base)
            if line is None:
                line=next((l for l in c['lines'] if f"{l['c']}_{l['n']}"==base and l.get('runtimeActorId','')==actor),None)
            if line is None:raise ValueError(f'Missing reviewed source {src}: {key}')
            if not any(f"{l['c']}_{l['n']}"==base and l.get('runtimeActorId','')==actor for l in c['lines']):
                ln=copy.deepcopy(line)
                if actor:ln['runtimeActorId']=actor
                ln['attribution']='reviewed-person-identity';ln['attributionReason']=row['canon']
                c['lines'].append(ln)
            if base in docs['nodes']:
                docs['nodes'][key]={**docs['nodes'][base],'who':cid,'nm':row['name']}
            prior_review = original['attribution_reviews'].get(base)
            if prior_review and prior_review.get('owner') == src:
                docs['attribution_reviews'][key] = {**prior_review,'owner':cid}
            if row.get('genderConflict') or (src=='name_frightenedresident' and actor):
                docs['attribution_reviews'][key] = {'owner':cid,'status':'confirmed','reason':row.get('genderConflict') or 'The conversation targets the surviving actor. Narration may describe the other civilian; exact actor ID determines the speaking person.'}
            for name in ['line_segments','spoken_overrides','directed','text_edits','seg_overrides']:
                for k,v in original[name].items():
                    if k==base or k.startswith(base+'~') or k.startswith(base+'#'):
                        docs[name].setdefault(key+k[len(base):],copy.deepcopy(v))
            for k,v in original['variants'].get('segments',{}).items():
                if k==base or k.startswith(base+'~'):docs['variants'].setdefault('segments',{}).setdefault(key+k[len(base):],copy.deepcopy(v))
            raw=original['line_segments'].get(base)
            segkeys=[];gi=ci=0;nchar=sum(s['who']=='char' for s in raw or [])
            for seg in raw or []:
                if seg['who']=='gm':segkeys.append(('narrator',base+f'~g{gi}'));gi+=1
                else:segkeys.append((src,base if nchar==1 else base+f'~c{ci}'));ci+=1
            if not raw:segkeys=[(src,base)]
            for owner,k in segkeys:
                dst='narrator' if owner=='narrator' else cid
                newkey=key+k[len(base):]
                if first or src in oldlines and base in oldlines[src]:
                    copy_take(owner,dst,k,newkey)
                    for vid in original['variants'].get('segments',{}).get(k,{}).get('v',{}):copy_take(owner,dst,k+'#'+vid,newkey+'#'+vid)
        applied[cid]={'source':src,'name':row['name'],'effectiveCastingMigrated':True}

    # Fixed barks retain text hashes. Dynamic same-name actors get distinct exact actor suffixes.
    for base, info in list(docs['bark_speakers'].get('barks',{}).items()):
        if info.get('classification')!='dynamic':continue
        candidates=[]
        for cand in info.get('candidates',[]):
            src=cand['characterId']; oldkey=base+'@'+cand['runtimeKey']
            matches=[r for r in plan if r['source']==src and oldkey in r['barkKeys']]
            if not matches:candidates.append(cand);continue
            for r in matches:
                if len(r['actorIds'])!=1:raise ValueError(f'Expected exact actor for {r["id"]}: {oldkey}')
                aid=r['actorIds'][0];newkey=base+'@'+aid
                candidates.append({**cand,'characterId':r['id'],'actorName':r['name'],'runtimeKey':aid,'sourceActorName':cand['actorName'],'sourceActors':[a for a in cand.get('sourceActors',[]) if a['id']==aid]})
                copy_take('_barks','_barks',oldkey,newkey)
                # A qualified bark's script and direction belong with its inherited audio.
                # Otherwise the new identity displays plain text while its take was generated
                # with the user's old direction, and coverage falsely demands another take.
                for name in ['directed', 'text_edits', 'spoken_overrides']:
                    if oldkey in original[name]:
                        docs[name].setdefault(newkey, copy.deepcopy(original[name][oldkey]))
        info['candidates']=candidates
    for r in plan:
        for key in r['barkKeys']:
            if '@' in key:continue
            b=docs['barks'][key];b['sourceSpeaker']=b.get('sourceSpeaker',b['speaker']);b['speaker']=r['name'];b['characterId']=r['id']
            if key in docs['bark_speakers'].get('barks',{}):docs['bark_speakers']['barks'][key].update(speaker=r['name'],characterId=r['id'])

    # Portrait association is explicit in the plan; source design IDs and generation history stay auditable.
    for r in plan:
        cid,src=r['id'],r['source']; bid=r.get('portraitBriefId') or r.get('briefId')
        docs['character_models'][cid]=[{**sm,'label':r['label']} for sm in r['sourceModels']]
        if not bid:continue
        donor=r.get('portraitDonor') or r.get('briefId')
        if not donor:continue
        if bid not in docs['portrait_briefs']:
            docs['portrait_briefs'][bid]=copy.deepcopy(original['portrait_briefs'][donor])
        b=docs['portrait_briefs'][bid]
        b.update(characterId=cid,name=r['name'],label=r['label'],canon=r['canon'],nodeKeys=r['nodeKeys'],actorIds=r['actorIds'],barkKeys=r['barkKeys'],sourceModels=r['sourceModels'])
        if r.get('existingIdentity'):
            b['runtimeScope']='lab-only'
        donorowner=original['portrait_briefs'][donor].get('characterId',donor.split('@')[0])
        art=docs['portraits_ai'].setdefault(cid,{'files':[],'details':{}})
        sourceart=original['portraits_ai'].get(donorowner,{})
        files=[f for f in sourceart.get('files',[]) if sourceart.get('details',{}).get(f,{}).get('briefId',donorowner)==donor]
        for f in (files if cid not in previous else []):
            if f not in art['files']:art['files'].append(f)
            art.setdefault('details',{}).setdefault(f,{**sourceart.get('details',{}).get(f,{}),'briefId':bid,'inheritedDesign':donor})
        if donor in original['portrait_picks']:docs['portrait_picks'].setdefault(bid,original['portrait_picks'][donor])
        if bid!=donor:
            for jk,j in original['portrait_generation_jobs'].items():
                if j.get('briefId')==donor:
                    docs['portrait_generation_jobs'].setdefault(bid+':inherited:'+jk,{**j,'briefId':bid,'charId':cid,'inheritedFromJob':jk})
        else:
            for j in docs['portrait_generation_jobs'].values():
                if j.get('briefId')==bid:j['charId']=cid
        docs['portrait_review'].setdefault('profiles',{})[cid]={'status':'eligible','briefIds':[bid],'reason':r['canon']}
        docs['character_models'][cid]=[{**sm,'briefId':bid,'label':r['label']} for sm in r['sourceModels']]
    # Drain original placeholders; retain old notes/picks/takes as a recoverable archive.
    for src in source_ids:
        if src in by:
            moved={k.split('@')[0] for r in plan if r['source']==src for k in r['nodeKeys']}
            by[src]['lines']=[l for l in by[src].get('lines',[]) if f"{l['c']}_{l['n']}" not in moved]
            by[src]['identityArchive']=True
    docs['characters']['characters']=[c for c in cs if not c.get('identityArchive') or c.get('lines')]
    if GAME == 'hk':
        sys.path.insert(0, str(ROOT/'lab'))
        from portrait_briefs import runtime_exclusion
        cast = {c['id']: c for c in docs['characters']['characters']}
        for bid, brief in docs['portrait_briefs'].items():
            cid = brief.get('characterId', bid.split('@')[0])
            reason = runtime_exclusion(brief, cast.get(cid))
            if reason:
                brief.update(eligible=False, exclusionReason=reason, portraitScope='no-runtime-portrait')
                docs['portrait_review'].setdefault('profiles', {}).setdefault(cid, {}).update(status='no-runtime-portrait', reason=reason, briefIds=[bid])
    for n,d in docs.items():write(DATA/(n+'.json'),d)
    write(DATA/'identity_splits_applied.json',{'version':1,'profiles':applied})
    print(f'{GAME}: applied {len(plan)} person identities from {len(source_ids)} shared labels; original recordings retained.')

if __name__=='__main__':apply()
