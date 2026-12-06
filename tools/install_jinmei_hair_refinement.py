"""Adopt visually checked original Jinmei hair refinement; back up before replacing.
Q archive and all non-Jinmei App files are hash-checked, never written.
"""
from pathlib import Path
import shutil,json,hashlib
R=Path('/Users/lizhuolun/Documents/blender模型2');O=R/'金妹/App交付/v004_原版语义精修';F=R/'金妹最终版_2026-12-05';D=O/'最终版候选';A=Path('/Users/lizhuolun/Desktop/DigitalCompanion-OC/Packages/RealityKitContent/Sources/RealityKitContent');sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert not (O/'adoption.json').exists(),'Already adopted; do not overwrite rollback snapshot'
protected={str(p):sha(p) for p in A.rglob('*') if p.is_file() and (A/'jinmei') not in p.parents};protected[str(F/'金妹_Q版_最终版.blend')]=sha(F/'金妹_Q版_最终版.blend');B=O/'回退最终归档';B.mkdir();shutil.copytree(A/'jinmei',O/'回退App资源/jinmei')
for p in F.rglob('*'):
 if p.is_file() and p.name!='金妹_Q版_最终版.blend':
  dst=B/p.relative_to(F);dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dst)
for p in (O/'USD候选/jinmei').iterdir():
 if p.suffix in ['.usdc','.jpg','.png']:shutil.copy2(p,A/'jinmei'/p.name)
for p in D.rglob('*'):
 if p.is_file() and p.suffix in ['.blend','.png']:
  dst=F/p.relative_to(D);dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dst)
for name,key in [('整理与来源清单.json','prefix'),('最终文件校验.json','character')]:
 old=json.loads((F/name).read_text());new=json.loads((D/name).read_text())[0];new['file']=str(F/'金妹_原版_最终版.blend');old=[new if e[key]==new[key] else e for e in old];(F/name).write_text(json.dumps(old,ensure_ascii=False,indent=2))
p=F/'使用说明.txt';s=p.read_text().replace('49骨骼，26角色网格','53骨骼，34角色网格').replace('原版：使用 App交付/v002_实机返修 的修复工程和最终动作采样。','原版：使用 App交付/v004_原版语义精修 的修复工程和最终动作采样。').replace('当前49骨不含独立手指骨链','原版53骨、Q版49骨均不含独立手指骨链').replace('验证12动作、49骨骼','验证12动作、原版53/Q版49骨骼');s+='\n原版头发语义精修：修正胸前/肩旁发束与躯干的交叉错分，胸衣和裙摆片归回衣物。\n拆为刘海、头顶、呆毛、左右前发和后发等对象；增加左右各两节前发骨骼，重烘焙12动作。\n31919个原始面片的静止坐标、UV及材质逐面一致；脸、眼睫毛、全部口型及闭合尾巴未改。\n23个未涉及网格及旧49根骨骼原始矩阵逐项一致；Q版模型与App资源未改。\n新资源已同步App，更新安装后的实机复测仍待完成；并非完整布料/自碰撞模拟。\n回退文件：金妹/App交付/v004_原版语义精修/回退最终归档 与 回退App资源。\n';p.write_text(s)
assert all(sha(Path(p))==h for p,h in protected.items())
report={'scope':'original Jinmei hair/body cross-classification','native':str(O/'jinmei_semantic_refined_rig.blend'),'final':str(F/'金妹_原版_最终版.blend'),'app':str(A/'jinmei'),'protected_non_target_file_hashes':protected,'q_and_other_app_assets_unchanged':True,'realitykit_candidate_clips_passed':12,'hardware_retest_pending':True,'backups':[str(B),str(O/'回退App资源')]};(O/'adoption.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print('ADOPTED_ORIGINAL_ONLY')
