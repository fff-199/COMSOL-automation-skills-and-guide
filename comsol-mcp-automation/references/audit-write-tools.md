# Audit & Write-Path Tools（防“AI 探查遗漏”与深层写入闭环）

来源：上游 [wjc9011/COMSOL_Multiphysics_MCP](https://github.com/wjc9011/COMSOL_Multiphysics_MCP)（已通过 PR #25、PR #27、PR #28 合入主线，共 140 工具）及扩展 fork [fff-199/COMSOL_Multiphysics_MCP](https://github.com/fff-199/COMSOL_Multiphysics_MCP)（142 工具，含 `solver_recipe`、`knowledge_query`、静态知识 JSON 内存缓存与离线 pytest CI）。

核心源码模块：`src/tools/audit.py`（4）、`src/tools/modify.py`（22，含 PR #27 的 4 个选择集/几何写工具）、`src/tools/static_catalog.py`（7）、`src/tools/physicsbuilder.py`（3）、`src/tools/dossier.py` / `src/tools/simknowledge.py`（`model_dossier` + `solver_recipe`）与 `src/tools/knowledge_query.py`（`knowledge_query`）。

背景：复杂多物理场仿真（如三次电流分布 + 气泡流、锂电池电化学-热-力耦合）物理场多、边界条件多、嵌套深（电极表面→电化学反应→动力学参数），原 `model_inspect` 只给名字清单，AI 探查极易遗漏。此套工具按 tag 穷举模型树，实现“读全、写深、选择集可改、diff 验证”。

## 三条铁律

1. **改前必审计**：`model_audit` → 读 MD 报告（嵌套特征 / 选择集 / ⛔禁用标记全在）；拿到未知 `.mph` 可先免进程调 `model_dossier` 秒级摸底。
2. **改后必核验**：`model_audit` → `model_diff`，逐条核对增删改。
3. **特征类型名与属性名先查证**：优先用免会话的 `static_catalog_features` / `static_catalog_properties`，或对 GUI 示例执行 `model_export_java` 照抄，严禁凭记忆臆造 COMSOL 的 type / property 字符串。

## 审计工具（读侧，4 个）

| 工具 | 用途 | 备注 |
|---|---|---|
| `model_audit(sections=None)` | 穷举：参数 / 函数 / 几何 / 选择 / 物理（递归+全属性+默认值）/ 材料 / 网格 / 研究 / 求解器全树 / 结果节点 | 落盘 `<模型>_audit/{json,md}`；返回统计不返回全文；`sections=['physics','studies']` 省 token |
| `model_diff(old.json, new.json)` | 结构化差异：增删节点 / 属性 + 值变化 | 实测：单参数改动→“0增0删1变”；连 `dset1:hasbeenevaluated` 标志翻转都能抓到 |
| `model_export_java()` | `.java` + `_readable.java`（解码 `\uXXXX`） | 已内置自动创建父目录 + 回显 `output_path_raw_received`（KNOWN_ISSUES #1）；⚠️ `.java` 可能含历史重放，**看现状用 `model_audit`，看演变史用 `export`** |
| `geometry_boundary_info()` | 包围盒 / 单位 / 每边邻接域（`getAdj(1,2)`） | AI 借此判断“哪条边是阴极”；每边精确长度 client API 不暴露（工具内已注明） |

## 写路径工具（22 个）

### 1. 物理场特征 CRUD（嵌套任意深度，5 个）
- `physics_feature_info(physics, path)` — 单特征定向读（比全审计省 token）。path 例：`es2`、`es2/er1`
- `physics_feature_create(physics, type, parent=None, dim=None, selection=[..]|None, properties={..})` — 嵌套创建实测：`parent='es2', type='ElectrodeReaction', dim=1` ✅；边界特征必须给 `dim`（2D 中边界=1）
- `physics_feature_set(physics, path, {prop: value})` — 数组属性传 list（`{'Vi0': ['-2','0','0']}`）；`'label'` 特殊键改名；**每次 set 后自动回读返回**，核对 readback
- `physics_feature_toggle(physics, path, enabled)` — 禁用的特征在审计报告中显示 ⛔
- `physics_feature_delete(physics, path)` — 删除前建议 `model_save_version`

### 2. 选择集写入与几何特征删改（4 个，PR #27 新增）
补齐了原有写路径中“建完特征却改不了选择集、建错几何特征删不掉”的关键缺口：
- `physics_set_feature_selection(physics_name, feature_path, selection, model_name=None)` — 修改已有物理场特征（含嵌套路径如 `es2/er1`）的几何选择集；`selection` 支持实体编号列表 `[3, 5, 7]`、`'all'` 或命名选择集 tag（如 `'side_left'`），返回 readback。
- `physics_set_interface_selection(physics_name, selection, model_name=None)` — 设置整个物理场**接口**的求解域选择集（例如将层流 `spf` 限定在流体域 `[1]`，避免在固体电极域求解）。
- `geometry_set_feature_selection(feature_tag, selection, selection_group=None, component_name=None, geometry_name=None, model_name=None)` — 设置几何特征的实体选择集（专治 `Fillet` / `Chamfer` / `DeleteEntities` 等点/边选择集无法通过 `properties` 传入的痛点；例：`geometry_set_feature_selection('fil1', [3, 9], selection_group='point')`）。
- `geometry_feature_delete(feature_tag, component_name=None, geometry_name=None, model_name=None)` — 从几何序列移除误建特征（如空顶点多边形、无选点倒角、冗余布尔操作）并保持后续重建能力，无需废弃整个组件。

### 3. 求解器配置（3 个）
- `solver_feature_list(sol_tag)` — solver 特征树（如 `sol3: st1/v1/t1`）
- `solver_feature_set(sol_tag, path, props)` — 实测：`('sol3', 't1', {'maxstepbdf': '0.05'})` ✅
- `solver_feature_toggle(sol_tag, path, enabled)`

### 4. 后处理节点与任意坐标插值（5 个）
- `results_node_create(group, type, properties)` — `group ∈ {numerical, dataset, export, table}`；numerical type 例：`'Global'`（`{'expr': 'Itot'}`）、`'AveBoundary'`、`'IntSurface'`（配 selection）
- `results_node_set(group, tag, properties)` / `results_node_delete(group, tag)`
- `results_numerical_evaluate(tag, unit=None)` — 空结果带说明（数据集无解算数据时）
- `results_interpolate(exprs, coords, dataset, inner)` — **任意坐标求值**（`mphinterp` 等价物）：坐标用 **SI 米**（几何 mm 制自动换算）；实现 = `model.evaluate` 全场 + `scipy.interpolate.LinearNDInterpolator` 客户端插值，绕开 COMSOL 服务端 `at()`/`Interp` 在部分模型上返回 NaN / “找不到源点”的坑；网格外点返回 `null`，适合点探针与边界层剖面采样。

### 5. 函数与材料（5 个）
- `function_create(func_type, ...)` / `function_set(tag, properties)` — 支持 `Interpolation`（OCV 曲线务必用 `source='table'`、`interp='cubicspline'` 保证 $C^2$ 连续）、`Analytic`、`Piecewise` 等
- `material_create(...)` / `material_set(...)` / `material_delete(tag)` — 支持多属性组（如 `def` + `pgLiion`），组值可直接引用插值函数（如 `U_neg(soc)`）

## 完整闭环示例

```text
model_dossier('seed.mph')                        # 离线预检
→ model_audit(改前)
→ geometry_set_feature_selection('fil1', [3, 9], 'point')
→ physics_set_interface_selection('spf', [1])
→ physics_feature_create('tcd', 'ElectrodeReaction', parent='es2', dim=1, properties={'Eeq_ref': 'Eeq0_O2'})
→ physics_set_feature_selection('tcd', 'es2', [7])
→ physics_feature_set('tcd', 'es2/er_test', {'Eeq_ref': '1.5[V]', 'Vi0': ['-2', '0', '0']})
→ solver_feature_set('sol3', 't1', {'maxstepbdf': '0.05'})
→ model_audit(改后) → model_diff
```

## 开发与测试规范（改 MCP 代码时）

- client API 的 feature 对象**无 `.get()`**；读属性用 `from mph.node import get`（`getValueType` + 类型化 getter）。
- 遍历一律按 **tag**，勿按本地化 label；`mph` 的 `Node.children()` 按 label，中文环境下不可靠。
- 包名为 `src`（`packages=["src"]`，`import src.tools.audit`）。
- **离线单元测试**：仓库内置 `tests/`（已配置 `pytest` `testpaths` 与 GitHub Actions 离线 CI，无需安装 COMSOL 即可跑通 `model_dossier`、`static_catalog`、`knowledge_query`、`physicsbuilder` 等离线回归）：
  ```bash
  pytest tests/
  ```
- **实机写路径回归**：在 COMSOL 实例上修改 `modify.py` / `audit.py` 后，先在临时目录复制 `.mph` 副本跑完写路径与插值断言再提交。

## 与 LiveLink for MATLAB 的分工

- **MATLAB 侧保留**：优化闭环（`fmincon` / `ga` / `surrogateopt`）、`mphmatrix` $K/M/L$ 矩阵提取（ROM / 状态空间，`mli` 实现在加密 `.p` 中不可移植）、Simulink 联合仿真、`mphplot`
- **MCP 侧已覆盖**：离线 `model_dossier`、审计 / diff / Java 导出、`results_interpolate`（=`mphinterp`）、嵌套特征 / 选择集 / 几何删改 / 求解器 / 后处理节点写路径
- **共享服务器模式（已实测）**：`comsolmphserver -port 2036 -multi on` 同时接 MATLAB `mphstart` + MCP `comsol_connect(2036)`，两侧操作同一模型列表；MATLAB 可直接 `jsondecode(fileread('<model>_audit.json'))` 消费 MCP 审计输出（详见 `comsol-livelink-matlab` skill）。
