# COMSOL MCP Server — Full Tool Catalogue (140 Upstream / 142 Fork)

Full list of tools exposed by the server, grouped to match the source tree under `src/tools/` and `src/knowledge/`:

- **Upstream `wjc9011/COMSOL_Multiphysics_MCP` (`main` after PR #25, PR #27, PR #28)**: **140 tools**
  - Baseline (`0f6b2c5`, incl. 10 `electrochemistry_*` + Acoustics/PDE): **103 tools**
  - PR #25 (`fff-199/main`, 2026-10-31): **+32 tools** (4 audit + 18 modify + 7 `static_catalog_*` + 3 `physicsbuilder_*`) → **135**
  - PR #27 (`haishan97/feat/selection-write-tools`, 2026-11-21): **+4 tools** (selection write paths + geometry feature delete) → **139**
  - PR #28 (`fff-199/feat/model-dossier`, 2026-12-07): **+1 tool** (`model_dossier` offline `.mph` inspector) → **140**
- **Extended Fork `fff-199/COMSOL_Multiphysics_MCP`**: **142 tools** (+2 simulation knowledge tools: `solver_recipe`, `knowledge_query`, plus in-memory JSON caching, env-var path portability, and offline pytest CI).

---

## 1. Session (`src/tools/session.py`, 4)
- `comsol_start` — launch local COMSOL client
- `comsol_connect` — attach to a remote COMSOL server
- `comsol_disconnect` — close session
- `comsol_status` — session info

## 2. Model (`src/tools/model.py`, 11)
- `model_load` — open `.mph`
- `model_create` — initialize blank model
- `model_create_component`, `model_list_components` — component management
- `model_save`, `model_save_version` — save & versioned save
- `model_list`, `model_set_current`, `model_clone`, `model_remove`, `model_inspect`

## 3. Parameters (`src/tools/parameters.py`, 5)
- `param_get`, `param_set`, `param_list`
- `param_sweep_setup`, `param_description`

## 4. Geometry (`src/tools/geometry.py`, 15)
- primitives: `geometry_add_block`, `_cylinder`, `_sphere`, `_rectangle`, `_circle`
- boolean: `geometry_boolean_union`, `geometry_boolean_difference`
- import / build: `geometry_import` (CAD), `geometry_build`
- selections: `geometry_create_box_selection`, `geometry_create_side_selections`
- introspection: `geometry_list`, `geometry_list_features`
- generic: `geometry_create`, `geometry_add_feature`

## 5. Physics (`src/tools/physics.py`, 29)
- specific interfaces: `physics_add_heat_transfer`, `_laminar_flow`, `_electrostatics`, `_solid_mechanics`
- acoustics & PDE: `physics_add_acoustics`, `physics_add_pressure_acoustics`, `physics_configure_acoustic_boundary`, `physics_setup_acoustic_boundaries`, `physics_get_acoustic_boundary_conditions`, `physics_add_coefficient_form_pde`, `physics_add_general_form_pde`, `physics_add_weak_form_pde`, `physics_configure_pde_boundary`, `physics_setup_pde_boundaries`, `physics_get_pde_boundary_conditions`
- guided setup: `physics_interactive_setup_heat`, `_setup_flow`, `physics_setup_heat_boundaries`, `physics_setup_flow_boundaries`
- generic & BCs: `physics_add`, `physics_remove`, `physics_list`, `physics_list_features` *(upgraded: recursive subfeatures + selections + enabled state)*, `physics_get_available`, `physics_configure_boundary`, `physics_set_material`, `physics_boundary_selection`, `geometry_get_boundaries`
- coupling: `multiphysics_add`

## 6. Electrochemistry (`src/tools/electrochemistry.py`, 10)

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

Registry = offline `src/tools/electrochemistry_data.py` (26 interfaces / 688 feature types / 621 subfeatures; `design_only_types` flagged). On COMSOL 6.4+, confirm candidate names via `electrochemistry_list_feature_properties`. Worked example: `docs_get("electrochemistry")` → 18650 cell 1C discharge.

## 7. Mesh (`src/tools/mesh.py`, 4)
- `mesh_list`, `mesh_create_sequence`, `mesh_create`, `mesh_info`

> Note: shallow surface. For swept meshes, boundary layers, or named-size mesh sequences, fall back to Java export or `comsol-mesh-engineering`.

## 8. Study & Solve (`src/tools/study.py`, 9)
- creation / sync solve: `study_create`, `study_solve`
- async solve: `study_solve_async`, `study_get_progress`, `study_cancel`, `study_wait`
- introspection: `study_list`, `solutions_list`, `datasets_list`

## 9. Results & Export (`src/tools/results.py`, 8)
- evaluate: `results_evaluate`, `results_global_evaluate`
- export: `results_export_data`, `results_export_image`
- introspection: `results_plots_list`, `results_exports_list`
- indexing helpers: `results_inner_values` (time-dependent), `results_outer_values` (sweeps)

## 10. Knowledge & PDF Search (`src/knowledge/embedded.py`, 8)
- `docs_get`, `docs_list`, `physics_get_guide`
- `troubleshoot`, `modeling_best_practices`
- `pdf_search`, `pdf_search_status`, `pdf_list_modules` *(chunk count and PDF count vary per machine; verify via `pdf_search_status`)*

## 11. Audit & Diff (`src/tools/audit.py`, 4) — upstream via PR #25
- `model_audit` — 穷举模型树（按 tag）：全属性（含默认值）、嵌套子特征、边界实体号、⛔禁用标记、求解器全树；落盘 JSON + MD，返回统计；`sections` 可过滤（如 `['physics', 'studies']`）
- `model_diff` — 两份审计 JSON 结构化 diff：增删节点 / 属性 + 属性值变化（旧→新）
- `model_export_java` — 导出 `.java` + 自动生成 `_readable.java`（`\uXXXX` 已解码；自动创建父目录并回显 `output_path_raw_received`）
- `geometry_boundary_info` — 包围盒 + 长度单位 + 每条边邻接域（`getAdj(1,2)`）

## 12. Write-Path & Selection Tools (`src/tools/modify.py`, 22) — upstream via PR #25 (18) + PR #27 (4)
- **物理场特征 CRUD（嵌套任意深度，路径如 `es2/er1`，5 个）**：
  `physics_feature_info` / `physics_feature_create`（支持 parent 嵌套、dim、选择集、初始属性）/ `physics_feature_set`（数组属性传 list，label 特殊处理，自动回读验证）/ `physics_feature_toggle` / `physics_feature_delete`
- **选择集写入与几何特征删改（4 个，PR #27 新增）**：
  - `physics_set_feature_selection(physics_name, feature_path, selection, model_name)` — 修改已有物理场特征（含嵌套路径）的几何选择集（实体号列表 / `'all'` / 命名选择集 tag）
  - `physics_set_interface_selection(physics_name, selection, model_name)` — 设置整个物理场接口的求解域选择集（如将流体接口限定在流体域）
  - `geometry_set_feature_selection(feature_tag, selection, selection_group, component_name, geometry_name, model_name)` — 设置几何特征实体选择集（如 `Fillet`/`Chamfer` 的 `selection_group='point'`）
  - `geometry_feature_delete(feature_tag, component_name, geometry_name, model_name)` — 删除误建几何特征并继续重建几何序列
- **求解器配置（3 个）**：
  `solver_feature_list` / `solver_feature_set`（如 `sol3`/`t1` 的 `maxstepbdf`）/ `solver_feature_toggle`
- **后处理节点与任意坐标插值（5 个）**：
  `results_node_create` / `results_node_set` / `results_node_delete` / `results_numerical_evaluate` / `results_interpolate`（SI 米坐标，客户端 `LinearNDInterpolator` 绕开 COMSOL 服务端 `at()`/`Interp` 兼容坑）
- **函数与材料（5 个）**：
  `function_create` / `function_set` / `material_create` / `material_set` / `material_delete`
  - **OCV 曲线**：`function_create('Interpolation', table=[[x,y],...], funcname='U_neg', properties={'fununit':'1[V]','interp':'cubicspline'})`（`source='table'`，`interp='cubicspline'` 保证 $C^2$ 连续）
  - **材料属性组**：`material_create(property_groups={'def': {...}, 'pgLiion': {'Ds': '3.3e-14[m^2/s]', 'Uocv': 'U_neg(soc)'}})`

## 13. Offline Static Catalog (`src/tools/static_catalog.py`, 7) — upstream via PR #25
完全免 COMSOL 进程的离线静态字典查询（291 接口 / 14,211 特征类型 / 117k 属性行 / 19,170 变量定义）：
- `static_catalog_info`, `static_catalog_search`, `static_catalog_features`, `static_catalog_properties`, `static_catalog_variables`, `static_catalog_discretization`, `static_catalog_layer`

## 14. Physics Builder (`src/tools/physicsbuilder.py`, 3) — upstream via PR #25
基于验证模板生成与注册自定义物理场（`.mphphb`）：
- `physicsbuilder_generate`, `physicsbuilder_register`, `physicsbuilder_status`

## 15. Simulation Knowledge Tools (3: 1 upstream PR #28 + 2 fork)
完全**离线免会话**的仿真知识检索与模型诊断工具（不需要 COMSOL 进程与 license）：
- `model_dossier(model_path)` *(**已合入上游 PR #28**)* — **免 COMSOL 秒级解析 `.mph`**：直接解压解析 ZIP 内的 `dmodel.xml` 与 `usedlicenses.txt`，瞬间提取全局参数、物理场与特征计数（交叉校验 `static_catalog` 与模块 license）、研究拓扑结构与二进制解块清单。
- `solver_recipe(family)` *(extended fork)* — **官方反编译求解器配方**：支持 `cfd`（伪时间推进 CFL / PID / Anderson、两相流 `segaacc`）、`ec`（电化学初始步长 / PARDISO / MUMPS 扩容）、`heat`（辐射/对流 `aacc` + Saamg）、`sme`（结构力学基准对照）。
- `knowledge_query(key, query, limit)` *(extended fork)* — **14 键知识统一查询接口**（内置嵌套检索与内存缓存）：支持 `geometry_map`, `mesh_map`, `results_map`, `orchestration_map`, `material_requirement_map`, `material_lib_map`, `discretization_index`, `expression_functions`, `physics_variables`, `coupling_wiring`, `mph_dmodel_schema`, `CFD_solver_recipe`, `EC_solver_recipe`, `Heat_SME_solver_recipe`, `mph_binary_format`。

---

## Canonical Call Sequence & Verification Loop

```text
[offline] model_dossier("<seed>.mph") -> static_catalog_search / _features
comsol_start
  -> model_load -> model_audit(改前)
  -> [geometry_add_* ... -> geometry_set_feature_selection -> geometry_build]
  -> [physics_add_* | multiphysics_add] -> physics_set_interface_selection
  -> physics_configure_boundary / physics_feature_create/_set / physics_set_feature_selection
  -> physics_set_material / material_create
  -> mesh_create
  -> solver_feature_set
  -> study_solve | study_solve_async + study_get_progress + study_wait
  -> results_evaluate / results_numerical_evaluate / results_interpolate / results_export_image
  -> model_audit(改后) -> model_diff
  -> model_save | model_save_version
```

### Key Client-API Notes (for MCP contributors)
- Client API feature objects have **no `.get()`**; read properties via `from mph.node import get` (`getValueType` + typed getter).
- Always traverse by **tag**, never by localized label.
- Package name is `src` (`packages=["src"]`, `import src.tools.audit`).
- Run offline tests (`pytest tests/`) before pushing changes.
