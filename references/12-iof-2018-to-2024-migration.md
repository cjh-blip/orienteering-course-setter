# IOF 2018 → 2024 点标说明迁移与兼容口径

本文件只处理 **Control Descriptions（点标说明）** 的编码迁移。第 700 系套印尺寸见 `05-iof-overprint-and-cd.md`。

## 1. 兼容策略

- `course.json` 默认按 **IOF 2024** 校验。
- 需要保留旧数据时显式写 `"iof_standard": "2018"`；校验器会按旧口径解释并给出迁移建议。
- 推荐迁移到 2024；`iof_cd_2024.py` 的 `normalize_code()` 可将常见 2018 码映射到 2024。

## 2. 关键编号迁移

| 语义 | IOF 2018 | IOF 2024 | 备注 |
|---|---|---|---|
| Core feature 后段 | `5.23` 穿楼通道 | `5.21` Canopy | 2024 含义扩展，仍覆盖可穿行建筑通道 |
| Stairway | `5.24` | `5.22` | |
| Out of Bounds area | `5.25` | `5.23` | |
| Railway / tramway | 无 | `5.24` | 2024 新增 |
| G 栏 Side / Edge / Part / Corner / Tip / End | `11.1`–`11.8` | `12.1`–`12.8` | 方向后缀规则不变 |
| G 栏 Upper / Lower / Top / Foot / Beneath | `11.9`–`11.13` | `12.8`–`12.13` | 以 2024 表为准 |
| G 栏 Between | `11.15` | `12.14` | 必须 D/E 两个地物 |
| H 栏 First Aid / Refreshment | `12.1` / `12.2` | `13.1` / `13.2` | |
| H 栏 Manned control | 无独立常用 | `13.3` | |
| 计时起点到起跑三角 | `13.6` | `14.1` | 跨 8 栏居中绘制 |
| 特殊说明 | 旧版散落 | `15.1`–`15.6` | `15.6 Map flip` 为 2024 新增 |
| 终点说明 | `14.1` / `14.3` | `16.1` / `16.2` / `16.3` | 2024 拆为三种终点性质 |
| F 栏 Bend | `11.7` | `11.1` | 注意与旧 G 栏 `11.x` 不同 |

## 3. 不能只做字符串替换

- 2018 的 `1.4` / `1.6` 在旧实现中被当作 Spur / Re-entrant；2024 中它们是 Earth bank / Earth wall。Spur / Re-entrant 分别为 `1.2` / `1.3`。
- 2018 的 `3.5` 在部分实现中被当作 Marsh；2024 中 `3.5` 是 Ditch / minor water channel，Marsh 是 `3.7`。
- `5.23` / `5.24` / `5.25` 在 2018 与 2024 指向不同语义，必须连同 `iof_text` / `feature_en` / `feature_cn` 一起复核。
- 对 `10.1 Crossing`、`10.2 Junction`、`12.14 Between`，2024 校验要求 D、E 两栏分别给出一个地物；D 栏不允许放两个符号。

## 4. 迁移检查清单

1. 给每个旧 `course.json` 加 `iof_standard: "2018"` 或迁移后加 `iof_standard: "2024"`。
2. 跑 `python scripts/validate_course.py --course <course.json>`，确认无未知码、栏位错配、D/E 依赖错误。
3. 跑 `python scripts/lookup_iof_symbol.py --code <旧码> --standard 2018` 查看建议新码。
4. 重渲染 `control_descriptions.{pdf,png}` 并目检图形；不能只信退出码。
