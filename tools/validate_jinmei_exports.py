"""Structural acceptance only; rendered pose and device gates are separate."""
import json,struct,hashlib,numpy as np
from pathlib import Path
from pxr import Usd,UsdGeom,UsdSkel
ROOT=Path('/Users/lizhuolun/Documents/blender模型2/金妹/App交付/v001');CLIPS=set(['idle','happy','head_nod_yes','look_around','sad_idle','shaking_head_no','sitting_idle','talking','thankful','thinking','walking','waving'])
def load(path):
 r=path.read_bytes();n=struct.unpack_from('<I',r,12)[0];g=json.loads(r[20:20+n]);off=20+n;n=struct.unpack_from('<I',r,off)[0];return g,r[off+8:off+8+n]
def acc(g,b,i):
 a=g['accessors'][i];n={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}[a['type']];dt=np.dtype({5126:'<f4',5123:'<u2',5121:'u1',5125:'<u4'}[a['componentType']]);v=g['bufferViews'][a['bufferView']];return np.ndarray((a['count'],n),dt,buffer=b,offset=v.get('byteOffset',0)+a.get('byteOffset',0),strides=(v.get('byteStride',n*dt.itemsize),dt.itemsize))
report={}
for prefix in ['jinmei','jinmeiq']:
 base,bb=load(ROOT/'动作'/f'{prefix}_motions.glb');g,b=load(ROOT/'物理'/f'{prefix}_physics.glb');assert b.startswith(bb);assert {a['name'] for a in g['animations']}==CLIPS;assert len(g['skins'])==1 and len(g['skins'][0]['joints'])==49
 clips=[]
 for old,a in zip(base['animations'],g['animations']):
  N=len(old['channels']);assert a['channels'][:N]==old['channels'] and a['samplers'][:len(old['samplers'])]==old['samplers'];assert len(a['channels'])-N==27;targets=[(c['target']['node'],c['target']['path']) for c in a['channels']];assert len(set(targets))==len(targets);assert not any(p=='weights' for _,p in targets)
  for sm in a['samplers']:assert np.isfinite(acc(g,b,sm['input'])).all() and np.isfinite(acc(g,b,sm['output'])).all()
  clips.append({'name':a['name'],'body_channels_preserved':N,'physics_rotation_channels':27})
 out=ROOT/'USD候选'/prefix;stage=Usd.Stage.Open(str(out/f'{prefix}_idle.usdc'));assert stage and not stage.GetRootLayer().GetExternalReferences();meshes=[UsdGeom.Mesh(p) for p in stage.Traverse() if p.IsA(UsdGeom.Mesh)];names=set()
 for me in meshes:
  assert np.isfinite(np.array(me.GetPointsAttr().Get())).all();bd=UsdSkel.BindingAPI(me.GetPrim());w=np.array(bd.GetJointWeightsPrimvar().Get()).reshape(-1,bd.GetJointWeightsPrimvar().GetElementSize());assert np.allclose(w.sum(1),1,atol=2e-5);names.update(bd.GetBlendShapesAttr().Get() or [])
 assert {'expr_blink','expr_wink','expr_wink_r','viseme_a','viseme_i','viseme_u','viseme_e','viseme_o'}<=names,names
 for clip in CLIPS:
  st=Usd.Stage.Open(str(out/f'{prefix}_{clip}.usdc'));a=UsdSkel.Animation.Get(st,'/root/Armature/Skeleton/Anim');assert len(a.GetRotationsAttr().GetTimeSamples())>1
 report[prefix]={'clips':clips,'bones':49,'meshes':len(meshes),'facial_names':sorted(names),'binary_mesh_and_images_prefix_preserved':True,'physics':'120Hz endpoint springs, 27 secondary bones; not full cloth/self collision','structural_checks_passed':True,'app_ready':False,'visual_review_required':True,'device_test_passed':False}
(ROOT/'检查/export_validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print('EXPORT_STRUCTURAL_CHECKS_PASSED',list(report))
