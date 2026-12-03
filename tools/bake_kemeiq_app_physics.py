"""Bake restrained secondary-bone spring tests. Animated mesh is NOT cloth sim.
120Hz damped endpoint pendula; hair endpoint torso/floor collision, cone limits.
Rest mesh, UV, facial targets and existing humanoid curves remain unchanged.
"""
import bpy,numpy as np,math,json,hashlib,struct
from pathlib import Path
from mathutils import Vector,Quaternion
import argparse,sys
ap=argparse.ArgumentParser();ap.add_argument('--rig',type=Path,required=True);ap.add_argument('--sources',type=Path,required=True);ap.add_argument('--output',type=Path,required=True);args=ap.parse_args(sys.argv[sys.argv.index('--')+1:])
O=args.rig.parent;D=args.output;D.mkdir(parents=True,exist_ok=True)
clips={p.stem:p for p in sorted(args.sources.glob('*.blend'))};metadata={}
for clip,path in clips.items():
 bpy.ops.wm.open_mainfile(filepath=str(path));s=bpy.context.scene;r=bpy.data.objects['KemeiQ_Armature'];metadata[clip]={'path':path,'action':r.animation_data.action.name,'modes':{p.name:p.rotation_mode for p in r.pose.bones},'end':s.frame_end,'key_action':None}
def hash_body(act):
 return hashlib.sha256(json.dumps([(fc.data_path,fc.array_index,[(list(k.co),list(k.handle_left),list(k.handle_right),k.interpolation) for k in fc.keyframe_points]) for fc in act.fcurves if 'mixamorig:' in fc.data_path],sort_keys=True).encode()).hexdigest()
def capcollision(p,a,b,radius):
 d=b-a;t=max(0,min(1,(p-a).dot(d)/max(d.length_squared,1e-9)));near=a+d*t;v=p-near
 if v.length<radius:
  if v.length<1e-7:v=Vector((1,0,0))
  return near+v.normalized()*radius,True
 return p,False
reports=[]
for clip,info in metadata.items():
 bpy.ops.wm.open_mainfile(filepath=str(args.rig));s=bpy.context.scene;r=bpy.data.objects['KemeiQ_Armature'];meshes=[ob for ob in r.children_recursive if ob.type=='MESH'];names=[info['action']]+([info['key_action']] if info['key_action'] else [])
 with bpy.data.libraries.load(str(info['path']),link=False) as (src,dst):dst.actions=names
 body=dst.actions[0];r.animation_data_create();r.animation_data.action=body;before_hash=hash_body(body)
 for pb in r.pose.bones:pb.rotation_mode=info['modes'][pb.name]
 if clip=='seated':
  keys=bpy.data.objects['Skirt_Decor'].data.shape_keys;keys.animation_data_create();keys.animation_data.action=dst.actions[1]
 else:bpy.data.objects['Skirt_Decor'].data.shape_keys.key_blocks['corrective_seated_skirt'].value=0
 s.frame_start=0;s.frame_end=info['end'];s.render.fps=30
 # Shared facial action, all named targets are actual mesh deformations.
 face=bpy.data.objects['Head_Face'].data.shape_keys;face.animation_data_create()
 for name in ['expr_blink','expr_smile']:
  k=face.key_blocks[name];k.value=.12 if name=='expr_smile' and clip in ['idle','waving'] else 0
  for f in [0,s.frame_end]:k.keyframe_insert(data_path='value',frame=f)
 for center in [54,160,230]:
  if center+7>s.frame_end:continue
  for f,val in [(center-5,0),(center,1),(center+6,0)]:face.key_blocks['expr_blink'].value=val;face.key_blocks['expr_blink'].keyframe_insert(data_path='value',frame=f)
 fact=face.animation_data.action;fact.name=clip+'_facial_preview'
 for name in ['Mouth_Interior','Eyelid_Covers','Blink_Lash']:
  if name not in bpy.data.objects:continue
  kd=bpy.data.objects[name].data.shape_keys;kd.animation_data_create();kd.animation_data.action=fact
 spring_names=[p.name for p in r.pose.bones if p.name.startswith(('Hair','Skirt_'))]
 spring_names.sort(key=lambda n:(len(r.pose.bones[n].parent_recursive),n));state={};anglemax={n:0. for n in spring_names};collision_count=0
 frames=[0]*30+list(range(s.frame_end+1));bone_samples=[]
 for iteration,f in enumerate(frames):
  s.frame_set(f)
  for n in spring_names:r.pose.bones[n].rotation_mode='QUATERNION';r.pose.bones[n].rotation_quaternion=Quaternion()
  bpy.context.view_layer.update()
  torsoA=r.matrix_world@r.pose.bones['mixamorig:Hips'].head;torsoB=r.matrix_world@r.pose.bones['mixamorig:Neck'].head
  for n in spring_names:
   pb=r.pose.bones[n];bpy.context.view_layer.update();wm=r.matrix_world@pb.matrix;anchor=wm.translation.copy();restrot=wm.to_quaternion();tail=r.matrix_world@pb.tail;target=tail.copy();length=(tail-anchor).length;restDir=(tail-anchor).normalized();hair=n.startswith('Hair');tip='Tip' in n
   freq,damp,g,limit=(1.75,.76,.55,12) if tip else (2.25,.80,.35,8) if hair else (2.6,.86,0.,1.2 if clip=='seated' else 4.)
   omega=math.tau*freq;cone=math.radians(limit)
   if n not in state:state[n]=[target.copy(),Vector((0,0,0))]
   p,vel=state[n]
   for sub in range(4):
    tm=(max(0,iteration-30)+(sub+1)/4)/30;phase=.7*spring_names.index(n);wind=Vector((.12*math.sin(math.tau*.42*tm+phase),.05*math.cos(math.tau*.31*tm+phase),-g)) if hair else Vector((.035*math.sin(math.tau*.5*tm+phase),0,0))
    acceleration=(target-p)*(omega*omega)-vel*(2*damp*omega)+wind;vel+=acceleration/120;p+=vel/120
    if hair:
     p,hit=capcollision(p,torsoA,torsoB,.118);collision_count+=int(hit)
     if p.z<.025:p.z=.025;vel.z=max(0,vel.z)
    dv=p-anchor
    if dv.length<1e-7:dv=restDir.copy()
    direction=dv.normalized();angle=restDir.angle(direction)
    if angle>cone:
     swing=restDir.rotation_difference(direction);direction=Quaternion(swing.axis,cone)@restDir;vel*=.75
    p=anchor+direction*length;vel-=direction*vel.dot(direction)
   swing=restDir.rotation_difference((p-anchor).normalized());local=restrot.conjugated()@swing@restrot;pb.rotation_quaternion=local.normalized();state[n]=[p,vel];anglemax[n]=max(anglemax[n],math.degrees(swing.angle))
   if iteration>=30:pb.keyframe_insert(data_path='rotation_quaternion',frame=f)
  if iteration>=30 and f in [0,s.frame_end//4,s.frame_end//2,3*s.frame_end//4,s.frame_end]:
   bone_samples.append({'frame':f,'quaternions':{n:list(r.pose.bones[n].rotation_quaternion) for n in spring_names}})
 assert hash_body(body)==before_hash,'Humanoid animation changed'
 for n in spring_names:assert math.isfinite(anglemax[n])
 body.name=clip+'_secondary_v004';s.frame_set(0);s.cycles.samples=12;s.render.resolution_x=480;s.render.resolution_y=600
 focus=Vector((0,0,.43 if clip=='seated' else .50));s.camera.location=focus+Vector((1.5,-3,.15));s.camera.rotation_euler=(focus-s.camera.location).to_track_quat('-Z','Y').to_euler();s.camera.data.ortho_scale=1.18
 for f in sorted(set([0,s.frame_end//3,2*s.frame_end//3])):
  s.frame_set(f);s.render.filepath=str(D/f'{clip}_{f:03d}.png');bpy.ops.render.render(write_still=True)
 s.frame_set(0);bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(D/f'kemeiq_{clip}_physics_v004.blend'))
 bpy.ops.object.select_all(action='DESELECT');r.select_set(True)
 for ob in meshes:ob.select_set(True)
 bpy.context.view_layer.objects.active=r;props=bpy.ops.export_scene.gltf.get_rna_type().properties
 kwargs=dict(filepath=str(D/f'kemeiq_{clip}_physics_v004.glb'),export_format='GLB',use_selection=True,export_animations=True,export_skins=True,export_morph=True,export_morph_normal=False,export_frame_range=True,export_force_sampling=True)
 if 'export_animation_mode' in props and 'SCENE' in props['export_animation_mode'].enum_items.keys():kwargs['export_animation_mode']='SCENE'
 if 'export_anim_scene_split_object' in props:kwargs['export_anim_scene_split_object']=False
 bpy.ops.export_scene.gltf(**kwargs)
 path=D/f'kemeiq_{clip}_physics_v004.glb'
 raw=path.read_bytes();ln,typ=struct.unpack('<II',raw[12:20]);doc=json.loads(raw[20:20+ln]);tail=raw[20+ln:]
 for i,animation in enumerate(doc.get('animations',[])):animation['name']=('sitting_idle' if clip=='seated' else clip)+(('_'+str(i)) if i else '')
 encoded=json.dumps(doc,separators=(',',':')).encode();encoded+=b' '*(-len(encoded)%4);path.write_bytes(struct.pack('<4sII',b'glTF',2,20+len(encoded)+len(tail))+struct.pack('<II',len(encoded),typ)+encoded+tail)
 report={'clip':clip,'frames':s.frame_end+1,'fps':30,'simulation_hz':120,'secondary_bones':len(spring_names),'maximum_local_angle_degrees':anglemax,'humanoid_animation_hash_unchanged':True,'hair_endpoint_collision_events':collision_count,'export_animation_names':[a.get('name') for a in doc.get('animations',[])],'garment_corrective':1 if clip=='seated' else 0,'samples':bone_samples,'limitations':['Secondary-bone spring prototype, not full cloth simulation.','Only hair endpoints use torso/floor projection; no strand/triangle self-collision.','Seated skirt cone limited to1.2 degrees; approved seated contact residuals not solved.'],'paid_tasks_added':0};reports.append(report);(D/f'{clip}_physics_report.json').write_text(json.dumps(report,indent=2)+'\n');print('PHYSICS_CLIP_DONE',clip,anglemax,flush=True)
(D/'physics_report.json').write_text(json.dumps(reports,indent=2)+'\n');print('ALL_PHYSICS_DONE',flush=True)
