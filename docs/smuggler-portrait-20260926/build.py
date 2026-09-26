from pathlib import Path
import json,hashlib,importlib.util,sys,tempfile,shutil
from PIL import Image
R=Path('/home/mmo/dev/voices');S=R/'games/shadowrun';D=S/'app/data/hk';O=S/'docs/smuggler-portrait-20260926';C='name_smuggler'
load=lambda p:json.loads(p.read_text())
char=next(c for c in load(D/'characters.json')['characters'] if c['id']==C)
name='srrv_design_'+hashlib.sha256(C.encode()).hexdigest()[:16]+'.png'
with tempfile.TemporaryDirectory(prefix='smuggler-portrait-pack-') as td:
 base=Path(td);data=base/'app/data/hk';data.mkdir(parents=True)
 (data/'characters.json').write_text(json.dumps({'characters':[char]}))
 for n in ['portrait_picks','portraits_ai','portrait_briefs']:(data/(n+'.json')).write_text(json.dumps({C:load(D/(n+'.json'))[C]}))
 spec=importlib.util.spec_from_file_location('build_portraits',S/'tools/build_portraits.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
 m.BASE=str(base);m.ROOT=str(R);sys.argv=['build_portraits.py','hk'];m.main()
 built=base/'portraits_pack/hk';index=dict(row.split('\t') for row in (built/'portraits.index').read_text().splitlines());expected={'node:'+l['c']+'_'+str(l['n']) for l in char['lines']}|{'actor:'+a for a in load(D/'portrait_briefs.json')[C].get('actorIds',[])}
 assert set(index)==expected and set(index.values())=={name}
 installed=Path('/mnt/c/Program Files (x86)/Steam/steamapps/common/Shadowrun Hong Kong/BepInEx/plugins/SRRVoices/portraits');checks={}
 for label,path in [('workspace',S/'portraits_pack/hk/portraits.index'),('installed',installed/'portraits.index')]:
  actual=dict(r.split('\t') for r in path.read_text().splitlines() if r and not r.startswith('#'))
  assert all(actual.get(k)==name for k in expected)
  checks[label]={'nodeKeys':len(expected),'file':name,'indexSha256':hashlib.sha256(path.read_bytes()).hexdigest()}
 with Image.open(built/name) as im:assert im.size==(424,556);im.verify()
 target=O/'validated-build';target.mkdir(exist_ok=True)
 shutil.copy2(built/name,target/name);shutil.copy2(built/'portraits.index',target/'smuggler-only.index')
 report={'characterId':C,'selected':load(D/'portrait_picks.json')[C],'packedFile':name,'sha256':hashlib.sha256((built/name).read_bytes()).hexdigest(),'size':[424,556],'checkedRuntimeMappings':checks,'exactNodeKeys':sorted(expected),'nativePortraitProtected':not char.get('portraitFile'),'builder':'games/shadowrun/tools/build_portraits.py, isolated Smuggler fixture','runtimeExecuted':False}
 (O/'pack-validation.json').write_text(json.dumps(report,indent=2)+'\n');print('PASS: portrait built at 424 x 556; all '+str(len(expected))+' runtime mappings verified.')
