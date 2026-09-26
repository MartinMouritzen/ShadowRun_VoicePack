#!/usr/bin/env python3
"""Render installed SRHK character meshes/textures offscreen for portrait research.

Requires UnityPy, numpy, Pillow and moderngl (EGL). Uses the authored bind pose,
not a screenshot of a running game. Does not change or foreground the game.

Rendering is forced onto Mesa llvmpipe: in WSL the EGL default can pick the D3D12 driver on
/dev/dxg, which shares the adapter with the Windows desktop, and a wedge there freezes the
whole machine. render_modular_models / render_scene_models import this module, so they inherit it.
"""
import os
os.environ["LIBGL_ALWAYS_SOFTWARE"]="1";os.environ["GALLIUM_DRIVER"]="llvmpipe";os.environ["MESA_LOADER_DRIVER_OVERRIDE"]="llvmpipe"
import argparse,json,math,re
from pathlib import Path
import numpy as np
import UnityPy
from UnityPy.helpers.MeshHelper import MeshHandler
from PIL import Image,ImageDraw,ImageFont
import moderngl
ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'games/shadowrun/docs/portrait-review-hk/models'
ASSETS=Path('/mnt/c/Program Files (x86)/Steam/steamapps/common/Shadowrun Hong Kong/SRHK_Data/StreamingAssets/standalone')
def slug(s):return re.sub(r'[^a-zA-Z0-9_.-]+','_',s)
def prefab(env,entry):
 go=env.container[entry].read();meshes=[]
 if not hasattr(go,'m_Component'):
  go=next((o.read() for o in env.objects if o.type.name=='GameObject'
           and o.read().m_Name.lower()==entry),go)
 if not hasattr(go,'m_Component'):
  raise ValueError('Container name resolves to a texture, with no matching character prefab')
 return go

def collect_meshes(go,texture_override=None,tint=None,modular=False):
 meshes=[]
 def visit(g,parent=np.eye(4,dtype='f4')):
  components=[p.read() for _,p in g.m_Component if p]
  transform=next((o for o in components if o.__class__.__name__=='Transform'),None)
  world=parent
  if transform is not None:
   q=transform.m_LocalRotation;x,y,z,w=q.x,q.y,q.z,q.w
   rotation=np.array([[1-2*y*y-2*z*z,2*x*y-2*z*w,2*x*z+2*y*w],
                      [2*x*y+2*z*w,1-2*x*x-2*z*z,2*y*z-2*x*w],
                      [2*x*z-2*y*w,2*y*z+2*x*w,1-2*x*x-2*y*y]],dtype='f4')
   s=transform.m_LocalScale;p=transform.m_LocalPosition
   local=np.eye(4,dtype='f4');local[:3,:3]=rotation@np.diag([s.x,s.y,s.z]);local[:3,3]=[p.x,p.y,p.z]
   world=parent@local
  for obj in components:
   if obj.__class__.__name__=='Transform':
    for ch in obj.m_Children:visit(ch.read().m_GameObject.read(),world)
   kind=obj.__class__.__name__
   if kind in ('SkinnedMeshRenderer','MeshRenderer') and obj.m_Enabled:
    meshptr=getattr(obj,'m_Mesh',None)
    if kind=='MeshRenderer':
     mf=next((x for x in components if x.__class__.__name__=='MeshFilter'),None)
     meshptr=mf.m_Mesh if mf is not None else None
    if not meshptr or not obj.m_Materials:continue
    mh=MeshHandler(meshptr.read());mh.process()
    v=np.array(mh.m_Vertices,dtype='f4');uv=np.array(mh.m_UV0,dtype='f4')[:,:2]
    if kind=='MeshRenderer':v=(np.c_[v,np.ones(len(v))]@world.T)[:,:3].astype('f4')
    elif modular and transform is not None:
     # SkinnedMeshTools.ProcessBonedObject preserves localScale, and the
     # runtime combiner resets local position/rotation before baking meshes.
     s=transform.m_LocalScale;v=v*np.array([s.x,s.y,s.z],dtype='f4')
    for ix,tri in enumerate(mh.get_triangles()):
     matptr=obj.m_Materials[min(ix,len(obj.m_Materials)-1)]
     if not matptr:continue
     mat=matptr.read()
     te=next((v for k,v in mat.m_SavedProperties.m_TexEnvs if k.name in ('_MainTex','_Diffuse')),None)
     if texture_override is None and (te is None or not te.m_Texture):continue
     tex=texture_override.copy() if texture_override is not None else te.m_Texture.read().image.convert('RGBA')
     if tint is not None:
      pixels=np.asarray(tex,dtype='f4')/255;rgb=pixels[:,:,:3];color=np.array(tint)
      pixels[:,:,:3]=np.where(rgb<.5,2*rgb*color,1-2*(1-rgb)*(1-color))
      tex=Image.fromarray(np.clip(pixels*255,0,255).astype('uint8'))
     idx=np.array(tri,dtype='i4').reshape(-1)
     meshes.append((v,uv,idx,tex))
 visit(go)
 return meshes

def render_model(env,entry,dest,clothing=False):
 go=prefab(env,entry)
 return render_meshes(collect_meshes(go),dest,go.m_Name,clothing)

def render_meshes(meshes,dest,label,clothing=False):
 if not meshes:raise ValueError('No visible textured skinned meshes')
 allv=np.concatenate([m[0] for m in meshes]);lo=allv.min(0);hi=allv.max(0);height=float(hi[1]-lo[1]);center=(hi+lo)/2
 ctx=moderngl.create_standalone_context(backend='egl');ctx.enable(moderngl.DEPTH_TEST)
 prog=ctx.program(vertex_shader='''#version 330
 in vec3 pos;in vec2 uv;out vec2 tx;uniform mat4 transform;
 void main(){gl_Position=transform*vec4(pos,1.0);tx=uv;}''',fragment_shader='''#version 330
 uniform sampler2D diffuse;in vec2 tx;out vec4 frag;
 void main(){vec4 c=texture(diffuse,tx);if(c.a<0.5)discard;frag=vec4(c.rgb,1.0);}''')
 size=(520,700);fbo=ctx.simple_framebuffer(size);fbo.use();panels=[]
 for angle,head in [(0,False),(-35,True),(180,False)]:
  a=math.radians(angle);rotation=np.array([[math.cos(a),0,math.sin(a),0],[0,1,0,0],[-math.sin(a),0,math.cos(a),0],[0,0,0,1]],dtype='f4')
  tr=np.eye(4,dtype='f4');tr[:3,3]=-center
  span=height*(.49 if head else 1.07)
  if head:tr[1,3]=-(hi[1]-height*.22)
  if clothing:
   # Costume-only camera: excludes the reused prefab's face when narration
   # identifies a different person/gender. This is another geometry render.
   span=height*.32;tr[1,3]=-(lo[1]+height*.69)
  # Unity's left-handed coordinates need an X reflection for this GL view.
  scale=np.diag([-2/(span*size[0]/size[1]),2/span,-.2,1]).astype('f4')
  prog['transform'].write((scale@rotation@tr).T.tobytes());fbo.clear(.14,.17,.2,1,depth=1)
  for v,uv,idx,tex in meshes:
   data=np.concatenate([v,uv],axis=1).astype('f4');buf=ctx.buffer(data.tobytes());ib=ctx.buffer(idx.tobytes());va=ctx.vertex_array(prog,[(buf,'3f 2f','pos','uv')],ib)
   t=ctx.texture(tex.size,4,tex.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes());t.use();t.filter=(moderngl.LINEAR,moderngl.LINEAR);va.render();t.release();va.release();ib.release();buf.release()
  im=Image.frombytes('RGB',size,fbo.read(components=3)).transpose(Image.Transpose.FLIP_TOP_BOTTOM);panels.append(im)
 sheet=Image.new('RGB',(1560,735),'#242c33')
 for i,im in enumerate(panels):sheet.paste(im,(i*520,0))
 clean_dest=dest.with_name(dest.stem+'_reference.png')
 clean_dest.parent.mkdir(parents=True,exist_ok=True);sheet.save(clean_dest)
 ImageDraw.Draw(sheet).text((12,708),label+' | original game mesh + diffuse texture | '+('costume details only' if clothing else 'bind-pose front / detail / back'),fill='white',font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',18))
 dest.parent.mkdir(parents=True,exist_ok=True);sheet.save(dest);ctx.release()
 return {'referenceFile':str(clean_dest.relative_to(ROOT)), 'object':label,'meshCount':len(meshes),'bounds':[lo.tolist(),hi.tolist()]}
def main():
 p=argparse.ArgumentParser();p.add_argument('--models',nargs='*');p.add_argument('--force',action='store_true');p.add_argument('--clothing-only',action='store_true');a=p.parse_args()
 ds=json.loads((OUT.parent/'source-dossiers.json').read_text());models=a.models or sorted({x['model'] for d in ds.values() for x in d['actorModels'] if x.get('model')})
 indexpath=OUT/'index.json';index=json.loads(indexpath.read_text()) if indexpath.exists() else {}
 targets={}
 for model in models:
  if model in index and index[model].get('clothingFile' if a.clothing_only else 'file') and not a.force:continue
  pack,local=model.split(':',1) if ':' in model else ('Seattle',model)
  name=local.rsplit('/',1)[-1].lower();targets.setdefault(pack,{}).setdefault(name,[]).append(model)
 for pack,names in targets.items():
  for bundle in sorted((ASSETS/pack).glob('*characters*.assetbundle')):
   try:env=UnityPy.load(str(bundle))
   except Exception as e:print('BUNDLE ERROR',bundle.name,str(e));continue
   for entry in set(env.container)&set(names):
    for model in names.pop(entry):
     try:
      dest=OUT/(slug(model)+('_clothing' if a.clothing_only else '')+'.png');result=render_model(env,entry,dest,a.clothing_only)
      if a.clothing_only:
       index.setdefault(model,{}).update(clothingFile=str(dest.relative_to(ROOT)), clothingReferenceFile=result['referenceFile'])
      else:
       result.update(file=str(dest.relative_to(ROOT)),bundle=str(bundle),model=model);index[model]=result
      print('RENDERED',model,flush=True)
     except Exception as e:index[model]={'error':str(e),'bundle':str(bundle)};print('ERROR',model,str(e),flush=True)
    OUT.mkdir(parents=True,exist_ok=True);indexpath.write_text(json.dumps(index,indent=2))
  for name,ms in names.items():
   for m in ms:index[m]={'error':'No matching character prefab in installed '+pack+' bundles'}
 OUT.mkdir(parents=True,exist_ok=True);indexpath.write_text(json.dumps(index,indent=2));print('Rendered',sum(bool(x.get('file')) for x in index.values()),'of',len(index))
if __name__=='__main__':main()
