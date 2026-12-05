import bpy,json,math
from pathlib import Path
from mathutils import Vector
ROOT=Path('/Users/lizhuolun/Documents/blender模型2/金妹/App交付/v001');OUT=ROOT/'检查/动作预览';OUT.mkdir(exist_ok=True);report={}
for prefix in ['jinmei','jinmeiq']:
 bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(ROOT/'物理'/f'{prefix}_physics.glb'));s=bpy.context.scene;rig=next(o for o in s.objects if o.type=='ARMATURE')
 helpers={p.custom_shape for p in rig.pose.bones if p.custom_shape}
 for o in helpers:bpy.data.objects.remove(o,do_unlink=True)
 for t in rig.animation_data.nla_tracks:t.mute=True
 s.render.engine='CYCLES';s.cycles.samples=10;s.cycles.use_denoising=True;s.render.resolution_x=480;s.render.resolution_y=600;s.render.resolution_percentage=100;s.world=bpy.data.worlds.new('World');s.world.color=(.15,.15,.15);s.view_settings.view_transform='Standard'
 for pos,power in [((1,-2,2.3),65),((-1.4,-1,1.7),45),((.5,1,2),65)]:
  bpy.ops.object.light_add(type='AREA',location=pos);o=bpy.context.object;o.data.energy=power;o.data.shape='DISK';o.data.size=2;o.rotation_euler=(Vector((0,-.05,.5))-o.location).to_track_quat('-Z','Y').to_euler()
 bpy.ops.object.camera_add(location=(.8,-3,.8));s.camera=bpy.context.object;s.camera.data.type='ORTHO';s.camera.data.ortho_scale=1.25;s.camera.rotation_euler=(Vector((0,-.06,.5))-s.camera.location).to_track_quat('-Z','Y').to_euler();report[prefix]={}
 for clip in ['idle','waving','walking','sitting_idle']:
  actions=[a for a in bpy.data.actions if a.name==clip or a.name.startswith(clip+'_')];assert len(actions)==1,[(a.name) for a in bpy.data.actions];a=actions[0];rig.animation_data.action=a
  if a.slots:rig.animation_data.action_slot=a.slots[0]
  frame=sum(a.frame_range)/2;s.frame_set(int(frame),subframe=frame-int(frame));s.render.filepath=str(OUT/f'{prefix}_{clip}.png');bpy.ops.render.render(write_still=True);report[prefix][clip]={'action':a.name,'frame':frame}
(ROOT/'检查/preview_frames.json').write_text(json.dumps(report,indent=2))
