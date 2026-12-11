---
name: comsol-mesh-engineering
description: "COMSOL Multiphysics mesh engineering and boundary layer generation guide. Use when building, configuring, or troubleshooting meshes in COMSOL, especially for boundary layer meshes (BLM/bndlayer), inflation layers, structured mapped/quad and swept/hex meshes, unstructured free tet/tri, mesh refinement (Refine regular vs longest), imported meshes defining geometry, corner handling (sharp corner split vs nospecial quad preservation), transition smoothing depth control (transdepth), boundary layer stretching factor and thickness modes, physics-specific meshing rules (CFD boundary layer y+, electromagnetic skin depth, acoustic wavelength, thin-film thermal), and mesh quality diagnosis (skewness, growth rate, min element quality)."
---

# COMSOL 网格工程与边界层控制 (COMSOL Mesh Engineering)

为 COMSOL Multiphysics 提供高精度网格设计、拓扑规划、边界层插入、过渡平滑控制与质量诊断规范。
核心涵盖：
1. **边界层后置插入机理与内部形变抑制** (`BoundaryLayers`, `transdepth`)；
2. **尖角处理模式权衡** (`cornershandling`: `split` 引入三角单元 vs `nospecial` 纯四边形拓扑保持)；
3. **网格细化拓扑保护** (`Refine`: 结构化网格严禁用 `longest`，必须用 `regular`)；
4. **导入网格定义几何** (`Import` 模式下的用户控制网格与命名选择绑定)；
5. **网格质量门禁** (偏度 `skewness` 与 CFD 关键指标增长率 `growthrate`)。

---

## 快速工作流 (4 步闭环)

1. **工况输入与尺度计算**：
   - CFD 场景：先运行 `cfd-boundary-layer-yplus` 获得目标 $y^+$ 的首层高度 $y_H$、膨胀率 $r$、层数 $N$ 与总厚度；
   - 波动/电磁场景：按波长 $\lambda/5$ 或导体趋肤深度 $\delta = \sqrt{2/(\omega \mu \sigma)}$ 计算网格尺度；
2. **选择拓扑路线与几何分块**：
   - 规则域/管道：几何分块 -> 映射面网格 (`Map`) -> 沿流向扫掠 (`Sweep`)；
   - 复杂域：内部自由剖分 (`FreeTri` / `FreeTet`) -> 壁面法向插入边界层 (`BoundaryLayers`)；
   - 导入网格重构：基于网格命名选择 (Named Selection) 定向加密与插入边界层；
3. **构建网格序列并配置高级参数**：
   - 调用辅助脚本快速生成 MPh/Java 代码：
     ```powershell
     python "%USERPROFILE%\.agents\skills\comsol-mesh-engineering\scripts\comsol_mesh_helper.py" bl --layers 6 --stretching 1.3 --first-height 5e-5 --corner nospecial --transdepth 2 --code
     ```
   - 设定关键参数：尖角模式 (`nospecial` vs `split`)、平滑深度 (`transdepth = 1` 或 `2`)；
4. **质量门禁与反向闭环**：
   - 检查最小单元质量：偏度 (Skewness) $> 0.1$；
   - 检查最大增长率：Growth Rate $< 1.4$；
   - 严禁倒置单元 (Inverted Elements = 0)。

---

## 核心工程规则库 (Rules of Thumb)

### 规则 1：网格定义几何时的命名选择绑定
- 当导入 `.mphbin` / `.mphtxt` 作为几何起点时，COMSOL 图标带指南针边框，**物理场控制网格完全失效**，必须全手动控制。
- 边界层与边界条件必须绑定到网格内置的**命名选择 (Named Selection)**，避免重新导入网格时边界 ID 漂移。

### 规则 2：细化 (Refine) 的拓扑保护铁律
- **四边形 (Quad) / 六面体 (Hex) 等非单纯形网格**：**必须使用 `regular` (常规细化)**。每边一分为二，生成 $2^{dim}$ 个同类子单元，保持正交性与边界曲率。
- **严禁对结构化网格使用 `longest` (最长边细化)**：它会把四边形切分成 1 个三角形 + 1 个倾斜四边形，彻底破坏结构化特性。

### 规则 3：边界层后置插入机理与形变深度隔离
- COMSOL 的边界层是在内部网格生成后**向内挤压插入**的，必然导致原内部网格变形。
- 默认的平滑过渡会向域内过深扩展，使内部多层原本平直的四边形发生严重剪切倾斜。
- **对策**：在 `BoundaryLayers` 节点下展开【过渡 (Transition)】栏，将 `要处理的最大单元深度 (transdepth)` 显式设置为 **`1` 或 `2`**。这能将变形严格限制在贴壁前两层，深部网格保持绝对正规。若背景网格尺寸匹配良好，可直接关闭过渡平滑 (`transition = off`)。

### 规则 4：尖角处理模式权衡 (`cornershandling`)
- **`split` (拆分 - 默认)**：在凸尖角处扇形拆分，局部法向分辨率极高，但**必定在全四边形网格中引入过渡三角形**；
- **`nospecial` (无特殊处理)**：边界层像带子一样平滑环绕尖角转弯，**完全保持纯四边形结构化拓扑**，适合严苛的全结构化流动模拟；
- **`blunt` (钝化)**：用于极狭窄内角，截断过密层，防止边界层自相交。

### 规则 5：边界层厚度模式选择
- **模式 A (`thicktype = "first"`)**：指定首层高度 $h_1$ (来自 $y^+$ 计算) 与拉伸因子 $r$。注意末层厚度 $h_N = h_1 \cdot r^{N-1}$ 与相邻第一层内部网格尺寸 $\Delta_{interior}$ 之比应在 $0.5 \sim 1.2$ 之间；
- **模式 B (`thicktype = "all"`)**：指定总厚度 $H_{total}$ 与拉伸因子 $r$。首层高度由几何级数反解：
  $$h_1 = H_{total} \cdot \frac{1 - r}{1 - r^N}$$

### 规则 6：网格质量评估的双指标体系
- **偏度 (Skewness)**：基础几何畸变度指标，底线要求 $> 0.1$，良好 $> 0.25$；
- **增长率 (Growth Rate)**：**CFD 与对流扩散问题的核心命门**。评估相邻单元尺寸跳变，上限严控在 $< 1.4$。增长率超标会导致求解器残差剧烈震荡、非线性迭代失步。

---

## 物理场针对性网格设计矩阵

| 物理场领域 | 核心控制准则 | 边界层配置 | 质量/尺度门禁 |
|---|---|---|---|
| **CFD (低雷诺数模型)** | 壁面法向解析 | $y^+ \approx 1$, $N = 15 \sim 30$, $r \le 1.25$ | 最大增长率 $< 1.35$, 偏度 $> 0.15$ |
| **CFD (壁面函数法)** | 壁面滑移外延 | $30 \le y^+ \le 100$, $N = 5 \sim 8$, $r \le 1.35$ | 避开 $y^+ < 15$ 的死区 |
| **高频电磁 / 涡流** | 趋肤深度 $\delta = \sqrt{2/(\omega \mu \sigma)}$ | 总厚度 $3\delta \sim 5\delta$, 首层 $h_1 \le 0.5\delta$, $N \ge 6$ | 导体表层高电导率域必设 |
| **射频 / 波动光学** | 波长空间离散 | 内部均匀自由四面体或扫掠 | 每个介质波长内至少 5 个二阶单元 ($\Delta x \le \lambda/5$) |
| **波动声学** | 波长与热黏性薄层 | 黏性边界层 $\delta_v = \sqrt{2\mu/(\rho\omega)}$, 声波长 $\lambda/5$ | 热黏性声学狭缝内必须剖分微米边界层 |
| **薄板 / 固体弯曲** | 消除剪切自锁 | 厚度方向严禁单层四面体，至少 3~4 层扫掠网格 | 接触对从面网格密度为主面 1.5~2 倍 |

---

## 代码模板 (COMSOL Java / MPh / MCP)

### 1. 结构化边界层配置 (MPh / Java)
```python
mesh = model.java.component("comp1").mesh("mesh1")

# 1. 边界层主节点
bl = mesh.create("bl1", "BoundaryLayers")
bl.selection().named("wall_boundaries")
bl.set("cornershandling", "nospecial")  # 保持纯四边形拓扑
bl.set("transdepth", 2)                 # 限制内部平滑深度为前 2 层

# 2. 边界层厚度属性
blp = bl.feature("bl1p1")
blp.set("nlayers", 6)
blp.set("stretching", 1.3)
blp.set("thicktype", "first")
blp.set("firstthickness", "0.05[mm]")

# 3. 运行网格序列
mesh.run()
```

### 2. 网格质量与增长率图绘制 (后处理评估)
```python
pg = model.java.result().create("pg_mesh", "PlotGroup2D")
plot = pg.create("mplot1", "Mesh")
plot.set("elemcolor", "quality")
plot.set("qualitymeasure", "growthrate") # 查看相邻单元增长率
pg.run()
```

---

## 联动关系与全流程协同

- **前置理论输入**：当遇到流动边界层问题时，联动 `cfd-boundary-layer-yplus` 计算目标 $y^+$ 与壁面剪切尺度；
- **物理场与材料输入**：物理场选型、边界条件和温变/浓变物性由 `comsol-physics-materials` 提供；
- **底层驱动引擎**：网格参数的执行通过 `comsol-mcp-automation`（MCP 140/142 工具链或 MPh/Java 批处理）落地；
- **求解监控闭环**：求解阶段强制联动 `comsol-live-monitor`，如果监控到前几步残差震荡或报 `Negative Jacobian`，立即返回本技能检查网格倒置与过渡深度。

---

## 深度技术参考文档

- [references/boundary-layer-tuning.md](references/boundary-layer-tuning.md): 官方教程深度技术剖析、等比数列推导、拐角处理与平滑深度内部机理；
- [references/mesh-type-selection.md](references/mesh-type-selection.md): 各物理场单元类型选型矩阵与几何分块扫掠策略；
- [references/mesh-quality-and-diagnostics.md](references/mesh-quality-and-diagnostics.md): 9 种网格质量度量定义、合格线门禁与排错对策；
- [references/comsol-api-mesh-reference.md](references/comsol-api-mesh-reference.md): COMSOL 5.x/6.x 网格 API 属性名速查字典。
