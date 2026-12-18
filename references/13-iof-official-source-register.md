# IOF 官方来源与版本口径登记表

> 访问日期：`2026-12-18`。本文件只登记稳定入口页、正式资料名与版本状态。带 `listtoken` / 会话 token 的 OneDrive `admin-ajax.php` 直链不写入仓库；需要从官方入口页临时取得。

## 1. 版本口径（写死）

| 场景 | 当前采用 | 状态 | 说明 |
|---|---|---|---|
| FootO Middle / Long | `ISOM 2017-2 Revision 6, January 2024` | 现役 | `1:15,000` / `1:10,000` 森林地图制图规范 |
| Sprint / Campus | `ISSprOM 2019-2 Revision 6, January 2024` | 现役 | `1:4,000`（可到 `1:3,000`）城市/校园短距离制图规范 |
| Control Descriptions | `International Specification for Control Descriptions - 2024` | 现役 | skill 默认 `iof_standard: 2024` |
| Control Descriptions 2018 | `2018 (updated 2019-03)` | legacy | 仅当课程显式标记 `"iof_standard": "2018"` 时启用 |
| Indoor Orienteering | `ISInOM 2027` | observation only | 前瞻/室内专项，不进入现役 FootO 硬校验 |
| Forest mapping future | `ISOM 2030 Call for ideas` / proposals | observation only | 提案/征询，不是现行规范 |
| Sprint mapping future | `ISSprOM 2031 Revision (2026-09)` | observation only | 前瞻修订，不是现行规范 |

**边界**：`ISInOM 2027`、`ISOM 2030`、`ISSprOM 2031` 只记录链接与状态。只有用户明确要求室内定向或未来赛事，且后续经过专项校验后，才允许启用；不得混入中距离/长距离/短距离当前硬校验。

**导出口径**：本地生成并通过 schema 检查的 `IOF XML 3.0` 是工程实现，不等同于 IOF Eventor 导入成功；Eventor 兼容性必须由目标赛事系统实测确认。

## 2. 规则与线路规划层

稳定入口：

- Competition Rules：https://orienteering.sport/orienteering/competition-rules/
- Plan & Organise an IOF Event：https://orienteering.sport/orienteering/internal/event-organising/plan-and-organise-an-iof-event/
- IOF Fair Play：https://orienteering.sport/iof/fair-play/

登记的官方资料（入口页取文件；不写会话直链）：

| 资料名 | 版本/日期 | 状态 | 用途 |
|---|---|---|---|
| `IOF Rules 2026` | `2026-01-30` updated | 现役 | 距离、比例尺、起终点、检查点、禁入区与公平性总则 |
| `IOF Rules 2027` | `2026-11-10` published | 前瞻 | 提前对齐 2027 规则修订，不覆盖 2026 硬规则 |
| `Guidelines for Course Planning (Sprint)` | `2020-06` | 工具指南 | Sprint 路线博弈、708/709/714、Forking、观众区 |
| `Guidelines for Course Planning (Forest)` | `2020-06` | 工具指南 | Forest Middle/Long/Relay 点位选择、技术与体能平衡、安全 |
| `Sprint Fair Play Guideline` | `2026-03-05` updated | 现役指南 | 围栏/墙体、禁入区与临时封闭公平性底线 |
| `IOF Referee System Sprint` | `2023-11 v1.5` | 参考 | Sprint 违规判定 |
| `Fair Play Principles - Event Organisers` | — | 参考 | 赛事组织公平性原则 |
| `Embargoed Areas Guide v1.0` | — | 参考 | 禁区信息控制 |
| `Prior knowledge of terrain v4` | — | 参考 | 地形先验知识控制 |

## 3. 检查点说明表字典层

稳定入口：

- https://orienteering.sport/iof/rules/control-descriptions/
- https://orienteering.sport/resources/control-descriptions/

登记：

- `IOF Control Descriptions 2024.pdf`：现役；本 skill 默认标准。机器字典见 `references/iof-2024-cd-symbols.json`。
- `IOF Control Descriptions 2018 (updated 2019-03)`：legacy；仅显式 opt-in。
- 仅 IOF 正式批准发布的版本构成官方 Control Descriptions；第三方编辑器符号表不能替代 IOF 文本规范。

## 4. 底图通行度与立体结构层

稳定入口：

- IOF Mapping：https://orienteering.sport/iof/mapping/
- O-Map Wiki：https://omapwiki.orienteering.sport/
- ISOM：https://omapwiki.orienteering.sport/specifications/isom/
- ISSprOM：https://omapwiki.orienteering.sport/specifications/issprom/
- ISInOM：https://omapwiki.orienteering.sport/specifications/isinom/

登记：

| 资料名 | 版本/日期 | 状态 | 用途 |
|---|---|---|---|
| `IOF ISOM 2017-2 Rev 6` | `2024-01` | 现役 | Forest Middle/Long 制图与通行度语义 |
| `IOF ISSprOM 2019-2 Rev 6` | `2024-01` | 现役 | Sprint/Campus 制图；`520/521/522/532` 等不可穿越判断 |
| `Best practices for sprint mapping` | `2025-05` | 指南 | Sprint 制图可读性与降噪 |
| `Guidelines for complex urban structures` | `2022-01` | 指南 | `501.2`、`512.1–512.3` 多层建筑通行结构 |
| `IOF ISInOM 2027` | `2026-12-13` published | observation only | 室内定向地图规范；不进入 FootO 硬校验 |
| `ISOM 2030 Call for ideas` | — | observation only | 提案/征询 |
| `ISSprOM 2031 Revision` | `2026-09` | observation only | 前瞻修订 |

## 5. 叠印几何、印刷与视觉降噪

稳定入口：

- `IOF Printing and Colour Definitions A4 Rev 4 (2024-09)`：从 IOF Mapping 入口页登记；不写会话直链。
- O-Map Wiki 符号页：`https://omapwiki.orienteering.sport/symbols/...`

本 skill 当前只把稳定数值写入 `references/05-iof-overprint-and-cd.md` 与 `references/14-overprint-geometry-audit.md`；不复制官方图形。

## 6. 质量审核与软件对接

稳定入口：

- Eventor Guides：https://orienteering.sport/orienteering/internal/event-organising/administrative-resources/eventor-guides/
- Eventor Help：https://eventor.orienteering.org/Home/HelpAndSupport
- O-Map Wiki：https://omapwiki.orienteering.sport/

登记：

| 资料名 | 版本/日期 | 状态 | 用途 |
|---|---|---|---|
| `Event Adviser checklist for controlling maps Rev 6` | `2024-09` | 现役指南 | 图幅、比例尺、通行度、图例与印刷审核 |
| `Control process of the mapping for major IOF events` | `2026-10` | 指南 | 重大赛事地图质控流程 |
| `SEA-Guidelines 2024 Edition FINAL` | `2024` | 指南 | 高级赛事顾问审核要求 |
| `Symbols.xml - Instructions for Purple Pen` | `2026-08-16` | 工具指南 | `.ppen` 符号映射；不等同于 IOF 点标说明规范 |
| `Symbol set for school orienteering maps` | `2019` | 工具指南 | 教学/入门简化符号集 |

## 7. 不建议写死的内容

- `wp-admin/admin-ajax.php?...listtoken=...` 会话直链：会过期，且可能包含会话标识。
- OneDrive `1drv.ms` 短链：可记录为“官方页面提供的下载链接”，但不作为长期唯一来源。
- 第三方编辑器（Purple Pen / OCAD / O-SIM）的符号实现：只能作为工程交换或 UI 实现参考，不能覆盖 IOF 规范文本。
