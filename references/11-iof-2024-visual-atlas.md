# IOF 2024 图形点标索引（洁净室重绘口径）

用户提供的 `【英文】国际检查点说明规范IOF-2024 Control Descriptions.pdf` 含完整官方点标图形：

- p6–p17：`C` / `D` / `E` / `F` / `G` / `H` / 特殊行的逐符号图；
- p18–p29：109 个完整示例，每个示例含地图片段、地形片段、控制说明图与文字描述。

本 skill 为 MIT 洁净室仓库，**不打包官方 PDF 页面截图或复制插图**。本文件提供可追溯索引：查图时按下列页码在原 PDF 中定位，或使用 `references/iof-2024-cd-symbols.json` 的 `page` / `examples` 字段由查询脚本输出。

## 图形索引

| 内容 | 官方页码 | 本 skill 查询入口 |
|---|---|---|
| C 栏 `0.1–0.5` | p6 | `lookup_iof_symbol.py --q northern` / `--code 0.1` |
| D 栏地貌 `1.1–1.16` | p6–p7 | `--code 1.4` / `--q earth bank` |
| D 栏岩石 `2.1–2.10` | p7–p8 | `--code 2.1` / `--q cliff` |
| D 栏水体 `3.1–3.11` | p8–p9 | `--code 3.5` / `--q ditch` |
| D 栏植被 `4.1–4.10` | p9–p10 | `--code 4.9` / `--q tree` |
| D 栏人造地物 `5.1–5.24` | p10–p11 | `--code 5.24` / `--q railway` |
| D 栏特殊/地方符号 `6.1`、`6.2`、`7.n` | p12 | `--code 6.1` |
| E 栏 `8.1–8.11` | p12–p13 | `--code 8.10` / `--q broad leaved` |
| F 栏 `9.1–9.4`、`10.1`、`10.2`、`11.1` | p13–p14 | `--code 10.1` / `--q crossing` |
| G 栏 `12.1–12.14` | p14–p16 | `--code 12.14` / `--q between` |
| H 栏 `13.1–13.3` | p16 | `--code 13.2` / `--q refreshment` |
| 起点距离 `14.1` | p16 | `--code 14.1` |
| 特殊说明 `15.1–15.6` | p16–p17 | `--code 15.6` / `--q map flip` |
| 终点说明 `16.1–16.3` | p17 | `--code 16.3` |
| 109 个完整示例 | p18–p29 | 字典条目 `examples` 字段 |
| Trail Orienteering | p30 | `--q trail` / `--code 13.1`（Trail-O H 栏箭头语义） |

## 常用示例速查

| 主题 | 官方示例 | 页码 |
|---|---:|---:|
| Spur / Re-entrant / Earth bank / Quarry | 3–16 | p18–p19 |
| Hill / Knoll / Saddle / Depression / Pit | 17–28 | p19–p20 |
| Cliff / Boulder / Boulder field / Boulder cluster | 29–45 | p21–p22 |
| Lake / Stream / Ditch / Marsh / Well / Spring | 46–66 | p23–p24 |
| Vegetation / Prominent tree | 67–77 | p25–p26 |
| Road / Path / Crossing / Junction / Bend | 78–91 | p26–p27 |
| Wall / Fence / Building / Ruin / Pipeline | 92–100 | p28 |
| Special man-made / Stairway / Trench / Flower bed | 101–109 | p29 |

## 重绘边界

- 本 skill 自带 `scripts/iof_symbols.py` 是原创几何符号库；使用前必须确认码表为 IOF 2024，不能混用 2018 的 `11.x` / `12.x` / `13.6` / `14.1` / `14.3`。
- 若需要精确图形，只引用官方页码，不在仓库内复制官方 PDF 图像。
- 对未被字典覆盖或无法确认的码，渲染应显式报错或标记未知符号，不能静默画圆。
