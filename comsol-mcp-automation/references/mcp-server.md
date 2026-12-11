# wjc9011 COMSOL MCP Server

Reference for the most complete from-scratch automation path.

- Upstream (140 tools, incl. PR #25 / #27 / #28): https://github.com/wjc9011/COMSOL_Multiphysics_MCP
- Extended fork (142 tools, adds `solver_recipe`, `knowledge_query`, JSON memory caching & offline CI): https://github.com/fff-199/COMSOL_Multiphysics_MCP

## When to prefer it

- end-to-end build from natural language
- boolean geometry, multiple physics, or coupled physics
- MPh's high-level API would force frequent drops to `model.java`
- deep inspection, model-tree audit/diff, nested feature edits, or selection reassignment

Skip when the model is validated and only needs sweeps/exports, or when the probe reports `recommendation` is NOT `mcp_server_ready`.

## Install (once per machine)

```bash
git clone --depth 1 --single-branch --branch main \
  https://github.com/wjc9011/COMSOL_Multiphysics_MCP.git
cd COMSOL_Multiphysics_MCP
python -m pip install -e .
```

*(To use the 142-tool extended fork with `solver_recipe` and `knowledge_query`, clone `https://github.com/fff-199/COMSOL_Multiphysics_MCP.git` instead.)*

Repo is ~491 MB (PDF knowledge base committed). Always shallow-clone.

Register in the host MCP config under `mcpServers` / `mcp_servers` / `mcp` (host-specific file):

| Host | Config file | Key shape | Notes |
|---|---|---|---|
| **Antigravity** | `~/.gemini/config/mcp_config.json` | 顶层 `mcpServers` | 改后在 Antigravity → Customizations → MCP Servers → Refresh 或重启 |
| **Claude Code** | `~/.claude.json` | 顶层 `mcpServers` | 标准 stdio MCP 配置 |
| **ZCode** | `~/.zcode/cli/config.json` | 嵌套 `mcp.servers` | 严格 schema：`command` 必须为字符串，未知键会被丢弃；建议设 `timeoutMs: 180000` |
| **Codex** | `~/.codex/config.toml` | `[mcp_servers.comsol]` | 建议设 `startup_timeout_sec = 120`, `tool_timeout_sec = 3600` |
| **opencode** | `~/.config/opencode/opencode.json` | `mcp.<name>` | 字段 `enabled: true`, `environment` |

**通用配置条目模板（按本机实际路径替换占位符）**：

```json
"comsol": {
  "type": "stdio",
  "command": "<absolute-path-to-comsol-mcp-executable>",
  "args": [],
  "env": {
    "JAVA_HOME": "<COMSOL_ROOT>/java/win64/jre",
    "COMSOL_ROOT": "<COMSOL_ROOT>",
    "HF_ENDPOINT": "https://hf-mirror.com",
    "HF_HOME": "<hf-cache-dir>",
    "COMSOL_STARTUP_TIMEOUT": "120",
    "COMSOL_MCP_PRESTART": "1"
  }
}
```

> 路径获取命令：`python -c "import shutil; print(shutil.which('comsol-mcp'))"`。
> `COMSOL_MCP_PRESTART=1` makes the server pre-start the COMSOL session on the main thread before `mcp.run()` (avoids the AnyIO-worker JVM hang on Windows). `COMSOL_MCP_CORES` optionally caps cores. `COMSOL_KNOWLEDGE` optionally points to a local static knowledge directory.

Restart the host agent after editing. The probe script (`probe_comsol_env.py`) reports `recommendation: mcp_server_ready` when the setup is complete.

## Canonical call sequence

```text
[offline] model_dossier("<model>.mph")       # 免 COMSOL 秒级摸底（上游 PR #28）
[offline] static_catalog_search / _features  # 免 COMSOL 核验接口与属性名
comsol_start
  -> model_load  ->  model_audit             # 理解现状（复杂模型必做，防遗漏）
  -> model_create (从零建)
  -> [geometry_add_* ... -> geometry_boolean_* -> geometry_set_feature_selection -> geometry_build]
  -> geometry_boundary_info                  # 边界号 → 空间位置映射
  -> [physics_add_* | multiphysics_add]
  -> physics_set_interface_selection         # 限定物理场求解域（PR #27）
  -> physics_configure_boundary (per-BC)
  -> physics_feature_create/_set             # 嵌套特征（如电极反应 es2/er1）与深层属性
  -> physics_set_feature_selection           # 重绑默认/嵌套特征几何选择集（PR #27）
  -> physics_set_material / material_create
  -> mesh_create
  -> solver_feature_set                      # 求解器细节（时间步/容差/连续化链）
  -> study_solve | study_solve_async + study_get_progress + study_wait
  -> results_node_create + results_numerical_evaluate / results_interpolate
  -> model_audit -> model_diff               # 改动核验（与改前审计 diff）
  -> model_save | model_save_version
```

## Tool catalogue summary

See `comsol-mcp-server-setup/references/tool-catalogue.md` for the full listing (**140 tools upstream** after PR #25/#27/#28; **142 tools** in the `fff-199` fork with `solver_recipe` + `knowledge_query`). Exact breakdown matching `src/tools/`:

| Group | Count | Key tools |
|-------|-------|-----------|
| Session | 4 | `comsol_start`, `_connect`, `_disconnect`, `_status` |
| Model | 11 | `model_load`, `_create`, `_create_component`, `_list_components`, `_save`/`_save_version`, `_list`, `_set_current`, `_clone`, `_remove`, `_inspect` |
| Parameters | 5 | `param_get`, `_set`, `_list`, `_sweep_setup`, `_description` |
| Geometry | 15 | `geometry_add_block`/`_cylinder`/`_sphere`/`_rectangle`/`_circle`, `_boolean_union`/`_difference`, `_import`, `_build`, `_create_box_selection`, `_create_side_selections` |
| Physics (Core + Acoustics/PDE) | 29 | `physics_add_*` (electrostatics/solid/heat/flow/acoustics/PDE), `multiphysics_add`, `physics_configure_*`, `physics_interactive_setup_*`, `physics_list_features` (递归+选择集+启用态) |
| Electrochemistry | 10 | `electrochemistry_get_interfaces`, `_get_feature_types`, `_add_interface`, `_list_features`, `_add_feature`, `_set_feature_selection`, `_list/_set_interface_properties`, `_list/_set_feature_properties` |
| Mesh | 4 | `mesh_list`, `mesh_create_sequence`, `mesh_create`, `mesh_info` (shallow — complex BLM/swept meshes use `comsol-mesh-engineering` or Java export) |
| Study | 9 | `study_list`, `_create`, `_solve` (sync), `_solve_async` + `_get_progress` + `_cancel` + `_wait`, `solutions_list`, `datasets_list` |
| Results | 8 | `results_evaluate`, `_global_evaluate`, `_inner_values`, `_outer_values`, `_export_data`/`_image`, `_exports_list`, `_plots_list` |
| **Audit & Diff** *(PR #25)* | 4 | `model_audit` (穷举审计，含嵌套特征/选择集/禁用标记/求解器树), `model_diff`, `model_export_java` (+`_readable` 解码版), `geometry_boundary_info` |
| **Write-path / Modify** *(PR #25 + PR #27)* | 22 | 物理特征 CRUD (5) + **选择集/几何删改 (4, PR #27)**: `physics_set_feature_selection`, `physics_set_interface_selection`, `geometry_feature_delete`, `geometry_set_feature_selection` + 求解器 (3) + 后处理/插值 (5) + 函数/材料 (5) |
| **Static Catalog** *(PR #25, 免会话)* | 7 | `static_catalog_info`, `_search`, `_features`, `_properties`, `_variables`, `_discretization`, `_layer` |
| **PhysicsBuilder** *(PR #25)* | 3 | `physicsbuilder_generate`, `_register`, `_status` |
| **Simulation Knowledge** *(PR #28 + fork)* | 3 | `model_dossier` *(upstream PR #28, 免 COMSOL 秒级解析 `.mph`)*; `solver_recipe` & `knowledge_query` *(fork 扩展)* |
| Knowledge (PDF/Doc) | 8 | `docs_get`/`_list`, `physics_get_guide`, `troubleshoot`, `modeling_best_practices`, `pdf_search`, `pdf_search_status`, `pdf_list_modules` |
| **Total** | **142** | **140 upstream (`wjc9011`) + 2 fork (`solver_recipe`, `knowledge_query`)** |

> **防遗漏铁律：改动复杂模型前先 `model_audit`，改后 `model_diff` 核验。**

## Data paths (cross-machine portable)

跨机器复用时先运行探针脚本动态发现 COMSOL 根目录、Python/JRE 与本地仓库，不要硬编码绝对盘符：

```powershell
python "$env:SKILLS_ROOT\comsol-mcp-automation\scripts\probe_comsol_env.py" --json
```

### A. MCP 代码仓库与 PDF 知识库（供 `pdf_search` 检索）

| 项 | 相对位置 / 环境变量 | 探测命令 |
|----|--------------------|---------|
| MCP 代码仓库根 | `<mcp_repo>`（`COMSOL_AUTOMATION_ROOT` 或 `~/.agents/COMSOL_Multiphysics_MCP`） | `python -c "import shutil; print(shutil.which('comsol-mcp'))"` |
| PDF 模块手册目录 | `<mcp_repo>/pdf/`（可软链/junction 指向大容量数据盘） | `ls <mcp_repo>/pdf` |
| ChromaDB 向量索引 | `<mcp_repo>/knowledge_base/` | `pdf_search_status` |
| 静态知识 JSON | `<mcp_repo>/src/knowledge/` 或 `%COMSOL_KNOWLEDGE%` | `static_catalog_info` / `knowledge_query` |

### B. COMSOL 安装与 Application Library（供 `model_load` 加载官方案例）

| 项 | 路径约定 |
|----|---------|
| COMSOL 根目录 | `%COMSOL_ROOT%`（常见路径：`C:\Program Files\COMSOL\COMSOL64\Multiphysics` 或 `COMSOL63`） |
| 案例库目录 | `%COMSOL_ROOT%\applications\` |

> 注意：COMSOL 6.x 把案例库目录名从旧版的 `applicationLibraries` **改名为 `applications`**。路径里含逗号（如 `Batteries,_General`）可能让部分 shell 通配符统计为 0，**使用 Python `find_examples.py` 即可精准检索**。

### C. 重建 PDF 向量知识库（添加新 PDF 后）

```powershell
python "<mcp_repo>\scripts\build_knowledge_base.py" --no-mirror --rebuild
```

## Known limitations & Traps

- **One COMSOL client per Python process** (singleton). If a session goes bad, restart the MCP server process.
- **Mesh control is shallow** (4 tools, auto-mesh oriented). For mesh sequences with size, distribution, swept layers, or boundary-layer meshes, fall back to Java export (§3 in `runtime-modes.md`) or use `comsol-mesh-engineering`.
- **First `pdf_search` is slow**: sentence-transformers model download (~200 MB). Set `HF_HOME=<hf-cache-dir>` and `HF_ENDPOINT=https://hf-mirror.com` so the weights are cached locally after the first call.
- **多阶段研究数据集陷阱 (KNOWN_ISSUES #2)**: 多阶段研究（cdi→cdi2→stat→time）自动序列共用数据集时，`results_evaluate` 默认取**第一个阶段**的解，指标会静默读错——多解模型一律显式传 `dataset` 参数，并核对返回里的 dataset tag。
- **长求解严禁 `study_solve` 同步等待 (KNOWN_ISSUES #3)**: sync 等待会占死单线程 MCP 服务器（工具超时、进程 zombie 化）——长求解一律使用 `study_solve_async` + `study_get_progress` + `study_wait` 异步轮询。
- **非编辑相选择陷阱 (KNOWN_ISSUES #4)**: 在燃料电池（fc）/锂电池（liion）相特征报“不可编辑选择”错误时，该相的选择由子特征自动推导，应转为配置 Membrane/GDL/FlowChannel/CurrentCollector 等子特征。
- **`model_export_java` 路径修复 (#1)**: 已内置自动创建父目录 + 回显 `output_path_raw_received`。

## Electrochemistry & Acoustics/PDE tools

包含 10 个 `electrochemistry_*` 工具（支持 26 个接口 / 688 种特征类型；涵盖电池、电流分布、腐蚀、电沉积、燃料电池、电分析），以及声学与 PDE 接口工具。电池主设定位于接口级 `BatterySettings` 属性组（`Q_cell0`, `SOC_cell0`, `I_app`，负值代表放电）。详见 `comsol-mcp-server-setup/references/tool-catalogue.md`。
