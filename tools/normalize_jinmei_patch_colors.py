"""Blender exports emission vertex albedo as COLOR_1 with a white COLOR_0.
These two local unlit patches must use standard glTF base vertex albedo instead.
No mesh, skin, morph, image payload or animation bytes are edited.
"""
import json,struct
from pathlib import Path
PATCHES={'Jinmei_LeftUpperEyeSkin_Clean','Jinmeiq_Waist_Lining_Purple','Jinmei_DeviceTail_Patch'}
def normalize(path):
 path=Path(path);raw=path.read_bytes();n=struct.unpack_from('<I',raw,12)[0];g=json.loads(raw[20:20+n]);b=raw[28+n:];ids={i for i,m in enumerate(g['materials']) if m.get('name') in PATCHES};count=0
 for i in ids:
  m=g['materials'][i];m.setdefault('pbrMetallicRoughness',{})['baseColorFactor']=[1,1,1,1];m.pop('emissiveFactor',None);m.setdefault('extensions',{})['KHR_materials_unlit']={}
 for m in g['meshes']:
  for p in m['primitives']:
   if p.get('material') in ids:
    a=p['attributes']
    if 'COLOR_1' in a:a['COLOR_0']=a.pop('COLOR_1')
    assert 'COLOR_0' in a;count+=1
 g['extensionsUsed']=sorted(set(g.get('extensionsUsed',[]))|{'KHR_materials_unlit'});doc=json.dumps(g,separators=(',',':')).encode();doc+=b' '*(-len(doc)%4);path.write_bytes(struct.pack('<4sII',b'glTF',2,len(doc)+len(b)+28)+struct.pack('<I4s',len(doc),b'JSON')+doc+struct.pack('<I4s',len(b),b'BIN\0')+b);return count
if __name__=='__main__':
 import sys
 for p in sys.argv[1:]:print('NORMALIZED_PATCH_ALBEDO',p,normalize(p))
