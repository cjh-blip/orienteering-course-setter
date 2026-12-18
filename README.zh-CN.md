# orienteering-course-setter

[English](README.md) | [简体中文](README.zh-CN.md)

**面向 Agent Skills 平台的规范化、实证化国际锦标赛级定向越野定线、制图校验与多格式工程交换 Skill（`v2.4.1`）。** 完整覆盖 **ISOM 2017-2 森林中距离（`1:10,000`）**、**ISOM 2017-2 森林长距离（`1:15,000` / `1:10,000`）**、**ISSprOM 2019-2 城市/校园短距离（`1:4,000` / `1:3,000`）** 与 **森林/短距离接力（`Farsta` / `Phi` 分叉制）**。

本 Skill 基于 **34 场经逐图校验的国内外真实大赛原图逆向调研** 及国际定联（IOF）系列竞赛与制图规范沉淀而成，旨在替代无约束 AI 默认的“外圈旅行商环路”行为，建立确定性的定线工程闭环：场地灵魂提取（Venue Soul Extraction）、有机多边形白边裁切、自然 `60°–100°` 蝴蝶交叉、零 Dog-leg 与 Z 字折返、基于原生障碍的真选路博弈（默认 `0` 块凭空捏造 `709` 禁区）、车行可达的赛事后勤体系（`702→707→701` 远端出发与大路口/房屋旁 `713` 补水站）、100 分制 `craft_score_100` 量化工艺审计、矢量特征吸附落点与逐点放大实景拼图目检。

---

## 效果展示（仓内 100% 原创开源合成测试基准）

| 森林中距离 (`1:10,000` ISOM 2017-2) | 森林长距离 (`锦标赛长距离` ISOM 2017-2) | 校园短距离 (`1:4,000` ISSprOM 2019-2) |
| :---: | :---: | :---: |
| ![森林中距离展示图](demos/showcase/forest_middle_event.png) | ![森林长距离展示图](demos/showcase/forest_long_event.png) | ![校园短距离展示图](demos/showcase/campus_sprint_event.png) |
| *双翼有机白边、`60°–100°` 蝴蝶交叉、等高线优先布点、严格 `1:1` 正方格 IOF 2024 点标表（兼容 2018 legacy）。* | *原生屏障劈出均势 A/B/C 选路、远端 `702→707→701` 起跑、路网交叉口独立 `713` 纯紫红敞口水杯。* | *`6.0 mm` `703` 点圈、`520`/`521`/`411`/`301` 零穿越合规、出点方向陷阱、白描边 `704` 编号。* |

---

## 1. 问题定义：无约束 AI 定线的六类结构性失效模式

通用大语言模型或旅行商（TSP）路径规划天然倾向于最小化欧氏总路径长度，这会系统性违背锦标赛级定向越野的认知考察与制图规范。在对未校准基准（`v1.2.2`）的四场全国赛底图复盘中，集中暴露了以下六类结构性病灶：

1. **闭合外圈与方正画幅惰性**：在未裁切的矩形底图外围沿林道做单调顺/逆时针画圈，缺乏方向重置与空间记忆干扰。
2. **路边凑数懒政（`trail_control_ratio` 高达 `31.3%–53.3%`）**：大量点标挂在道路岔口、小径弯或桥梁端角，把森林技术赛退化成看路跑（而真实 WOC/国赛样本实测仅为 `0.0%–13.3%`）。
3. **均分步长自动驾驶（`leg_length_cv < 0.25`）**：全线充斥 `220–320 m` 均匀段距与连续 `>= 3` 条直线腿（转折 `< 25°`），丧失速度与精读之间的“换挡”考察。
4. **凭空捏造 `709` 假禁区**：在普通林地或公园草坪上拍紫斜杠格子硬造选路，忽视或未能利用底图既有的 `410/411` 深绿、`520` 橄榄绿、`521` 建筑、陡坡与水体等原生障碍。
5. **未校验坐标漂移与符号错绘**：目估网格常产生 `5–25 m` 偏移；简单矢量输出易造成 `closePath` 飞线、`702` 误画成圆、`713` 错加外圈白底盘，或混淆 IOF `2.5`（石块地）与 `2.6`（石群）编码。
6. **违背真实赛事后勤与流线逻辑**：把 `702` 领图点或 `713` 补水站抛进无路深山或孤石/土坑微地形，或在赛程中段未标 `arena_pass` 时靠近终点后又甩回远处（假终点挑逗 `early_finish_tease`）。

---

## 2. 国际规范体系与制图合规基准

本 Skill 的全部几何参数、套印符号、点标说明表与工程导出协议严格对齐以下国际定联（IOF）规范与通用软件生态：

| 规范 / 工具体系 | 本仓库落实的核心条款与工程语义 |
| :--- | :--- |
| **IOF 《徒步定向竞赛规则》**<br>*(FootO Rules, 含 Appendix 2 & Appendix 6, Rules 22.9–22.10)* | 各赛种获胜时间窗口（中距离 `30–35 min`、长距离 `90–100 min`、短距离 `12–15 min`）；爬升控制（通常 `<= 4%–5%` 最短合理路线长）；`702→707→701` 远端出发防窥视与动态开图缓冲；公平性与反跟跑机制；可车行到达的补水与会场后勤布局；无诱骗 `707` 终点彩带。 |
| **IOF 《ISOM 2017-2》（第二版）** | 森林赛制标准比例尺（长距离 `1:15,000`、中距离/放大长距离 `1:10,000`）；植被可跑性×视野分级（`401`–`410`）；岩石地物严格区分（`204/205` 独立石 vs `207` 石群 vs `208/209` 石块地）；第 700 系紫红套印规格（`0.35 mm` 线宽、正片叠底/半透明压印保留底层地形）。 |
| **IOF 《ISSprOM 2019-2》（第二版）** | 短距离标准比例尺（`1:4,000`；放大 `1:3,000`）；强制 **`6.0 mm`**（实地 `24 m`）`703` 点圈（严禁误用 `5.0 mm`）；法定致罚（DQ）不可穿越屏障（`520` 橄榄绿、`521` 建筑、`515` 墙体、`518` 护栏、`411` 绿篱/不可穿植被、`301` 水体）；`704` 编号加 `0.15 mm` 白色描边；立体多层通道唯一消歧（`512.100`/`512.200`/`512.3xx`/`522`/`532`）。 |
| **IOF 《检查点说明表规范（2024，默认；2018 仅作 legacy）》** | 严格 `1:1` 正方格（标准 `6.0 × 6.0 mm`，表宽 `48.0 mm`）纯黑墨水 8 栏网格（`A`–`H`）；每 3 点加粗横线分隔；跨 8 栏居中绘制 `13.6`（`702→701`）、`14.1`（全程彩带终点）与 `14.3`（自由导航终点）；开放路径显式 `closePath=False`；精确区分 `2.4`（单石）/ `2.5`（石块地，5 实心三角）/ `2.6`（石群，2 重叠实心三角）及同点补水 `12.2`（H 栏）。 |
| **制图与数据交换生态** | **OpenOrienteering Mapper (`.omap`)** 零静默丢弃通用 XML 渲染引擎；**Purple Pen (`.ppen`)** 导出（含 `<special-object kind="out-of-bounds" \| "water">` 及 `symbols.xml`）；**IOF Data Standard XML 3.0 (`CourseData`)**；SW/NW 严格守恒双口径 JSON（`y_m + y_m_from_north == map_height_m`）及可选 O-SIM 3D 中心原点 JSON。 |

### 第 700 系紫红套印与说明表制图对照（详见 [references/05-iof-overprint-and-cd.md](references/05-iof-overprint-and-cd.md)）

| 编码 | 名称 | ISOM `1:15k` / `1:10k` / ISSprOM `1:4k` | 制图与竞赛强制规范 |
| :---: | :--- | :--- | :--- |
| **`701`** | 起点三角（Start） | 边长 `6.0` / `7.0` / `7.0 mm`（线宽 `0.35 mm`） | 等边三角形，几何中心落于起点地物，顶角严格指向 `#1`。 |
| **`702`** | 领图点（Map Issue） | `3.75 × 0.90 mm` 实心紫红短杠 | 垂直于 `707` 引导虚线起端绘制；**严禁画成圆圈**。 |
| **`703`** | 检查点圈（Control） | 直径 `5.0` / `6.0` / `6.0 mm`（线宽 `0.35 mm`） | 圆心对准精确地物特征，圆内保持透空不穿线。 |
| **`704`** | 点位编号（Number） | 字高 `4.0` / `6.0` / `4.0 mm` 正体（短距离加 `0.15 mm` 白描边） | 实际印刷 Cap Height；避让进出 `705` 连线、相邻编号及关键路口/过街通道。 |
| **`705`** | 路线连线（Course Line） | 线宽 `0.35 mm` 实线 | 严格裁切在 `701` 外缘与 `703` 外周，不得穿入圆/三角内部。 |
| **`706`** | 终点（Finish） | 双圆 `4.5/6.5`（`1:15k`）或 `5.0/7.0 mm`（`1:10k`/`1:4k`） | 同心双圆落于开阔会场广场或草坪。 |
| **`707`** | 必经引导彩带（Marked） | `0.35 mm` 虚线（`>= 4.5 mm` / 至少 2 段） | 100% 沿合法通道与大门布设，止于 `701` 三角外边沿。 |
| **`708` / `709` / `710`** | 禁区界线 / 禁入区 / 穿越点 | 边界线 / 紫斜线网格 / `( )` 双括号 | `708` = 禁区边界，`709` = 禁入区（默认 `0` 块伪造），`710` = 强制穿越点。 |
| **`712` / `713`** | 急救站 / 独立补水站 | 十字（`3.0–3.5 mm`） / 纯紫红 3D 敞口杯（`~2.7×3.5`–`3.1×4.0 mm`） | `713` 专用于非检查点独立水站，必须绘为**无外圈、无白底盘的纯紫红 3D 椭圆口敞口水杯**；设于检查点处的补水仅在点标表 H 栏标 `12.2`。 |

---

## 3. 实证调研基础（34 场国内外大赛真图逆向分析）

本 Skill 的工艺评价指标与 `validate_course.py` 阈值均经 **34 场国内外赛事分析样本**（**15 场国际大赛** + **19 场国内及港澳赛事与匿名化样本**）独立逆向校验校准，详见 [references/08-real-event-case-studies.md](references/08-real-event-case-studies.md) 与 [references/07-athlete-testing-and-terrain-craft.md](references/07-athlete-testing-and-terrain-craft.md)。**本仓库不存储、不收录也不分发任何第三方赛事地图原图**，仅引述量化技术特征比例与结构规律。

- **国际公开档案样本库（15 张）**：WOC 2021 捷克（短距 Terezín、短接力 Doksy、中距 Buková、森林接力 Martinská stěna、长距 Husa）、WOC 2023 瑞士（中距 Flims、接力 La Mutta）、WOC 2025 芬兰（长距 Kuopio Neulaniemi）、EOC 2026 立陶宛（长距 Petroškų Miškas）、JWOC 2021 土耳其（中距 Mudarlı）、World Cup 2023 捷克（短距与短接力 Česká Lípa）、71st Jukola 2019 芬兰（Kangasala）及瑞典国家队选拔赛（KO-Sprint 与 Stockholm Sprint，含 QuickRoute GPS 实测配速）。
- **国内与港澳样本库（19 场：15 张公开归档 + 4 组匿名化锦标赛样本）**：2025 成都世界运动会（高塔村中距离、世园会短距离接力）、香港定向锦标赛暨 WRE（大棠、柴湾公园）、北斗定向大赛（2020/2025 霍山、龙塘、佗城北、温贯村）、南粤古驿道 WRE（砚洲岛、黄埔古港、西樵山、海珠湿地）及 4 组 2026 国内锦标赛匿名样本（A–D）。

### 真实大赛实测指标 vs 未校准 AI 基准对照

| 赛事与样本 | 赛种与比例尺 | 规模（直线 / 爬升 / 点数） | 实测 `trail_control_ratio` | 逆向提炼的工艺签名 |
| :--- | :--- | :--- | :---: | :--- |
| **WOC 2021 Buková** *(捷克)* | 森林中距离 `1:10k` | `5.4 km / 320 m / 24 点` | **`~0.0%`** | 零路边凑数点；核心岩石坡 `#1–#13` 多向蝴蝶切入 + `#19→#20` `180 m` 会场引导。 |
| **WOC 2023 Flims** *(瑞士)* | 森林中距离 `1:10k` | `22 点` | **`~0.0%`** | `1–4` 高山碎丘零热身急刹 → `4→5` 长腿换挡 → `5–14` 卡斯特微地形 → 绕湖收官。 |
| **2025 成都世运会 高塔村** | 森林中距离 `1:10k` | `6.0 km / 180 m / 20 点` | **`5.0%` (`1/20`)** | 仅末点 `#20` 落路；`#1–#19` 全部锚定冲沟、山脊、土坎与孤立微地貌。 |
| **2012 香港大棠 WRE** | 森林中距离 `1:10k` | `3.3 km / 235 m / 15 点` | **`0.0%` (`0/15`)** | 100% 陡坡等高线与岩石地貌，零纯路点。 |
| **国内锦标赛匿名样本 D（2026）** | 森林中距离 `1:10k` | `4.1 km / 135 m / 15 点` | **`13.3%` (`2/15`)** | 西北陡峻山脊等高线精读（含蝴蝶交叉），仅中谷转场 `#8/#10` 借用路岔。 |
| **WOC 2021 Husa** *(捷克)* | 森林长距离 `1:15k` | `13.6 km / 1050 m / 29 点` | **极低** | 砂岩峡谷迷宫 + 多条 `1.0–2.5 km` 等时怪兽腿 + `240 m` 会场穿行 + 长腿末端微地形急刹。 |
| **国内锦标赛匿名样本 C（2026）** | 森林长距离 `1:10k` | `4.6 km / 120 m / 14 点` | **`0.0%` (`0/14`)** | 中央大湿地实设 `709` 劈出宏观选路，全地形点收尾。 |
| **2020/2025 北斗 龙塘** | 森林长距离 `1:15k` | `9.6 km / 31` · `8.9 km / 26` | **`3.2%–3.8%`** | 连续爬升与跨谷宏观博弈，几乎不靠路岔凑点。 |
| **国内锦标赛匿名样本 B（2026）** | 森林接力 `1:10k` | `4.8 km / 90 m / 15 点` | **`6.7%` (`1/15`)** | 林区 `1–12` 零纯路点，小镇街道仅保留给末段高观赛性观众冲刺。 |
| *未校准 `v1.2.2` AI 基准* | *2026 匿名样本 A–D 复盘* | *`4.9–8.3 km`* | *`31.3%–53.3%`* | *城镇/小路四连点、外围擦边、绕空建筑内院（经 `v2.0.0–v2.2.1` 评分门禁彻底修复）。* |

### 五项实证沉淀的锦标赛定线准则
1. **场地灵魂提取（Venue Soul Extraction）**：布点前先诊断五区地形，将 `60%–75%` 的技术难点与蝴蝶交叉压入全图等高线/岩石/院落最密集的灵魂舞台，拒绝沿路网撒点。
2. **抑制路边懒政（Trail-Laziness Suppression）**：中距离目标 `trail_control_ratio <= 20%`、长距离 `<= 25%`（`> 35%` 告警），严禁 `>= 3` 个纯路点连续串联。
3. **速度与精度换挡（Speed-vs-Precision Gear-Shift）**：高密度微操段与 `450–1,500 m` 宏观长腿咬合交替（`leg_length_cv >= 0.35–0.50`），宏观腿末端必须立即接微地形点急刹抓 Overshoot。
4. **原生屏障均势选路（Route-Choice Equity `< 10%–15%`）**：依托底图既有的 `410/411` 深绿、陡坡、水体与 `520/521` 建筑，天然劈出 A/B/C 等时选路（直穿翻脊 vs 绕路提速 vs 半程横切），默认 `0` 块伪造 `709`。
5. **短距出点陷阱与接力早期拆群**：短距离将点标锚定于院落内角、绿篱端头与台阶端（使进点直行惯性被阻挡，逼出 `90°–150°` 反向绕背）并呈 `50–110 m` ↔ `220–450 m` 锯齿配速；接力赛在第 `1–3` 点启动 `Farsta` / `Phi` 分叉。

---

## 4. 四赛种核心指标矩阵

专项手册：[森林中距离](references/02-isom-forest-middle.md) · [森林长距离](references/03-isom-forest-long.md) · [城市/校园短距离](references/04-issprom-sprint.md) · [场地灵魂与接力工艺](references/07-athlete-testing-and-terrain-craft.md)。

| 赛种 | 规范与比例尺 | `703` 点圈直径 | IOF 获胜时间 | 典型直线距离 / 点位数 | `trail_control_ratio` 目标 / 告警 | `leg_length_cv` 与拓扑约束 |
| :--- | :--- | :---: | :---: | :--- | :---: | :--- |
| **森林中距离 (Middle)** | ISOM `1:10,000` | `6.0 mm` (`60 m`) | `30–35 min` | `4.2–5.5 km` / **`17–22`**（均腿 `200–280 m`，`< 3` 条 `> 500 m`） | **`<= 20%`** / `> 35%` WARN | `>= 0.35`；`150–350 m` 局部 `2–4` 处 `60°–100°` 蝴蝶交叉；爬升 `<= 4%`；零热身开局 + 微地形收官。 |
| **森林长距离 (Long)** | ISOM `1:15,000` (`1:10,000`) | `5.0 mm` (`6.0 mm`) | `90–100 min` | `9.0–15.0 km` (`1:10k` `8–11 km`) / `18–26` | **`<= 25%`** / `> 35%` WARN | `>= 0.50`；`2–4` 条怪兽腿（`1.0–2.5 km`）；长腿后微地形急刹；`2+` 车行可达 `713`/`12.2` 水站。 |
| **城市/校园短距离 (Sprint)** | ISSprOM `1:4,000` (`1:3,000`) | **`6.0 mm`** (`24 m`) | `12–15 min` | `2.5–3.5 km`（实跑 `1.30–1.45×`） / `16–24` | 校验 `sprint_tech_ratio`（`>= 2` 段 `<= 110 m` + `>= 1` 段 `>= 200 m`） | `>= 0.40`；密集街区 `0–1` 交叉（开阔校园 `0–2`）；严禁 `520`/`521`/`515`/`518`/`411`/`301` 违规；出点方向陷阱。 |
| **森林/短距接力 (Relay)** | ISOM `1:10k` / ISSprOM `1:4k` | `6.0 mm` | `30–40` / `12–15 min`/棒 | 依基础赛种 + 分叉树 | 沿用基础赛种阈值 | 第 `1–3` 点早期 `Farsta`（森林）/ `Phi` 或 `Diamond`（短距）拆群；共点分支差 `<= 15–30 m`；`S`/`F` 共用会场枢纽。 |

---

## 5. 工程架构与两阶段人机协作流水线

### 三通道通用底图解析（`scripts/parse_map.py`）
- **OpenOrienteering Mapper (`.omap`)**：**零静默丢弃**通用 XML 渲染引擎（`--strict-omap` + 自动输出 `symbol_coverage.md`）。支持多画幅自选（`--omap-part`）、CMYK 图层 Z 序、三次贝塞尔采样、建筑镂空环（`even-odd`）、严格按 `flags & 2` 控制闭合、真实 XML `dash_length`/`break_length` 虚线周期、通用 `start`/`end`/`mid`/`dash_symbol` 切向挂载（含 `mid_symbols_per_spot`、`rotatable`）、`pattern type="2"` 二维点阵填充、`text_symbol` 中英文标签、外部矢量底图混用（`--base-pdf`），以及语义障碍/特征提取（`521`, `520`, `411`, `301`, `512`, `522`, `532`, `515`, `518`, `513`, `519`, `417`）。
- **矢量 PDF (`.pdf`)**：自动比例尺与米制坐标映射，并按颜色语义提取水体、建筑、橄榄绿、密林、陡崖与石块。
- **栅格图片 (`.png` / `.jpg`)**：生成带米制坐标网格的读图底图（`base_grid.png`）及空间障碍像素簇聚类（`raster_obstacles`）。

### 默认两阶段门禁工作流（支持「全自动」直出）
- **Stage 1（场地灵魂提取与考题剧本拍板）**：解析底图并目视检查 `base_grid.png`，输出五区地形诊断、有机白边裁切轮廓、原生屏障识别（默认 `0` 新增 `709`）、真实后勤点位（`702`/`713`/`F`）及考题章节剧本，待总定线员确认。
- **Stage 2（矢量吸附 → 自动审计 → 强制放大拼图目检 → 四件套交付）**：吸附 `features.json` 真实矢量特征，通过 `validate_course.py` 硬红线与 `craft_metrics` 审计，切出每点与每处独立 `713` 水站的 `55×55 m`（短距）/ `130×130 m`（森林）实景核验拼图逐格排查漂移，最终导出全套交付物。

### 完整四件套工程交付（`scripts/render_course.py`, `scripts/export_formats.py`）
1. **竞赛与核验出图**：白边纯净竞赛图（`pure_course_map.{pdf,png}`）、含严格 `1:1` IOF 2024 八栏表（兼容 2018 legacy）与动态 `713` 图例的赛事成图（`event_sheet.{pdf,png}`）、独立 300 DPI 点标说明表（`control_descriptions.{pdf,png}`）与逐点实景放大核验拼图（`verify_contact_sheet.png`）。
2. **离线交互审图器（`course_reviewer.html`）**：支持白边开关、多 `709` 禁区开关、独立 `713` 水站图层（`refreshment_points`）、A/B/C 多选路对比及实时 SW/NW 双口径坐标 HUD。
3. **双口径与 3D 模拟器 JSON（`course_export.json`、可选 `course_osim.json`）**：对检查点、白边顶点、选路折线与独立水站强制保证 `y_m + y_m_from_north == map_height_m`，可选 `--osim-area` 导出 O-SIM 中心原点 JSON。
4. **定向工业标准导出**：**Purple Pen（`.ppen`）**（自动映射 `<special-object kind="out-of-bounds">` 与 `<special-object kind="water">`）及 **IOF XML 3.0（`CourseData`）**。

---

## 6. 自动化治理门禁：硬红线与 `craft_score_100` 百分配分体系

`scripts/validate_course.py` 同时执行不可妥协的几何/IOF 硬红线拦截与透明 100 分制工艺审计，全规则由 `evals/run_evals.py` 自动化回归覆盖。

### 一票否决硬红线（命中即失败，并将 `craft_score_100` 上限锁定为 `<= 45.0`）
- **几何与折返**：相邻两腿内角 `< 35°` 判 Dog-leg FAIL；连续两腿异向 `< 55°` Z 字折返 FAIL；非邻接连线穿切他点点圈（`< 0.55 × r_circle`）FAIL；零交叉外圈倾向、`< 45°` 浅角交叉、`< 50°` 尖锐发卡、`< 60°` 溜溜球回折与 `< 1.0 × r_circle` 擦圈输出告警。
- **白边、禁区与障碍碰撞**：检查点、独立 `713` 水站或选路折线顶点越出 `white_mask_polygon_nw` 或落入 `709` 禁区；落点深入 `521`、`520`、`411`、`301`、`existing_oob_709`（`> 1.5 m`）或密集栅格障碍簇；`707` 引导彩带未走合法 `519` 通道穿障。
- **坐标守恒、文本与导出完备性**：`|y_m + y_m_from_north - map_height_m| > 0.05 m`；残留 `TODO`/`TBD`/`placeholder`/`待核对` 占位词；`.ppen`（含 `kind="water"`/`out-of-bounds`）、IOF XML 3.0、`course_reviewer.html`（`node --check` 语法检查）及 `--osim` 坐标残差检验不通过。

### 100 分制 `craft_score_100` 五维明细（`validate_course.py`）

| 维度字段 | 满分 | 量化评分准则 |
| :--- | :---: | :--- |
| `terrain_and_feature_purity_25` | **25** | 森林赛种按 `trail_control_ratio` 计分（`<= 0.15` 满分，`0.15–0.35` 线性降至 `18.0`，`> 0.35` 陡降；离散地形占比 `< 0.45` 扣 `4.0`）；短距按 `sprint_tech_ratio`（基准 `0.75`）评分。 |
| `rhythm_and_speed_change_20` | **20** | 分段长度变异系数 `leg_length_cv >= 0.45` 最高 `10.0` 分 + 短密技术腿（`<= 180/250/110 m`）`5.0` 分 + 宏观长腿（`>= 450/700/200 m`）`5.0` 分；中距离低密度（`< 17` 点或 `>= 3` 条 `> 500 m` 腿）扣 `4.0` 分。 |
| `geometry_and_anti_following_20` | **20** | 对 `< 50°` 尖角发卡（每处 `-2`，上限 `-6`）、`>= 3` 连续直线铁路腿（`-5`）、非短距零交叉（`-6`）、缺乏 `55°–115°` 蝴蝶交叉（`-2`）、短距交叉过多（`>= 3` 扣 `-4`）、黄金转向比 `< 0.55`（`-3`）及 `early_finish_tease` / `macro_shuttle_swings`（每次 `-5`，上限 `-8`）扣分。 |
| `route_choice_equity_20` | **20** | 统计 `max/min` 折线比 `<= 1.35` 的真均势选路腿（长距 `>= 2` 处满分，中/短距 `>= 1` 处满分）；若存在 `ratio > 1.45` 的伪选路扣 `5.0` 分。 |
| `cartographic_and_safety_15` | **15** | 有机白边（`+5` vs `+1`）、清晰无误点标（`+3`）、图廓安全留白（`+4`，每处边缘告警 `-2`）、同类地物朝向反模板化多样性（`+3`），并对无路微地形 `inaccessible_refreshment_count` 每处扣 `2.0` 分。 |

**工艺分级阈值**：`master`（`>= 85.0`）· `championship`（`75.0–84.9`）· `passing`（`60.0–74.9`）· `needs_work`（`< 60.0` 或存在任一硬失败）。

### 自动化回归测试套件（`evals/run_evals.py`）
运行 `python evals/run_evals.py` 即可完整校验：
- **4 类解析管线**：`.pdf`、`.omap --strict-omap`（`silent_drops == 0` + `symbol_coverage.md`）、`.png` 栅格障碍聚类、以及 `--base-pdf` 混合渲染模式。
- **5 条端到端（E2E）流水线**：森林中距离、森林长距离（含 `--osim-area` 与 `.ppen` `<special-object kind="water">`）、校园短距离（`.omap` / `.png` / 混合 `.omap`），全部退出码 `0`。
- **9 类负向红线陷阱 + 3 组工艺/后勤非破坏性告警**：建筑碰撞、`< 35°` Dog-leg、异向 Z 字折返、非邻接连线穿圈、双口径坐标失衡、检查点出白边、水站出白边、`707` 穿墙、未收口 `TODO` 描述，以及 `craft_metrics`、`early_finish_tease`/`macro_shuttle_swing` 与无路微地形水站（`Inaccessible water station`）告警。

---

## 7. 仓库结构、安装与命令行速查

```text
orienteering-course-setter/
├── SKILL.md                    # 核心工作流、赛种矩阵与十条硬红线
├── CHANGELOG.md                # 版本发布日志 (v1.0.0 – v2.2.1)
├── THIRD_PARTY_NOTICES.md      # AGPLv3 运行时依赖告知、商标与知识产权免责声明
├── LICENSE                     # MIT License
├── references/
│   ├── 01-anti-ai-redlines.md
│   ├── 02-isom-forest-middle.md
│   ├── 03-isom-forest-long.md
│   ├── 04-issprom-sprint.md
│   ├── 05-iof-overprint-and-cd.md
│   ├── 06-export-schemas.md
│   ├── 07-athlete-testing-and-terrain-craft.md
│   ├── 08-real-event-case-studies.md
│   ├── 09-iof-2024-control-descriptions-dictionary.md  # A-H 字典、页码索引、硬规则
│   ├── 10-iof-2024-feature-recipes.md  # 地图符号反查与设计器缺口说明
│   ├── 11-iof-2024-visual-atlas.md     # 洁净室图形/点标索引（不含 PDF 摘录）
│   ├── 12-iof-2018-to-2024-migration.md
│   ├── 13-iof-official-source-register.md  # IOF 官方来源、版本状态、不写会话直链
│   └── 14-overprint-geometry-audit.md      # 双层紫、709 线宽/线型审计
│   ├── iof-2024-cd-symbols.json # 机器可读 2024 字典，含 2018 旧码别名
│   └── diagrams/               # 原创战术矢量示意图 (SVG)
├── scripts/
│   ├── parse_map.py            # .omap / .pdf / .png|.jpg 解析与严格 XML 渲染器
│   ├── validate_course.py      # 反 AI 硬红线与 craft_score_100 校验器
│   ├── render_course.py        # 纯净图、IOF 2024/2018 legacy 赛事成图与核验拼图渲染器
│   ├── export_formats.py       # 双口径 / O-SIM JSON、.ppen、IOF XML 3.0 与交互网页导出
│   ├── iof_symbols.py          # MIT 原创 legacy 几何点标符号库
│   ├── generate_demo_maps.py   # 仓内原创合成森林与校园示范底图生成器
│   ├── iof_cd_2024.py          # 字典加载、旧码归一化与栏位校验
│   └── lookup_iof_symbol.py    # CLI 字典查询：编码、别名、名称或地图符号
├── demos/                      # 合成底图、示范路线与 README 展示成图
└── evals/                      # 端到端与负向红线回归测试 (run_evals.py)
```

### 安装与环境依赖
```bash
git clone https://github.com/cjh-blip/orienteering-course-setter.git ~/.agents/skills/orienteering-course-setter
pip install pymupdf pillow
```
*(依赖 Python 3.10+、PyMuPDF 与 Pillow；可选安装 Node.js 用于自动检验生成的 `course_reviewer.html` 脚本语法。)*

### 快速验证与手动运行管线
```bash
# 运行全部 E2E 与负向回归测试
python evals/run_evals.py

# 像查字典一样查询 IOF 2024 点标说明
python scripts/lookup_iof_symbol.py --q cliff
python scripts/lookup_iof_symbol.py --q 417
python scripts/lookup_iof_symbol.py --code 11.15 --standard 2018

# 或处理自定义底图（.omap / .pdf / .png）
python scripts/parse_map.py --input path/to/map.omap --out-dir ./work --strict-omap
python scripts/render_course.py --course my_course.json --base-pdf ./work/base_clean.pdf --out-dir ./out
python scripts/export_formats.py --course my_course.json --base-png ./work/base_clean.png --features ./work/features.json --out-dir ./out
python scripts/validate_course.py --course ./out/course_export.json --features ./work/features.json --ppen ./out/course.ppen --iof3 ./out/course_iof3.xml --html ./out/course_reviewer.html
```

---

## 8. 权威规范与参考文献

1. **国际定向运动联合会（IOF）**, *Competition Rules for Foot Orienteering Events*（含 Appendix 2: *Control Descriptions*、Appendix 6: *Competition Formats* 及 Rule 22.9–22.10 出发规范）。
2. **国际定向运动联合会（IOF）**, *ISOM 2017-2: International Specification for Orienteering Maps*（第 2 版）。
3. **国际定向运动联合会（IOF）**, *ISSprOM 2019-2: International Specification for Sprint Orienteering Maps*（第 2 版）。
4. **国际定向运动联合会（IOF）**, *International Specification for Control Descriptions*（2024 版；2018 仅作 legacy 映射保留）。
5. **国际定向运动联合会（IOF）**, *IOF Data Standard 3.0 (`CourseData` XML Schema)*。
6. **OpenOrienteering Mapper (OOM)**, `.omap` XML 地图格式及官方 `ISOM 2017-2` / `ISSprOM 2019-2` / `Course_Design` 符号集。
7. **Purple Pen (`.ppen`)**, 赛事定线工程格式与 `symbols.xml` IOF 2018 图形点标定义。
8. **World of O**, *Course of the Year* 与 *Route to Christmas* 国际大赛路线精读档案（WOC 2021–2025、EOC 2026、JWOC 2021、World Cup 2023）。
9. **各国及地区定协规范**：British Orienteering（*Course Planning Guidelines*）、Orienteering Australia（ONSW / OACT）、Orienteering New Zealand（ONZ）及中国定向运动协会竞赛规则。

---

## 9. 知识产权、商标与第三方依赖声明

完整法律与开源许可条款见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

- **洁净室 MIT 原始仓**：本仓库全部源码、合成示范底图（`demos/`）、战术 SVG 图解（`references/diagrams/`）及内置解析几何矢量符号（`scripts/iof_symbols.py`、`scripts/render_course.py` 中的 `draw_713_refreshment`）均为独立洁净室实现，基于 **MIT License**（[LICENSE](LICENSE)）开源。仓库内**不打包、不分发任何第三方真实赛事地图、IOF PDF 截图/插图或 GPLv3 OOM / Purple Pen 符号集文件**。
- **未打包的 AGPLv3 运行时依赖（PyMuPDF）**：PDF 解析与出图依赖由用户独立安装的 `pymupdf`（`fitz`，基于 MuPDF），其上游采用 **GNU AGPLv3**（或 Artifex Software 商业许可）授权。如基于本工具开展网络服务分发（SaaS）或二次发行，请务必自行核验并遵守 GNU AGPLv3 条款或获取商业授权。
- **商标与非关联免责**：本项目为独立开源研究与工程工具，与国际定向运动联合会（`IOF`、`ISOM`、`ISSprOM`、`WOC`、`JWOC`、`EOC`）、OpenOrienteering、Purple Pen、World of O、Jukola、IWGA（`The World Games`）、O-SIM 及文中引述的各国定协或赛事主办方**不存在任何官方隶属、赞助、背书或认证关系**。
- **用户底图版权自负**：用户在本地或 CLI 运行时自行传入的 `.omap`、`.pdf`、`.png`/`.jpg` 底图或 `--symbols-xml` 文件均受原权利方版权及对应开源协议保护，用户须确保自身具备合法地图使用授权。

---

## 开源协议

基于 **MIT License** 开源（见 [LICENSE](LICENSE)）。仓库内所有示范合成底图、战术 SVG 示意图与内置解析几何矢量符号均为 100% 原创。
