"""Copy verified motion/physics samples onto the repaired neutral mesh, by bone name."""
import json,struct,copy,numpy as np
from pathlib import Path
R=Path('/Users/lizhuolun/Documents/blender模型2/金妹/App交付');O=R/'v004_原版语义精修';(O/'动作').mkdir(exist_ok=True)
def load(path):
 r=path.read_bytes();n=struct.unpack_from('<I',r,12)[0];g=json.loads(r[20:20+n]);off=20+n;return g,bytearray(r[off+8:])
g,b=load(O/'jinmei_neutral.glb');old,ob=load(R/'v001/动作/jinmei_motions.glb');names={n['name']:i for i,n in enumerate(g['nodes']) if 'name' in n};mapped={i:names[n['name']] for i,n in enumerate(old['nodes']) if n.get('name') in names}
assert all(c['target']['node'] in mapped for a in old['animations'] for c in a['channels'])
for j,n in enumerate(old['nodes']):
 if j in mapped and n.get('name','').startswith('mixamorig:'):
  nn=g['nodes'][mapped[j]]
  for key,default in [('translation',[0,0,0]),('rotation',[0,0,0,1]),('scale',[1,1,1])]:assert np.allclose(n.get(key,default),nn.get(key,default),atol=1e-6),(n['name'],key)
cache={}
def acc(index):
 if index in cache:return cache[index]
 a=copy.deepcopy(old['accessors'][index]);assert 'sparse' not in a;v=old['bufferViews'][a['bufferView']];width={'SCALAR':1,'VEC3':3,'VEC4':4,'MAT4':16}[a['type']];assert a['componentType']==5126;offset=v.get('byteOffset',0)+a.get('byteOffset',0);data=np.ndarray((a['count'],width),dtype='<f4',buffer=ob,offset=offset,strides=(v.get('byteStride',width*4),4)).tobytes();b.extend(bytes(-len(b)%4));newview=len(g['bufferViews']);g['bufferViews'].append({'buffer':0,'byteOffset':len(b),'byteLength':len(data)});b.extend(data);a['bufferView']=newview;a.pop('byteOffset',None);idx=len(g['accessors']);g['accessors'].append(a);cache[index]=idx;return idx
g['animations']=copy.deepcopy(old['animations'])
for a in g['animations']:
 for sm in a['samplers']:sm['input']=acc(sm['input']);sm['output']=acc(sm['output'])
 for c in a['channels']:c['target']['node']=mapped[c['target']['node']]
g['buffers'][0]['byteLength']=len(b);doc=json.dumps(g,separators=(',',':')).encode();doc+=b' '*(-len(doc)%4);out=O/'动作/jinmei_motions.glb';out.write_bytes(struct.pack('<4sII',b'glTF',2,len(doc)+len(b)+28)+struct.pack('<I4s',len(doc),b'JSON')+doc+struct.pack('<I4s',len(b),b'BIN\0')+b);print('TRANSFERRED_EXACT_SAMPLES',len(g['animations']),len(cache))
