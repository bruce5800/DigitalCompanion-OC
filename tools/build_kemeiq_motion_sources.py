"""Blender 4.2: retarget the eight remaining common clips to the approved Q rig.
CLI: blender -b --python this.py -- --rig ... --mixamo-dir ... --retarget-tool ... --output ...
"""
import bpy,sys,math,json,importlib.util,argparse
from pathlib import Path
from mathutils import Vector
p=argparse.ArgumentParser();p.add_argument('--rig',type=Path,required=True);p.add_argument('--mixamo-dir',type=Path,required=True);p.add_argument('--retarget-tool',type=Path,required=True);p.add_argument('--output',type=Path,required=True);args=p.parse_args(sys.argv[sys.argv.index('--')+1:]);args.output.mkdir(parents=True,exist_ok=True)
sys.dont_write_bytecode=True;spec=importlib.util.spec_from_file_location('retarget',args.retarget_tool);rt=importlib.util.module_from_spec(spec);spec.loader.exec_module(rt)
clips={'Happy':'happy','Look Around':'look_around','Sad Idle':'sad_idle','Talking':'talking','Thankful':'thankful','Thinking':'thinking','head nod yes':'head_nod_yes','shaking head no':'shaking_head_no'};reports=[]
for filename,clip in clips.items():
 bpy.ops.wm.open_mainfile(filepath=str(args.rig));scene=bpy.context.scene;target=bpy.data.objects['KemeiQ_Armature'];rt.enable_addon();source=rt.import_any(str(args.mixamo_dir/(filename+'.fbx')),'Mixamo')
 scene.rsl_retargeting_armature_source=source;scene.rsl_retargeting_armature_target=target;scene.rsl_retargeting_use_pose='REST';scene.rsl_retargeting_auto_scaling=True;bpy.ops.rsl.build_bone_list();scene.rsl_retargeting_bone_list.clear();mapped=0
 for b in target.data.bones:
  if not b.name.startswith('mixamorig:'):continue
  matches=[s.name for s in source.data.bones if s.name.split(':')[-1]==b.name.split(':')[-1]]
  if len(matches)==1:
   it=scene.rsl_retargeting_bone_list.add();it.bone_name_source=matches[0];it.bone_name_target=b.name;mapped+=1
 assert mapped==52;assert bpy.ops.rsl.retarget_animation()=={'FINISHED'}
 bpy.ops.object.select_all(action='DESELECT');source.select_set(True)
 for c in source.children_recursive:c.select_set(True)
 bpy.ops.object.delete();act=target.animation_data.action;start,end=map(float,act.frame_range)
 for fc in act.fcurves:
  for kp in fc.keyframe_points:
   kp.co.x-=start;kp.handle_left.x-=start;kp.handle_right.x-=start
 act.name=clip;scene.frame_start=0;scene.frame_end=round(end-start);scene.render.fps=30;hips=target.pose.bones['mixamorig:Hips'];inv=(target.matrix_world.to_3x3()@hips.bone.matrix_local.to_3x3()).inverted();corrections=[]
 for f in range(scene.frame_end+1):
  scene.frame_set(f);bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get();low=1e9
  for ob in target.children_recursive:
   if ob.type!='MESH' or not ob.name.startswith('Leg_Boot'):continue
   ev=ob.evaluated_get(dg);me=ev.to_mesh();low=min(low,min((ev.matrix_world@v.co).z for v in me.vertices));ev.to_mesh_clear()
  assert math.isfinite(low);corrections.append(-low);hips.location+=inv@Vector((0,0,-low));hips.keyframe_insert(data_path='location',frame=f)
 for a in list(bpy.data.actions):
  if a!=act:bpy.data.actions.remove(a)
 scene.frame_set(0);bpy.ops.wm.save_as_mainfile(filepath=str(args.output/(clip+'.blend')));reports.append({'clip':clip,'mapped':mapped,'end':scene.frame_end,'fps':30,'floor_correction_range':[min(corrections),max(corrections)]});print('APP_RETARGET_DONE',clip,flush=True)
(args.output/'retarget_report.json').write_text(json.dumps(reports,indent=2)+'\n')
