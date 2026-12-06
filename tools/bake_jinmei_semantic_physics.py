"""Bake existing hair/skirt/tail bones with the established 120Hz spring solver.
Not cloth simulation; no self-collision guarantee. Does not edit mesh payload.
"""
import bpy,importlib.util,sys,json
from pathlib import Path
ROOT=Path('/Users/lizhuolun/Documents/blender模型2/金妹/App交付/v004_原版语义精修');spec=importlib.util.spec_from_file_location('spring','/Users/lizhuolun/Desktop/DigitalCompanion/tools/blend_pipeline/bake_character_springs.py');m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m);out=ROOT/'物理';out.mkdir(exist_ok=True)
class NumericSkirt(tuple):
 def index(self,value,*args):return (4-int(value))%8 if str(value).isdigit() else super().index(value,*args)
m.SKIRT=NumericSkirt(m.SKIRT)
BaseSimulator=m.Simulator
class Simulator(BaseSimulator):
 def __init__(self,*a,**kw):
  super().__init__(*a,**kw);self.action=self.action.replace('_',' ')
m.Simulator=Simulator
for prefix in ['jinmei']:
 bpy.ops.wm.open_mainfile(filepath=str(ROOT/'jinmei_semantic_refined_rig.blend'));arm=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE');ends={b.name:tuple((arm.matrix_world@b.tail_local)[i] for i in [0,2,1]) for b in arm.data.bones};ends={n:(v[0],v[1],-v[2]) for n,v in ends.items()}
 g,b=m.read_glb(ROOT/'动作'/f'{prefix}_motions.glb');rig=m.Rig(g,b)
 def define(r):
  for n,e in ends.items():
   if n.startswith(('Hair_','Skirt_','Tail_')):
    kind='hair_front' if n.startswith('Hair_Front_') else 'hair_tip' if n.startswith('Hair_') and n.endswith('_2') else 'hair' if n.startswith('Hair_') else 'skirt' if n.startswith('Skirt_') else 'tail'
    # The established solver has a 2.5cm minimum; shorter tip endpoints are extended
    # along their own rest direction, without changing bones or skin.
    d=m.Vector(e)-r.rest[r.names[n]].translation
    if d.length<.025:e=r.rest[r.names[n]].translation+d.normalized()*.026
    r.spring(n,kind,e)
 m.add_shenmei_rig=define;m.define_springs(rig,'shenmei')
 for animation in g['animations']:m.bake(rig,animation,'jinmei')
 b.extend(bytes(-len(b)%4));path=out/f'{prefix}_physics.glb';m.write_glb(path,g,b)
 (out/f'{prefix}_physics_report.json').write_text(json.dumps({'profile':prefix,'simulation_hz':120,'secondary_bones':[rig.nodes[j]['name'] for j in rig.springs],'clips':[a['name'] for a in g['animations']],'type':'baked secondary-bone endpoint spring with body capsule/floor collision','limitations':['Not cloth or mesh self-collision simulation.','Seated garment contacts and app playback need visual acceptance.'],'app_ready':False},indent=2));print('JINMEI_PHYSICS_DONE',prefix,flush=True)
