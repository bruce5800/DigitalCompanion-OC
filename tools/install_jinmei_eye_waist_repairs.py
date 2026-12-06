"""Adopt the checked two local repairs, with full resource/archive rollback copies."""
from pathlib import Path
import shutil,json,hashlib
R=Path('/Users/lizhuolun/Documents/blender模型2');O=R/'金妹/App交付/v005_眼影与Q版衣服补洞';F=R/'金妹最终版_2026-12-05';D=O/'最终版候选';A=Path('/Users/lizhuolun/Desktop/DigitalCompanion-OC/Packages/RealityKitContent/Sources/RealityKitContent');sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert not (O/'adoption.json').exists(),'Already adopted: never overwrite rollback copies'
protected={str(p):sha(p) for p in A.rglob('*') if p.is_file() and not any((A/n) in p.parents for n in ['jinmei','jinmeiq'])};shutil.copytree(F,O/'回退最终归档')
for prefix in ['jinmei','jinmeiq']:
 shutil.copytree(A/prefix,O/'回退App资源'/prefix)
 for p in (O/'USD候选'/prefix).iterdir():
  if p.suffix in ['.usdc','.jpg','.png']:shutil.copy2(p,A/prefix/p.name)
for p in D.rglob('*'):
 if p.is_file() and p.suffix in ['.blend','.png']:
  dst=F/p.relative_to(D);dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dst)
for name in ['整理与来源清单.json','最终文件校验.json']:
 data=json.loads((D/name).read_text())
 for row in data:row['file']=str(F/Path(row['file']).name)
 (F/name).write_text(json.dumps(data,ensure_ascii=False,indent=2))
for name in ['assemble','verify']:
 p=F/'整理工具'/(name+'.py')
 if name=='assemble':
  s=(O/'assemble_local_repairs.py').read_text().replace(f'O=Path({str(D)!r})',f'O=Path({str(F)!r})');p.write_text(s)
s=(F/'使用说明.txt').read_text().replace('49骨骼，131角色网格','49骨骼，132角色网格').replace('原版：使用 App交付/v004_原版语义精修 的修复工程和最终动作采样。','原版与Q版：当前局部修复来源为 App交付/v005_眼影与Q版衣服补洞；所有动作和次级物理采样与上一采用版完全一致。');s+='\n2026-12-06 局部实机问题修复：\n原版角色左眼（金瞳）上方烘焙残影改为邻近干净肤色的局部材质，正常睫毛和眉毛保留。\nQ版腰部补一层封闭紫色内衬，藏于原蝴蝶结/星饰后，随现有腰身骨骼变形。\n两版所有既有顶点、UV、口型/眨眼形态、蒙皮权重和骨骼静止矩阵逐项未改。\n原版仍53骨/34网格，Q版49骨/132网格（新内衬570点568面）；每版仍12动作。\n原版尾巴补洞颜色、前发分离，以及Q版颈肩修复均保留。\n新材质已规范为glTF COLOR_0无光照底色并烘焙为USD RGB图集，避免白色补片。\n备份位于 金妹/App交付/v005_眼影与Q版衣服补洞/回退最终归档 和 回退App资源。\n仍待重新构建安装后的实机复测；不宣称已解决全部裙摆接触或布料自碰撞问题。\n';(F/'使用说明.txt').write_text(s)
assert all(sha(Path(p))==v for p,v in protected.items());report={'scope':'adult left upper-eye baked shadow and Q waist opening','prefixes':['jinmei','jinmeiq'],'other_character_App_files_unchanged':True,'protected_other_file_hashes':protected,'candidate_realitykit_clips_passed':24,'hardware_retest_pending':True,'rollback_archive':str(O/'回退最终归档'),'rollback_app_resources':str(O/'回退App资源')};(O/'adoption.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print('ADOPTED_EYE_AND_Q_WAIST_WITH_ROLLBACK')
