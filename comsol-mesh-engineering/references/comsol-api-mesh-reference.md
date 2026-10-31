# COMSOL 网格特征 API 与属性映射清单 (Mesh API Reference)

本清单汇总 COMSOL Multiphysics (v5.6 - v6.3) 中网格序列核心特征类型的 Java API / MPh 属性名与取值映射。

---

## 1. 边界层网格 (`BoundaryLayers` / `bndlayer`)

主特征类型：`BoundaryLayers`
```python
# 创建主边界层节点
bl = mesh.create("bl1", "BoundaryLayers")
bl.selection().named("wall_boundaries")  # 绑定选择
```

### 1.1 主节点属性 (`BoundaryLayers`)
| 属性键名 (`set`) | 类型 | 可选值 | 说明 |
|---|---|---|---|
| `cornershandling` | string | `"split"` (默认), `"nospecial"`, `"blunt"` | 尖角处理方式。纯四边形网格必须选 `"nospecial"` |
| `transition` | string | `"on"` (默认), `"off"` | 是否启用与内部网格的过渡平滑 |
| `transdepth` | int | 整数 (如 `1`, `2`, `4`) | 要处理的最大单元深度。抑制内部四边形歪斜建议设为 `1` 或 `2` |
| `numiterations` | int | 整数 (如 `4`, `10`) | 平滑迭代次数。数值越大平滑越彻底但耗时增加 |
| `sharpangle` | double | 角度 (如 `60`, `120`) | 尖角判定的最小夹角阈值 |

### 1.2 子属性节点 (`BoundaryLayerProperties`)
通过 `bl.feature("blp1")` 访问（默认自带）或通过 `bl.create("blp2", "BoundaryLayerProperties")` 创建：
| 属性键名 (`set`) | 类型 | 可选值 | 说明 |
|---|---|---|---|
| `nlayers` | int | 整数 (如 `6`, `15`) | 边界层层数 |
| `stretching` | double | 浮点数 (如 `1.2`, `1.4`) | 拉伸因子 (Stretching Factor) |
| `thicktype` | string | `"all"`, `"first"` | 厚度定义模式：`"all"` 指定总厚度，`"first"` 指定首层厚度 |
| `totalthickness`| string | 长度带单位 (如 `"1[mm]"`, `"0.005[m]"`) | 边界层总厚度 (当 `thicktype="all"` 时生效) |
| `firstthickness`| string | 长度带单位 (如 `"0.02[mm]"`) | 第一层厚度 (当 `thicktype="first"` 时生效) |

---

## 2. 网格细化 (`Refine`)

特征类型：`Refine`
```python
ref = mesh.create("ref1", "Refine")
ref.selection().all() # 或指定选择
```
| 属性键名 | 类型 | 可选值 | 说明 |
|---|---|---|---|
| `method` | string | `"regular"`, `"longest"` | **细化方法**。结构化四边形/六面体严禁用 `"longest"`，必须用 `"regular"` |
| `numrefine` | int | 整数 (默认 `1`) | 细化次数。每细化 1 次，单元数变为原来的 $2^{dim}$ 倍 |

---

## 3. 尺寸控制 (`Size`)

主全局尺寸节点为 `mesh.feature("size")`；局域尺寸节点通过 `mesh.create("size1", "Size")` 创建。
| 属性键名 | 类型 | 示例值 | 说明 |
|---|---|---|---|
| `custom` | string | `"on"`, `"off"` | 是否启用自定义尺寸控制 |
| `hmax` | string | `"0.02[m]"` | 最大单元尺寸 (Maximum element size) |
| `hmin` | string | `"0.001[m]"` | 最小单元尺寸 (Minimum element size) |
| `hgrad` | double | `1.15`, `1.3` | 最大单元增长率 (Maximum element growth rate) |
| `hcurve` | double | `0.3`, `0.6` | 曲率因子 (Curvature factor) |
| `hnarrow` | double | `1.0` | 狭窄区域分辨率 (Resolution of narrow regions) |

---

## 4. 映射与扫掠 (`Map` & `Sweep`)

### 4.1 映射网格 (`Map`)
二维结构化四边形剖分节点：
```python
map_node = mesh.create("map1", "Map")
map_node.selection().set([1, 2]) # 选定四边形几何域
```

### 4.2 扫掠网格 (`Sweep`)
三维六面体/棱柱扫掠节点：
```python
swp = mesh.create("swp1", "Sweep")
swp.selection().set([1]) # 选定可扫掠域
swp.set("sourcemethod", "auto") # 源面自动识别或手动指定

# 添加沿扫掠方向的单元分布 (Distribution)
dist = swp.create("dis1", "Distribution")
dist.set("numelem", 20)          # 沿扫掠方向划分 20 层
dist.set("type", "geometric")    # 几何级数渐变分布
dist.set("elemratio", 3.0)       # 首尾层厚度比
```

---

## 5. 网格质量与结果图绘制 (`Mesh Plot`)

在后处理中自动创建网格质量评估图：
```python
# 创建网格绘图组
pg = model.java.result().create("pg_mesh_eval", "PlotGroup2D")
plot = pg.create("mplot1", "Mesh")
plot.set("elemcolor", "quality")
plot.set("qualitymeasure", "growthrate") # 可选: "skewness", "growthrate", "maxangle"
pg.run()
```
