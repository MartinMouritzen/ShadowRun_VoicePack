#!/usr/bin/env python3
"""Read-only provenance for each floating-text actor used in HK portrait research."""
import json
from pathlib import Path
from extract_bark_speakers import subs,sub,fields,text,f1,parameters,action_text_and_target,md5key,actor_condition
ROOT=Path(__file__).resolve().parents[3];OUT=ROOT/'games/shadowrun/docs/portrait-review-hk'
SRC=Path('/mnt/c/Program Files (x86)/Steam/steamapps/common/Shadowrun Hong Kong/SRHK_Data/StreamingAssets/ContentPacks')
A=json.load(open('/tmp/hk-source-actors.json'));out={}
for pk in ['HongKong','hk_coda']:
 for surface in ['scenes','maps']:
  for file in sorted((SRC/pk/'data'/surface).glob('*.bytes')):
   for trigger in subs(file.read_bytes(),1):
    for block in subs(trigger,4)+subs(trigger,9):
     for action in subs(block,1):
      if f1(action) not in ['Display Text over Actor','Display Text over Prop','Display Text over Point']:continue
      spoken,target=action_text_and_target(action)
      if not spoken:continue
      ps=parameters(action);ids=ps[0].get('actorIds',[]) if ps else []
      if target=='Triggering Actor':
       for condblock in subs(trigger,3):
        for cond in subs(condblock,1):
         if f1(cond)=='Comparison (Actor)':
          match=actor_condition(cond,{})
          if match and match.get('is') and match.get('actorId'):ids.append(match['actorId'])
      actors=[a for aid in ids for a in A.get(aid,[]) if a['file']==file.name]
      if not actors:actors=[a for aid in ids for a in A.get(aid,[])]
      row={'scene':file.name,'trigger':f1(trigger),'text':spoken,'target':target,'actorIds':ids,'actors':actors}
      out.setdefault(md5key(spoken),[]).append(row)
# Reviewed dynamic dispatch already records every eligible source actor for a bark.
review=json.load(open(ROOT/'games/shadowrun/app/data/hk/bark_speakers.json')).get('barks',{})
for key,entry in review.items():
 for candidate in entry.get('candidates',[]):
  for actor in candidate.get('sourceActors',[]):
   out.setdefault(key,[]).append({'text':entry['text'],'target':'reviewed runtime candidate',
     'characterId':candidate['characterId'],'actorIds':[actor['id']],
     'actors':A.get(actor['id'],[]),'reason':entry.get('reason')})
(OUT/'bark-actor-sources.json').write_text(json.dumps(out,ensure_ascii=False,indent=1));print('Bark keys',len(out))
D=json.load(open(OUT/'source-dossiers.json'))
for cid,d in D.items():
 if not d['barksOnly']:continue
 print('\n',cid)
 targets={}
 for key,bark in d['barks']:
  for row in out.get(key.split('@')[0],[]):
   if row.get('characterId') and row['characterId']!=cid:continue
   for a in row['actors']:
    x=targets.setdefault(a['id'],{'actor':a,'keys':[],'text':[]});x['keys'].append(key);x['text'].append(bark['text'])
 for aid,x in targets.items():print(aid,x['actor']['label'],x['actor']['model'],x['text'])
