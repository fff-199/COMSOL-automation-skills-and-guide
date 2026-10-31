# COMSOL 网格类型选型与拓扑规划指南 (Mesh Type Selection & Topology)

---

## 1. COMSOL 网格单元类型与物理场匹配矩阵

| 单元类型 | 2D 对应节点 | 3D 对应节点 | 优势 | 劣势 | 最优适用物理场 |
|---|---|---|---|---|---|
| **单纯形 (Simplex)** | 自由三角形 (`FreeTri`) | 自由四面体 (`FreeTet`) | 适应任意复杂曲面几何，全自动剖分 | 自由度消耗大，法向高梯度解析效率低 | 复杂 3D 结构力学、无规则腔体静电场/声场 |
| **四边形 (Quad)** | 自由四边形 (`FreeQuad`), 映射 (`Mapped`) | - | 正交性好，高长宽比下精度高 | 仅限相对规则或分块区域 | 2D CFD 壁面、二维平板层流/传热 |
| **六面体 (Hex)** | - | 扫掠 (`Swept`) | 计算效率极高，各向异性收敛快，刚度矩阵优 | 需要几何可扫掠（源面到目标面拓扑同构） | 规则管道流体、薄板壳结构弯曲、层状电磁体 |
| **棱柱/金字塔 (Prism/Pyramid)** | - | 边界层 (`BoundaryLayers`) | 四面体与六面体/边界层之间的过渡桥梁 | 极锐角可能退化 | 3D CFD 壁面边界层向内部四面体过渡 |

---

## 2. 各物理场的网格尺度基准法则

### 2.1 CFD 流体动力学 (Fluid Dynamics)
1. **壁面法向首层高度 ($y^+$ 控制)**:
   - 低雷诺数模型 (SST, $k-\omega$, Low-Re $k-\epsilon$): 目标 $y^+ \approx 1$。
   - 壁面函数法 (标准 $k-\epsilon$): 目标 $30 \le y^+ \le 100$ (上限 300，绝对避开 $y^+ < 15$ 的缓冲层失效区)。
   - 具体首层高度 $y_H$ 必须由 `cfd-boundary-layer-yplus` 工具先行计算。
2. **法向增长率 (Stretching Factor)**:
   - 严禁超过 $1.4$。工程高精度推荐 $1.15 \sim 1.25$。
3. **边界层总层数**:
   - 壁面函数法推荐 $5 \sim 8$ 层；低雷诺数模型解析层推荐 $15 \sim 30$ 层。

### 2.2 高频电磁场 (RF & Wave Optics)
1. **波长空间离散准则**:
   - 介质中波长 $\lambda = c_0 / (f \sqrt{\epsilon_r \mu_r})$。
   - 每个波长内至少离散 **5 个二阶网格单元** ($\Delta x \le \lambda / 5$)，对于强共振或高 Q 值腔体需 $\Delta x \le \lambda / 8$。
2. **趋肤深度 (Skin Depth) 边界层**:
   - 趋肤深度公式：$\delta = \sqrt{\frac{2}{\omega \mu \sigma}} = \frac{1}{\sqrt{\pi f \mu \sigma}}$。
   - 在良导体表面必须建立边界层网格：总厚度覆盖 $3\delta \sim 5\delta$；首层厚度 $h_1 \le 0.5\delta$；层数不少于 $5 \sim 8$ 层。

### 2.3 波动声学 (Pressure Acoustics)
1. **波长准则**:
   - $\Delta x \le \lambda_{min} / 5$ 或 $\Delta x \le c / (5 f_{max})$。
2. **黏性边界层与热边界层 (Viscous & Thermal Boundary Layer)**:
   - 黏性耗散薄层 $\delta_v = \sqrt{2\mu / (\rho \omega)}$，热耗散薄层 $\delta_t = \sqrt{2k / (\rho C_p \omega)}$。
   - 微型扬声器、微通道热声分析中必须沿固体边界插入纳米/微米级边界层网格。

### 2.4 固体力学与接触力学 (Solid Mechanics & Contact)
1. **弯曲应力与薄板结构**:
   - 厚度方向严禁仅用单层线性四面体（会产生强烈的剪切自锁 Shear Locking）。
   - 至少划分 **3~4 层扫掠网格 (Swept)** 或二阶减缩积分单元。
2. **接触对 (Contact Pairs)**:
   - 从面 (Slave / Destination) 网格密度必须**明显高于**主面 (Master / Source)，推荐比例 $1.5 \sim 2$ 倍，防止节点穿透导致接触发散。

---

## 3. 几何分块与结构化扫掠路线 (Partitioning & Swept Strategy)

当模型包含规则管道、同轴圆柱或分层膜结构时，优先采用几何分块而非全域自由四面体：

1. **几何分割 (Partition Domains)**:
   - 用辅助面将大域切分成由单一进出面连接的柱状子域。
2. **源面划分 (Source Face Meshing)**:
   - 在扫掠起始端面上生成高质量的映射四边形 (`Mapped`) 或三角形 (`FreeTri`)。
3. **扫掠生成 (Swept Sequence)**:
   - 沿流动方向或厚度方向配置分布 (`Distribution`)，指定等间距或渐变间距。
   - 自由度比全域四面体减少 60%~80%，且消除流向数值扩散。
