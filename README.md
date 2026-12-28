# 暗区音效识别 · ArenaAudioDetector

Windows 本地音效识别工具。监听《暗区突围：无限》的拾取和放下音效，默认在屏幕右上角显示候选物品和占用格数。浮窗不抢焦点，鼠标可穿透，4 秒后自动隐藏。

**[下载 v1.0.4 · Windows x64 单文件 EXE](https://github.com/flyingpig14/ArenaAudioDetector-Fixed/releases/download/v1.0.4/ArenaAudioDetector_v1.0.4_windows_x64.exe)** · [发行说明](https://github.com/flyingpig14/ArenaAudioDetector-Fixed/releases/tag/v1.0.4)

无需安装 Python。请先确认游戏规则允许使用此类工具。多个物品可能共用音效，识别结果仅供参考。

![音频来源、监听状态及快捷键](docs/images/listening_preview.png)

## 使用

1. 再次启动会退出当前桌面上已打开的识别窗口，并停止原来的监听。启动 EXE，阅读[免责声明](docs/images/startup_notice.png)。首次使用需确认用户协议。
2. 在“音频来源”选择游戏实际使用的耳机或扬声器，优先选择标为“播放”的设备。设备未列出时点击“刷新”。
3. 点击“开始监听”，或按 **Alt + ~** 切换监听。按 Esc 下方的键，不用按 Shift。播放声音时，电平条应有变化。
4. 如需修改快捷键，点击左下角的按键组合，再按新组合。Esc 取消，注册成功后自动保存。若启动时快捷键不可用，关闭占用该组合的程序，软件会自动重试。

软件在本机实时处理声音，不保存录音。设置保存在 `%APPDATA%\ArenaAudioDetector\settings.json`。详见[识别流程与测试结果](docs/recognition.md)。

## 浮窗设置

在主窗口点击“浮窗设置”，调整位置、大小和显示品质。

![浮窗设置](docs/images/overlay_settings.png)

- 拖动蓝色标题条或预览内容，在主屏幕内选择位置。点击滑轨可直接定位，拖动滑块可将宽度和字号缩放到 70% 至 160%，高度随候选数量变化。长列表接近屏幕边缘时会自动调整。
- 默认勾选红、金、紫。蓝色可单独开启。至少要选一种品质。
- 勾选后立即更新预览。打开设置时若已有结果，会优先预览当前候选。保存后应用设置，取消则放弃本次修改。正常浮窗始终鼠标穿透。
- 不同品质的物品可共用同一音效，即使只显示红色，也无法断定实际物品为红色。

浮窗按格数从大到小排列候选，用横线分隔不同格数。只勾选红色时显示货物档次和概率，其他品质组合只显示名称和格数。

只勾红色时，如果识别出的音效在行商目录中没有任何红色候选，浮窗显示“不是红”。未识别或结果不明确时不弹出新提示。共用音效的红、紫物品仍可能混淆。

![无红色候选提示](docs/images/non_red.png)

例如 `同步阵列镜片  2格  普 1%  普（高）41%  稀 0%  稀（高）0%  罕 50%`。普、稀、罕分别指神秘货物、稀有神秘货物、Rare Mystery Cargo（暂译为罕见神秘货物）。同格数、同档次有两种售价时，较高的一档标注「（高）」。只有一种售价时不加标记。

正概率四舍五入后最低显示 1%，该档无此物品显示 0%。概率按[同音同格的货池权重](docs/recognition.md#行商概率)推算，与音效匹配分数无关。

双颈鲁特琴、冰海战船、活字印刷组同音。仅勾红色时，三行的「红 100%」均指该组 6 格出红的玩家经验，无法区分具体物品。同音 4 格的傩戏面具暂无可靠权重，显示「红 ？」。

![仅显示红色候选](docs/images/overlay_red.png)

在 v1.0.5 预览版中，三轴陀螺仪同音组的 6 格首行在格数旁标注「竖6必红」。这是玩家经验提示，需自行观察货物朝向。软件只识别音效，概率仍合并横竖方向计算。

## 项目结构

| 路径 | 内容 |
| --- | --- |
| [arena_audio_detector/](arena_audio_detector/) | 应用、音频采集、匹配器、浮窗和音效模板 |
| [tests/](tests/) | 功能测试和音效识别回归测试 |
| [scripts/](scripts/) | Windows 构建、PyInstaller 配置和离线重放 |
| [docs/](docs/) | 界面截图、识别说明、物品尺寸和素材来源 |
| `release/` | 本地构建生成的 EXE，不提交到 Git。正式版由 GitHub Releases 分发 |

## 开发与打包

在 Windows x64 安装 Python 3.12，在仓库根目录打开 PowerShell。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m arena_audio_detector
```

运行[测试](docs/recognition.md#离线验证)并打包。

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\.venv\Scripts\python.exe -m scripts.replay_audio
.\scripts\build_windows.ps1 -Python .\.venv\Scripts\python.exe
```

## 来源与许可

项目最初参考 [ZHZMM/ArenaAudioDetector](https://github.com/ZHZMM/ArenaAudioDetector)，沿用了部分音频采集和浮窗代码。当前识别器仅使用 [ABiBuilder 商人页](https://abibuilder.com/merchant) 的拾取和放下音效。

代码保留原作者 ZHZHMM 与 ND 的 [MIT 版权和许可声明](LICENSE)，另见[用户协议](EULA.md)。游戏音效等第三方素材归各自权利人所有，详见[素材来源](docs/third_party_notices.md)和[物品尺寸资料](docs/item_sizes.md)。
