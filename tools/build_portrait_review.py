#!/usr/bin/env python3
"""Publish the individually reviewed HK portrait scope; no generation or casting."""
import json,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];DATA=ROOT/'games/shadowrun/app/data/hk';OUT=ROOT/'games/shadowrun/docs/portrait-review-hk'
def main():
 d=json.load(open(OUT/'source-dossiers.json'));b=json.load(open(DATA/'portrait_briefs.json'));cast=json.load(open(OUT/'cast-inventory.json'));by={}
 for bid,v in b.items():by.setdefault(v.get('characterId',bid.split('@')[0]),[]).append(bid)
 reasons={
 'narrator':('not-a-person','Narration describes the world and other people; it has no embodied narrator character.'),
 'name_computer':('device','Computer, Matrix and terminal responses. No humanoid identity to illustrate.'),
 'name_turret':('device','Automated turret and its control interface.'),
 'name_admincomputer':('device','Hotel administration computer and message index.'),
 'name_hoteldatacore':('device','Repulse Bay central data hub, a computer interface.'),
 'name_medicalsupplykiosk':('device','Automated health-service kiosk, including its screen smiley.'),
 'name_cyberwaremachine':('device','CryoGen service machine with a prerecorded greeting.'),
 'name_consolidatedpress':('written-source','News organization byline on written articles, not an individual reporter.'),
 'name_draumingxa':('written-source','Geologist quoted in the written sea-level article; adjacent nodes introduce a quotation, not an on-camera appearance.'),
 'name_gertrudeschoen':('written-source','Financial analyst quoted in a written Consolidated Press article.'),
 'name_liquishan':('written-source','Legal spokesman quoted in that written article; no depicted speaker.'),
 'name_eldermagpie':('written-source','Stockroom-key note on Magpie’s desk; no speaking or depicted Magpie in these lines.'),
 'name_arestechnicianlee':('written-source','Signed warning note inside the power conduit.'),
 'name_chorusofservitors':('non-humanoid','A chorus of creatures with enamel-lined carapaces, explicitly described in the narration; outside humanoid portrait scope.'),
 'bark:Tutorial':('not-a-person','Tutorial and interface notifications, including instructions to select a decker.'),
 'bark:Fuchi Drone':('device','Two automated drones, with machine bodies and existing generic drone references.'),
 'bark:Unknown':('needs-attribution','Four source barks still lack a verified final character. One targets a player slot with developer placeholder wording; the others reference absent actors. No invented face assigned.'),
 'name_exec':('mixed-source','Two Wuxing qi lines belong to Gobbet and Gaichû, who already have original portraits and correct per-line voice overrides. Four other lines are terminal notices. This mixed label does not identify a new executive character.')}
 profiles={}
 for cid,v in d.items():
  if cid in by and not any(b[bid].get('eligible') for bid in by[cid]):status,reason='no-runtime-portrait',b[by[cid][0]].get('exclusionReason','No portrait is displayed in game.')
  elif cid in by:status,reason='eligible','Individual humanoid design reviewed against dialogue, narration and available source actor models.'
  elif cid in reasons:status,reason=reasons[cid]
  elif v.get('screenSpeaker')=='bbs':status,reason='written-source','Anonymous or named BBS handle represented only by written posts. Written-only identities are outside this portrait batch.'
  else:
   assert all(any(s.lower() in cn.lower() for s in ['computer','comp','datastore','archive','terminal','pda','panel']) for cn in v['conversations']),cid
   status,reason='written-source','Author or department represented only in computer correspondence, notices or records: '+', '.join(v['conversations'])+'.'
  evidence=[{'key':x['c']+'_'+str(x['n']),'text':x['t']} for x in v['dialogue'][:2]]
  if not evidence:evidence=[{'key':k,'text':x['text'],'reason':x.get('attributionReason')} for k,x in v['barks']]
  profiles[cid]={'name':v['name'],'status':status,'reason':reason,'briefIds':by.get(cid,[]),'evidence':evidence}
 result={'reviewedAt':time.time(),'game':'srr-hk','originalPortraitProfiles':sum(bool(x.get('portraitFile') or x.get('effectivePortrait',{}).get('src')) for x in cast),'initialMissingProfiles':len(d),'profiles':profiles,'method':'Each generated design is visually inspected for metatype, stated clothing, anatomy and framing. Model references are offscreen renders of original meshes and diffuse textures in bind pose; no running-game screenshot is implied. Narrator descriptions override reused prefab conflicts.'}
 (DATA/'portrait_review.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print('Reviewed',len(profiles),'profiles;',len(by),'eligible profiles;',len(b),'individual designs')
if __name__=='__main__':main()
