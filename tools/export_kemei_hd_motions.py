"""Blender 4.2 + local mmd_tools/Rokoko. Non-destructive PMX -> 12 baked GLBs.
Run with --output <staging-dir> [--clips idle ...]. Source PMX is never saved.
"""
import argparse,sys,json,math,hashlib
from pathlib import Path
import bpy
from mathutils import Vector,Matrix
P=argparse.ArgumentParser();P.add_argument('--output',type=Path,required=True);P.add_argument('--clips',nargs='+');P.add_argument('--reuse-prepared',action='store_true');args=P.parse_args(sys.argv[sys.argv.index('--')+1:])
OUT=args.output;OUT.mkdir(parents=True,exist_ok=True)
SRC=Path('/Users/lizhuolun/Documents/blender模型2/克妹/克妹');MIX=Path('/Users/lizhuolun/Documents/blender模型2/通用')
CLIPS={'idle':'Idle','happy':'Happy','head_nod_yes':'head nod yes','look_around':'Look Around','sad_idle':'Sad Idle','shaking_head_no':'shaking head no','sitting_idle':'Sitting Idle','talking':'Talking','thankful':'Thankful','thinking':'Thinking','walking':'Walking','waving':'Waving'}
FACE={'あ':'viseme_a','い':'viseme_i','う':'viseme_u','え':'viseme_e','お':'viseme_o','まばたき':'expr_blink','ウィンク':'expr_wink','ウィンク右':'expr_wink_r','にやり':'expr_smile','ワ':'expr_laugh','困る':'expr_sad','怒り':'expr_angry','びっくり':'expr_surprised'}
MAP={'Hips':'腰','Spine':'上半身','Spine2':'上半身2','Neck':'首','Head':'頭'}
for side,suf in [('Left','.L'),('Right','.R')]:
 for eng,jp in [('Shoulder','肩'),('Arm','腕'),('ForeArm','ひじ'),('Hand','手首'),('UpLeg','足D'),('Leg','ひざD'),('Foot','足首D'),('ToeBase','足先EX')]:MAP[side+eng]=jp+suf
 for eng,jp,nums in [('Thumb','親指','０１２'),('Index','人指','１２３'),('Middle','中指','１２３'),('Ring','薬指','１２３'),('Pinky','小指','１２３')]:
  for i,num in enumerate(nums,1):MAP[side+'Hand'+eng+str(i)]=jp+num+suf
base=OUT/'kemei_hd_prepared.blend'
if args.reuse_prepared:
 info=json.loads((OUT/'source.json').read_text());MAP=info['mapping'];physics=set(info['physics_bones'])
else:
 bpy.ops.wm.read_factory_settings(use_empty=True)
 bpy.ops.preferences.addon_enable(module='bl_ext.blender_org.mmd_tools');bpy.ops.preferences.addon_enable(module='rokoko-studio-live-blender-1-4-3')
 bpy.ops.mmd_tools.import_model(filepath=str(SRC/'克妹.pmx'),scale=.08,types={'MESH','ARMATURE','PHYSICS','MORPHS'},clean_model=False,remove_doubles=False,log_level='ERROR')
 rig=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE');meshes=[o for o in rig.children_recursive if o.type=='MESH' and not o.rigid_body];assert len(meshes)==1
 root=rig.parent;bpy.context.view_layer.objects.active=root;bpy.ops.mmd_tools.build_rig()
 physics={p.name for p in rig.pose.bones if any(c.name.startswith('mmd_tools_rigid_track') for c in p.constraints)}
 # Deform D legs are driven directly; disable IK and their duplicate inheritance.
 for pb in rig.pose.bones:
  for c in list(pb.constraints):
   if c.type=='IK' or pb.name in MAP.values():pb.constraints.remove(c)
 original_bones={b.name:i for i,b in enumerate(rig.data.bones)}
 renames={n:('mixamorig_'+next(k for k,v in MAP.items() if v==n)) if n in MAP.values() else f'mmd_{i:04d}' for n,i in original_bones.items()}
 for old,new in renames.items():rig.data.bones[old].name=new
 MAP={k:renames[v] for k,v in MAP.items()};physics={renames[n] for n in physics}
 rig.name='KemeiHD_Armature';root.name='KemeiHD';mesh=meshes[0];mesh.name='KemeiHD_Body'
 # Keep native topology/UV/weights, expose only verified native face targets to App.
 for key in list(mesh.data.shape_keys.key_blocks)[1:]:
  if key.name in FACE:key.name=FACE[key.name];key.value=0
  else:mesh.shape_key_remove(key)
 for mat in mesh.data.materials:
  image=next((n.image for n in mat.node_tree.nodes if n.type=='TEX_IMAGE' and n.name=='mmd_base_tex'),None);assert image,mat.name
  stem=Path(bpy.path.abspath(image.filepath)).stem;mat.name='KemeiHD_'+mat.name;mat.use_nodes=True;nodes=mat.node_tree.nodes;nodes.clear();links=mat.node_tree.links
  bs=nodes.new('ShaderNodeBsdfPrincipled');bs.inputs['Roughness'].default_value=.65;bs.inputs['Metallic'].default_value=0;out=nodes.new('ShaderNodeOutputMaterial');links.new(bs.outputs[0],out.inputs['Surface']);tex=nodes.new('ShaderNodeTexImage');tex.image=image;links.new(tex.outputs['Color'],bs.inputs['Base Color'])
  # Preserve cutout layers without MMD toon/sphere duplication.
  links.new(tex.outputs['Alpha'],bs.inputs['Alpha']);mat.blend_method='CLIP';mat.alpha_threshold=.5;mat.use_backface_culling=False
  orm=SRC/'PBR'/(stem+'_orm.png')
  if orm.exists():
   t=nodes.new('ShaderNodeTexImage');t.image=bpy.data.images.load(str(orm),check_existing=True);t.image.colorspace_settings.name='Non-Color';sep=nodes.new('ShaderNodeSeparateColor');links.new(t.outputs['Color'],sep.inputs[0]);links.new(sep.outputs['Green'],bs.inputs['Roughness']);links.new(sep.outputs['Blue'],bs.inputs['Metallic'])
  normal=SRC/'PBR'/(stem+'_normal.png')
  if normal.exists():
   t=nodes.new('ShaderNodeTexImage');t.image=bpy.data.images.load(str(normal),check_existing=True);t.image.colorspace_settings.name='Non-Color';n=nodes.new('ShaderNodeNormalMap');links.new(t.outputs['Color'],n.inputs['Color']);links.new(n.outputs[0],bs.inputs['Normal'])
  em=SRC/'PBR'/(stem+'_emissive.png')
  if em.exists():
   t=nodes.new('ShaderNodeTexImage');t.image=bpy.data.images.load(str(em),check_existing=True);links.new(t.outputs['Color'],bs.inputs['Emission Color']);bs.inputs['Emission Strength'].default_value=.6
 scene=bpy.context.scene;scene.render.fps=30;scene.render.fps_base=1;scene.frame_start=0;scene.frame_end=1
 bpy.context.preferences.filepaths.save_version=0;bpy.ops.file.pack_all();base=OUT/'kemei_hd_prepared.blend';bpy.ops.wm.save_as_mainfile(filepath=str(base))
 (OUT/'source.json').write_text(json.dumps({'pmx':str(SRC/'克妹.pmx'),'sha256':hashlib.sha256((SRC/'克妹.pmx').read_bytes()).hexdigest(),'vertices':len(mesh.data.vertices),'bones':len(rig.data.bones),'physics_bones':sorted(physics),'bone_renames':renames,'mapping':MAP,'face_mapping':FACE},ensure_ascii=False,indent=2))
for clip in args.clips or CLIPS:
 bpy.ops.wm.open_mainfile(filepath=str(base));scene=bpy.context.scene;scene.render.fps=30;rig=bpy.data.objects['KemeiHD_Armature'];meshes=[bpy.data.objects['KemeiHD_Body']];root=rig.parent
 scene.rigidbody_world.enabled=False
 bpy.ops.import_scene.fbx(filepath=str(MIX/(CLIPS[clip]+'.fbx')),automatic_bone_orientation=True)
 source=next(o for o in scene.objects if o.type=='ARMATURE' and o!=rig)
 scene.rsl_retargeting_armature_source=source;scene.rsl_retargeting_armature_target=rig;scene.rsl_retargeting_use_pose='REST';scene.rsl_retargeting_auto_scaling=True
 bpy.ops.rsl.build_bone_list();scene.rsl_retargeting_bone_list.clear()
 for name,target in MAP.items():
  found=[b.name for b in source.data.bones if b.name.split(':')[-1]==name];assert len(found)==1,name
  it=scene.rsl_retargeting_bone_list.add();it.bone_name_source=found[0];it.bone_name_target=target
 assert bpy.ops.rsl.retarget_animation()=={'FINISHED'}
 bpy.ops.object.select_all(action='DESELECT');source.select_set(True)
 for ob in source.children_recursive:ob.select_set(True)
 bpy.ops.object.delete();act=rig.animation_data.action;start,end=act.frame_range
 for fc in act.fcurves:
  for kp in fc.keyframe_points:kp.co.x-=start;kp.handle_left.x-=start;kp.handle_right.x-=start
 scene.frame_start=0;scene.frame_end=round(end-start);act.name=clip
 # Keep walking in place: the App owns locomotion.
 if clip=='walking':
  for fc in act.fcurves:
   if fc.data_path==f'pose.bones["{MAP["Hips"]}"].location' and fc.array_index<2:
    first=fc.keyframe_points[0].co.y
    for kp in fc.keyframe_points:kp.co.y=first;kp.handle_left.y=first;kp.handle_right.y=first
 # Bullet preroll at held first pose; bake evaluated transforms, including inheritance.
 rbw=scene.rigidbody_world;rbw.enabled=True;rbw.substeps_per_frame=10;rbw.solver_iterations=10;rbw.point_cache.frame_start=-30;rbw.point_cache.frame_end=scene.frame_end
 samples=[]
 for f in range(-30,scene.frame_end+1):
  scene.frame_set(f);bpy.context.view_layer.update()
  if f>=0:samples.append([p.matrix.copy() for p in rig.pose.bones])
  if f%60==0:print('SIM',clip,f,scene.frame_end,flush=True)
 for pb in rig.pose.bones:
  for c in list(pb.constraints):pb.constraints.remove(c)
 rbw.enabled=False;rig.animation_data_clear();baked=bpy.data.actions.new(clip);rig.animation_data_create();rig.animation_data.action=baked
 # Convert captured visual matrices to local basis before writing in bulk.
 # Bulk FCurve writes avoid millions of dependency-graph keyframe_insert calls.
 import numpy as np
 bones=list(rig.data.bones);index={b.name:i for i,b in enumerate(bones)};frames=np.arange(len(samples),dtype=float)
 for j,b in enumerate(bones):
  values=[];previous=None
  for matrices in samples:
   kw={} if not b.parent else {'parent_matrix':matrices[index[b.parent.name]],'parent_matrix_local':b.parent.matrix_local}
   basis=b.convert_local_to_pose(matrices[j],b.matrix_local,invert=True,**kw);loc,q,sc=basis.decompose()
   if previous is not None and q.dot(previous)<0:q.negate()
   previous=q.copy();values.append([*loc,*q,*sc])
  values=np.array(values);rig.pose.bones[b.name].rotation_mode='QUATERNION'
  for prop,offset,width in [('location',0,3),('rotation_quaternion',3,4),('scale',7,3)]:
   for axis in range(width):
    fc=baked.fcurves.new(data_path=f'pose.bones["{b.name}"].{prop}',index=axis);fc.keyframe_points.add(len(frames));fc.keyframe_points.foreach_set('co',np.column_stack((frames,values[:,offset+axis])).ravel())
    for k in fc.keyframe_points:k.interpolation='LINEAR'
    fc.update()
 for act in list(bpy.data.actions):
  if act!=baked:bpy.data.actions.remove(act)
 scene.frame_set(0);bpy.ops.object.select_all(action='DESELECT')
 for ob in [root,rig,*meshes]:ob.select_set(True)
 bpy.context.view_layer.objects.active=rig
 bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(clip+'.blend')))
 bpy.ops.export_scene.gltf(filepath=str(OUT/(clip+'.glb')),export_format='GLB',use_selection=True,export_animations=True,export_animation_mode='ACTIVE_ACTIONS',export_force_sampling=True,export_frame_range=True,export_anim_slide_to_zero=True,export_morph=True,export_morph_normal=False,export_skins=True,export_optimize_animation_size=False)
 print('CLIP_DONE',clip,scene.frame_end,flush=True)
