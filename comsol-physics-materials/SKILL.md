---
name: comsol-physics-materials
description: "Use when the user wants to select physics interfaces, configure multiphysics couplings, define materials (including temperature/concentration-dependent properties, Arrhenius kinetics, user-defined functions, and phase change), or search and match models from the COMSOL Application Library (across CFD, heat transfer, electrochemistry, batteries, corrosion, chemical reactions, porous media, pipe flow, and multiphase flow). Handles physics interface selection, boundary conditions, application library case discovery, headless model reproduction, material constitutive relations, and transient startup recovery."
---

# COMSOL 物理场选型、案例库匹配与材料物性 (COMSOL Physics & Materials)

本技能覆盖 COMSOL Multiphysics 仿真全流程中几何之后、网格之前的核心阶段：
1. **案例库智能检索与匹配** (`scripts/find_examples.py` 覆盖 15 大官方物理模块)；
2. **物理场接口与多物理场耦合选型** (流动、传热、电化学、化学反应、多相流、相变)；
3. **材料物性赋权与温变/浓变非线性函数** ($k(T)$, $C_p(T)$, $\rho(T)$, $\mu(T)$, $D(c)$, $\sigma(c)$, Arrhenius动力学)；
4. **无头复现与瞬态初值启动恢复** (从零脚本重建、变量缩放与 BDF 初步收敛)。

---

## 快速工作流

1. **四维分类用户问题**：
   - 物理场主导域：流体 (CFD)、传热 (HT)、电化学/电池 (EC/BAT)、化学工程 (CRE)、多孔介质、结构/声学；
   - 流态/动力学特征：层流、湍流、不可压/弱可压、非牛顿流、微流控、管流；
   - 耦合类型：非等温流 (NITF)、焦耳热、电化学反应热、流固耦合 (FSI)、组分对流扩散；
   - 几何维度：0D 动力学、1D/2D 轴对称、平面 2D、全三维 3D。
2. **检索官方案例库进行对标**：
   - 运行本地案例检索脚本：
     ```powershell
     python "%USERPROFILE%\.agents\skills\comsol-physics-materials\scripts\find_examples.py" --keyword nonisothermal
     python "%USERPROFILE%\.agents\skills\comsol-physics-materials\scripts\find_examples.py" --module Heat_Transfer_Module --keyword phase_change
     ```
3. **定义材料与温变/浓变本构函数**：
   - 线性材料直接调用 Built-in 库；
   - 具有强热/质耦合的问题，必须在材料节点或 Component Definitions 下建立解析函数 (`Analytic`)、分段函数 (`Piecewise`) 或插值表 (`Interpolation`)。
4. **物理场与边界条件配置**：
   - 参考 [references/modeling-patterns.md](references/modeling-patterns.md) 确定物理场接口主辅关系；
   - 采用现代 COMSOL 边界规范，避免使用旧版本废弃边界标签。
5. **网格与求解交接**：
   - 网格划分交接给 `comsol-mesh-engineering`；
   - 求解执行交接给 `comsol-mcp-automation`，并强制挂载 `comsol-live-monitor`。
6. **MANDATORY: Model Tree to PDE 1:1 Strict Mapping & Software Grounding (严禁随意发挥，必须完整呈现模型树节点与底层数学方程 1:1 映射)**:
   任何物理场与多物理场模型的解析与交付，必须严格遵循软件底层物理方程。严禁主观编造或含糊说明。必须给出模型树图形节点（如电极表面反应、多孔介质传递、边界动量约束、辊支撑、通量/源、热通量）与底层数学控制方程（如 Butler-Volmer 反应通量、Fick 扩散、Laplace 欧姆传导、Navier-Stokes/Brinkman 动量守恒、Fourier 导热）的 1:1 结构化映射表与物理机制说明。
7. **MANDATORY: Zero Unmonitored Solves (严禁裸奔求解)**: 所有求解流程必须接入 `comsol-live-monitor`，强制挂载 `ModelUtil.showProgress`，实时监控 BDF 步长与对数残差，严禁盲目等待。

---

## 案例库对标决策树

运行检索脚本快速定位参考案例：
```powershell
python "$env:SKILLS_ROOT\comsol-physics-materials\scripts\find_examples.py"
python "$env:SKILLS_ROOT\comsol-physics-materials\scripts\find_examples.py" --keyword electrolyzer --keyword pem
python "$env:SKILLS_ROOT\comsol-physics-materials\scripts\find_examples.py" --module Heat_Transfer_Module --keyword heat_pipe
python "$env:SKILLS_ROOT\comsol-physics-materials\scripts\find_examples.py" --module CFD_Module --keyword non_isothermal
```

预设搜索范围涵盖 15 大核心模块：
- `Electrochemistry_Module`
- `Fuel_Cell_and_Electrolyzer_Module`
- `Electrodeposition_Module`
- `Corrosion_Module`
- `Battery_Design_Module`
- `CFD_Module`
- `Heat_Transfer_Module`
- `Chemical_Reaction_Engineering_Module`
- `Structural_Mechanics_Module`
- `Acoustics_Module`
- `ACDC_Module`
- `Microfluidics_Module`
- `Porous_Media_Flow_Module`
- `Pipe_Flow_Module`
- `COMSOL_Multiphysics`

---

## 材料物性与温变/浓变非线性函数工程规范

在多物理场耦合中，材料参数往往不是常数，而是因变量的强非线性函数：

### 1. 温变物性定义 (Temperature-Dependent Properties)
流体与固体热传导的关键物性 $k(T)$, $C_p(T)$, $\rho(T)$, $\mu(T)$ 遵循以下规则：
- **COMSOL 内置物性函数映射**：
  在材料的 `Basic` 特征组中，将参数设为以 `T` 为自变量的函数，如 `rho(T[1/K])[kg/m^3]`、`k(T[1/K])[W/(m*K)]`。
- **自定义拟合多项式 / 分段函数**：
  在 `model.component("comp1").definitions().create("an1", "Analytic")` 中建立解析多项式，确保定义了正确的输入自变量单位 (`K`) 与函数返回值单位 (`W/(m*K)`)。
- **防发散平滑处理 (Smoothing)**：
  对带有相变或台阶突变的物性（如相变潜热 $C_p(T)$ 峰值或凝固黏度跃升），**严禁使用绝对阶跃函数 (`step`)**，必须在 `Analytic` 或 `Piecewise` 节点中开启 `Continuous 2nd derivative`（连续二阶导数平滑），过渡带宽根据温度梯度合理设定（通常 $1 \sim 5\text{ K}$），防止 Newton-Raphson 求解器导数不连续发散。

### 2. 浓变与电导率物性 (Concentration-Dependent Properties)
电解液与多组分扩散体系中：
- 扩散系数 $D_i(c_i)$、电解质电导率 $\sigma_l(c, T)$；
- 浓溶液活度系数模型：采用 Kohlrausch 定律或 Nernst-Planck 修正项；
- 避免 $c \le 0$ 的数学奇异：在根号或分母含有浓度项（如电导率 $\sigma \propto \sqrt{c}$ 或动力学 Exchange Current $j_0 \propto c^\alpha$）的公式中，必须使用保护算子：
  `flc2hs(c, eps_c) * sqrt(max(c, 1e-9[mol/m^3]))`，防止迭代震荡至负浓度时实数变复数导致求解器崩溃。

### 3. 化学反应与动力学本构 (Kinetics & Constitutive Models)
- **Arrhenius 反应速率**：
  $$r = k_0 \exp\left(-\frac{E_a}{R \cdot T}\right) \prod c_i^{\nu_i}$$
  在高温热失控或化学反应器中，直接在 `Reaction` 节点设定活化能 $E_a$ 与指前因子 $k_0$。
- **电化学 Butler-Volmer 方程**：
  在电极表面 (`ElectrodeSurface` / `ElectrodeReaction`) 设定交换电流密度 $i_0(c, T)$ 与阳极/阴极传递系数 $\alpha_a, \alpha_c$。

---

## 典型建模家族选型速查

- **电分析与基础电化学**：`cyclic_voltammetry`, `microdisk_voltammetry`, `impedance_spectroscopy`, `diffuse_double_layer`
- **电化学传递与分离**：`electrodialysis`, `capacitive_deionization`, `chlor_alkali`, `isoelectric_focusing`, `zone_electrophoresis`
- **电解槽与燃料电池**：`alkaline_electrolyzer`, `pem_electrolyzer`, `soec`, `nonisothermal_pem_fuel_cell`, `two_phase_pemfc`, `pemfc_serpentine_flow_field`
- **电沉积与表面工程**：`decorative_plating`, `electroplating_rack`, `pcb_designer`, `cu_electrowinning_bubbly_flow`, `cu_deposition_trench`
- **锂电池多物理场**：`li_battery_designer`, `li_plating`, `sei_formation`, `li_ion_battery_impedance`, `lumped_li_battery_capacity_loss`, `internal_short_circuit`, `li_battery_thermal_2d_axi`
- **腐蚀与防护**：`atmospheric_corrosion`, `galvanic_corrosion_mg_alloy`, `pitting_corrosion`, `localized_corrosion`, `pipeline_corrosion_protection_iccp`
- **流动与共轭传热**：`backstep`, `turbulent_mixing`, `heat_sink`, `electrokinetic_valve`, `electroosmotic_mixer`, `convection_porous_medium`, `heat_exchanger_plate`

---

## 深入参考文档

- [references/case-map.md](references/case-map.md): 精选应用案例库家族与对应应用场景详解；
- [references/modeling-patterns.md](references/modeling-patterns.md): 物理场接口选型、现代流动边界条件升级、共轭传热与流体耦合模式；
- [references/coupling-verification.md](references/coupling-verification.md): 强耦合物理场一致性审查与重力方向/质量通量陷阱；
- [references/headless-rebuild-reproduction.md](references/headless-rebuild-reproduction.md): 纯代码脚本无头重构 Application Library 案例十步法则；
- [references/read-only-model-autopsy.md](references/read-only-model-autopsy.md): 针对已求解 `.mph` 模型的只读剖析技术；
- [references/fuelcell-headless-rebuild.md](references/fuelcell-headless-rebuild.md): 氢燃料电池与两相流电化学重构实战；
- [references/transient-startup-recovery.md](references/transient-startup-recovery.md): 耦合瞬态启动步长发散、初值自洽与时间门限急救。
