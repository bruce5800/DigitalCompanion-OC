# 克妹 Q 版 App 接入

## 使用

选择克妹后，顶部出现“切换Q版／切换原版”。外观按角色分别保存；深妹仍沿用原来的 `shenmei.modelAppearance.v1`，克妹使用 `kemei.modelAppearance.v1`。人设、聊天记录和 API 动作 ID 始终是 `kemei` / `kemei_*`，只有加载时映射为 `kemeiq_*`。小柴现已按稳定脸部、关闭眨眼的后备方案接入Q版；见 `xiaochaiq-app-integration.md`。

资源在 `Packages/RealityKitContent/Sources/RealityKitContent/kemeiq/`：一个共享几何 idle、11 个薄动画层和一张原生贴图，合计约8.7MB。补齐十二动作并烘焙头发／裙摆二级骨骼运动，保留用户认可的坐姿修正。USD 不烘焙自动眨眼／微笑，由 App 实时表情服务负责；仅坐姿层的 `corrective_seated_skirt` 为1，其余为0。

## 表情同步

RealityKit 合并蒙皮后仍有脸、口内、睫线等多个权重集合，且自动组件可能只包含其中一个。`FacialBlendShapeDriver` 总是从完整 mesh mapping 构造集合，保留已有值，按同名语义同步全部面部集合。每帧只推进一次表情状态机和口型平滑；不覆盖裙装／饰品修正。保留旧角色的日文元音别名。

原有异步加载的“最新资源请求”检查继续生效：切换外观不改变动作挂载握手、世界锚点或角色记录。

## 已验证

- visionOS Simulator：`DigitalCompanion` 构建成功，未签名或自动安装设备。
- 实际构建 App 包中的十二个克妹 Q 版 USD 均可被 RealityKit 加载、播放／seek。
- 每动作3个面部集合同步：口型驱动2个集合，眨眼驱动2个集合；衣裙修正未被覆盖，缓存模板未污染。
- 深妹原有十二动作、双外观路由回归通过。
- macOS ARView 实际渲染并检查全身、张嘴、眨眼、微笑和坐姿。须像 App 一样逐帧写入，而不是仅设置一次权重。

```sh
bash tests/run_kemeiq_checks.sh /absolute/path/to/built/RealityKitContent_RealityKitContent.bundle/kemeiq
bash tests/run_shenmeiq_checks.sh /absolute/path/to/built/RealityKitContent_RealityKitContent.bundle/shenmeiq
```

资产重建工具：`tools/build_kemeiq_motion_sources.py`、`tools/bake_kemeiq_app_physics.py`、`tools/export_kemeiq_assets.py`，参数由各脚本 `--help` 指定。USD 转换器复用工作区原有 `DigitalCompanion/tools/blend_pipeline/export_character_usdc_set.py`。原生建模文件、快照和完整记录位于源模型项目的 `克妹/v001/App交付/v001/`。

## 边界

保留已获认可的首版表情和坐姿外观及已记录接触残余；弹簧是烘焙骨动画，不是完整布料碰撞。开发侧未替代 Vision Pro 真机体验验收。接入本身未调用付费 API，原版角色资源未改。
