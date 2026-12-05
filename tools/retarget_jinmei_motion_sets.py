"""Blender 5.2 entrypoint: immutable mesh payload, 12 local Mixamo clips."""
import importlib.util,sys
from pathlib import Path
ROOT=Path('/Users/lizhuolun/Documents/blender模型2/金妹/App交付/v001');spec=importlib.util.spec_from_file_location('rt','/Users/lizhuolun/Desktop/DigitalCompanion/tools/retarget/retarget_mixamo_named_glb.py');rt=importlib.util.module_from_spec(spec);spec.loader.exec_module(rt)
clips={'idle':'Idle','happy':'Happy','head_nod_yes':'head nod yes','look_around':'Look Around','sad_idle':'Sad Idle','shaking_head_no':'shaking head no','sitting_idle':'Sitting Idle','talking':'Talking','thankful':'Thankful','thinking':'Thinking','walking':'Walking','waving':'Waving'};out=ROOT/'动作';out.mkdir(exist_ok=True)
for prefix in ['jinmei','jinmeiq']:
 sys.argv=['blender','--','--model',str(ROOT/'绑定'/f'{prefix}_neutral.glb'),'--output',str(out/f'{prefix}_motions.glb'),'--no-face-keys']
 for label,file in clips.items():sys.argv+=['--clip',label+'=/Users/lizhuolun/Documents/blender模型2/通用/'+file+'.fbx']
 rt.main()
