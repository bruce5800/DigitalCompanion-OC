"""Non-destructive local staging rigs. Q automatic weights require visual review."""
import bpy,numpy as np,json,sys
from pathlib import Path
from mathutils import Vector
ROOT=Path('/Users/lizhuolun/Documents/blender模型2/金妹/App交付/v001');INV=json.loads((ROOT/'检查/source_inventory.json').read_text());OUT=ROOT/'绑定';OUT.mkdir(exist_ok=True)
def smooth(a,b,x):
 t=np.clip((x-a)/(b-a),0,1);return t*t*(3-2*t)
for prefix,info in INV.items():
 bpy.ops.wm.open_mainfile(filepath=info['source']);s=bpy.context.scene
 for ob in s.objects:
  if ob.animation_data:ob.animation_data_clear()
  if ob.type=='MESH' and ob.data.shape_keys:
   ob.data.shape_keys.animation_data_clear()
   for k in ob.data.shape_keys.key_blocks:k.value=0
 meshes=[o for o in s.objects if o.type=='MESH'];snapshot={o.name:np.array([v.co[:] for v in o.data.shape_keys.key_blocks[0].data if True]) if o.data.shape_keys else np.array([v.co[:] for v in o.data.vertices]) for o in meshes}
 if prefix=='jinmei':rig=bpy.data.objects['Jinmei_Armature']
 else:
  tailrig=bpy.data.objects['Jinmeiq_TailRig'];td=[(b.name,list(tailrig.matrix_world@b.head_local),list(tailrig.matrix_world@b.tail_local),b.parent.name if b.parent else None) for b in tailrig.data.bones]
  ar=bpy.data.armatures.new('Jinmeiq_Humanoid');rig=bpy.data.objects.new('Jinmeiq_Armature',ar);s.collection.objects.link(rig);bpy.context.view_layer.objects.active=rig;rig.select_set(True);bpy.ops.object.mode_set(mode='EDIT')
  def add(n,h,t,p=None):
   b=ar.edit_bones.new(n);b.head=h;b.tail=t
   if p:b.parent=ar.edit_bones[p]
   b.align_roll(Vector((0,-1,0)))
  def hum(n,h,t,p=None):add('mixamorig:'+n,h,t,'mixamorig:'+p if p else None)
  hum('Hips',(0,-.13,.31),(0,-.13,.36));hum('Spine',(0,-.13,.36),(0,-.13,.40),'Hips');hum('Spine1',(0,-.13,.40),(0,-.13,.44),'Spine');hum('Spine2',(0,-.13,.44),(0,-.13,.49),'Spine1');hum('Neck',(0,-.13,.49),(0,-.13,.535),'Spine2');hum('Head',(0,-.13,.535),(0,-.10,.91),'Neck')
  for side,sign in [('Left',1),('Right',-1)]:
   hum(side+'Shoulder',(sign*.04,-.13,.465),(sign*.14,-.13,.465),'Spine2');hum(side+'Arm',(sign*.14,-.13,.465),(sign*.23,-.13,.465),side+'Shoulder');hum(side+'ForeArm',(sign*.23,-.13,.465),(sign*.31,-.13,.465),side+'Arm');hum(side+'Hand',(sign*.31,-.13,.465),(sign*.39,-.13,.465),side+'ForeArm');hum(side+'UpLeg',(sign*.055,-.13,.31),(sign*.06,-.13,.18),'Hips');hum(side+'Leg',(sign*.06,-.13,.18),(sign*.06,-.14,.075),side+'UpLeg');hum(side+'Foot',(sign*.06,-.14,.075),(sign*.06,-.21,.035),side+'Leg');hum(side+'ToeBase',(sign*.06,-.21,.035),(sign*.06,-.24,.03),side+'Foot')
  for side,sign in [('Left',1),('Right',-1),('Back',0)]:
   for j,(z0,z1) in enumerate([(.76,.58),(.58,.39),(.39,.23)]):add('Hair_'+side+'_'+str(j),(sign*.22,.12 if sign else .24,z0),(sign*.27,.14 if sign else .26,z1),'mixamorig:Head' if j==0 else 'Hair_'+side+'_'+str(j-1))
  for j in range(8):
   a=j*np.pi/4;add('Skirt_'+str(j),(.08*np.sin(a),-.13+.07*np.cos(a),.39),(.19*np.sin(a),-.13+.17*np.cos(a),.22),'mixamorig:Hips')
  for n,h,t,p in td:add(n,h,t,p or 'mixamorig:Hips')
  bpy.ops.object.mode_set(mode='OBJECT')
  for ob in meshes:
   if ob.name=='Jinmeiq_Tail':
    for mod in ob.modifiers:
     if mod.type=='ARMATURE':mod.object=rig
    ob.parent=rig;continue
   a=snapshot[ob.name];x,y,z=a.T;ax=abs(x);w={}
   def put(n,val):w[n]=w.get(n,np.zeros(len(a)))+val
   def h(n,val):put('mixamorig:'+n,val)
   cid=ob.get('native_component_id');hi=z.max();lo=z.min();mean=a.mean(0)
   if 'Hair_Main' in ob.name or cid in [40,41]:
    rigid=smooth(.58,.75,z);h('Head',rigid);back=smooth(.08,.22,y)*(1-smooth(.06,.16,ax));t=np.clip((.58-z)/.19,0,2);j=np.floor(t).astype(int);f=t-j
    for side,amt in [('Left',(x>=0)*(1-back)),('Right',(x<0)*(1-back)),('Back',back)]:
     for k in range(3):put('Hair_'+side+'_'+str(k),(1-rigid)*amt*((j==k)*(1-f)+(np.minimum(j+1,2)==k)*f))
   elif lo>.52 or ob.name.startswith(('Jinmeiq_Oral','Jinmeiq_Sclera')):h('Head',np.ones(len(a)))
   elif cid==1:
    hd=smooth(.505,.54,z);neck=(1-hd)*smooth(.475,.515,z);chest=(1-hd-neck)*smooth(.40,.45,z);h('Head',hd);h('Neck',neck);h('Spine2',chest);h('Spine1',1-hd-neck-chest)
   elif cid in [6,7,10,11,13,14,30,31,34,35,37] or (abs(mean[0])>.15 and mean[2]>.42 and hi<.53):
    for side,sg in [('Left',1),('Right',-1)]:
     m=x*sg>0;el=smooth(.20,.26,ax);hand=smooth(.29,.33,ax);h(side+'Arm',m*(1-el));h(side+'ForeArm',m*(el-hand));h(side+'Hand',m*hand)
   elif cid==12 or hi<.26 and abs(mean[0])<.145 and mean[1]>-.255:
    for side,sg in [('Left',1),('Right',-1)]:
     m=x*sg>0;knee=1-smooth(.15,.21,z);ank=1-smooth(.065,.12,z);toe=ank*(1-smooth(-.225,-.19,y));h(side+'UpLeg',m*(1-knee));h(side+'Leg',m*(knee-ank));h(side+'Foot',m*(ank-toe));h(side+'ToeBase',m*toe)
   elif hi<.42:
    attach=smooth(.35,.40,z);h('Hips',attach);ang=np.mod(np.arctan2(x,y+.13),2*np.pi)*8/(2*np.pi)
    for k in range(8):d=abs(ang-k);d=np.minimum(d,8-d);put('Skirt_'+str(k),(1-attach)*np.clip(1-d,0,1))
   else:h('Spine2',np.ones(len(a)))
   for g in list(ob.vertex_groups):ob.vertex_groups.remove(g)
   vals=np.stack(list(w.values()),axis=1);assert np.min(vals)>=-1e-8;tot=vals.sum(1);assert np.min(tot)>.99,(ob.name,tot.min())
   for n,v in w.items():
    g=ob.vertex_groups.new(name=n)
    for i in np.flatnonzero(v>1e-7):g.add([int(i)],float(v[i]/tot[i]),'REPLACE')
   for mod in list(ob.modifiers):
    if mod.type=='ARMATURE':ob.modifiers.remove(mod)
   mod=ob.modifiers.new('Humanoid','ARMATURE');mod.object=rig;world=ob.matrix_world.copy();ob.parent=rig;ob.matrix_world=world
  bpy.data.objects.remove(tailrig,do_unlink=True)
 for p in rig.pose.bones:p.matrix_basis.identity()
 rig.data.pose_position='POSE';s.frame_set(0);s.frame_start=0;s.frame_end=1
 for ob in meshes:assert np.array_equal(snapshot[ob.name],np.array([v.co[:] for v in (ob.data.shape_keys.key_blocks[0].data if ob.data.shape_keys else ob.data.vertices)]))
 bpy.context.preferences.filepaths.save_version=0;bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(prefix+'_rig_candidate.blend')))
 bpy.ops.object.select_all(action='DESELECT');rig.select_set(True)
 for ob in meshes:ob.select_set(True)
 bpy.context.view_layer.objects.active=rig;bpy.ops.export_scene.gltf(filepath=str(OUT/(prefix+'_neutral.glb')),export_format='GLB',use_selection=True,export_animations=False,export_morph_normal=False)
 print('BASE_RIG_EXPORTED',prefix,len(rig.data.bones),flush=True)
