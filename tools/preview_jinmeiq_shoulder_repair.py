import bpy,json
from pathlib import Path
from mathutils import Vector
O=Path('/Users/lizhuolun/Documents/blender模型2/金妹/App交付/v003_Q版颈肩返修');sources={'before':Path('/Users/lizhuolun/Documents/blender模型2/金妹/App交付/v001/物理/jinmeiq_physics.glb'),'after':O/'物理/jinmeiq_physics.glb'}
for stage,path in sources.items():
 bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(path));s=bpy.context.scene;r=next(o for o in s.objects if o.type=='ARMATURE');helpers={p.custom_shape for p in r.pose.bones if p.custom_shape}
 for ob in helpers:bpy.data.objects.remove(ob,do_unlink=True)
 for t in r.animation_data.nla_tracks:t.mute=True
 s.render.engine='CYCLES';s.cycles.samples=12;s.cycles.use_denoising=True;s.render.resolution_x=640;s.render.resolution_y=800;s.render.resolution_percentage=100;s.world=bpy.data.worlds.new('World');s.world.color=(.15,.15,.18);s.view_settings.view_transform='Standard'
 for pos,power in [((1,-2,2.3),65),((-1.4,-1,1.7),45),((.5,1,2),65)]:
  bpy.ops.object.light_add(type='AREA',location=pos);ob=bpy.context.object;ob.data.energy=power;ob.data.size=2;ob.rotation_euler=(Vector((0,-.05,.5))-ob.location).to_track_quat('-Z','Y').to_euler()
 bpy.ops.object.camera_add(location=(.8,-3,.8));s.camera=bpy.context.object;s.camera.data.type='ORTHO';s.camera.data.ortho_scale=1.25;s.camera.rotation_euler=(Vector((0,-.06,.5))-s.camera.location).to_track_quat('-Z','Y').to_euler();out=O/'检查'/stage;out.mkdir(exist_ok=True)
 for clip in ['idle','waving','thinking','sitting_idle','head_nod_yes','look_around']:
  action=next(a for a in bpy.data.actions if a.name==clip);r.animation_data.action=action;r.animation_data.action_slot=action.slots[0];frame=sum(action.frame_range)/2;s.frame_set(int(frame),subframe=frame-int(frame));s.render.filepath=str(out/f'{clip}.png');bpy.ops.render.render(write_still=True)
 print('REPAIR_PREVIEW_DONE',stage,flush=True)
