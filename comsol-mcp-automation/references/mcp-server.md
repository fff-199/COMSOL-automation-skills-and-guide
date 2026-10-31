# wjc9011 COMSOL MCP Server

Reference for the most complete from-scratch automation path.

Upstream: https://github.com/wjc9011/COMSOL_Multiphysics_MCP

## When to prefer it

- end-to-end build from natural language
- boolean geometry, multiple physics, or coupled physics
- MPh's high-level API would force frequent drops to `model.java`

Skip when the model is validated and only needs sweeps/exports, or when the probe reports `recommendation` is NOT `mcp_server_ready`.

## Install (once per machine)

```bash
git clone --depth 1 --single-branch --branch main \
  https://github.com/wjc9011/COMSOL_Multiphysics_MCP.git
cd COMSOL_Multiphysics_MCP
python -m pip install -e .
```

Repo is ~491 MB (PDF knowledge base committed). Always shallow-clone.

Register in the host MCP config under `mcpServers` / `mcp_servers` / `mcp` (host-specific file). On this workstation (`fff`), the server is registered in **four** hosts — user's primary hosts first:

| Host | Config file | Key shape | Notes |
|---|---|---|---|
| **Antigravity**(主用) | `~/.gemini/config/mcp_config.json`(`~/.gemini/antigravity/mcp_config.json` 是指向它的软链) | 顶层 `mcpServers` | 改后 Antigravity 里 Customizations → MCP Servers → Refresh 或重启 |
| **ZCode**(主用) | `~/.zcode/cli/config.json` | 嵌套 `mcp.servers` | 严格 schema:`command` 必须字符串,未知键会被整条丢弃;已设 `timeoutMs: 180000` |
| Codex | `~/.codex/config.toml` | `[mcp_servers.comsol]` | `startup_timeout_sec = 120`, `tool_timeout_sec = 3600` |
| opencode | `~/.config/opencode/opencode.json` | `mcp.<name>` | 字段 `enabled: true`, `environment` |

**当前机器（fff 工作站，COMSOL 6.3）配置条目**：

```json
"comsol": {
  "type": "stdio",
  "command": "D:\\PYTHON314\\Scripts\\comsol-mcp.exe",
  "args": [],
  "env": {
    "JAVA_HOME": "F:\\comsol\\COMSOL63\\Multiphysics\\java\\win64\\jre",
    "HF_ENDPOINT": "https://hf-mirror.com",
    "HF_HOME": "D:\\huggingface_cache",
    "COMSOL_STARTUP_TIMEOUT": "120",
    "COMSOL_MCP_PRESTART": "1"
  }
}
```

> **其他机器范例（如目标机 F30018260002，COMSOL 6.4）**：
> `command`: `C:\Users\F30018260002\code\COMSOL_Multiphysics_MCP\.venv\Scripts\comsol-mcp.exe`
> `JAVA_HOME`: `D:\Program Files\COMSOL\COMSOL64\Multiphysics\java\win64\jre`

`COMSOL_MCP_PRESTART=1` makes the server pre-start the COMSOL session on the main thread before `mcp.run()` (avoids the AnyIO-worker JVM hang). `COMSOL_MCP_CORES` optionally caps cores. Codex additionally sets `startup_timeout_sec = 120`, `tool_timeout_sec = 3600` — recommended for slow solves.

Restart the host agent after editing. The probe script (`probe_comsol_env.py`) reports `recommendation: mcp_server_ready` when the setup is complete.

## Canonical call sequence

```
comsol_start
  -> model_load  ->  model_audit            # 理解现状(复杂模型必做,防遗漏)
  -> model_create (从零建)
  -> [geometry_add_*  ... -> geometry_boolean_*  -> geometry_build]
  -> geometry_boundary_info                 # 边界号 → 空间位置映射
  -> [physics_add_* | multiphysics_add]
  -> physics_configure_boundary  (per-BC)
  -> physics_feature_create/_set            # 嵌套特征(如电极反应 er1)与深层属性
  -> physics_set_material
  -> mesh_create
  -> solver_feature_set                     # 求解器细节(时间步/容差/连续化链)
  -> study_solve  |  study_solve_async + study_get_progress + study_wait
  -> results_node_create + results_numerical_evaluate   # 后处理节点
  -> model_audit -> model_diff              # 改动核验(与改前审计 diff)
  -> model_save  |  model_save_version
```

## Tool catalogue summary

See `comsol-mcp-server-setup/references/tool-catalogue.md` for the full listing (fork v6.5 = **138 tools** — 103 upstream incl. 10 electrochemistry_* + 32 fork-added: 4 audit + 18 modify + 7 static_catalog + 3 physicsbuilder; deployed locally, active in MCP session). Quick reference:

| Group | Count | Key tools |
|-------|-------|-----------|
| Session | 4 | `comsol_start`, `_connect`, `_disconnect`, `_status` |
| Model | 9 | `model_load`, `_create`, `_save`/`_save_version`, `_inspect` |
| **Audit & Diff** | 4 | `model_audit` (穷举审计,含嵌套特征/选择集/禁用标记/求解器树), `model_diff` (改前改后 diff), `model_export_java` (+_readable 解码版), `geometry_boundary_info` (包围盒+邻接域) |
| Geometry | 14 | `geometry_add_block`/`_cylinder`/`_sphere`, `_boolean_union`/`_difference`, `_build` |
| Physics | 16+5 | `physics_add_*`, `multiphysics_add`; **嵌套写路径** `physics_feature_create/_set/_info/_toggle/_delete` (路径如 `es2/er1`) |
| Solver | 3 | `solver_feature_list/_set/_toggle` (如 sol3/t1 的 maxstepbdf) |
| Mesh | 3 | `mesh_create`, `_list`, `_info` (shallow — no size/distribution/swept-layers) |
| Study | 8 | `study_solve` (sync), `_solve_async` + `_get_progress` + `_wait` |
| Results | 9+4 | `results_evaluate`, `_global_evaluate`, `_export_data`/`_image`; **节点 CRUD** `results_node_create/_set/_delete`, `results_numerical_evaluate` |
| **Static Catalog** | 7 | `static_catalog_info`, `_search`, `_features`, `_properties`, `_variables`, `_discretization`, `_layer` (免 COMSOL 会话快速检索官方特征树与变量字典) |
| **PhysicsBuilder** | 3 | `physicsbuilder_generate`, `_register`, `_status` (自定义物理场生成与注册) |
| **Simulation Knowledge** | 3 | `model_dossier` (免 COMSOL 秒级解析 .mph), `solver_recipe` (官方反编译求解配方), `knowledge_query` (14 键知识全量查询) |
| Knowledge (PDF/Doc) | 8 | `docs_get`/`_list`, `pdf_search`, `troubleshoot`, `modeling_best_practices` |

> 标"新增"的是 fork 增量(共 35 个自有新增),详见 tool-catalogue.md § "Audit & Write-path (22)"。
> **防遗漏铁律:改动复杂模型前先 `model_audit`,改后 `model_diff` 核验。**
> `physics_list_features` 已升级为递归 + 选择集 + 启用状态。

## Data paths (this machine)

> ⚠️ **跨机器路径对应：**
> - **导出机（用户 `fff` 工作站，COMSOL 6.3）**：
>   - MCP 代码仓库：`D:\VScode file\github\COMSOL_Multiphysics_MCP`
>   - COMSOL 根路径：`F:\comsol\COMSOL63\Multiphysics`
>   - 知识库与案例库：实体目录，36,798 chunks，598 个 Application Gallery PDF
>   - 逆向体系知识库：`F:\comsol files\COMSOL逆向笔记\`
> - **目标机（用户 `F30018260002` 工作站，COMSOL 6.4）**：
>   - MCP 代码仓库：`C:\Users\F30018260002\code\COMSOL_Multiphysics_MCP`
>   - COMSOL 根路径：`D:\Program Files\COMSOL\COMSOL64\Multiphysics`
>   - 知识库采用 junction 指向 `D:\COMSOL_MCP_Data\`（50,287 chunks）
>   - 增量包存放于 `E:\comsol-mcp-fork\`
>
> 跨机器复用时先跑探针脚本动态发现:
> ```powershell
> python "$env:SKILLS_ROOT\comsol-mcp-automation\scripts\probe_comsol_env.py" --json
> ```

### A. MCP 代码仓库与 PDF 知识库(供 `pdf_search` 检索)

| 项 | 导出机实测值（fff） | 目标机实测值（F30018260002） | 探测命令 |
|----|--------------------|----------------------------|---------|
| MCP 代码仓库根 | `D:\VScode file\github\COMSOL_Multiphysics_MCP` | `C:\Users\F30018260002\code\COMSOL_Multiphysics_MCP` | `python -c "import shutil;print(shutil.which('comsol-mcp'))"` |
| PDF 模块手册目录 | `<repo>\pdf\` (实体目录) | 仓库 `pdf\` junction → `D:\COMSOL_MCP_Data\pdf\` | `ls <repo>/pdf` |
| ChromaDB 向量索引 | `<repo>\knowledge_base\` | junction → `D:\COMSOL_MCP_Data\knowledge_base\` | `pdf_search_status` |
| 索引 chunk 数 | 36,798 | 50,287 | `pdf_search_status` |

### B. Gallery 教程 PDF

导出机（fff）拥有 598 个完整 gallery 教程 PDF；目标机当前有 50 个。若需在目标机补全，可将导出机 PDF 复制过去后重建索引。

### C. COMSOL 安装与 Application Library(供 `model_load` 加载官方案例)

| 项 | 导出机实测值（fff） | 目标机实测值（F30018260002） |
|----|--------------------|----------------------------|
| COMSOL 版本 / 根 | **COMSOL 6.3** → `F:\comsol\COMSOL63\Multiphysics` | **COMSOL 6.4** → `D:\Program Files\COMSOL\COMSOL64\Multiphysics` |
| 案例库目录 | `<COMSOL_ROOT>\applications\` | `<COMSOL_ROOT>\applications\` |

> 注意:COMSOL 6.x 把案例库目录名从旧版的 `applicationLibraries` **改名为 `applications`**。用 `find -name "applicationLibraries"` 会找不到。路径里含逗号(如 `Batteries,_General`)会让某些 bash 工具统计为 0,**用 Python `find_examples.py` 即可精准检索**。

### D. 重建知识库(添加新 PDF 后)

在对应环境的 Python 中执行：
```powershell
python "<repo>\scripts\build_knowledge_base.py" --no-mirror --rebuild
```

## Known limitations & Traps

- **One COMSOL client per Python process** (singleton). If a session goes bad, restart the MCP server process.
- **Mesh control is shallow** (3 tools, auto-mesh oriented). For mesh sequences with size, distribution, swept layers, or boundary-layer meshes, fall back to Java export (§3 in `runtime-modes.md`) or use `comsol-mesh-engineering`.
- **First pdf_search is slow**: sentence-transformers model download (~200 MB)。`HF_HOME=D:\huggingface_cache`；首次调用经 `HF_ENDPOINT=https://hf-mirror.com` 下载后落盘缓存，之后不再慢。
- **多阶段研究数据集陷阱 (KNOWN_ISSUES #2)**: 多阶段研究（cdi→cdi2→stat→time）自动序列共用数据集时，`results_evaluate` 默认取**第一个阶段**的解，指标会静默读错——多解模型一律显式传 `dataset` 参数，并核对返回里的 dataset tag。
- **长求解严禁 `study_solve` 同步等待 (KNOWN_ISSUES #3)**: sync 等待会占死单线程 MCP 服务器（所有工具 30 s 超时、进程 zombie 化）——长求解一律使用 `study_solve_async` + `study_get_progress` + `study_wait` 异步轮询。
- **非编辑相选择陷阱 (KNOWN_ISSUES #4)**: 在燃料电池（fc）/锂电池（liion）相特征报“不可编辑选择”错误时，该相的选择由子特征自动推导，应转为配置 Membrane/GDL/FlowChannel/CurrentCollector 等子特征。
- **`model_export_java` 路径修复 (#1)**: 已内置自动创建父目录 + 回显 `output_path_raw_received`。

## Electrochemistry & Acoustics/PDE tools

包含 10 个 `electrochemistry_*` 工具（支持 26 个接口 / 688 种特征类型；涵盖电池、电流分布、腐蚀、电沉积、燃料电池、电分析），以及声学与 PDE 接口工具。电池主设定位于接口级 `BatterySettings` 属性组（`Q_cell0`, `SOC_cell0`, `I_app`，负值代表放电）。详见 `comsol-mcp-server-setup/references/tool-catalogue.md`。
