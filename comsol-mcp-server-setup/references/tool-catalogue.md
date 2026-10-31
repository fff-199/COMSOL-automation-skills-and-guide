# wjc9011 COMSOL MCP Server — Tool Catalogue

Full list of tools exposed by the server: 103 upstream (0f6b2c5, incl. 10 electrochemistry_* + acoustics/PDE additions) + 22 fork-added = **125** (fff workstation, merged 2026-10-18). Group names match the source tree under `src/tools/`.

## Session (4)
- `comsol_start` — launch local COMSOL client
- `comsol_connect` — attach to a remote COMSOL server
- `comsol_disconnect` — close session
- `comsol_status` — session info

## Model (9)
- `model_load` — open `.mph`
- `model_create` — initialize blank model
- `model_save` / `model_save_version`
- `model_list`, `model_set_current`, `model_clone`, `model_remove`, `model_inspect`

## Geometry (14)
- primitives: `geometry_add_block`, `_cylinder`, `_sphere`, `_rectangle`, `_circle`
- boolean: `geometry_boolean_union`, `geometry_boolean_difference`
- import / build: `geometry_import` (CAD), `geometry_build`
- introspection: `geometry_list`, `geometry_list_features`, `geometry_get_boundaries`
- generic: `geometry_create`, `geometry_add_feature`

## Physics (16)
- specific add: `physics_add_heat_transfer`, `_laminar_flow`, `_electrostatics`, `_solid_mechanics`
- guided: `physics_interactive_setup_heat`, `_setup_flow`
- generic: `physics_add`, `physics_remove`, `physics_list`, `physics_list_features`, `physics_get_available`
- BCs / materials: `physics_configure_boundary`, `physics_set_material`, `physics_setup_heat_boundaries`, `physics_boundary_selection`
- coupling: `multiphysics_add`

## Mesh (3)
- `mesh_create`, `mesh_list`, `mesh_info`

> Note: shallow surface. For swept meshes, boundary layers, or named-size mesh sequences, fall back to Java export.

## Study & Solve (8)
- sync: `study_solve`
- async: `study_solve_async`, `study_get_progress`, `study_cancel`, `study_wait`
- introspection: `study_list`, `solutions_list`, `datasets_list`

## Results & Export (9)
- evaluate: `results_evaluate`, `results_global_evaluate`
- export: `results_export_data`, `results_export_image`
- introspection: `results_plots_list`, `results_exports_list`
- indexing helpers: `results_inner_values` (time-dependent), `results_outer_values` (sweeps)

## Knowledge (8)
- `docs_get`, `docs_list`, `physics_get_guide`
- `troubleshoot`, `modeling_best_practices`
- `pdf_search`, `pdf_search_status`, `pdf_list_modules`
  - Chunk 数、PDF 数随机器变化 — 以 `pdf_search_status` 实测为准(本机 36,798 chunks,51 个模块手册目录,**无** Application Gallery 教程 PDF)
  - 数据路径 ⚠️ 本机专用,跨机器需重新探测 — 见 `comsol-mcp-automation/references/mcp-server.md` § "Data paths"

## Electrochemistry (10) — upstream since 0f6b2c5, verified on live COMSOL 6.3.0.290

| Tool | Purpose |
|---|---|
| `electrochemistry_get_interfaces` | List the 26 verified interface types (battery / current distribution / corrosion / electrodeposition / fuel cell / electroanalysis / shell-BEM-pipe) |
| `electrochemistry_get_feature_types` | Verified feature types of one interface, incl. dimensions and subfeatures |
| `electrochemistry_add_interface` | Add a verified interface (`LithiumIonBatteryMPH`, `LumpedBattery`, `SecondaryCurrentDistribution`, ...) |
| `electrochemistry_list_features` | Inspect features with actual COMSOL types (`getType()`) |
| `electrochemistry_add_feature` | Create any verified feature, incl. subfeatures via `parent_feature` (singletons reuse defaults) |
| `electrochemistry_set_feature_selection` | Assign domains/boundaries/edges/points or named selection |
| `electrochemistry_list_interface_properties` / `_set_interface_properties` | Interface-level property groups — battery main settings live here (`BatterySettings`: `Q_cell0`, `SOC_cell0`, `I_app` negative=discharge, `OperationMode`) |
| `electrochemistry_list_feature_properties` / `_set_feature_properties` | Feature props; rejected names reported explicitly |

Registry = offline `src/tools/electrochemistry_data.py` (26 interfaces / 688 feature types / 621 subfeatures; design_only_types flagged). ⚠️ Verified on COMSOL 6.3.0.290 only — on 6.4 treat names as candidates and confirm via `electrochemistry_list_feature_properties`. Worked example: `docs_get("electrochemistry")` → 18650 cell 1C discharge.

## Acoustics & PDE additions (upstream since 0f6b2c5)

`physics_add_acoustics`, `physics_add_pressure_acoustics`, `physics_configure_acoustic_boundary`, `physics_setup_acoustic_boundaries`, `physics_get_acoustic_boundary_conditions`, `physics_add_coefficient_form_pde`, `physics_add_general_form_pde`, `physics_add_weak_form_pde`, `physics_configure_pde_boundary`, `physics_setup_pde_boundaries`, `physics_get_pde_boundary_conditions`, plus `geometry_create_box_selection` / `geometry_create_side_selections` and `mesh_create_sequence`.

## Canonical call sequence for from-scratch builds

```
comsol_start
  -> model_create
  -> [geometry_add_*  ... -> geometry_boolean_*  -> geometry_build]
  -> [physics_add_* | multiphysics_add]
  -> physics_configure_boundary  (per-BC)
  -> physics_set_material
  -> mesh_create
  -> study_solve  |  study_solve_async + study_get_progress + study_wait
  -> results_evaluate  |  results_export_data  |  results_export_image
  -> model_save  |  model_save_version
```

## Audit & Write-path (22) — added 2026-10-11, local fork only

> 这些工具是 fork 新增的（共 35 个自有新增（+ model_dossier, solver_recipe, knowledge_query）：4 audit + 18 modify + 7 static_catalog + 3 physicsbuilder），上游 wjc9011 仓库没有。需重连 MCP 会话后生效。
> - **导出机（用户 fff 工作站，COMSOL 6.3）**：仓库 `D:\VScode file\github\COMSOL_Multiphysics_MCP`，安装于 `D:\PYTHON314\Scripts\comsol-mcp.exe`，已部署 138 工具。
> - **目标机（用户 F30018260002 工作站，COMSOL 6.4）**：仓库 `C:\Users\F30018260002\code\COMSOL_Multiphysics_MCP`，增量包在 `E:\comsol-mcp-fork\`，已部署 138 工具。
> 核心逻辑在 `src/tools/audit.py`、`src/tools/modify.py`、`src/tools/static_catalog.py` 与 `src/tools/physicsbuilder.py`，模块级函数可脱离 MCP 直接测试。

### 审计(读侧,防"AI 探查遗漏")
- `model_audit` — 穷举模型树(按 tag):全属性(含默认值)、嵌套子特征、边界实体号、
  ⛔禁用标记、求解器全树;落盘 JSON+MD,返回统计;`sections` 可过滤(如 `['physics','studies']`)
- `model_diff` — 两份审计 JSON 结构化 diff:增删节点/属性 + 属性值变化(旧→新)。
  实测精度:只改一个参数时报告"0 增 0 删 1 变化",连 `dset1:hasbeenevaluated` 标志位翻转都能捕获
- `model_export_java` — 导出 .java + 自动生成 `_readable.java`(\uXXXX 已解码)。
  ⚠️ .java 导出可能含历史状态重放(同一属性 set 多次,最后一次生效),看"现状"用 model_audit
- `geometry_boundary_info` — 包围盒 + 长度单位 + 每条边邻接域(`getAdj(1,2)`);
  每边精确长度 client API 不暴露(工具内已注明)

### 写路径(补齐嵌套/求解器/后处理)
- 物理场特征(嵌套任意深度,路径如 `es2/er1`):
  `physics_feature_info` / `physics_feature_create`(支持 parent 嵌套、dim、选择集、初始属性)
  / `physics_feature_set`(数组属性传 list,label 特殊处理,自动回读验证)
  / `physics_feature_toggle` / `physics_feature_delete`
- 求解器配置: `solver_feature_list` / `solver_feature_set`(如 `sol3`/`t1` 的 `maxstepbdf`) / `solver_feature_toggle`
- 后处理节点(numerical/dataset/export/table CRUD):
  `results_node_create` / `results_node_set` / `results_node_delete` / `results_numerical_evaluate`
- 任意坐标求值(mphinterp 等价物): `results_interpolate`
- 材料与函数(从零建电池材料,2026-10-11 第二批新增):
  `function_create` / `function_set` / `material_create` / `material_set` / `material_delete`
  - **OCV 曲线**:`function_create('Interpolation', table=[[x,y],...], funcname='U_neg',
    properties={'fununit':'1[V]','interp':'cubicspline'})` — C2 连续,严禁常数 OCV
  - **材料属性组**:`material_create(property_groups={'def':{'density':...},
    'pgLiion':{'Ds':'3.3e-14[m^2/s]','Uocv':'U_neg(soc)'}})`,组值可引用插值函数
  - client API 坑:material().create 只认**两参数** `create(tag,'Common')`;
    Interpolation 的 `source` 合法值是 `table`(不是 user),`interp` 用 `cubicspline`
  - liion 接口的标准组名/属性名:先 `model_export_java` 一个 GUI 材料照抄
  - 输入坐标 **SI 米**(几何 mm 制自动换算);实现为全场求值 + scipy 客户端插值,
    绕开 COMSOL 服务端 at()/Interp 的框架兼容坑(实测 at2 在部分模型上"找不到源点")
  - 实测:cCu=564 mol/m³、phil=-0.33 V @ (0,-0.7 m);网格外点返回 null

### 已升级
- `physics_list_features` — 现在递归子特征 + 选择集实体号 + 启用状态;label/tag 均可查;
  `include_details=True` 带全属性

### 标准防遗漏闭环
```
model_audit(改前) → 修改(任写工具/GUI) → model_audit(改后) → model_diff → 核对
```

### 已知 API 坑(写代码时注意)
- client API 的 feature 对象**没有 `.get()`**;读属性必须 `from mph.node import get`
  (getValueType + 类型化 getter)
- 节点遍历按 **tag**,不要按本地化 label(中文环境不稳)
- 本仓库 python 包名就是 `src`(`packages=["src"]`,import `src.tools.audit`)
- 改 MCP 代码先跑自包含回归测试 `tests/test_modify.py` (+ `test_interp.py`), 全绿再同步真仓库

## Simulation Knowledge Tools (3) — added 2026-10-26 (v6.5)

这些工具是完全**离线免会话**的仿真知识检索与模型诊断工具（不需要 COMSOL 进程与 license）：

- `model_dossier(model_path)` — **免 COMSOL 秒级解析 .mph**：利用 .mph 为 ZIP 归档的特性，直接解压解析 `dmodel.xml` 与 `usedlicenses.txt`，瞬间提取模型内全部全局参数（expressions）、物理场标签与特征类型计数（自动比对 static_catalog 校验合法性与依赖模块 license）、研究拓扑结构（Study steps）、二进制解块清单。
- `solver_recipe(family)` — **官方反编译求解器配方**：提取自官方 `AutoSolverSuggestion` 反编译源码。支持 `cfd`（伪时间推进 CFL 初始 5/目标 10000、PID P=0.65/D=0.15/I=0.15、Anderson 加速阈值 9000、两相流分离解法 segaacc 维数 5/混合 0.9/延迟 1）、`ec`（电化学初始步长 1 / PARDISO / MUMPS 内存扩容）、`heat`（传热放射/对流 aacc 加速、Saamg 预条件）、`sme`（结构力学通用无阻尼起步对照）。
- `knowledge_query(key, query, limit)` — **14 键知识统一查询接口**：一键查询底层静态目录与求解器配方，支持的 key 包含：`geometry_map`, `mesh_map`, `results_map`, `orchestration_map`, `material_requirement_map`, `material_lib_map`, `discretization_index`, `expression_functions`, `physics_variables`, `coupling_wiring`, `mph_dmodel_schema`, `CFD_solver_recipe`, `EC_solver_recipe`, `Heat_SME_solver_recipe`, `mph_binary_format`。
