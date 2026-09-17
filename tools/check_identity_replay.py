"""Read-only integration check: replay migration in a temporary data directory."""
import importlib.util,json,tempfile,shutil,hashlib
from pathlib import Path
R=Path(__file__).resolve().parents[3];path=R/'games/shadowrun/tools/apply_identity_splits.py';spec=importlib.util.spec_from_file_location('identity',path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
with tempfile.TemporaryDirectory() as td:
 m.DATA=Path(td);m.AUDIO=Path(td)/'audio'
 for f in (R/'games/shadowrun/app/data/hk').glob('*.json'):shutil.copy2(f,m.DATA/f.name)
 p=m.read(m.DATA/'picks.json');p['name_securityguard__4']={'voiceId':'user-recast','voiceName':'User choice'};m.write(m.DATA/'picks.json',p)
 locks=m.read(m.DATA/'voice_locks.json');locks['locked'].append('name_securityguard__4');m.write(m.DATA/'voice_locks.json',locks)
 takes=m.read(m.DATA/'takes.json');key=next(iter(takes['name_securityguard__4']));takes['name_securityguard__4'][key]['selected']=None;m.write(m.DATA/'takes.json',takes)
 m.apply()
 assert m.read(m.DATA/'picks.json')['name_securityguard__4']['voiceId']=='user-recast'
 assert 'name_securityguard__4' in m.read(m.DATA/'voice_locks.json')['locked']
 assert m.read(m.DATA/'takes.json')['name_securityguard__4'][key]['selected'] is None
 hashes={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in m.DATA.glob('*.json')}
 m.apply();after={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in m.DATA.glob('*.json')}
 assert hashes==after,[k for k in hashes if hashes[k]!=after[k]]
 print('Replay passed: later user recasts, locks and keeper choices survive; second application changes no files.')
