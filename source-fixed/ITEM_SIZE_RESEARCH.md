# 本次尺寸补齐（2026-12-20）

现有48个物品键均已有尺寸；原音效候选关系、顺序和颜色不变。占格是每件物品的资料，不是从声音推断的唯一结果。

| 代码键 | 对应物品 | 尺寸 | 尺寸来源 |
|---|---|---|---|
| necklace | 宝石项链 / 卡莫纳之星 | 均2×2，4格 | [ABI Helper](https://abihelper.pro/sounds)，[ABI Builder](https://abibuilder.com/merchant) |
| hemera_menu | 赫芙拉彩蛋 | 2×2，4格 | [ABI Helper](https://abihelper.pro/sounds) |
| lens_array | 同步阵列镜片 | 1×2，2格 | [Beskor](https://www.beskor.net/arenabreakout/item/skyhook-synchronized-array-mirror/) |
| chaos_matter | 混沌质 | 2×2，4格 | [Distruct](https://distruct.info/en/arena_breakout/wiki/chaotic-matter) |
| robotic_arm | T-008终极机械手臂 | 1×3，3格 | [ABI Database](https://arenabreakout-infinite.com/items/quest-items/) |
| wiesel_diary | 维塞尔日记 / Voss' Journal | 1×2，2格 | [ABI Helper](https://abihelper.pro/sounds)，[Distruct](https://distruct.info/arena_breakout/wiki/voss-journal) |
| planet_child | 《行星之子》漫画 / Space Boy Comic | 1×2，2格 | [ABI Helper](https://abihelper.pro/sounds) |
| nonlinear_detector | 非线性节点探测仪 | 3×1，3格 | [Distruct](https://distruct.info/en/arena_breakout/wiki/nonlinear-junction-detector) |
| white_snake | 盘蛇金像 / Gold Snake | 2×2，4格 | [Beskor](https://beskor.net/arenabreakout/item/gold-snake/) |
| photoelectric_model | 超维空间光电模型 | 2×2，4格 | [ABI Helper](https://abihelper.pro/sounds) |
| feast_statue | 盛宴雕像 / Majestic Sculpture | 2×3，6格 | [Beskor](https://www.beskor.net/arenabreakout/item/majestic-sculpture/) |
| cipher_x7l | K7-L密码机 | 2×2，4格 | [ABI Helper](https://abihelper.pro/sounds)，[ABI Builder](https://abibuilder.com/merchant) |

## 名称对应及资料限制

- 上游「赫美拉菜单」未找到对应游戏物品；按同音效组的Hefra Egg以及[Infinite官方S5公告转载](https://news.17173.com/content/04012026/223059376.shtml)中的赫芙拉彩蛋纠正。这是根据名称、组别及同组物品交叉判断的映射。
- [MoreFun的PC游戏介绍](https://www.taptap.cn/app/775514/all-info)使用「同步阵列镜片」「盘蛇金像」，修正原来的整列镜片、白蛇金像。
- [S6中文预览](https://www.vgover.com/news/218825)使用卡莫纳之星；各英文表均使用Star of Kamona Pendant，且它和宝石项链均4格。保持两个WAV原有共同候选关系，不推定各WAV只代表其中哪件。
- 维塞尔日记与Voss' Journal的对应依据同音效组、物品类型及[中文任务列表](https://gl.ali213.net/html/2026-1/1735305_11.html)综合判断，尚无中英并列页面。不同数据库对该英文物品的尺寸一致。
- [游戏活动报道](https://news.17173.com/content/06092026/101840415.shtml)明确《行星之子》是漫画；英文同音组对应Space Boy Comic。
- [魔方工作室投稿](https://www.gcores.com/articles/205312)确认T-008终极机械手臂的身份。任务物品表尺寸为1×3；未使用该表存在量级问题的价格。
- 密码机原X7-L与资料K7-L按同组、同类及唯一名称对应，显示改为资料表中的K7-L。
- 非线性探测仪资料稀有度为Gold，而原仓库为Purple。本次仅更新尺寸，保留原颜色；未扩改音效候选库。
- 尺寸来自PC Infinite社区数据库；部分页面由搜索索引读取。只采用已明确给出的尺寸字段，未将过时的掉落说明等一并移植。


## 2026-12-21 商人目录补充

来源：https://abibuilder.com/merchant ，页面内数据快照 2026-09-22 / 1.0.0.151.10。这里只补充该表中遗漏的红色物品和新声组同音候选，不因商人表没有列出而删除原有物品。原始数据和比较报告在 ../diagnostics/abibuilder-catalog.json 与 abibuilder-red-catalog-audit.json。

| 声组 | 名称 | 尺寸/格数 |
|---|---|---|
|14|Double-Neck Lute|2×3 / 6|
|14|Studio Monitor（金色同音）|2×2 / 4|
|18|Amber Heart of Heaven|2×3 / 6|
|18|MRID Clamshell Laptop|2×2 / 4|
|22|Voice of Civilization Gold Record|2×2 / 4|
|22|EEG|2×2 / 4|
|22|Phaethon's Clock|2×2 / 4|
|30|Northern Stars Amber Drink|2×2 / 4|

补充后 56 个候选键尺寸齐全。
