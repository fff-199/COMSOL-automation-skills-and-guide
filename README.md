# COMSOL Multiphysics 自动化与 AI Agent 接口工具链
## COMSOL Multiphysics Automation & AI Agent Toolchain

[中文](#中文说明) | [English](#english-description)

---

## 中文说明

本仓库开源了一套专为 **COMSOL Multiphysics 自动化控制与 AI Agent（如 Antigravity、Claude Code、Codex、Cursor 等）** 设计的全生命周期技能与规范生态（Skills & MCP Server）。工具链打通了从**多物理场选型决策、案例库对标检索、仿真环境一键部署、高精度网格工程、140/142 工具级 MCP 无头建模与全树审计、后台求解全流程实时监控，到 MATLAB LiveLink 联合仿真与闭环优化**的全链路自动化闭环。

> [!NOTE]
> **🎉 Upstream 官方上游持续合入进展（140 上游工具 / 142 Fork 工具）**
> 本工具链与社区协作推进的多项核心扩展已陆续正式合入上游主仓库 [wjc9011/COMSOL_Multiphysics_MCP](https://github.com/wjc9011/COMSOL_Multiphysics_MCP)：
> - **[PR #25](https://github.com/wjc9011/COMSOL_Multiphysics_MCP/pull/25)（+32 工具）**：模型全树审计与 Diff（`model_audit`/`model_diff`）、多层嵌套子特征与求解器/后处理写路径、7 项免 COMSOL 进程的离线静态目录检索（`static_catalog_*`）、3 项 Physics Builder 自定义物理场生成工具（`physicsbuilder_*`）。
> - **[PR #27](https://github.com/wjc9011/COMSOL_Multiphysics_MCP/pull/27)（+4 工具）**：补齐物理场接口/特征选择集写入与几何特征删除/选择集写入（`physics_set_feature_selection`、`physics_set_interface_selection`、`geometry_feature_delete`、`geometry_set_feature_selection`）。
> - **[PR #28](https://github.com/wjc9011/COMSOL_Multiphysics_MCP/pull/28)（+1 工具）**：免 COMSOL 进程秒级离线 `.mph` 剖析工具 **`model_dossier`** 正式合入上游主线！
>
> 当前工具规模：**上游主线 140 工具**；搭配扩展 fork [fff-199/COMSOL_Multiphysics_MCP](https://github.com/fff-199/COMSOL_Multiphysics_MCP)（额外提供 `solver_recipe`、`knowledge_query`、静态知识 JSON 内存缓存、环境变量去硬编码与离线 pytest CI）共 **142 工具**。

---

### 📂 核心模块架构 (6-Skill Lifecycle Matrix)

本工具链将仿真全生命周期精简并内聚为 **6 个专业 Skill 模块**（原 `comsol-electrochem-fluid` 已完整合并升级至 `comsol-physics-materials`，后者为其 100% 严格超集）：

| 模块名称 | 核心职责与关键能力 | 关键资产 / 脚本 |
| :--- | :--- | :--- |
| **[comsol-mcp-server-setup](./comsol-mcp-server-setup)**<br>*(环境部署与服务注册)* | 自动探测系统环境（COMSOL 6.3/6.4、Python、JVM）、自动发现 COMSOL 内置 JRE 与 HuggingFace 镜像，一键向 Host 注入标准 stdio MCP 配置。 | `references/tool-catalogue.md`<br>`references/probe-patch.md` |
| **[comsol-physics-materials](./comsol-physics-materials)**<br>*(物理场决策、EC-CFD 与材料本构)* | 覆盖 15 大官方模块的 Application Library 智能案例检索；整合电化学-流体传热传质（EC-CFD）四轴分类框架与析气电导率修正；材料温变/浓变非线性本构（$k(T), \mu(T), \sigma(c)$、Arrhenius、插值函数）与瞬态启动初值恢复。 | `scripts/find_examples.py`<br>`references/case-map.md`<br>`references/modeling-patterns.md`<br>`references/transient-startup-recovery.md` |
| **[comsol-mesh-engineering](./comsol-mesh-engineering)**<br>*(高精度网格工程)* | 边界层（BLM/`bndlayer`）后置插入形变抑制；尖角处理模式权衡（`nospecial` 纯四边形保持 vs `split` 扇形细分）；结构化网格细化拓扑保护铁律（严禁 `longest`，强制 `regular`）；过渡深度隔离（`transdepth = 1~2`）；网格质量门禁（Skewness / Growth Rate）。 | `scripts/comsol_mesh_helper.py`<br>`references/boundary-layer-tuning.md`<br>`references/mesh-type-selection.md` |
| **[comsol-mcp-automation](./comsol-mcp-automation)**<br>*(140/142 工具 MCP 深度执行终端)* | 依托 140（上游）/ 142（fork）项 MCP 工具实现全流程无头建模；模型全树递归审计与 Diff（`model_audit`/`model_diff`）；`/` 语法多层嵌套子特征与选择集写入（含 PR #27 几何/物理选择集写路径）；离线 `model_dossier` 秒级剖析 `.mph`；离线静态字典检索（291 物理场 / 1.9 万变量）；Physics Builder 自定义弱形式物理场生成。 | `scripts/probe_comsol_env.py`<br>`references/audit-write-tools.md`<br>`references/mcp-server.md` |
| **[comsol-live-monitor](./comsol-live-monitor)**<br>*(求解全流程实时监控)* | 恪守“零裸奔求解”铁律；注入 `ModelUtil.showProgress` 原生进度流；实时追踪 BDF 时间步长、Res/Jac/Sol 计数、分离组对数残差；内存水位预警与停滞/发散/OOM 自动诊断；生成高刷新 Web 动态监控看板（`solver_dashboard.html`）。 | `scripts/comsol_live_monitor.py`<br>`scripts/Start-ComsolMonitored.ps1`<br>`templates/run_template.py` |
| **[comsol-livelink-matlab](./comsol-livelink-matlab)**<br>*(MATLAB LiveLink 联合仿真)* | 通过 LiveLink for MATLAB（`mli`）无缝驱动 COMSOL；有限元刚度/质量/阻尼矩阵直接抽取（状态空间与降阶模型 ROM）；闭环智能优化算法挂载（`fmincon`、遗传算法 `ga`、代理模型）；支持共享服务器模式与 MCP 协同。 | `scripts/test_livelink_connection.m`<br>`references/matrix-extraction-and-rom.md`<br>`references/optimization-closed-loop.md` |

---

### 🚀 核心技术突破与工程创新

#### 1. 工业级全树控制与选择集闭环（PR #25 + PR #27 + PR #28）
针对原版 MCP Server 在复杂工业建模中“子特征不可写、选择集不可改、求解器不可调、离线查表难”的痛点，工具链已完成全链路闭环升级：
* **模型全树审计与差异比对 (Audit & Diff)**：`model_audit` 递归遍历全局模型树导出完整 JSON 与 Markdown 档案（展开全部子特征、隐藏选择集与启用状态）；`model_diff` 自动核对修改前后的节点级差异，彻底消除“盲改导致的漏改/误删”。
* **全树嵌套写入与选择集精准绑定 (Nested & Selection Write Paths)**：支持以 `/` 路径直接创建和操控多层嵌套子特征（如在二次电流分布 `es2` 下动态挂载反应 `es2/er1`）；结合 PR #27 新增的 `physics_set_interface_selection`、`physics_set_feature_selection`、`geometry_set_feature_selection` 与 `geometry_feature_delete`，打通了几何圆角/倒角点选择、物理场作用域限定及默认边界条件重绑定的最后一公里。
* **免 COMSOL 进程离线剖析与静态目录 (Session-Free Intelligence)**：
  * **`model_dossier`**（已合入上游 PR #28）：直接解析 `.mph`（ZIP 归档）内的 `dmodel.xml` 与 `usedlicenses.txt`，无需启动 COMSOL 进程即可秒级输出参数、物理场清单、研究拓扑与许可证依赖。
  * **`static_catalog_*`**：提取 291 种物理场接口、14,211 个特征类型、11.7 万条参数属性字典及 19,170 个物理场变量定义，离线校验类型与属性，将试错与 Token 消耗降低 90% 以上。
  * **`solver_recipe` & `knowledge_query`**（fork 扩展）：提供反编译级 CFD（伪时间推进 CFL/PID/Anderson）、电化学、传热与结构力学求解器配方及 14 键统一查询（内置内存缓存与离线 pytest CI 回归保障）。
* **Physics Builder 自定义物理场开发**：通过 `physicsbuilder_*` 工具链，直接依据弱形式方程模板生成 `.mphphb` 自定义物理场文件，并自动完成 COMSOL 偏好设置的排重与反斜杠转义注册。

---

### 🔧 跨机器环境变量约定 (Portability)

所有脚本与文档均遵循环境变量优先、自动探测兜底原则，无硬编码私有路径：

| 环境变量 | 作用 | 示例 |
| :--- | :--- | :--- |
| `COMSOL_ROOT` | COMSOL Multiphysics 安装根目录 | `C:\Program Files\COMSOL\COMSOL64\Multiphysics` |
| `SKILLS_ROOT` | 本技能包本地安装根目录 | `%USERPROFILE%\.agents\skills` |
| `COMSOL_KNOWLEDGE` | 离线逆向知识库目录（可选） | `<path-to-knowledge-dir>` |
| `COMSOL_MONITOR_ROOT` | 实时监控脚本目录（默认使用 `comsol-live-monitor/scripts`） | `%SKILLS_ROOT%\comsol-live-monitor\scripts` |
| `COMSOL_TEMP` | COMSOL 求解临时文件目录（避免系统盘写满） | `<fast-disk>\comsol_temp` |

---

### ⚡ 关键避坑与工业级设计准则

#### 规则 1：JVM 启动死锁修复（JPype + FastMCP/AnyIO）
> [!WARNING]
> FastMCP 会自动将同步工具（`@mcp.tool()`）调度到 `ThreadPoolExecutor` 子线程池执行。在 Windows 下，通过子线程调用 `jpype.startJVM()` 或 `mph.Client()` 会与主线程事件循环和标准 I/O 重定向冲突，导致 **JVM 永久卡死**在 `Starting Java virtual machine`。

**解决对策**：在 MCP 配置的 `env` 中设置 `COMSOL_MCP_PRESTART=1`（或在 `main()` 调用 `mcp.run()` 前于**主线程**预启动 `session_manager.start()`），绕过 AnyIO 子线程池死锁。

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
python "$env:SKILLS_ROOT\comsol-live-monitor\scripts\comsol_live_monitor.py" run worker_script.py --output-dir monitor_case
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

### 🧪 典型工作流示例 (140/142 工具闭环)

```text
[1. 离线预检] model_dossier("reactor_seed.mph")          # 免 COMSOL 秒级摸底
              static_catalog_search("secondary") / find_examples.py
      │
[2. 会话加载] comsol_start() -> model_load("reactor_seed.mph")
      │
[3. 改前审计] model_audit() -> 生成基准模型树 JSON / Markdown 档案
      │
[4. 精细写入] geometry_set_feature_selection("fil1", [3, 9], "point")
              physics_set_interface_selection("spf", [1])
              physics_feature_create("tcd", "ElectrodeReaction", parent="es2", dim=1)
              physics_set_feature_selection("tcd", "es2", [7])
              solver_feature_set("sol1", "t1", {"tlist": "range(0, 0.1, 10)"})
              function_create("Interpolation", table=..., funcname="U_neg")
      │
[5. 网格工程] geometry_build() -> boundary_layers 插入 (transdepth=1)
      │
[6. 监控求解] ModelUtil.showProgress() -> study_solve_async() + comsol_live_monitor
      │
[7. 核验后处] model_audit() -> model_diff() -> results_numerical_evaluate() / results_export_image()
```

---
---

## English Description

This repository open-sources a complete, production-grade toolchain and skill ecosystem designed for **COMSOL Multiphysics Automation and AI Agents (Antigravity, Claude Code, Codex, Cursor, etc.)**. It connects every stage of simulation engineering: **multiphysics design decisions, application library benchmarking, one-click environment setup, advanced mesh engineering, 140/142-tool MCP headless control with full model-tree auditing, real-time background solver monitoring, and MATLAB LiveLink co-simulation with closed-loop optimization**.

> [!NOTE]
> **🎉 Upstream Merger Progress (140 Upstream Tools / 142 Fork Tools)**
> Multiple major tool extensions have been officially merged into the upstream repository [wjc9011/COMSOL_Multiphysics_MCP](https://github.com/wjc9011/COMSOL_Multiphysics_MCP):
> - **[PR #25](https://github.com/wjc9011/COMSOL_Multiphysics_MCP/pull/25) (+32 tools)**: Full model-tree `model_audit`/`model_diff`, nested feature/solver/results write paths, 7 session-free `static_catalog_*` tools, and 3 `physicsbuilder_*` custom physics tools.
> - **[PR #27](https://github.com/wjc9011/COMSOL_Multiphysics_MCP/pull/27) (+4 tools)**: Selection write paths & geometry feature delete (`physics_set_feature_selection`, `physics_set_interface_selection`, `geometry_feature_delete`, `geometry_set_feature_selection`).
> - **[PR #28](https://github.com/wjc9011/COMSOL_Multiphysics_MCP/pull/28) (+1 tool)**: Session-free offline `.mph` inspector **`model_dossier`** merged into upstream main.
>
> Current scale: **140 tools in upstream main**, and **142 tools in the [fff-199/COMSOL_Multiphysics_MCP](https://github.com/fff-199/COMSOL_Multiphysics_MCP) fork** (adding `solver_recipe`, `knowledge_query`, in-memory static JSON caching, environment-variable portability, and offline pytest CI).

---

### 📂 Repository Structure & 6-Skill Lifecycle Matrix

The toolchain consolidates the simulation lifecycle into **6 high-cohesion skills** (the legacy `comsol-electrochem-fluid` skill has been fully merged into `comsol-physics-materials`, which is its strict superset):

| Module | Core Responsibility & Capabilities | Key Assets / Scripts |
| :--- | :--- | :--- |
| **[comsol-mcp-server-setup](./comsol-mcp-server-setup)** | Automated environment probing (COMSOL 6.3/6.4, Python, JVM), COMSOL bundled JRE detection, HuggingFace mirror injection, and stdio MCP registration into host configs. | `references/tool-catalogue.md`<br>`references/probe-patch.md` |
| **[comsol-physics-materials](./comsol-physics-materials)** | Application Library retrieval covering 15 official modules; unified Electrochemistry–Fluid Dynamics (EC-CFD) four-axis classification & Maxwell gas-bubble conductivity correction; nonlinear constitutive relations ($k(T), \mu(T), \sigma(c)$, Arrhenius, interpolation tables); transient startup recovery. | `scripts/find_examples.py`<br>`references/case-map.md`<br>`references/modeling-patterns.md`<br>`references/transient-startup-recovery.md` |
| **[comsol-mesh-engineering](./comsol-mesh-engineering)** | Boundary layer mesh (BLM/`bndlayer`) deformation suppression; corner handling trade-offs (`nospecial` quad preservation vs `split` fan triangulation); structured refinement rules (`regular` strictly required; `longest` forbidden for quads); transition depth isolation (`transdepth = 1~2`); mesh quality gates (Skewness / Growth Rate). | `scripts/comsol_mesh_helper.py`<br>`references/boundary-layer-tuning.md`<br>`references/mesh-type-selection.md` |
| **[comsol-mcp-automation](./comsol-mcp-automation)** | Industrial-grade execution terminal powered by 140 (upstream) / 142 (fork) MCP tools; exhaustive model-tree audit & diff (`model_audit`/`model_diff`); nested feature & selection write paths (`/` syntax + PR #27 selection tools); session-free `model_dossier` `.mph` inspection; offline static catalog query (291 interfaces, 19k variables); custom PDE generation via Physics Builder. | `scripts/probe_comsol_env.py`<br>`references/audit-write-tools.md`<br>`references/mcp-server.md` |
| **[comsol-live-monitor](./comsol-live-monitor)** | Enforces the "Zero Unmonitored Solves" rule; hooks native `ModelUtil.showProgress` log streams; tracks real-time BDF time steps, Res/Jac/Sol counters, segregated group linear residuals, memory footprint, and stall/divergence diagnostics; serves auto-refreshing Web dashboard (`solver_dashboard.html`). | `scripts/comsol_live_monitor.py`<br>`scripts/Start-ComsolMonitored.ps1`<br>`templates/run_template.py` |
| **[comsol-livelink-matlab](./comsol-livelink-matlab)** | Seamlessly drives COMSOL from MATLAB via LiveLink (`mli`); extracts finite element stiffness, mass, and damping matrices for state-space control and reduced-order models (ROM); connects closed-loop optimization (`fmincon`, `ga`, `surrogateopt`); supports shared-server co-execution with MCP. | `scripts/test_livelink_connection.m`<br>`references/matrix-extraction-and-rom.md`<br>`references/optimization-closed-loop.md` |

---

### ⚡ Critical Engineering Guidelines

1. **JVM Startup Deadlock Fix**: Set `COMSOL_MCP_PRESTART=1` (or pre-start the COMSOL session on the **main thread** before calling `mcp.run()`) to bypass AnyIO worker thread pool deadlocks on Windows.
2. **Zero Unmonitored Solves**: Never call unmonitored `.run()` or `sol.runAll()`. Always hook `ModelUtil.showProgress` and stream logs to `comsol_live_monitor`.
3. **Model Tree to PDE 1:1 Strict Mapping**: Eliminate hallucinations. Every physics node must map 1:1 to its geometric target, governing PDE / weak form, and physical mechanism.
4. **Mesh Refinement Topology Rule**: Use `regular` refinement for quad/hex structured elements; `longest` refinement destroys quad orthogonality by introducing split triangles.

---

### 📄 License & Attribution

* Released under the MIT License.
* Upstream COMSOL MCP Server: [wjc9011/COMSOL_Multiphysics_MCP](https://github.com/wjc9011/COMSOL_Multiphysics_MCP).
* Extended Fork (142 tools + offline CI & caching): [fff-199/COMSOL_Multiphysics_MCP](https://github.com/fff-199/COMSOL_Multiphysics_MCP).
