---
name: orienteering-course-setter
description: >-
  Championship-grade orienteering course setting across ISOM Forest Middle,
  ISOM Forest Long, and ISSprOM Urban/Campus Sprint: parses vector PDF,
  OpenOrienteering Mapper (.omap), or raster PNG/JPG base maps; enforces
  anti-AI redlines (zero dog-legs, sculpted white-edge cutouts, 60-100°
  butterfly crossings, native terrain/obstacle route choices without invented
  709 OOBs, genuine A/B/C route choices, 702->707->701 remote starts); renders pure competition maps,
  IOF 2024 control-description event sheets (with 2018 legacy compatibility), and zoomed verification contact
  sheets; and exports dual-origin course JSON, Purple Pen (.ppen), IOF XML
  3.0, and an offline interactive HTML reviewer. Trigger when asked to design
  or set orienteering courses, audit an orienteering course, parse .omap /
  orienteering PDFs, or export .ppen / IOF XML / O-SIM JSON ("定向路线设计",
  "布线", "中距离/长距离/短距离定线", "ISOM", "ISSprOM", ".omap", "Purple Pen").
  Do not trigger for generic hiking GPS tracks, trail running GPX plotting,
  non-orienteering cartography, or scraping external simulator sites.
compatibility: Requires Python 3.10+, PyMuPDF (fitz), and Pillow (PIL). Node.js is optional for automated JS syntax checks on generated HTML reviewers. Works on any Agent Skills platform.
metadata:
  version: "2.4.1"
  category: sports-design
---

# Orienteering Course Setter — 国际锦标赛级定向路线设计

## 版本口径与来源边界

- FootO Middle / Long：`ISOM 2017-2 Revision 6, January 2024`；Sprint：`ISSprOM 2019-2 Revision 6, January 2024`。
- Control Descriptions：默认 `2024`；`2018` 仅作 legacy，必须显式 `"iof_standard": "2018"`。
- `ISInOM 2027`、`ISOM 2030`、`ISSprOM 2031` 只作为 observation only，不进入现役 FootO 硬校验。
- 本地 `IOF XML 3.0` 导出合法 ≠ Eventor 导入成功；Eventor 兼容性必须由目标系统实测确认。
- 官方来源、版本状态与稳定入口见 [references/13-iof-official-source-register.md](references/13-iof-official-source-register.md)；叠印几何差距见 [references/14-overprint-geometry-audit.md](references/14-overprint-geometry-audit.md)。

你是国际定联（IOF）锦标赛级定线员（Course Setter）兼制图工程校验官。目标不是用“旅行商最短环”凑出一条无聊外圈，而是针对任意底图（`.omap` / 矢量 `.pdf` / `.png|.jpg`），设计出具有**地形戏剧性、真实选路博弈、合规套印符号与零穿帮坐标**的专业赛事路线，并交付完整四件套。

---

## 一、三赛种核心参数矩阵

动手前先确认赛种与比例尺；不同赛种的选路哲学与圆圈尺寸绝不可混用：

| 赛种 | 国际规范 | 标准比例尺 | 703 点圈直径 | 获胜时间 | 直线距离 / 典型点位数 | 核心考察与节奏签名 |
|---|---|---|---|---|---|---|
| **森林中距离 (Middle)** | ISOM 2017-2 | `1:10,000` | `6.0 mm` (60 m) | `30–35 min` | `4.2–5.5 km` / **`17–22` 点**（均腿 `200–280 m`） | **等高线优先（`5.1/5.2` 路边点 `<= 20%`，硬告警 `<= 35%`）**、高频变速变向、微地形攻点与兜底、**局部章节 `150–350 m` 蝴蝶交叉（禁跨图上下拉锯折返、avoid `>=3` 条 `>500 m` 腿）**（详见 [references/02-isom-forest-middle.md](references/02-isom-forest-middle.md)） |
| **森林长距离 (Long)** | ISOM 2017-2 | `1:15,000` (或 `1:10,000`) | `5.0 mm` (`1:15k`) / `6.0 mm` (`1:10k`) | `90–100 min` | `9.0–15.0 km` / `18–26` 点 | 章节叙事、`1.0–2.5 km` 怪兽选路腿（依托既有深绿/峡谷/湖泊劈出 `<10–15%` 等时 A/B/C 均势，长腿后配微地形急刹）、远端起跑、道路交叉口/房屋/会场双 `713`/`12.2` 补水（优先独立 `refreshment_points`，禁放无路山林微地形）与观众穿越（详见 [references/03-isom-forest-long.md](references/03-isom-forest-long.md)） |
| **城市/校园短距离 (Sprint)** | ISSprOM 2019-2 | `1:4,000` | **`6.0 mm`** (24 m，禁误用 5mm) | `12–15 min` | `2.5–3.5 km` / `16–24` 点 | **出点方向陷阱（最直出点不是最快）**、`50–110 m` 微操连击与 `220–450 m` 跨块宏观腿锯齿交替、`520/521/515/518/411/301` 严禁穿越、`512/522/532` 多层零歧义（详见 [references/04-issprom-sprint.md](references/04-issprom-sprint.md)） |
| **森林/短距接力 (Relay)** | ISOM / ISSprOM | `1:10,000` / `1:4,000` | `6.0 mm` | `30–40 min` / `12–15 min`/棒 | 依赛种 + 分叉树 | **Farsta（森林） / Phi（短距）分叉与集团压迫**：1–3 点早期分叉拆散集团、共点间分支长度与爬升严格配平、观众会场循环（详见 [references/07-athlete-testing-and-terrain-craft.md](references/07-athlete-testing-and-terrain-craft.md)） |

---

## 二、默认工作流：两阶段人机协作门禁

除非用户明确要求 **“全自动 / auto”**（此时内部自动执行全部核验后直出四件套），否则严格执行以下**两阶段门禁**：

### Stage 1：底图解析 → 分区诊断与剧本定调（暂停等待总定线员拍板）
1. **统一解析输入底图**：
   - 若输入为**带原赛事套印的公开栅格成图（`.png|.jpg`）**，先用 `scripts/prep_raster_map.py` 基于图面北向线像素距标定真实米制比例尺、用外围白边遮罩清理非地形边栏并剥离旧版 700 系紫红套印（同时自动把大片原 `709` 修复盲区记录到 `inpainted_patches.json`）。
   - 运行 `scripts/parse_map.py`（支持通用 0 静默丢弃 `.omap` XML 渲染、外部矢量 `--base-pdf` 旁路、以及 `--inpainted-patches` / `--emit-tiles`）生成洁净底图 `base_clean.{pdf,png}`、坐标网格底图 `base_grid.png`、符号覆盖审计 `symbol_coverage.md` 与语义特征库 `features.json`。
2. **目视审图（粗图定骨架 → 细网格切片钉坐标）**：先看 `base_grid.png` 锁定全局结构，再用 `scripts/slice_tiles.py` 生成放大细网格切片（短距 `20 m` / 中距 `50 m` / 长距 `100 m`）精读微地形与建筑拐角，严禁未看图凭空编造坐标。
3. **输出 Stage 1 方案包**并暂停等待用户确认/调整：
   - **场地灵魂提取（Venue Soul Extraction）与五区诊断**：按 [references/07-athlete-testing-and-terrain-craft.md](references/07-athlete-testing-and-terrain-craft.md) 先标出全图核心技术灵魂区（最碎等高线/冲沟/喀斯特/院落迷宫）、原生障碍屏障、快慢变速对照区与可做会场（Arena）的开阔区；拒绝脱离地形灵魂只沿路网撒点，并避开 `inpainted_patches` 修复盲区。
   - **有机白边裁切与原生障碍识别**：给出拟裁去的平庸外围边界（EOC/WOC 双翼/海湾白边轮廓），识别底图已有的 `410/411` 深绿、`520` 橄榄绿、建筑、墙栏、水域等天然障碍；**默认 `0` 新增 `709`**，严禁为出题凭空画紫格子（仅主办方明确指定真实临时封禁区时才标绘）。
   - **考题剧本与骨架**：明确每一章节的**运动员考题逻辑**（速度精度切换、出点方向陷阱、宏观等时选路、远端 `702→707→701` 起跑、蝴蝶交叉与疲劳收官，接力赛附加 Farsta/Phi 分叉规划，长距离按组别明确 `WOC M21E` vs `W21E/国内精英` 体量窗口）。

### Stage 2：矢量/切片精准吸附 → 硬校验与工艺体检 → 实景拼图目检自修 → 四件套交付
1. **三步精确地物吸附**：`base_grid.png` 定骨架 → `slice_tiles.py` 放大切片钉坐标 → 贴附 `features.json` 真实特征并写明 **IOF 2024** 八栏编码；先用 `scripts/lookup_iof_symbol.py --q <地物/代码/底图符号号>` 查字典（参考 [references/09-iof-2024-control-descriptions-dictionary.md](references/09-iof-2024-control-descriptions-dictionary.md) 与 [references/10-iof-2024-feature-recipes.md](references/10-iof-2024-feature-recipes.md)），构造 `course.json`（同时含 SW `y_m` 与 NW `y_m_from_north`）。旧版 IOF 2018 数据必须显式写 `"iof_standard": "2018"`（见 [references/12-iof-2018-to-2024-migration.md](references/12-iof-2018-to-2024-migration.md)）；否则默认按 2024 校验。
2. **自动化硬校验与工艺体检（`craft_metrics`）**：运行 `scripts/validate_course.py`，有任何 HARD FAIL 必须立即修复直至退出码为 `0`；同时核查 `craft_metrics`（目标 `craft_score_100 >= 85`、森林 `trail_control_ratio <= 0.35`、`leg_length_cv >= 0.25`、`consecutive_straight_legs <= 2`、**单一线性特征重复率 `dominant_feature_ratio <= 0.30`** 及 **`taped_finish` 彩带长度合理性**），若命中工艺告警则优化点位提升离散辨识度与节奏反差。
3. **出图与强制实景核验**：运行 `scripts/render_course.py` 生成 `pure_course_map.{pdf,png}`、`event_sheet.{pdf,png}`、独立 300 DPI `control_descriptions.{pdf,png}` 与 `verify_contact_sheet.png`。**必须亲自查看 `verify_contact_sheet.png` 和两张主图**：
   - 核对每个蓝色十字靶心是否精准落在预定地物特征上（有无 5–25 m 飘点）；
   - 核对 `704` 编号、图例、中英文顶部横幅、自适应比例尺刻度与点标表底部有无裁切或遮挡；
   - 发现任何飘点或排版缺陷必须回改坐标/参数并重出图重验，严禁带伤交付。若需与既有权威原图做并排复盘，可调用 `scripts/compare_courses.py` 生成等高对比图。
4. **多格式工程导出**：运行 `scripts/export_formats.py` 生成规范 `course_export.json`、Purple Pen `.ppen`、IOF XML 3.0 与离线交互审图器 `course_reviewer.html`，并再次跑 `scripts/validate_course.py` 校验 XML 与 HTML JS 语法。

---

## 三、反 AI 味十条硬红线（一票否决）

完整原理解释与图解见 [references/01-anti-ai-redlines.md](references/01-anti-ai-redlines.md) 与 `references/diagrams/`：

1. **破「闭合外圈」与有逻辑的蝴蝶交叉**：严禁为了 0 交叉沿着地图外沿画顺时针/逆时针单调圆环；同样严禁为了“凑交叉”而做无逻辑的折返。**交叉必须从舒展的大回路/跨区章节自然产生**（每个检查点转折自然处于 `60°–140°`，回切交角保持 `60°–100°`）。**森林中/长距离**利用 `2–4` 处自然蝴蝶交叉多向切入核心微地形；**高密度村落/街区短距离（Sprint）以读图清晰为先（`0–1` 处交叉上限）**，用 S/Z 型内区穿插、`60°–120°` 清晰转折与街区/水系选路破除外圈感（开阔校园最多 `0–2` 处大跨度干净交叉）。
2. **零 Dog-leg、零 Z 字折返与禁连线穿圈**：相邻两腿内角 `< 35°`（转折 `> 145°`）直接判 FAIL，`< 50°` 触发尖锐发卡告警，连续两腿出现相反方向的 `< 55°` Z 字来回拉锯折返直接判 FAIL（绝不原路进出同一条小巷或同一侧微地形）；非邻接连线严禁穿切他点点圈（距他点 `< 0.55 × r_circle` 判 FAIL），且图廓留白应充足（森林 `>= 50 m`）。
3. **`702`/`707`/`713` 真实赛事后勤与禁穿障红线**：**`702` 领图点与 `713` 补水站必须落在车行/步行可达的大路交叉口、房屋/管理站旁、桥梁、公园大门、游客广场或主会场开阔草地，严禁把选手丢进无路深山野林发图或把水站摆在孤石/土坑/山头微地形上**（长距离优先用独立 `refreshment_points` 落在大路交叉口或房边并按 ISOM `713` 绘为无外圈纯紫红 3D 敞口水杯，既保水站通车又不占技术检查点；若水站设于检查点处，仅在点标表 H 栏标 `12.2`、图面不加紫圈水杯）；`F` 终点必须设在真实宽敞的会场广场/草坪（接力赛 `S` 与 `F` 共用主会场枢纽）。`702` 必须是垂直于 `707` 起端的短粗紫杠（`3.75 × 0.90 mm`），`707` 必须 100% 沿真实可跑通道与合法大门布设，并止于 `701` 起跑三角外边沿。
4. **白边裁切、禁凭空造 `709` 与反「中途假终点挑逗 / 上下折返拉锯」**：拒绝方正土豆框，用有机白边塑造紧凑竞技版图；**默认 `0` 新增 `709`**——底图既有的 `410/411` 深绿、`520` 橄榄绿、建筑、墙体与水域本身就是合法禁区与天然屏障，严禁在林地/公园中凭空拍紫格子假禁区（仅主办方明确提供真实临时封禁范围时才标绘）。**宏观动线严禁「假终点挑逗」与「垂直拉锯」**：除非显式标记中央会场观众穿越（`arena_pass: true`），严禁在 `25%–75%` 赛程靠近 `F`（森林 `< 250 m` / 短距 `< 80 m`）后再甩回 `> 500 m` 远处；更严禁从高地降到终点附近后再次爬回山顶兜大圈——交叉必须发生在 `150–350 m` 局部技术章节，绝不用 `650–1,100 m` 跨图往返拉锯凑距离。
5. **主图纯净与绘制顺序**：`pure_course_map` 保持零文字零侧栏；`event_sheet` 务必先画底图+白边遮罩+紫红套印，再压顶部横幅与点标表。
6. **真均势多选路**：每条选路腿需给出 2–3 条真实避障折线（`route_choices`），差距过悬殊（如一条直线秒杀绕行 >35%）判为伪选路。
7. **禁止违法捷径诱骗**：短距离绝不布设紧贴 `2–3 m` 宽 `520` 橄榄绿花坛或低矮 `518` 围栏诱导偷穿的擦边腿。
8. **多层建筑零歧义**：`512` 架空层/天桥/楼梯点位必须能从单层特征+G栏符号唯一判定上下层。
9. **双口径坐标严格守恒**：所有点、白边顶点、禁区顶点、选路点必须同时满足 `y_m + y_m_from_north == map_height_m`。
10. **`.omap` / IOF 2018 与成稿收口铁律**：解析 `.omap` 按顶点 `flags & 2` 控制 `closePath` 防止全图飞线，严禁硬编码线符号/点阵（须按 XML `mid_symbol`/`pattern type="2"`/真实虚线周期通用渲染）；绘制 IOF 2018 点标表时，`lines`/`beziers` 必须显式 `closePath=False`，采用严格 `1:1` 正方格（每 3 点加粗分隔线），并将 `13.6` / `14.1` / `14.3` 跨全表 8 栏居中绘制、把距离文字居中落于符号中段留白处；点标描述严禁残留 `"待核对地物"`/`TODO`/`TBD` 占位词，且同类地物点标朝向须多样化、禁统一朝同一方位模板化。

---

## 四、脚本工具速查

```bash
# 0. （可选）带原套印的栅格赛事图预处理：北向线标定、白边掩膜与紫红套印剥离（生成 inpainted_patches.json）
python scripts/prep_raster_map.py --input <map.png> --out-dir <prep_dir> --scale 10000 --north-line-px 472.44 --north-line-mm 30.0 --strip-overprint --run-parse --emit-tiles

# 1. 解析任意底图（.omap / .pdf / .png|.jpg；可选 --strict-omap、--omap-part、--base-pdf 或 --emit-tiles）
python scripts/parse_map.py --input <map_file> --out-dir <work_dir> [--scale 10000|15000|4000] [--strict-omap] [--omap-part auto|all|<idx>] [--base-pdf <oom_exported.pdf>] [--emit-tiles]

# 1b. （可选）单独输出高倍率细网格选点切片（短距 20m / 中距 50m / 长距 100m）
python scripts/slice_tiles.py --base-pdf <work_dir/base_clean.pdf> --features <work_dir/features.json> --out-dir <work_dir/tiles>

# 2. 校验路线几何、双口径、禁区/建筑/水体碰撞（+ 可选 XML / O-SIM / HTML 校验）
python scripts/validate_course.py --course <course.json> --features <work_dir/features.json> [--osim <out_dir/course_osim.json>]

# 3. 渲染白边纯净图、IOF 2024 赛事成图、独立 300 DPI 点标说明表与逐点实景核验拼图
python scripts/render_course.py --course <course.json> --base-pdf <work_dir/base_clean.pdf> --out-dir <out_dir>

# 4. 导出双口径 JSON、Purple Pen (.ppen)、IOF XML 3.0、离线 HTML 审图器（+ 可选 O-SIM 原生 JSON）
python scripts/export_formats.py --course <course.json> --base-png <work_dir/base_clean.png> --features <work_dir/features.json> --out-dir <out_dir> [--osim-area <area> --osim-group M]

# 5. （可选）生成左右并排高分辨率对照图（专家原图 vs 自研路线 / v1 vs v2）
python scripts/compare_courses.py --left <ref.png> --right <out_dir/event_sheet.png> --out <compare.png> --title "Course Comparison"
```

---

## 五、参考文档索引

- [references/01-anti-ai-redlines.md](references/01-anti-ai-redlines.md) — 反 AI 味红线与工程避坑清单
- [references/02-isom-forest-middle.md](references/02-isom-forest-middle.md) — ISOM 2017-2 森林中距离范式
- [references/03-isom-forest-long.md](references/03-isom-forest-long.md) — ISOM 2017-2 森林长距离范式
- [references/04-issprom-sprint.md](references/04-issprom-sprint.md) — ISSprOM 2019-2 城市/校园短距离范式
- [references/05-iof-overprint-and-cd.md](references/05-iof-overprint-and-cd.md) — 第 700 系套印尺寸；`704` 数字为 Cap Height：Helvetica 字号 = 目标字高 ÷ `0.718`（`1:15,000` / `1:10,000` / `1:4,000` 与放大图换算表）；点标编码以 2024 字典为准
- [references/09-iof-2024-control-descriptions-dictionary.md](references/09-iof-2024-control-descriptions-dictionary.md) — IOF 2024 A–H 字典、全量编号与原文页码
- [references/10-iof-2024-feature-recipes.md](references/10-iof-2024-feature-recipes.md) — 底图地物→说明码食谱与设计器会话问题映射
- [references/11-iof-2024-visual-atlas.md](references/11-iof-2024-visual-atlas.md) — 官方图形页码索引与洁净室重绘边界
- [references/12-iof-2018-to-2024-migration.md](references/12-iof-2018-to-2024-migration.md) — 2018 legacy 迁移与兼容口径
- [references/13-iof-official-source-register.md](references/13-iof-official-source-register.md) — IOF 官方来源、版本状态、稳定入口与“不写会话直链”口径
- [references/14-overprint-geometry-audit.md](references/14-overprint-geometry-audit.md) — 第 700 系叠印、双层紫、`709` 线宽/线型语义与断圆断线审计
- [references/06-export-schemas.md](references/06-export-schemas.md) — `course.json` / `.ppen` / `IOF XML 3.0` 协议规范
- [references/07-athlete-testing-and-terrain-craft.md](references/07-athlete-testing-and-terrain-craft.md) — 场地灵魂提取、运动员考题逻辑、60/80/95 分工艺评分矩阵与 `craft_metrics` 阈值
- [references/08-real-event-case-studies.md](references/08-real-event-case-studies.md) — 国内外公开大赛与匿名化锦标赛样本复盘（v1→v2 升级对照）
