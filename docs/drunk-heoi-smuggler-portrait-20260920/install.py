from pathlib import Path
import json,hashlib,shutil,datetime,os
R=Path('/home/mmo/dev/voices');O=R/'games/shadowrun/docs/drunk-heoi-smuggler-portrait-20260920'
load=lambda p:json.loads(p.read_text());sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
ui=load(O/'voice-lab-validation.json');assert ui['realWrites']==0 and not ui['errors']
v=load(O/'pack-validation.json');assert ui['selectedPortrait']==v['selected'];name=v['packedFile'];src=O/'validated-build'/name
assert sha(src)==v['sha256']
assert load(R/'games/shadowrun/app/data/hk/portrait_picks.json')['name_drunkheoismuggler']==v['selected']
game=Path('/mnt/c/Program Files (x86)/Steam/steamapps/common/Shadowrun Hong Kong')
dest=game/'BepInEx/plugins/SRRVoices/portraits'/name
pack=R/'games/shadowrun/portraits_pack/hk'/name
for base in [pack.parent,dest.parent]:
 index=dict(row.split('\t') for row in (base/'portraits.index').read_text().splitlines() if row and not row.startswith('#'))
 assert all(index.get(k)==name for k in v['exactNodeKeys'])
stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
backup=game/'VoicesBackups'/('drunk-heoi-smuggler-portrait-'+stamp);backup.mkdir(parents=True)
shutil.copy2(dest,backup/name);shutil.copy2(pack,O/'before'/name)
old=sha(dest)
for target in [pack,dest]:
 temp=target.with_suffix('.smuggler-new.tmp');shutil.copy2(src,temp);os.replace(temp,target);assert sha(target)==v['sha256']
receipt={'installedAt':stamp,'file':str(dest),'backup':str(backup/name),'previousSha256':old,'installedSha256':sha(dest),'validatedSha256':v['sha256'],'workspaceSha256':sha(pack),'size':v['size'],'verifiedDialogueKeys':len(v['exactNodeKeys']),'restartRequired':True,'gameRestarted':False,'newMaster':str(R/'games/srr-hk/portraits_ai'/v['selected'])}
(O/'installation.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt,indent=2))
