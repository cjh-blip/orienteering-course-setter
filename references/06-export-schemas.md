# 数据导出协议规范（`course.json` / `.ppen` / `IOF XML 3.0`）

---

## 一、通用课程 `course.json` 规范（兼容 O-SIM 双口径）

为避免数学笛卡尔（SW 原点向上）与 PDF/图像/Web Canvas（NW 原点向下）混用引发镜像错位，所有点位、遮罩、禁区与选路折线必须同时维持**双口径坐标**：

```json
{
  "schema_version": "1.0",
  "event_name": "Demo Event",
  "standard": "ISOM 2017-2",
  "discipline": "middle | long | sprint",
  "scale": 10000,
  "map_width_m": 2000.0,
  "map_height_m": 2000.0,
  "start_taped_route": {
    "nw": [[x1, y1_nw], [x2, y2_nw]],
    "sw": [[x1, y1_sw], [x2, y2_sw]],
    "distance_m": 120.0
  },
  "white_mask_polygon_nw": [[x, y_nw], "..."],
  "white_mask_polygon_sw": [[x, y_sw], "..."],
  "forbidden_709_polygons_nw": [
    {"id": "709-A", "name_cn": "...", "poly_nw": [[x, y_nw], "..."]}
  ],
  "forbidden_709_polygons_sw": [
    {"id": "709-A", "name_cn": "...", "poly_sw": [[x, y_sw], "..."]}
  ],
  "refreshment_ids": ["5"],
  "refreshment_points": [
    {
      "id": "W1",
      "x_m": 671.9,
      "y_m": 890.4,
      "y_m_from_north": 1109.6,
      "kind": "road_junction",
      "feature_cn": "大路交叉口补水站",
      "feature_en": "Main road junction water"
    }
  ],
  "points": [
    {
      "id": "S | 1..N | F",
      "code": "S | 31.. | F",
      "x_m": 100.0,
      "y_m": 1900.0,
      "y_m_from_north": 100.0,
      "isom_code": "701 | 703 | 706",
      "feature_cn": "...",
      "feature_en": "...",
      "iof_cols": {"A": "1", "B": "31", "C": "", "D": "1.10", "E": "", "F": "", "G": "", "H": ""},
      "iof_text": "..."
    }
  ],
  "route_choices": [
    {
      "leg_id": "4->5",
      "title": "...",
      "options": [
        {"name": "A...", "color": "#16a34a", "summary": "...", "pts_nw": [[x, y]], "pts_sw": [[x, y]]}
      ]
    }
  ]
}
```

硬约束：`abs(y_m + y_m_from_north - map_height_m) <= 0.05`。

---

## 二、Purple Pen（`.ppen`）XML 导出协议

- 根标签 `<course-scribe-event>`，含 `<event id="1">`、`n` 个 `<control>`、`<course id="1" kind="normal" order="1">`、链表结构的 `<course-control>`，以及临时禁区 `<special-object id="..." kind="out-of-bounds">` 和独立补水站 `<special-object id="..." kind="water">`（由 `refreshment_points` 自动导出）。
- **坐标变换（与 `.omap` 对接时）**：
  - `.omap` 原始单位为微米（`1000 units = 1 mm`），Y 轴向下；
  - Purple Pen `<location x="..." y="..."/>` 单位为毫米（`mm`），**Y 轴向上**：
    `x_ppen_mm = (x0_um + x_m / um_to_m) / 1000.0`
    `y_ppen_mm = -(y0_um + y_m_from_north / um_to_m) / 1000.0`
  - 若底图非 `.omap`（如 PDF/PNG），直接按本地 SW 毫米映射：`x_ppen_mm = x_m * 1000.0 / scale`，`y_ppen_mm = y_m * 1000.0 / scale`。

---

## 三、IOF XML 3.0（`CourseData`）导出协议

- 命名空间 `xmlns="http://www.orienteering.org/datastandard/3.0"`，`iofVersion="3.0"`。
- `<Map><Scale>` + `<MapPositionTopLeft>` + `<MapPositionBottomRight>`（单位 `mm`）。
- `<Control type="Start|Control|Finish">` 含 `<Id>` 与 `<MapPosition x="..." y="..." unit="mm"/>`（SW 原点向上，供 Livelox / OCAD / 计分软件直读）。
- `<Course>` 含 `<Length>`（米）与有序 `<CourseControl>` 及 `<LegLength>`。

---

## 四、O-SIM 原生 3D 模拟器 JSON 导出协议（`course_osim.json`）

经实测底图矢量中心反查验证（最大残差 `0.00 m`），O-SIM 采用地图中心为原点的 Three.js 平面坐标系（`+x` 向东、`+z` 向南，对 `2000×2000 m` 底图范围为 `[-1000, +1000]`）：

- **双口径换算公式**：
  - `x_osim = x_m - map_width_m / 2.0`
  - `z_osim = y_m_from_north - map_height_m / 2.0 = map_height_m / 2.0 - y_m`

```json
{
  "version": 1,
  "area": "qingshiling",
  "group": "M",
  "title": "全图 · 练习副本",
  "scale": 10000,
  "controls": [
    {
      "x": -604.0,
      "z": -588.8,
      "code": "48",
      "kind": "boulder",
      "level": 0,
      "description": "巨石北侧"
    }
  ],
  "zones": [],
  "start": {
    "x": -853.68,
    "z": -641.27,
    "code": "S",
    "kind": "road",
    "level": 0,
    "description": "道路"
  },
  "finish": {
    "x": 562.5,
    "z": 723.14,
    "code": "F",
    "kind": "road",
    "level": 0,
    "description": "道路"
  }
}
```

- **常用点位 `kind` 枚举**（优先选用 O-SIM 编辑器可直接吸附的离散点状特征）：
  `road`、`boulder`、`cluster`、`smallDepression`、`pit`、`knoll`、`tree`、`earthBank`、`cliff`、`building`、`water`、`field`。
- 使用 `export_formats.py --osim-area <area> [--osim-group M]` 可直接写出 `course_osim.json`，并由 `validate_course.py --osim <course_osim.json>` 校验协议与坐标一致性。
