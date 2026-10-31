# COMSOL Multiphysics 自动化与 AI Agent 接口工具链
## COMSOL Multiphysics Automation & AI Agent Toolchain

[中文](#中文说明) | [English](#english-description)

---

## 中文说明

本仓库开源了一套专为 **COMSOL Multiphysics 自动化控制与 AI Agent（如 Antigravity, Claude Code, Cursor 等）** 设计的全生命周期工具链与规范生态（Skills & MCP Server）。工具链打通了从**多物理场选型决策、案例库对标检索、仿真环境一键部署、高精度网格工程、138 级 MCP 自动化执行与模型审计、后台求解全流程实时监控，到 MATLAB LiveLink 联合仿真与闭环优化**的全链路自动化闭环。

> [!NOTE]
> **🎉 Upstream 官方合并公告**  
> 本工具链贡献的 **32 项核心工具扩展（模型全树审计/Diff、嵌套子特征精细写入、离线静态知识目录、Physics Builder 弱形式生成等）** 已通过 [PR #25](https://github.com/wjc9011/COMSOL_Multiphysics_MCP/pull/25) **正式合入官方上游主仓库 [wjc9011/COMSOL_Multiphysics_MCP](https://github.com/wjc9011/COMSOL_Multiphysics_MCP)**！官方支持工具规模正式从 103 项扩展跃升至 135+ 项（结合仿真知识扩展达 138 项）。

---

### 📂 核心模块架构 (Skills Matrix)

本工具链将仿真全生命周期拆解为 7 个高内聚、模块化的专业 Skill / 工具模块：

| 模块名称 | 核心职责与关键能力 | 关键资产 / 脚本 |
| :--- | :--- | :--- |
| **[comsol-mcp-server-setup](./comsol-mcp-server-setup)**<br>*(环境部署与服务注册)* | 自动探测系统环境（COMSOL 6.3/6.4、Python、JVM）、修复 Bundled JRE 路径与 HuggingFace 镜像，一键向 Host 注入标准 stdio MCP 接口配置。 | `references/tool-catalogue.md`<br>`references/probe-patch.md` |
| **[comsol-physics-materials](./comsol-physics-materials)**<br>*(物理场决策与材料本构)* | 覆盖 15 大官方模块的 Application Library 智能案例检索；非等温流/电化学/相变等复杂多物理场耦合规划；材料温变/浓变非线性本构（$k(T), \mu(T), \sigma(c)$、Arrhenius、分段/插值函数）与瞬态启动初值恢复。 | `scripts/find_examples.py`<br>`references/modeling-patterns.md`<br>`references/transient-startup-recovery.md` |
| **[comsol-mesh-engineering](./comsol-mesh-engineering)**<br>*(高精度网格工程)* | 边界层（BLM/bndlayer）后置插入形变抑制；尖角处理模式权衡（`nospecial` 纯四边形保持 vs `split` 扇形细分）；结构化网格细化拓扑保护铁律（严禁 `longest`，强制 `regular`）；过渡深度隔离（`transdepth = 1~2`）；网格质量门禁（Skewness/Growth Rate）。 | `scripts/comsol_mesh_helper.py`<br>`references/boundary-layer-tuning.md`<br>`references/mesh-type-selection.md` |
| **[comsol-mcp-automation](./comsol-mcp-automation)**<br>*(138 工具 MCP 深度执行终端)* | 依托 138 项 MCP 工具集实现全流程无头建模；模型全树递归审计与 Diff（`model_audit`/`model_diff`）；`/` 语法多层嵌套子特征写入（如 `es2/er1`）；求解器参数树控制；离线静态字典检索（291 物理场/1.9 万变量）；Physics Builder 自定义弱形式方程生成。 | `scripts/probe_comsol_env.py`<br>`references/audit-write-tools.md`<br>`references/mcp-server.md` |
| **[comsol-live-monitor](./comsol-live-monitor)**<br>*(求解全流程实时监控)* | 恪守“零裸奔求解”铁律；注入 `ModelUtil.showProgress` 原生进度流；实时追踪 BDF 时间步长、Res/Jac/Sol 计数、分离组对数残差；内存水位预警与停滞/发散/OOM 自动诊断；生成高刷新 Web 动态监控看板（`solver_dashboard.html`）。 | `scripts/comsol_live_monitor.py`<br>`scripts/Start-ComsolMonitored.ps1`<br>`templates/run_template.py` |
| **[comsol-livelink-matlab](./comsol-livelink-matlab)**<br>*(MATLAB LiveLink 联合仿真)* | 通过 LiveLink for MATLAB（`mli`）无缝驱动 COMSOL；有限元刚度/质量/阻尼矩阵直接抽取（状态空间与降阶模型 ROM）；闭环智能优化算法挂载（`fmincon`、遗传算法 `ga`、代理模型）；Simulink 协同仿真。 | `scripts/test_livelink_connection.m`<br>`references/matrix-extraction-and-rom.md`<br>`references/optimization-closed-loop.md` |
| **[comsol-electrochem-fluid](./comsol-electrochem-fluid)**<br>*(EC-CFD 垂直专题方法论)* | 电化学-流体传热传质强耦合专项方法论；四轴分类决策框架（电化学保真度、流态、耦合场、空间维度）；多相流析气电导率修正（Maxwell 关系式）；模型树节点与底层偏微分方程 1:1 映射规范。 | `references/case-map.md`<br>`references/coupling-verification.md` |

---

### 🚀 核心技术突破与工程创新

#### 1. 32 项工具上游合入：从“浅层调包”跃迁为“工业级全树控制”
针对原版 MCP Server 在复杂工业建模中子特征不可写、求解器不可调、离线查表难的痛点，本工具链实现了重大扩展：
* **模型全树审计与差异比对 (Audit & Diff)**：`model_audit` 递归遍历全局模型树导出完整 JSON 与 Markdown 档案（展开全部子特征、隐藏选择集与启用状态）；`model_diff` 自动核对修改前后的节点级差异，彻底消除“盲改导致的漏改/误删”。
* **全树精细写入路径 (Fine-grained Write Paths)**：支持以 `/` 路径直接创建和操控多层嵌套子特征（如在二次电流分布 `es2` 的电极表面 `es2/eas1` 下动态挂载反应 `es2/eas1/er1`）；支持针对求解器特性树（`solver_feature_*`）微调阻尼因子、CFL 伪时间推进、容差与线性解法器内存。
* **免 COMSOL 进程离线静态目录 (Static Catalog)**：提取了 291 种物理场接口、14,211 个特征类型、11.7 万条参数属性字典以及 19,170 个物理场变量定义。AI Agent 无需启动耗时费资源的 COMSOL 进程即可完成参数类型离线校验，将 Token 浪费和反复试错降低 90% 以上。
* **Physics Builder 自定义物理场开发**：通过 `physicsbuilder_*` 工具链，直接依据弱形式方程模板生成 `.mphphb` 自定义物理场文件，并自动完成 COMSOL 偏好设置的排重与反斜杠转义注册。
* **仿真知识资产与求解器配方**：`model_dossier` 实现免 COMSOL 进程秒级解析 `.mph` 模型档案；`solver_recipe` 提供官方反编译级 CFD（伪时间推进 CFL/PID/Anderson）、电化学、非等温流与结构力学求解器标准建议。

---

### ⚡ 关键避坑与工业级设计准则

#### 规则 1：JVM 启动死锁修复（JPype + FastMCP/AnyIO）
> [!WARNING]
> FastMCP 会自动将同步工具（`@mcp.tool()`）调度到 `ThreadPoolExecutor` 子线程池执行。在 Windows 下，通过子线程调用 `jpype.startJVM()` 或 `mph.Client()` 会与主线程事件循环和标准 I/O 重定向冲突，导致 **JVM 永久卡死**在 `Starting Java virtual machine`。

**解决对策**：绝不要在工具回调（子线程）中延迟加载 JVM。必须在服务主入口 `main()` 函数启动后、`mcp.run()` 执行前，强制在**主线程**内预启动 COMSOL 会话：
```python
def main() -> None:
    register_all_tools()
    register_all_resources()
    
    # 核心修复：在主线程启动阶段预加载 JVM，绕过 AnyIO 子线程池死锁
    logger.info("Pre-starting COMSOL session on main thread...")
    from .tools.session import session_manager
    session_manager.start() # 内部执行 mph.Client() 初始化 JVM
        
    mcp.run() # 启动 FastMCP 服务
```

#### 规则 2：严禁裸奔求解 (Zero Unmonitored Solves)
> [!CAUTION]
> 进程活着并不代表求解在推进！严禁在 Python 或 MPh 中裸写无监控的 `.run()` 或 `sol.runAll()`。

所有求解流程必须在调用前注入 COMSOL 原生日志流：
```python
from com.comsol.model.util import ModelUtil
ModelUtil.showProgress(str(os.path.abspath("monitor/progress.log")))
```
或直接通过监控包装器启动：
```powershell
python "<skills_root>/comsol-live-monitor/scripts/comsol_live_monitor.py" run worker_script.py --output-dir monitor_case
```
启动后即刻输出 Web 看板链接 `file:///.../solver_dashboard.html`，实现 BDF 步长与对数残差秒级可视化跟踪。

#### 规则 3：模型树节点与底层数学方程 1:1 映射 (Model Tree to PDE Mapping)
在解析模型或生成报告时，**严禁空洞抽象的主观猜测**。必须给出严格的三层 1:1 对应表：
1. **精确模型树节点与 Tag**（如 `solid` 下的线弹性材料 `lemm1`、辊支撑 `rol1`）；
2. **作用几何实体编号与物理位置**（如边界 2、3 为对称镜像面）；
3. **底层数学控制方程与弱形式**（如 Navier-Stokes 动量方程、Fick 扩散定律、Butler-Volmer 电化学界面反应通量）；
4. **工程机理必要性解释**（如为什么必须使用“辊支撑（Roller）”滑动镜面对称而绝不能误用“固定约束（Fixed）”以防止诱发人造应力奇异性）。

#### 规则 4：网格工程拓扑保护铁律
1. **结构化网格细化 (Refine)**：四边形（Quad）与六面体（Hex）**必须使用 `regular`（常规细化）**；**严禁使用 `longest`（最长边细化）**，否则会切出三角形彻底破坏正交拓扑。
2. **边界层过渡深度隔离**：COMSOL 边界层是向内挤压插入的，必须将 `transdepth` 显式设为 `1` 或 `2`，防止内层四边形发生大范围倾斜剪切形变。

---

### 🧪 典型工作流示例 (138 工具闭环)

```
[1. 离线检索] static_catalog_search("secondary") / find_examples.py
      │
[2. 模型加载] model_load("reactor_seed.mph")
      │
[3. 状态审计] model_audit() -> 获得基准模型树 JSON / Markdown 档案
      │
[4. 精细写入] physics_feature_create("es/eas1/er1", "ElectrodeReaction")
              solver_feature_set("sol1/t1", "tlist", "range(0, 0.1, 10)")
              function_create("an1", "Analytic", {"expr": "c0*exp(-Ea/(R*T))"})
      │
[5. 网格工程] geometry_build() -> boundary_layers 插入 (transdepth=1)
      │
[6. 监控求解] ModelUtil.showProgress() -> study_solve() -> 看板实时诊断
      │
[7. 后处理]   results_numerical_evaluate("intop1(ht.T)") / results_export_image()
```

---
---

## English Description

This repository open-sources a complete, production-grade toolchain and skill ecosystem designed for **COMSOL Multiphysics Automation and AI Agents (e.g., Antigravity, Claude Code, Cursor)**. The toolkit seamlessly connects every stage of simulation engineering: **multiphysics design decisions, application library benchmarking, one-click environment setup, advanced mesh engineering, 138-tool MCP headless control with full model-tree auditing, real-time background solver monitoring, and MATLAB LiveLink co-simulation with closed-loop optimization**.

> [!NOTE]
> **🎉 Upstream Merger Announcement**  
> The **32 core tool enhancements (full model-tree audit & diff, fine-grained nested write-paths, offline static catalogs, custom physics generation with Physics Builder, etc.)** contributed by this toolchain have been **officially merged into the upstream repository [wjc9011/COMSOL_Multiphysics_MCP](https://github.com/wjc9011/COMSOL_Multiphysics_MCP) via [PR #25](https://github.com/wjc9011/COMSOL_Multiphysics_MCP/pull/25)**! The official server now provides 135+ tools (138 tools with the simulation knowledge suite).

---

### 📂 Repository Structure & Skill Matrix

The toolchain divides the full simulation lifecycle into 7 modular, high-cohesion skills:

| Module | Core Responsibility & Capabilities | Key Assets / Scripts |
| :--- | :--- | :--- |
| **[comsol-mcp-server-setup](./comsol-mcp-server-setup)** | Automated environment probing (COMSOL 6.3/6.4, Python, JVM), COMSOL bundled JRE detection, mirror injection, and registration of standard stdio MCP interfaces into host configs. | `references/tool-catalogue.md`<br>`references/probe-patch.md` |
| **[comsol-physics-materials](./comsol-physics-materials)** | Application Library retrieval covering 15 official modules; interface selection for non-isothermal flows, electrochemistry, and phase changes; nonlinear material constitutive relations ($k(T), \mu(T), \sigma(c)$, Arrhenius, piecewise/interpolation tables); transient startup recovery. | `scripts/find_examples.py`<br>`references/modeling-patterns.md`<br>`references/transient-startup-recovery.md` |
| **[comsol-mesh-engineering](./comsol-mesh-engineering)** | Boundary layer mesh (BLM/bndlayer) deformation suppression; corner handling trade-offs (`nospecial` quad preservation vs `split` fan triangulation); structured refinement rules (`regular` strictly required; `longest` forbidden for quads); transition depth isolation (`transdepth = 1~2`); mesh quality gates (Skewness/Growth Rate). | `scripts/comsol_mesh_helper.py`<br>`references/boundary-layer-tuning.md`<br>`references/mesh-type-selection.md` |
| **[comsol-mcp-automation](./comsol-mcp-automation)** | Industrial-grade execution terminal powered by 138 MCP tools; exhaustive model tree audit & diff (`model_audit`/`model_diff`); nested feature write paths with `/` syntax (e.g., `es2/er1`); solver tree manipulation; offline static catalog query (291 interfaces, 19k variables); custom PDE generation via Physics Builder. | `scripts/probe_comsol_env.py`<br>`references/audit-write-tools.md`<br>`references/mcp-server.md` |
| **[comsol-live-monitor](./comsol-live-monitor)** | Enforces the "Zero Unmonitored Solves" rule; hooks native `ModelUtil.showProgress` log streams; tracks real-time BDF time steps, Res/Jac/Sol counters, segregated group linear residuals, memory footprint, and stall/divergence diagnostics; serves auto-refreshing Web dashboard (`solver_dashboard.html`). | `scripts/comsol_live_monitor.py`<br>`scripts/Start-ComsolMonitored.ps1`<br>`templates/run_template.py` |
| **[comsol-livelink-matlab](./comsol-livelink-matlab)** | Seamlessly drives COMSOL from MATLAB via LiveLink (`mli`); extracts finite element stiffness, mass, and damping matrices for state-space control and reduced-order models (ROM); connects closed-loop optimization algorithms (`fmincon`, `ga`, `surrogateopt`); enables Simulink co-simulation. | `scripts/test_livelink_connection.m`<br>`references/matrix-extraction-and-rom.md`<br>`references/optimization-closed-loop.md` |
| **[comsol-electrochem-fluid](./comsol-electrochem-fluid)** | Specialized methodology for Electrochemistry-Fluid Dynamics (EC-CFD) coupled systems; Four-Axis Classification framework (EC fidelity, flow regime, coupled physics, spatial dimension); gas bubble conductivity correction (Maxwell relation); 1:1 PDE mapping. | `references/case-map.md`<br>`references/coupling-verification.md` |

---

### ⚡ Critical Engineering Guidelines

1. **JVM Startup Deadlock Fix**: Pre-start COMSOL session and initialize JVM on the **main thread** before calling `mcp.run()` to bypass AnyIO worker thread pool deadlocks.
2. **Zero Unmonitored Solves**: Never call unmonitored `.run()` or `sol.runAll()`. Always hook `ModelUtil.showProgress` and stream logs to `comsol_live_monitor`.
3. **Model Tree to PDE 1:1 Strict Mapping**: Eliminate hallucinations. Every physics node must map 1:1 to its geometric target, governing PDE / weak form, and physical mechanism.
4. **Mesh Refinement Topology Rule**: Use `regular` refinement for quad/hex structured elements; `longest` refinement destroys quad orthogonality by introducing split triangles.

---

### 📄 License & Attribution

* Released under the MIT License.
* Upstream COMSOL MCP Server: [wjc9011/COMSOL_Multiphysics_MCP](https://github.com/wjc9011/COMSOL_Multiphysics_MCP).
