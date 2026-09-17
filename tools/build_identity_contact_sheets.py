import json
from pathlib import Path
from PIL import Image,ImageOps,ImageDraw
R=Path(__file__).resolve().parents[3];p=R/'games/shadowrun/app/data/hk';b=json.loads((p/'portrait_briefs.json').read_text());a=json.loads((p/'portraits_ai.json').read_text());pk=json.loads((p/'portrait_picks.json').read_text());j=json.loads((p/'portrait_generation_jobs.json').read_text());byfile={v.get('file'):v for v in j.values()};rows=[]
def refs(f,seen=None):
 seen=set() if seen is None else seen
 if f in seen:return []
 seen.add(f);out=[]
 for x in byfile.get(f,{}).get('refs',[]):
  if '/portraits_ai/' in x['path']:out+=refs(Path(x['path']).name,seen)
  else:out.append(x['path'])
 return list(dict.fromkeys(out))
for bid,v in b.items():
 if not v.get('eligible'):continue
 cid=v.get('characterId',bid.split('@')[0]);fs=[f for f in a.get(cid,{}).get('files',[]) if a[cid].get('details',{}).get(f,{}).get('briefId',cid)==bid]
 if not fs:continue
 f=pk.get(bid) if pk.get(bid) in fs else fs[0];rr=[x for x in refs(f) if '/portraits/' in x];rows.append({'bid':bid,'name':v.get('label',v['name']),'file':f,'refs':rr})
rows.sort(key=lambda r:(r['refs'][0] if r['refs'] else '',r['name']))
out=R/'games/shadowrun/docs/portrait-identity-hk';(out/'inventory.json').write_text(json.dumps(rows,indent=2))
for offset in range(0,len(rows),24):
 page=Image.new('RGB',(1440,1200),'#15191e');draw=ImageDraw.Draw(page)
 for i,r in enumerate(rows[offset:offset+24]):
  x=(i%6)*240;y=(i//6)*300
  paths=[R/'games/srr-hk/portraits_ai'/r['file']]+([R/r['refs'][0]] if r['refs'] else [])
  for k,path in enumerate(paths):
   im=Image.open(path).convert('RGB');im=ImageOps.fit(im,(116,220),centering=(.5,.25));page.paste(im,(x+k*120,y+35))
  draw.text((x,y),f'{offset+i+1}. '+r['name'][:32],fill='white');draw.text((x,y+18),'RESULT                REFERENCE',fill='#bbbbbb')
 page.save(out/f'sheet-{offset//24+1}.jpg')
print(len(rows),'portraits,', (len(rows)+23)//24,'sheets')
