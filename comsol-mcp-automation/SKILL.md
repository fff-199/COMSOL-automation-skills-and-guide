---
name: comsol-mcp-automation
description: 'Use when the user wants to automate COMSOL Multiphysics on this Windows machine through an MCP server (140 upstream / 142 fork tools: geometry, physics, BCs, materials, mesh, solve, results, plus exhaustive model audit/diff, nested-feature/selection/geometry/solver/postprocessing write-paths, 7 session-free static_catalog_* tools, 3 custom physicsbuilder_* tools, and 3 simulation knowledge tools: model_dossier [upstream PR #28], solver_recipe, knowledge_query), MPh, Java export, or batch workflows: probe the local COMSOL environment, start or connect sessions, load or create models, change parameters, build geometry, assign physics or boundary conditions, mesh, solve, extract results, export artifacts, or search installed COMSOL documentation. Prefer this skill for direct automation and execution-path decisions between MCP server, MPh, Java export, and existing .mph batch runs. Combine with comsol-physics-materials when the task also needs physics interface selection, materials definition, or application library example matching, or comsol-mesh-engineering for advanced meshing.'
---

# COMSOL MCP Automation

## Quick Start

1. Probe the machine before assuming any COMSOL path, Python package, Java runtime, or local toolkit location.
2. Choose the runtime mode deliberately, in this priority order:
   - **MCP server (`wjc9011/COMSOL_Multiphysics_MCP`, 140 upstream tools; or `fff-199/COMSOL_Multiphysics_MCP` fork, 142 tools)** when the probe reports `registered_in_claude_json: true` (or registered in any active host config) - most complete path for from-scratch conversational automation (includes PR #25 audit/modify/static_catalog/physicsbuilder, PR #27 selection write paths & geometry feature delete, PR #28 session-free `model_dossier`, plus fork `solver_recipe` & `knowledge_query` — see references/mcp-server.md).
   - direct MPh control when MCP server is not registered but `mph` imports.
   - Java export plus `comsolcompile` or `comsolbatch` for GUI-validated models or when MPh's high-level API is too narrow.
   - existing `.mph` batch runs when the model is already stable and only inputs or outputs change.
3. **MANDATORY: Zero Unmonitored Solves (严禁裸奔求解)**: For ANY COMSOL solve (transient, stationary, parametric, or batch), NEVER call `.run()` or `sol.runAll()` without hooking native progress output. You MUST either:
   - (A) Inject in code before solving:
     ```python
     from com.comsol.model.util import ModelUtil
     progress_file = os.path.abspath(os.path.join(MONITOR_DIR, "progress.log"))
     os.makedirs(os.path.dirname(progress_file), exist_ok=True)
     ModelUtil.showProgress(str(progress_file))
     ```
   - (B) Or launch the script wrapped with `comsol_live_monitor.py run`:
     ```powershell
     python "<skills_root>/comsol-live-monitor/scripts/comsol_live_monitor.py" run your_script.py --output-dir monitor_case
     ```
   Always output the clickable local link `file:///.../solver_dashboard.html` to the user immediately after launching, ensuring real-time BDF time steps, Res/Jac/Sol counters, and linear/nonlinear residual curves are streamed from second 1.
4. **MANDATORY: Model Tree to PDE 1:1 Strict Mapping & Software Grounding (严禁随意发挥，必须完整呈现模型树节点与底层数学方程 1:1 映射)**:
   在对任何 COMSOL 模型进行解析、技术报告编制、文档沉淀或方案汇报时：
   - **绝对禁止空洞抽象、含糊其辞与未经底层验证的主观臆断**（严禁颠倒物理符号、严禁臆造不存在的特征）。
   - **必须提供完整的“COMSOL 模型树 GUI 节点 -> 底层数学控制方程 -> 真实物理机制”三层 1:1 映射解析**：
     1. **精确节点与内部 Tag 对齐**：明确列出每个物理场接口及其子特征（如 solid 下的线弹性材料 lemm1、热膨胀 thexp1、边界载荷 bndl1、辊支撑 rol1、自由 free1；c_pde 下的系数形式偏微分方程 cfeq1、零通量 zf1、通量/源 flux1；ec 下的固体中的电流守恒 cucn1、电绝缘 ins1、接地 gnd1、法向电流密度 cur1 等）；
     2. **作用几何实体**：明确注明作用的域（Domain）、边界（Boundary）、边（Edge）或点（Point）编号与物理几何位置；
     3. **底层数学偏微分方程与弱形式**：明确写出 COMSOL 在该节点上实际装配执行的控制方程（如将系数形式 PDE 的通用系数 $e_a, d_a, c, \alpha, \gamma, \beta, a, f$ 逐项代换还原为 Fick 第二定律 $\frac{\partial c_s}{\partial t} = \nabla \cdot (D_s \nabla c_s)$，将通量边界 $g = -j_{\rm loc}/F$ 还原为法拉第界面通量，将热膨胀 $dL = \varepsilon_{\rm chem}$ 还原为本征收缩应变 $\boldsymbol{\varepsilon}_{\rm in} = \varepsilon_{\rm chem}\mathbf{I}$）；
     4. **深层物理机理与工程必要性解释**：深入阐述边界条件的真实力学与电化学含义（如深入阐明为什么必须使用“辊支撑（Roller）”滑动镜面对称而绝对不能误用“固定约束（Fixed）”，固定约束如何因锁死横向泊松滑移而激发人造应力奇异性导致求解器发散；阐明电荷守恒与电流颈缩聚焦的物理机制）。
   - **闭环数据流拓扑图**：对于强非线性多物理场耦合，必须绘制 Mermaid 闭环数据流图，打通变量区（var）在各个物理场节点间的传递链路。
5. If the user is still deciding which COMSOL example or coupling family to start from, combine this skill with `comsol-physics-materials` first. If configuring or tuning boundary layers, structured quad/hex meshes, refinement, or mesh quality diagnostics, combine with `comsol-mesh-engineering`.
6. **For any existing complex model (multi-physics, nested features, many BCs): audit before you touch it.** Run `model_audit`, read the generated markdown report, verify every intended change afterwards with `model_audit` + `model_diff`. Never rely on `model_inspect` name lists alone — they hide nested sub-features, selections, and disabled features. See [references/audit-write-tools.md](references/audit-write-tools.md).
7. Keep four items explicit in every automation task:
   - model source
   - parameters to change
   - study or solve target
   - required outputs

## AI 仿真决策树（知识资产路由，2026-10-25 知识体系接入）

> 知识库根目录由环境变量 `%COMSOL_KNOWLEDGE%` 指定（导航 `00_总览.md`；数据在 `%COMSOL_KNOWLEDGE%\case数据\`）；未配置本地知识目录时，直接调用免会话 MCP 工具（`static_catalog_*` / `model_dossier` / `solver_recipe` / `knowledge_query`）。
> **离线 CLI 快捷方式**：`python "%COMSOL_KNOWLEDGE%\case数据\scripts\ai_knowledge.py" <key> [query]` 一步查全部知识资产（14 个 key：variables/expr_funcs/cfd_recipe/ec_recipe/material_map/...），无需启动 COMSOL。
> 原则：**先查静态知识，再动 COMSOL**——类型/属性/变量/配方全部可离线校验，禁止凭记忆臆造。

| 场景 | 动作（按序） |
|---|---|
| 建物理场前 | MCP `static_catalog_search(关键词)` 验类型名（291 接口+license）→ `static_catalog_features(接口)` 拿特征树+属性默认值（117,640 条） |
| 设特征属性前 | `static_catalog_properties(layer, type)`（geom135/mesh46/sol20+85/study79…）或 features 树内 props |
| 写后处理表达式前 | `static_catalog_variables(query, module)`（19,170 变量定义）+ `%COMSOL_KNOWLEDGE%\case数据\expression_functions.json`（165 内置函数签名） |
| 不收敛排障 | 先读 `%COMSOL_KNOWLEDGE%\case数据\CFD_solver_recipe.md`（伪时间 CFL/PID/Anderson、两相 segaacc）或 `EC_solver_recipe.md`（tcd: initstep=1/maxiter5/pardiso+mumpsalloc）——对照"官方设计点"再动手；几何容差 auto 实际值 = 尺寸×1e-10（build 后 usedrepairtol 可读回） |
| 收到未知 .mph | 优先调用免进程 MCP 工具 `model_dossier(<模型路径>)`（或运行 `offline_mph_reader.py <模型>`）秒出档案（参数/物理×目录交叉/研究拓扑/材料/license），不必先起 COMSOL |
| 选材料/配材料 | `%COMSOL_KNOWLEDGE%\case数据\material_requirement_map.json`（物理类→mat.X 需求→供给模型）+ `material_lib_map.json`（17 官方库；battery_lib 石墨带 OCV 插值） |
| 批量/扫掠选型 | `%COMSOL_KNOWLEDGE%\case数据\orchestration_map.json`：Parametric=进程内（快、共死）；**BatchSweep=每参数点独立 comsolbatch.exe + -recover 断点续跑**；sweeptype=sparse=稀疏网格 DOE |
| 非标准物理 | MCP `physicsbuilder_generate → register → 重启会话 → physics().create`（Poisson 实测解析解 5 位命中）；写耦合范本看 `coupling_wiring.json`（arg.X_here 约定） |
| 几何疑难 | `%COMSOL_KNOWLEDGE%\case数据\geometry_map.json`（135 特征/16 类+属性）；零件复用=`geom().load([tag],file,[partTags])+PartInstance`；Form Union 规则：Part/WorkPlane 不自动建对 |
| LiveLink/外部几何 | `livelink_responder.py`（ZIP 协议：exportinfo+sync<N>/parameters.txt+dwg/sat/x_t；GUI 两击流程） |
| 风险预检 | license 组合 71 种可预判（physics.xml）；大模型客户端 -Xmx 调大；求解必挂 live-monitor（Zero Unmonitored Solves） |

知识来源与更多细节：`00_总览.md` → 十九章认知总结（E-001~E-026 证据链在 case数据\evidence\）。

## Workflow

### 1. Probe the local environment first

Run the bundled probe script:

```powershell
python "$env:SKILLS_ROOT\comsol-mcp-automation\scripts\probe_comsol_env.py"
python "$env:SKILLS_ROOT\comsol-mcp-automation\scripts\probe_comsol_env.py" --json
```

`SKILLS_ROOT` is this skill pack's root (set it before use; typically `%USERPROFILE%\.agents\skills`).

If `python` is not on `PATH`, use the full interpreter path instead of the literal `python` command.

Use the probe results to answer these questions before you automate anything:

- Is COMSOL installed on this machine, and where is the best root path?
- Is the **wjc9011 COMSOL MCP server** registered in `~/.claude.json` (`mcp_server.registered_in_claude_json`)?
- Is `mph` importable in the current Python environment?
- Is Java available - either on PATH/JAVA_HOME, or as the COMSOL-bundled JRE under `<root>/java/win64/jre/bin/java.exe` (`java.source == comsol_bundled_jre`)?
- Are COMSOL docs and the application library present under the detected root?
- Is there an existing local automation repo or toolkit worth reusing?

If `java.available` is false but a COMSOL root was detected, tell the user the bundled JRE path so they can set `JAVA_HOME` or call it directly - do not claim Java is unavailable.

If COMSOL is not detected, stop guessing paths and ask the user for the install root or model location.

### 2. Choose the execution path

Read [references/runtime-modes.md](references/runtime-modes.md) and pick the lightest path that matches the task.

Default path selection:

- Use the MCP server when the probe reports `mcp_server_ready` and the task is from-scratch conversational modeling.
- Use direct MPh control when the MCP server is not registered but the user wants scripted model edits, sweeps, or result extraction and `mph` is available.
- Use Java export when the model has already been validated in COMSOL Desktop and reproducing exact tags, selections, or couplings matters more than fast iteration.
- Use `.mph` batch runs when the model already works and only parameters, studies, or export targets need to change.

### 3. Use the MCP server or direct MPh sequence when possible

If the MCP server is registered, prefer MCP tool calls (`comsol_start`, `model_create`, `geometry_add_block`, `physics_add_*`, `mesh_create`, `study_solve`, `results_evaluate`) as listed in [references/mcp-server.md](references/mcp-server.md). These tools handle the full pipeline without writing code (140 upstream tools / 142 fork tools; includes `static_catalog_*`, `physicsbuilder_*`, `model_dossier`, PR #27 selection write tools, plus fork `solver_recipe` and `knowledge_query`; active after the host reconnects its MCP session).

For nested physics features (e.g. electrode reactions under an ElectrodeSurface), selection reassignment (`physics_set_feature_selection`, `physics_set_interface_selection`, `geometry_set_feature_selection`, `geometry_feature_delete`), solver configuration details, and postprocessing node creation, use the write-path tools — `physics_feature_create/_set/_toggle`, `solver_feature_set`, `results_node_create` — documented in [references/audit-write-tools.md](references/audit-write-tools.md). Find exact feature-type and property names via `static_catalog_*` or by exporting Java from a GUI-built example (`model_export_java`), never from memory.

If MPh is the only option, drop to `model.java` for boolean ops, physics interface registration, materials, named selections, and mesh sequences - these are not stable in MPh's high-level API.

Read [references/workflow.md](references/workflow.md) for the detailed loop.

The canonical order is:

1. start or connect to a COMSOL session
2. load an existing model or create a new one
3. set parameters before rebuilding geometry
4. build geometry, add or inspect physics, and regenerate the mesh
5. solve the intended study - **MANDATORY RULE**: NEVER launch an unmonitored solve. Every solve script MUST hook native progress via `ModelUtil.showProgress(...)` or be executed with `comsol_live_monitor.py run ...`. This ensures real-time BDF time step tables, linear/nonlinear residuals (Res/Jac/Sol/LinErr/LinRes), and the auto-refreshing HTML dashboard (`solver_dashboard.html`) are streamed from the very first second.
6. evaluate or export results
7. save a versioned artifact if the state should be kept

If the user mentions MCP tools explicitly, mirror that same order with tool calls like `comsol_start`, `model_load`, `param_set`, `geometry_build`, `mesh_create`, `study_solve`, and `results_evaluate`.
If the user wants plain Python automation, mirror the same order through `mph.Client` and `model` methods.

### 4. Prefer Java export for fragile GUI-built models

Use Java export when one or more are true:

- the geometry tree is large or selection-sensitive
- the model depends on tags, named selections, or couplings that are tedious to recreate by hand
- a working Desktop model already exists
- the user needs a durable scripted baseline for future edits

Recommended path:

1. validate the `.mph` interactively in COMSOL Desktop
2. export Java from the validated model
3. patch the generated Java minimally instead of rewriting it from scratch
4. compile and run it through the local COMSOL toolchain
5. move parameter sweeps and output harvesting around that validated baseline

### 5. Use `.mph` batch mode for stable repeat runs

Prefer batch mode over rebuilding the full model if:

- the geometry and physics are already correct
- the task is a parameter sweep, study rerun, or export refresh
- the user cares more about throughput than interactive edits

In that path, preserve the baseline model, vary only the intended knobs, and keep outputs and run metadata predictable.

### 6. Use docs and knowledge only as needed

Read [references/mph-mcp-gotchas.md](references/mph-mcp-gotchas.md) when you hit API or execution edge cases.

For documentation:

- prefer the installed COMSOL docs under the detected COMSOL root
- use `pdf_search` to query the local PDF knowledge base (chunk count and PDF count vary by machine; verify via `pdf_search_status`; see `references/mcp-server.md` § "Data paths")
- do not copy entire manuals into the skill; keep the skill lightweight and path-driven

### 7. Troubleshoot systematically

- If `mph` is missing but COMSOL exists, suggest installing `mph` in the active Python environment before writing a large wrapper.
- If direct scripting becomes fragile because of tags or selections, fall back to Desktop validation plus Java export.
- If boundary selections break after geometry edits or boolean operations, rebuild or re-inspect those selections before assuming the physics API is wrong.
- If long solves need progress, cancellation, or remote execution, prefer an async or batch path instead of blocking local scripting, and attach `comsol-live-monitor` to the detached run for live BDF/residual dashboards and stall adjudication (its `solve-acceptance-gates` reference governs when a stalled run may be stopped or rebuilt).
- If the task starts with "which example should I adapt", hand off that decision to `comsol-physics-materials` before automating.

## References

- Read [references/mcp-server.md](references/mcp-server.md) for the MCP tool catalogue (140 upstream tools incl. PR #25/#27/#28; 142 tools in the extended fork with `solver_recipe` + `knowledge_query`), install steps, known limitations, and the field known-issues traps (#2 multi-stage dataset default, #3 sync-solve deadlock, #4 non-editable-selection errors).
- Read [references/audit-write-tools.md](references/audit-write-tools.md) for the audit/diff/write-path workflow (`model_audit`, `model_diff`, `model_export_java`, `geometry_boundary_info`, `physics_feature_*`, `physics_set_*_selection`, `geometry_feature_delete`, `geometry_set_feature_selection`, `solver_feature_*`, `results_node_*`) — mandatory before/after modifying complex models, plus the client-API gotchas and offline regression test conventions.
- Read [references/runtime-modes.md](references/runtime-modes.md) to choose between MCP server, direct MPh, Java export, and `.mph` batch runs.
- Read [references/workflow.md](references/workflow.md) for the end-to-end automation sequence and handoff points.
- Read [references/mph-mcp-gotchas.md](references/mph-mcp-gotchas.md) for common MPh and MCP implementation pitfalls (StoreSolution dataset binding trap, mass flux vs molar flux units, stiff segregated solver maxsegiter tuning, material input scope, CFD 3D velocity volume vs streamline/slice visibility, COMSOL 6.2/6.3 modern InletBoundary/OutletBoundary deprecation upgrade, Fluent vs COMSOL CHT setup paradigm, and Form Union coplanar boundary merging).
- Read [references/comsol-native-plotting.md](references/comsol-native-plotting.md) for COMSOL native postprocessing and image export with the official COMSOL logo, anisotropic view scaling (1:15 for thin membranes/channels), and model persistence under GUI Results.
- Read [references/inspection-gotchas.md](references/inspection-gotchas.md) for verifying real physics settings stored in `.mph` files (vector property blind spots, XML extraction, hardcoded uncoupling audit, long transient solves on Windows, MPh inner-index and dataset-mapping traps, interface-level `.prop()` accessor for turbulence-model switches, boundary-variable evaluation limits, mesh–wall-treatment y+ consistency check, radial concentration-profile diagnosis, isActive/disabled-feature gating, dormant-property false-alarm avoidance in MassActionLaw kinetics).
- Combine with `comsol-live-monitor` (`%SKILLS_ROOT%\comsol-live-monitor\SKILL.md`, toolkit root from `COMSOL_MONITOR_ROOT`) for real-time progress parsing, BDF step tracking, Segregated residual plotting, and HTML dashboard serving during execution.



---

## 必遵核心规范：模型树节点与底层偏微分方程 1:1 严格映射规范 (Model Tree to PDE 1:1 Mapping Protocol)

在任何向用户输出的报告、Markdown 文档或代码解析中，对于 COMSOL 模型的物理场设置，**必须严格提供以下 1:1 对齐映射表与深入机理解析**：

```markdown
### 模型树全景节点与物理方程 1:1 对齐映射表
| 物理场接口 | COMSOL 节点名称 | 内部 Tag | 作用几何域 / 边界 | 底层控制方程 / 边界弱形式 | 核心物理意义与微观工程机制 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **固体力学 (`solid`)** | 线弹性材料 1 | `lemm1` | 域 1, 2 | $\boldsymbol{\sigma} = \mathbf{C} : (\boldsymbol{\varepsilon} - \boldsymbol{\varepsilon}_{\rm in})$ | 各向同性弹性本构与模量失配 |
| | ↳ 热膨胀 1 | `thexp1` | 域 1 | $\boldsymbol{\varepsilon}_{\rm in} = \varepsilon_{\rm chem}\mathbf{I}, \ \mathrm{dL} = \varepsilon_{\rm chem}$ | 伪热应变法载入各向同性化学收缩特征应变 |
| | 辊支撑 1 | `rol_bot` | 边界 2, 5 | $\mathbf{u} \cdot \mathbf{n} = 0, \ \sigma_{xy} = 0$ | 镜面对称无摩擦滑移，允许横向泊松自由变形 |
| **偏微分方程 (`c_pde`)** | 系数形式偏微分方程 1 | `cfeq1` | 域 1 | $d_a \frac{\partial c_s}{\partial t} + \nabla \cdot (-c \nabla c_s) = 0$ | $d_a=1, c=D_s$ 退化为 Fick 第二扩散定律 |
| | 通量/源 1 | `flux1` | 边界 7 | $-D_s \nabla c_s \cdot \mathbf{n} = -j_{\rm loc}/F$ | 电化学反应流密与锂抽提摩尔通量法拉第守恒 |
| **电流 (`ec`)** | 固体中的电流守恒 1 | `cucn1` | 域 2 | $\nabla \cdot (-\kappa_{\rm SE}\nabla V) = 0$ | 单离子超离子导体稳态电中性 Laplace 方程 |
| | 法向电流密度 1 | `cur1` | 边界 7 | $-\mathbf{n} \cdot \mathbf{J} = j_{\rm loc}$ | 异质界面电荷注入与导电颈缩聚焦 |
```

### 编写核心准则 (Strict Grounding in Software Documentation)
1. **绝不随意发挥与主观臆测**：所有列出的方程必须与 COMSOL 官方数学文档完全一致，严禁写出软件底层不支持或不匹配的假想公式。
2. **严密核实物理符号**：例如脱锂体积收缩系数必须严格保证 $\varepsilon_{\rm chem} < 0$，严防正负号反转导致虚假膨胀。
3. **深入机理解释（为什么这样设？）**：必须解释每个边界条件的力学/物理必要性（如为什么底面必须用“辊支撑”而绝不能用“固定约束”，固定约束如何锁死横向滑移引发虚效应力奇异性导致发散）。
