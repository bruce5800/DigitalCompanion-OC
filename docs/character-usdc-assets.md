# 新角色 USDC 资源

已将深妹、克妹、小柴的 12 段动作加入 `RealityKitContent` 资源包。源角色、此前的 GLB、现有 `oc`、`sg`、`xo` 资源不受影响。

| 角色 | 资源子目录／文件名前缀 | 示例 |
| --- | --- | --- |
| 深妹 | `shenmei` | `shenmei_idle` |
| 克妹 | `kemei` | `kemei_waving` |
| 小柴 | `xiaochai` | `xiaochai_talking` |

剪辑后缀：`idle`、`happy`、`head_nod_yes`、`look_around`、`sad_idle`、`shaking_head_no`、`sitting_idle`、`talking`、`thankful`、`thinking`、`walking`、`waving`。

## 接入约定

- 用现有 `ModelCache.loadModel(fileName:)` 传不带扩展名的完整文件名。它按首个下划线之前的前缀查 Bundle 子目录；不需要新增一个加载器。
- `Package.swift` 通过 `.copy` 复制整个角色目录，不能把 USDC 和贴图分开移动。`*_idle.usdc` 包含共享几何、材质、骨架、形态键和待机；其余 11 份 USDC 引用该层，并覆写对应动作的骨骼关键帧。克妹和小柴的坐姿层另有裙面点位覆盖。
- 资源为米制、Y-up、+Z 朝前，动画从 0 开始、30 fps。走路是原地循环，由 App 锚点控制位移。头发和裙摆已离线烘焙，不需要运行时物理组件。
- 保留 `viseme_a/i/u/e/o` 和源模型已有的表情形态键；不烘焙面部权重动画，由 App 驱动。深妹把同 UV 的眼白与虹膜合成到一张贴图层，并把可驱动面部几何集中到主网格；USD 版不再保留独立虹膜层的转动，原 GLB 不受影响。
- Vision Pro 版角色卡位于 `DigitalCompanion/Characters/`；Xcode 将 JSON 放进 App 主 Bundle。它们复用原有的角色切换、表情、口型和走坐流程，Apple TTS 有各自的试用声线预设，未设置专用 Fish Audio 音色。iPhone 版不添加这三位角色。

资源生成使用同工作区 `DigitalCompanion` 的 `tools/retarget/retarget_mixamo_named_glb.py`、`tools/blend_pipeline/bake_character_springs.py` 和 `tools/blend_pipeline/export_character_usdc_set.py`。输入为 `blender模型2/通用` 的 12 个 FBX、深妹原 GLB、克妹和小柴的精修绑定 GLB。

## 克妹／小柴坐姿裙摆精修

只改了 `kemei_sitting_idle.usdc` 和 `xiaochai_sitting_idle.usdc`。前裙从腰部搭过大腿，沿膝盖转弯垂下；侧裙收回，保留小柴原有的开衩。用腿部近似胶囊给膝和小腿留间隙，再把修正点位反算到蒙皮前空间，沿用原坐姿曲线。不是实时布料模拟。

复现脚本为同工作区 `DigitalCompanion/tools/blend_pipeline/refine_seated_skirts.py`。输入坐姿 USDC，输出到有对应共享 `*_idle.usdc` 的目录，验收后再替换坐姿层。其余动作、共享模型、贴图、骨架和形态键不改。旧版及对照图保存在 `blender模型2/坐姿裙摆精修`。

## 真机反馈：身高和脸部串色

- 深妹、克妹、小柴在沉浸空间统一按 1.55 倍挂载，站姿约 1.55 m。只缩放角色实体，脚底原点、世界锚点和导航距离不变，原有角色不缩放。
- 对照原始 Blender 内嵌颜色贴图和导出图，眼周及小柴鼻梁上的部分发丝残影在原贴图上就存在。按模型正面投影标出瑕疵，局部补色并投回原 UV；保留实际刘海、瞳孔和睫毛。只替换克妹和小柴各自的 `*_tex_00.png`（仍为 4096 × 4096），所有动作自动共用。未重建眼睑或头发网格；原 BLEND／GLB、骨架、口型和坐姿裙面不变。
- 原贴图和正面前后对照保存在 `blender模型2/脸部贴图精修`。重新导出全套 USDC 时注意不要把这两张已修过的颜色贴图覆盖掉。

## 小柴双眼精修

- 在原网格上局部抬高画面左眼、略降画面右眼，并微调眼睑开合幅度。同步修正眨眼、眨单眼及其他受影响的表情形变，保留原瞳色、贴图、UV、权重和骨骼曲线。
- 修改共享 `xiaochai_idle.usdc` 和 `xiaochai_sitting_idle.usdc`。坐姿层已有整组点位覆盖，故需要写入同样的眼周位移，不能用共享点位覆盖掉已修好的裙摆。其余 10 段动作从共享层继承。
- 复现脚本为同工作区 `DigitalCompanion/tools/blend_pipeline/refine_xiaochai_eyes.py`（对未校正的导出文件只执行一次）；旧层和开眼／闭眼对照保存在 `blender模型2/小柴/双眼精修`。
- 日常微调优先在 Blender 编辑副本里用左右眼周、脸、刘海等命名选区定位，不直接拆 App 的蒙皮网格。需要独立转眼或替换部件时，再考虑重建独立眼球／拆头发，并同步迁移权重、形态键及 App 的面部绑定。

## Vision Pro 真机验收

1. 在 Xcode 打开 `DigitalCompanion.xcodeproj`，用 `DigitalCompanion` scheme 的 Debug 配置 Run 到 Apple Vision Pro。
2. 打开「炉边」，在左上角角色菜单切到深妹、克妹或小柴，再点「进入沉浸空间」。窗口底部的「动作预览」可直接选 12 段动作，不需要 LLM API Key。
3. 建议先选「坐姿（不对齐座椅）」从侧面看克妹和小柴的膝盖、裙摆和开衩，再选「原地步行」和「挥手问候」检查头发、裙摆与手指。口型可用角色初次登场时的开场白或聊天播报检查。
4. 测实际椅子时，先选回「站立静止」，等房间识别后，用「标记座位」和「去坐下」走原有的坐下流程。裙摆是离线烘焙的，不会实时与椅面碰撞或适应座椅高度。
