from pathlib import Path
import json,shutil,hashlib,time,os
from PIL import Image
R=Path('/home/mmo/dev/voices');D=R/'games/shadowrun/app/data/hk';O=R/'games/shadowrun/docs/smuggler-portrait-20260926';C='name_smuggler';F='name_smuggler_model_20260926.png'
load=lambda p:json.loads(p.read_text())
def save(p,d):
 t=p.with_suffix(p.suffix+'.smuggler-tmp');t.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n');os.replace(t,p)
r=load(O/'generation-1/result.json');src=Path(r['file']);now=time.time()
assert r['unlimited'] and r['creditsConsumed']==0 and hashlib.sha256(src.read_bytes()).hexdigest()==r['sha256']
with Image.open(src) as im:im.verify()
c=next(c for c in load(D/'characters.json')['characters'] if c['id']==C);assert not c.get('portraitFile') and not c.get('portrait')
assert r['creditsConsumed']==0
assert load(D/'portrait_identity_reviews.json')[C]['name_smuggler_77b1c73a.png']['note']==load(O/'source-notes.json')['userNote'], 'User note changed during generation'
backup=O/'before';backup.mkdir(exist_ok=True)
files=['portraits_ai','portrait_picks','portrait_briefs','portrait_identity_reviews','portrait_identity_findings']
for n in files:
 p=backup/(n+'.json');assert not p.exists(),'Already applied';shutil.copy2(D/(n+'.json'),p)
old=load(D/'portrait_picks.json')[C];assert old=='name_smuggler_77b1c73a.png'
shutil.copy2(src,R/'games/srr-hk/portraits_ai'/F);shutil.copy2(src,Path('/mnt/c/dev/voices/Review/Smuggler-20260926/smuggler-new.png'))
prompt=(O/'prompt.txt').read_text().strip();note=load(O/'source-notes.json')['userNote']
refs=[{'path':load(O/'source-notes.json')['reference'],'reason':'Primary likeness and costume evidence: shaved sides, slicked-back black hair with short ponytail, clean-shaven lean weathered face, charcoal rigger jumpsuit with tall collar, gray side panels, diagonal chest straps and red indicator light.'}]
review='Compared with recovered scene appearance s4h6c4 (NPC_HK_Tech_RiggerJumpsuit): shaved sides, slicked-back ponytail, clean-shaven lean weathered tan face, tall-collared charcoal jumpsuit, gray side panels, diagonal straps, red indicator light and wrist band. Broad grin kept from narration. Painted finish, blurred Heoi waterfront background.'
art=load(D/'portraits_ai.json');e=art[C];assert F not in e['files'];e['files'].append(F)
e['details'][F]={'briefId':C,'prompt':prompt,'refs':refs,'model':r['model'],'aspectRatio':'3:4','visualReview':'agent-reviewed','reviewNotes':review,'provider':'Magnific website Unlimited','creationId':r['creation'],'webUrl':r['webUrl'],'sha256':r['sha256'],'createdAt':now,'unlimited':True,'creditsConsumed':0,'sourceEvidence':'games/shadowrun/docs/smuggler-portrait-20260926/source-notes.json'};save(D/'portraits_ai.json',art)
b=load(D/'portrait_briefs.json');brief=b[C]
brief.setdefault('reviewHistory',[]).append({'review':brief.get('review'),'prompt':brief.get('prompt'),'refs':brief.get('refs'),'model':brief.get('model'),'latestCorrection':brief.get('latestCorrection'),'userCorrectionSource':brief.get('userCorrectionSource'),'archivedAt':now})
brief.update(refs=refs,prompt=prompt,model=r['model'],designChoices='Follow the recovered in-game model over the conflicting narration: lean weathered tan face, clean-shaven, black hair shaved at the sides and slicked back into a short ponytail. Charcoal rigger jumpsuit with tall collar, gray side panels, diagonal chest straps and red indicator light. Keeps the narrated broad white grin; painted finish and softly blurred Heoi waterfront background.',latestCorrection='2026-09-26 user note: '+note)
brief['userCorrectionSource']={'file':old,**load(D/'portrait_identity_reviews.json')[C][old]}
brief['modelReview']={'status':'visually-reviewed','notes':review,'requiresPortraitReview':False,'reviewedAt':now}
brief['review']={'status':'agent-reviewed','approvedOptions':brief.get('review',{}).get('approvedOptions',[]),'reviewedAt':now,'note':'Prior candidate approvals retained. This new candidate has been checked by the agent and remains pending user review.'};save(D/'portrait_briefs.json',b)
reviews=load(D/'portrait_identity_reviews.json');reviews[C][F]={'status':'unreviewed','note':'New model-likeness revision. Existing candidate notes are unchanged.','updatedAt':now};save(D/'portrait_identity_reviews.json',reviews)
f=load(D/'portrait_identity_findings.json');f[C]={'file':old,'action':'replace','status':'agent-reviewed','recommendedFile':F,'note':note,'replacementReview':review,'checkedAt':now,'referencesChecked':[r['path'] for r in refs]};save(D/'portrait_identity_findings.json',f)
picks=load(D/'portrait_picks.json');picks[C]=F;save(D/'portrait_picks.json',picks)
save(O/'registration.json',{'characterId':C,'previous':old,'selected':F,'sha256':r['sha256'],'registeredAt':now,'humanReview':'unreviewed','backup':str(backup)})
for n in files:
 a=load(backup/(n+'.json'));b=load(D/(n+'.json'));assert [k for k in set(a)|set(b) if a.get(k)!=b.get(k)]==[C]
assert load(backup/'portrait_identity_reviews.json')[C][old]==load(D/'portrait_identity_reviews.json')[C][old]
print('Registered and selected:',F)
