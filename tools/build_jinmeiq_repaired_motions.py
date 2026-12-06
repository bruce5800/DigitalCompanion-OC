"""Retarget changed arm pivots; retain secondary curves only after checking their body inputs."""
import importlib.util,sys,json,copy,struct,numpy as np
from pathlib import Path
O=Path('/Users/lizhuolun/Documents/blender模型2/金妹/App交付/v003_Q版颈肩返修');(O/'动作').mkdir(exist_ok=True);(O/'物理').mkdir(exist_ok=True);spec=importlib.util.spec_from_file_location('rt','/Users/lizhuolun/Desktop/DigitalCompanion/tools/retarget/retarget_mixamo_named_glb.py');rt=importlib.util.module_from_spec(spec);spec.loader.exec_module(rt)
clips={'idle':'Idle','happy':'Happy','head_nod_yes':'head nod yes','look_around':'Look Around','sad_idle':'Sad Idle','shaking_head_no':'shaking head no','sitting_idle':'Sitting Idle','talking':'Talking','thankful':'Thankful','thinking':'Thinking','walking':'Walking','waving':'Waving'};sys.argv=['blender','--','--model',str(O/'jinmeiq_neutral.glb'),'--output',str(O/'动作/jinmeiq_motions.glb'),'--no-face-keys']
for label,file in clips.items():sys.argv+=['--clip',label+'=/Users/lizhuolun/Documents/blender模型2/通用/'+file+'.fbx']
if not (O/'动作/jinmeiq_motions.glb').exists():rt.main()
def load(p):
 raw=p.read_bytes();n=struct.unpack_from('<I',raw,12)[0];return json.loads(raw[20:20+n]),bytearray(raw[28+n:])
g,b=load(O/'动作/jinmeiq_motions.glb');neutral,neutral_blob=load(O/'jinmeiq_neutral.glb');assert b.startswith(neutral_blob),'Cached body motion does not match repaired neutral mesh; move the old motion file before rebuilding.';old,ob=load(Path('/Users/lizhuolun/Documents/blender模型2/金妹/App交付/v001/物理/jinmeiq_physics.glb'));names={n['name']:i for i,n in enumerate(g['nodes']) if 'name' in n};cache={}
def array(doc,blob,i):
 a=doc['accessors'][i];v=doc['bufferViews'][a['bufferView']];w={'SCALAR':1,'VEC3':3,'VEC4':4}[a['type']];return np.ndarray((a['count'],w),'<f4',buffer=blob,offset=v.get('byteOffset',0)+a.get('byteOffset',0),strides=(v.get('byteStride',w*4),4)).copy()
def append(i):
 if i in cache:return cache[i]
 a=copy.deepcopy(old['accessors'][i]);data=array(old,ob,i).tobytes();b.extend(bytes(-len(b)%4));a['bufferView']=len(g['bufferViews']);a.pop('byteOffset',None);g['bufferViews'].append({'buffer':0,'byteOffset':len(b),'byteLength':len(data)});b.extend(data);out=len(g['accessors']);g['accessors'].append(a);cache[i]=out;return out
records=[]
for anim in g['animations']:
 before=next(a for a in old['animations'] if a['name']==anim['name']);lookup={(g['nodes'][ch['target']['node']]['name'],ch['target']['path']):ch for ch in anim['channels']};count=0
 for ch in before['channels']:
  name=old['nodes'][ch['target']['node']]['name'];sam=before['samplers'][ch['sampler']]
  if name.startswith(('Hair_','Skirt_','Tail_')):
   assert np.array_equal(array(old,ob,sam['input']),array(g,b,anim['samplers'][0]['input']));copied=copy.deepcopy(ch);copied['target']['node']=names[name];copied['sampler']=len(anim['samplers']);anim['samplers'].append({'input':anim['samplers'][0]['input'],'output':append(sam['output']),'interpolation':sam.get('interpolation','LINEAR')});anim['channels'].append(copied);count+=1
  elif not any(k in name for k in ['Shoulder','Arm','ForeArm','Hand']):
   newch=lookup[(name,ch['target']['path'])];newsam=anim['samplers'][newch['sampler']];assert np.allclose(array(old,ob,sam['input']),array(g,b,newsam['input']),atol=1e-6);assert np.allclose(array(old,ob,sam['output']),array(g,b,newsam['output']),atol=2e-6),(anim['name'],name)
 assert count==27;records.append({'clip':anim['name'],'preserved_secondary_channels':count,'simulation_driving_torso_head_legs_unchanged':True})
g['buffers'][0]['byteLength']=len(b);doc=json.dumps(g,separators=(',',':')).encode();doc+=b' '*(-len(doc)%4);(O/'物理/jinmeiq_physics.glb').write_bytes(struct.pack('<4sII',b'glTF',2,len(doc)+len(b)+28)+struct.pack('<I4s',len(doc),b'JSON')+doc+struct.pack('<I4s',len(b),b'BIN\0')+b);(O/'检查/motion_transfer_report.json').write_text(json.dumps(records,indent=2));print('REPAIRED_Q_12_CLIPS_READY',flush=True)
