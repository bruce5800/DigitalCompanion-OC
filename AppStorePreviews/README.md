# App Store 截图

以产品实际运行画面为底图，叠加本地化标题和品牌。上传时选各目录编号的成品 PNG，不上传 `*-raw.png`。

- `zh-Hans/`、`en/`：两套语言。
- `VisionPro/`：每套 7 张，3840 × 2160。**第 1 张用 `01-spatial-chat.png`**，画面是深妹和空间聊天窗口。
- `iPhone/`：每套 5 张，1320 × 2868；`iPhone-6.3/` 为相同画面导出的 1206 × 2622 版本。
- 手势和移动图是模拟器拍摄的操作引导、预选模式及预置动作，不代表模拟器做了手部追踪或找座位。

## 重拍

使用 `DigitalCompanion.xcodeproj` 构建对应的 Debug 模拟器 App（Vision Pro / iPhone 17 Pro Max）。用 `xcrun simctl list devices available` 找到设备 ID，然后在仓库根目录执行：

```bash
bash AppStorePreviews/capture_previews.sh vision <vision-sim-id> <DigitalCompanion.app> /tmp/store-shots
bash AppStorePreviews/capture_previews.sh iphone <iphone-sim-id> <DigitalCompanionPhone.app> /tmp/store-shots
python3 AppStorePreviews/generate_previews.py --directory /tmp/store-shots
```

合成脚本需要 Pillow 与 macOS 的苹方/黑体字体环境。确认首图的角色与对话都在画面内，并检查两个语言的功能图没有被系统覆盖，之后再把对应素材从暂存目录复制到这里。演示数据仅 Debug 生效，并写入独立的本机目录，不使用真实聊天、API Key 或 iCloud 设置。
