# 小柴 Q 版 App 接入

## 使用与回退

选择小柴，顶部可用“切换Q版／切换原版”。独立保存 `xiaochai.modelAppearance.v1`；默认仍是原版。API人设、聊天历史、动作ID保持 `xiaochai` / `xiaochai_*`，只在加载资源时映射为 `xiaochaiq_*`。深妹、克妹的外观偏好不受影响。旧异步资源的过期请求检查继续生效，切换不会重置世界锚点。

此次按用户“再试一轮、不行则接入现有模型”的后备方案交付。眼睑 v008 改为上睑下合，仍有遮罩边界和发际碎片，未采用。使用已完成12动作的稳定 `motion_set_v001`，不引入任何眼睑覆盖层。**小柴Q版的自动眨眼与左右单眼闭均禁用**：USD目标位移归零，实时驱动也按实际加载资源屏蔽这三项。原版小柴、深妹和克妹仍按原有逻辑眨眼。

## 资源

`Packages/RealityKitContent/Sources/RealityKitContent/xiaochaiq/` 包含一个共享几何 idle、11个薄动画层、两张原贴图。77骨骼保留25根发／裙／翼／尾二级骨骼的烘焙运动，非实时布料模拟。动作时长、30Hz、坐姿修正沿用现有动作集；坐姿 `corrective_seated_skirt` 为1，其余为0。转换为薄层不重新重定向或生成动作。

五元音及非闭眼表情由现有表情驱动控制，四个面部权重集合按语义同步，不覆盖裙装修正。USD转换对薄片增加独立背面顶点／法线；裙摆修正同步扩展到背面，避免共享反向面导致的法线抵消。原GLB、Blender和12动作源文件不修改。

## 验证

- visionOS Simulator 未签名 Debug 构建成功，新增目录实际打入 App 资源包。
- 对实际 App 包的12个USD逐个进行 RealityKit 加载、播放／seek、克隆、口型同步、闭眼屏蔽及非面部权重保留检查。
- USD检查：77骨骼、完整时间采样、四个面部集合、13个语义名称、无未解析依赖；9个闭眼目标位移均为0。
- 本机RealityKit实际渲染检查全身、中性、张嘴、微笑和坐姿；场景逐帧驱动后坐姿修正仍为1。
- 深妹与克妹Q版原测试回归通过，12个源GLB的SHA256仍与源清单相同。

运行：

```sh
bash tests/run_xiaochaiq_checks.sh /absolute/path/to/RealityKitContent_RealityKitContent.bundle/xiaochaiq
bash tests/run_kemeiq_checks.sh
bash tests/run_shenmeiq_checks.sh
```

重建：`tools/export_xiaochaiq_assets.py --help`。转换器参数指定工作区原有 `DigitalCompanion/tools/blend_pipeline/export_character_usdc_set.py`；输出目录必须为空。完整来源、校验与检查图保存在源模型项目 `小柴/v001/App交付/v001/`。

## 验收边界

这是已接入代码和本地验证的开发版本，不是商店发布或真机体验验收。未自动安装设备；Vision Pro 上的切换体验、移动／坐下状态衔接及帧率仍需体验验证。保留稳定版原有低多边形面部、张嘴轮廓和坐姿裙装折叠，不宣称已解决全部穿插／自碰撞。后续眼睑重做可独立进行，不阻塞本次接入。无新增付费API任务。
