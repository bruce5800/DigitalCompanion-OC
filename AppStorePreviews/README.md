# App Store 截图

以产品实际运行画面为底图，叠加本地化标题和品牌。上传时选各目录编号的成品 PNG，不上传 `*-raw.png`。

- `zh-Hans/`、`en/`：两套语言。
- `VisionPro/`：每套 8 张，3840 × 2160。**第 1 张用 `01-spatial-chat.png`**（保留原文件名），画面是深妹、克妹、小柴、金妹使用 `Carrying.fbx` 动作托抱各自 Q 版的合影，不显示聊天窗口。
- 第 2、3、4、8 张分别展示克妹、小柴、深妹、金妹，均为原版与对应 Q 版并肩，并保留对应角色的聊天窗口（中英文分别实拍）。模型使用随 App 发布的真实资源；合影用于展示可选外观，不表示产品支持八人同时聊天。
- `iPhone/`：每套 5 张，1320 × 2868；`iPhone-6.3/` 为相同画面导出的 1206 × 2622 版本。
- 手势和移动图是模拟器拍摄的操作引导、预选模式及预置动作，不代表模拟器做了手部追踪或找座位。

## 重拍

使用 `DigitalCompanion.xcodeproj` 构建对应的 Debug 模拟器 App（Vision Pro / iPhone 17 Pro Max）。用 `xcrun simctl list devices available` 找到设备 ID，然后在仓库根目录执行：

```bash
bash AppStorePreviews/capture_previews.sh vision <vision-sim-id> <DigitalCompanion.app> /tmp/store-shots
bash AppStorePreviews/capture_previews.sh iphone <iphone-sim-id> <DigitalCompanionPhone.app> /tmp/store-shots
python3 AppStorePreviews/generate_previews.py --directory /tmp/store-shots
```

只重拍 Vision Pro 时，合成命令加 `--platform vision`；只处理 iPhone 时加 `--platform iphone`。

本次仅替换首图及四张角色介绍图；第 5–7 张功能图沿用原有素材。复现此类角色更新时，先把两个语言的 `VisionPro/` 复制到暂存目录，再用 `vision-characters` 代替拍摄命令中的 `vision`，最后执行 `--platform vision` 合成，避免覆盖功能图。

### 客厅落地布景与机位

- 使用模拟器 **客厅（日间）**。角色站在沙发前的空地，家具保持在身后；合影与单角色图分别按取景统一缩放，人物比例不变。这些调整仅在 Debug 截图路由中生效。
- 镜头保持水平正视，仅做平移，**不出现右侧近处的墙角**，给头顶和脚底都留边距。推荐使用 `capture_door_shots.sh`：每张先复位、再启动路由、待加载后重放已确认的平移机位，避免上一轮的视点影响新布景。该脚本需要用户明确授权本机镜头辅助输入。
- 首图主标题与副标题均以画面中心 x=1920 对齐，顶部横幅压缩为 200 px，不压住角色头顶；四张角色双形态图的文案位于右上方，避开原版角色的脸和 Q 版。
- 不要用 `visualBounds.min.y` 对齐蒙皮角色：它包含静态包围盒，可能把角色抬离地面。当前偏移按 idle **0.5 秒**的实际蒙皮顶点计算；更新模型后运行 `python3 AppStorePreviews/verify_capture_floor.py`（需 `usd-core`），检查八个模型的落地偏移是否仍有效。
- `adjust_camera.swift` 是经用户授权使用的本机镜头输入辅助脚本。编译：`swiftc AppStorePreviews/adjust_camera.swift -o /tmp/dc-adjust-camera`。仅在 Simulator 位于前台且现有辅助功能权限允许时运行；脚本不申请权限、不修改系统设置。`key s 0.15` 表示短暂后退；`drag X Y DX DY` 从镜头俯角控制按钮的屏幕坐标开始发送相对拖动。坐标须按当前窗口重新确认，位移建议用 60 的倍数。不要把主画面当作拖动起点。

角色底图没有界面文字，因此中文与英文共用同一张校准后的原始画面，分别合成本地化标题，保证站位与机位完全一致。

### 抱持构图与 Carrying 动作导入

`candidates/2026-12-07-hug-study/` 保存门边正面构图的中英文候选及无文案原图：四位原版分别托抱缩小的坐姿 Q 版，不再把八个模型平铺。该旧 IK 候选保留作为对照；已确认的构图现使用新导入的 `Carrying.fbx` 更新正式首图，新版另存于 `candidates/2026-12-07-carrying/`。它是角色形象展示，不表示新增多人聊天或抱持交互功能。

- Debug 启动参数：`--screenshot-demo --screenshot-route=hug-study --hug-placement=door --screenshot-language=zh-Hans`。默认使用 Carrying 动作；`--hug-motion=ik` 可复现旧手工姿势。去掉 `--hug-placement=door` 可试电视前站位。
- 每轮先 **Reset Camera**，再启动候选路由，等模型载入后仅平移镜头；不使用俯角、侧倾或环绕。门边候选使用降低、后退、向左平移的机位，四位角色朝向镜头。不要直接沿用上一轮已移动的机位重启新一轮布景。
- `make_hug_pose.py` 只读原有 USD，在 idle 0.5 秒上用双骨 IK 计算上臂、前臂旋转，并检查手腕目标误差。输出 `StoreHugPoseData.swift`，只在显式使用 `--hug-motion=ik` 时由独立的 `StoreHugPreview` 应用，不改写原模型或动画。
- Q 版使用原有坐姿动画，按坐姿真实顶点高度统一成小型形象，再将骨盆对齐双臂承托区；原版与 Q 版放在同一转向组中，避免朝向镜头时相互脱离。
- `compose_hug_candidate.py <原始截图> <候选目录>` 只给候选叠加不挡脸的顶部文案，不覆盖 `zh-Hans/VisionPro/` 或 `en/VisionPro/` 的正式成品。

合成脚本需要 Pillow 与 macOS 的苹方/黑体字体环境。确认首图四组角色全身都在画面内、每个角色的 Q 版对应正确，且没有聊天窗/底部按钮遮挡；检查两个语言的功能图没有被系统覆盖，之后再把对应素材从暂存目录复制到这里。演示数据及 `lineup`（合影）、`pair`（双形态）布景仅 Debug 生效，并写入独立的本机目录，不使用真实聊天、API Key 或 iCloud 设置。iPhone 预览保持原有聊天、头像及记忆界面。

#### Carrying 可追溯资源

- 源文件：`/Users/lizhuolun/Documents/blender模型2/通用/Carrying.fbx`，10 秒、30 fps、301 帧。使用 `sample_carrying_fbx.py` 在 Blender 后台只读采样，再用 `import_carrying_motion.py` 适配四位原版骨架。
- 输出：每个角色资源目录新增 `<角色>_carrying.usdc`，以原有 idle 为 sublayer 共享几何、贴图和面部形变，只覆写动作。移除水平根位移，并逐帧按实际蒙皮顶点落地；原 idle 文件与源 FBX 的 SHA256 保存在 `carrying-import-report.json` 中。
- 首图暂停在 Carrying 0.5 秒，按各角色当前双手腕中点对齐 Q 版；不再用旧 IK 旋转覆盖该动作。手指仅映射模型已有的骨骼；没有独立手指骨骼的模型保持原有指形。
- `python3 AppStorePreviews/verify_carrying_motion.py` 验证动作长度、帧数、四元数、落地和原资产不变。
- **第 2、3、4、8 张不使用 Carrying**：仍走 `pair` 路由，原版与 Q 版均为 idle 正常站姿并排，统一到已确认的水平机位，并显示聊天窗口；中英文分别拍摄，不再共用无界面原图。聊天面板复用真实 `ContentView`，在 Debug 截图场景中固定于角色左侧，避免默认窗口太远或被标题遮住；正常产品窗口不变。第 5–7 张功能图和全部 iPhone 图保持不变。
- 重拍命令：`bash AppStorePreviews/capture_door_shots.sh <vision-sim-id> <DigitalCompanion.app> <暂存目录> all`。也可用 `hero` 或 `pairs` 只拍对应部分，再执行 `generate_previews.py --platform vision` 合成。
