# ArenaAudioDetector — 私有维护版

保存 2026-12-21 用户确认可用的版本：`1.0-fixed-20261221-red-sounds`。

## 直接运行

下载 `release/ArenaAudioDetector-Fixed.exe`，在 Windows 上启动。监听设备选择实际播放游戏声音的 WASAPI 环回设备。当前使用中的配置为 **Alt + ~** 开关监听；全新用户首次运行的代码默认键是 **Ctrl + Alt + S**，可在设置中改为 Alt + ~。按 Esc 下方按键时不需要 Shift。个人设置不随仓库上传。

浮窗显示所有同音候选，每项附格数；支持鼠标穿透，不抢焦点。

## 当前实现

- 保留上游 10 个模板及原版指纹算法。
- 独立补充红色物品相关 10 声组、20 段拾取/放下参考音效。
- 修复短音效跨采集块、静音尾部和低音量被提前跳过的问题。
- 同组变体合并判断，共享冷却；暂停和断流清空缓冲。
- 56 个物品键均带尺寸；其中项链键包含两件同尺寸物品。

## 源码运行与打包

需要 Windows、Python 3.12。以下命令在仓库根目录执行：

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r source-fixed/requirements-lock.txt
.venv\Scripts\python.exe source-fixed/main.py
.venv\Scripts\python.exe -m PyInstaller --noconfirm --distpath dist --workpath build source-fixed/ArenaAudioDetector.spec
```

## 验证

```powershell
.venv\Scripts\python.exe -m unittest discover -s source-fixed/tests -p test_*.py
.venv\Scripts\python.exe diagnostics/verify_merchant_stream.py
```

已通过 39 项回归检查、60 次完整分段正样本重放，56 段其他声组未误触发。补充匹配器的合成风噪/白噪、音量和偏移测试另见 diagnostics/merchant-matcher-report.json。用户已反馈本版本完全可用；离线统计不等于测得的实战准确率。

## 目录

- `source-fixed/`：当前运行源码与模板。
- `source/ArenaAudioDetector/`：用于原版数值等价测试的上游算法和 10 段模板。
- `diagnostics/`：公开参考测试数据与离线验证脚本、报告。
- `release/`：当前可运行 EXE 及版本/校验清单。

## 来源与许可

基于 [ZHZMM/ArenaAudioDetector](https://github.com/ZHZMM/ArenaAudioDetector)，上游版本 `ed384bdab51aba125c0683d0f27b2b2e0f396c55`。原作者版权和 MIT 许可保留于 [LICENSE](LICENSE)。音效、游戏物品及第三方素材的权利归各自权利人，来源见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
