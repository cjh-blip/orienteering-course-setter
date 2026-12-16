# orienteering-course-setter

[English](README.md) | [简体中文](README.zh-CN.md)

面向 Agent Skills 平台的**国际锦标赛级定向越野路线设计 Skill**，完整覆盖 **ISOM 森林中距离（`1:10,000`）**、**ISOM 森林长距离（`1:15,000` / `1:10,000`）** 与 **ISSprOM 城市/校园短距离（`1:4,000`）**。

专门克制普通 AI 定线“绕外圈兜风、零交叉、无脑直冲、坐标漂移”的通病：用工程校验 + 视觉核验闭环，交付从竞赛出图到 Purple Pen / IOF XML / 交互审图网页的全套成果。

---

## 效果展示（仓内 100% 原创开源合成测试图）

| 森林中距离 (`1:10,000` ISOM) | 森林长距离 (`EOC 大师版` ISOM) | 校园短距离 (`1:4,000` ISSprOM) |
| :---: | :---: | :---: |
| ![森林中距离](demos/showcase/forest_middle_event.png) | ![森林长距离](demos/showcase/forest_long_event.png) | ![校园短距离](demos/showcase/campus_sprint_event.png) |

---

## 核心能力

1. **三通道通用底图解析（`scripts/parse_map.py`）**
   - **OpenOrienteering Mapper（`.omap`）**：零静默丢弃通用 OOM XML 渲染引擎（支持 `--strict-omap` 与 `symbol_coverage.md` 覆盖审计），覆盖 CMYK 图层优先级排序、三次贝塞尔采样、镂空环（`even-odd`）、严格遵循 `flags & 2` 闭合控制、真实 XML `dash_length/break_length` 虚线周期、通用 `start/end/mid/dash_symbol` 切向挂载（含 `mid_symbols_per_spot`）、`pattern type="2"` 二维点阵填充、`text_symbol` 字体渲染及可选 `--base-pdf` 外部底图混用旁路，自动提取建筑 `521`、橄榄绿 `520`、绿篱 `411`、水体 `301`、架空穿廊 `512`、雨棚 `522`、阶梯 `532`、围墙/围栏 `515/518/513`、穿越点 `519` 与孤立大树 `417`。
   - **矢量 PDF（`.pdf`）**：自动换算比例尺与实景米坐标，按色彩语义抽取水体、建筑、橄榄绿、密林、陡崖与石块。
   - **栅格图片（`.png` / `.jpg`）**：生成带米制网格的可读底图并扫描障碍像素簇，支持无矢量源文件兜底。

2. **默认两阶段人机协作门禁（支持「全自动」直出）**
   - **Stage 1（场地灵魂提取与考题剧本定调）**：解析底图后输出五区地形与场地灵魂诊断（[references/07-athlete-testing-and-terrain-craft.md](references/07-athlete-testing-and-terrain-craft.md)）、有机白边裁切建议、原生障碍识别与考题骨架，交由总定线员拍板。
   - **Stage 2（精确吸附 → 硬校验与工艺体检 → 实景拼图目检 → 四件套交付）**：矢量吸附落点，跑完 `validate_course.py` 硬拦截与 `craft_metrics` 工艺体检（路边点占比、段距变异系数、连续直线腿、`708` 水站可达性校验、100 分工艺评分），生成每点及独立 `708` 水站 `55×55 m` / `130×130 m` 实景放大核验拼图逐格排查漂移后出图导出。

3. **完整四件套专业交付（`scripts/render_course.py`, `scripts/export_formats.py`）**
   - **专业成图**：纯净白边竞赛图（零侧栏 `pure_course_map.{pdf,png}`）、含严格 `1:1` 正方格 IOF 2018 八栏图形点标表赛事图（`event_sheet.{pdf,png}`）、独立 300 DPI 点标说明表（`control_descriptions.{pdf,png}`）及逐点实景核验拼图（`verify_contact_sheet.png`）。
   - **离线交互审图器（`course_reviewer.html`）**：支持白边开关、多 `709` 禁区与独立 `708` 水站开关、A/B/C 多选路叠加与实时 SW/NW 双口径坐标读数。
   - **双口径 JSON（`course_export.json`）**：同时维护 `y_m`（SW）与 `y_m_from_north`（NW），直连 3D 定向模拟器。
   - **定向圈工业标准导出**：**Purple Pen（`.ppen`）**（含 `<special-object kind="out-of-bounds">` 临时禁区与 `<special-object kind="water">` 独立水站）+ **IOF XML 3.0（`CourseData`）**。

---

## 安装与快速验证

### 安装为本地 Agent Skill
```bash
git clone https://github.com/cjh-blip/orienteering-course-setter.git ~/.agents/skills/orienteering-course-setter
```
依赖仅需 Python 3.10+、PyMuPDF 与 Pillow（可选 Node.js 用于 HTML JS 语法自检）：
```bash
pip install pymupdf pillow
```

### 一键运行全量回归测试
```bash
python evals/run_evals.py
```

---

## 开源协议

基于 **MIT License** 开源（见 [LICENSE](LICENSE)）。仓库内所有示范底图、战术 SVG 示意图与内置 IOF 2018 几何矢量符号均为 100% 原创。
