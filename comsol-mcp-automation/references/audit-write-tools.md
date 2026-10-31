> ⚠️ **跨机器注意**:本文档部分路径是导出机(用户 fff 工作站,
> COMSOL 6.3 @ F:\comsol\COMSOL63)的实测值(`C:\Users\fff\ZCodeProject\*` 测试
> 脚本、`F:\comsol files\*` 方法论文档)。本机 fork 已于 2026-10-11 应用到
> `C:\Users\F30018260002\code\COMSOL_Multiphysics_MCP`(COMSOL 6.4),
> 增量包存于 `E:\comsol-mcp-fork\`。工具用法本身通用。

# Audit & Write-Path Tools(2026-10-11 新增,防"AI 探查遗漏")

来源:本机 fork `C:\Users\F30018260002\code\COMSOL_Multiphysics_MCP` 的 `src/tools/audit.py`
与 `src/tools/modify.py`、`src/tools/static_catalog.py`、`src/tools/physicsbuilder.py`（32 个自有新增：4 audit + 18 modify + 7 static_catalog + 3 physicsbuilder）。增量包来源
`E:\comsol-mcp-fork\`:v1 基线 `5437481`(2026-10-11), v2 基线 `0f6b2c5` (125 工具), v6.5 (138 工具，2026-10-26 本机实测 138 工具已就绪，+model_dossier, +solver_recipe, +knowledge_query)。audit.py
含 `model_export_java` 路径修复(KNOWN_ISSUES #1:自动创建父目录 + 回显
`output_path_raw_received`)。static_catalog_* 免 COMSOL 会话查询官方特征属性树与离散格式，physicsbuilder_* 支持从模板外科手术式生成并注册自定义物理场。
背景:用户的电化学仿真(三次电流分布 + 气泡流)物理场多、边界条件多、嵌套深
(电极表面→电化学反应→动力学参数),原 `model_inspect` 只给名字清单、
`physics_list_features` 只列一层,AI 探查必遗漏。此套工具按 tag 穷举模型树,
读全、写深、diff 验证。

## 三条铁律

1. **改前必审计**:`model_audit` → 读 MD 报告(嵌套特征/选择集/⛔禁用标记全在)
2. **改后必核验**:`model_audit` → `model_diff`,逐条核对增删改
3. **特征类型名与属性名先从 `model_export_java` 查**(GUI 建一个示例 → 导出 → 照抄),
   不要凭记忆猜 COMSOL 的 type/property 字符串

## 审计工具(读)

| 工具 | 用途 | 备注 |
|---|---|---|
| `model_audit(sections=None)` | 穷举:参数/函数/几何/选择/物理(递归+全属性+默认值)/材料/网格/研究/求解器全树/结果节点 | 落盘 `<模型>_audit/{json,md}`;返回统计不返回全文;`sections=['physics','studies']` 省token |
| `model_diff(old.json, new.json)` | 结构化差异:增删节点/属性+值变化 | 实测:单参数改动→"0增0删1变";连 `dset1:hasbeenevaluated` 标志翻转都能抓到 |
| `model_export_java()` | .java + `_readable.java`(解码\uXXXX) | ⚠️ 可能含历史重放:同一属性 set 多次、最后生效;**看现状用 audit,看演变史用 export** |
| `geometry_boundary_info()` | 包围盒/单位/每边邻接域 | AI 借此判断"哪条边是阴极";每边长度 client API 不给(工具内已注明) |

## 写路径工具

### 物理场特征(嵌套任意深度)
- `physics_feature_info(physics, path)` — 单特征定向读(比全审计省)。path 例:`es2`、`es2/er1`
- `physics_feature_create(physics, type, parent=None, dim=None, selection=[..]|None, properties={..})` —
  嵌套创建实测:parent='es2', type='ElectrodeReaction', dim=1 ✅;边界特征必须给 dim(2D 中边界=1)
- `physics_feature_set(physics, path, {prop: value})` — 数组属性传 list(`{'Vi0': ['-2','0','0']}`);
  `'label'` 特殊键改名;**每次 set 后自动回读返回**,核对 readback
- `physics_feature_toggle(physics, path, enabled)` — 禁用的特征在审计报告中显示 ⛔
- `physics_feature_delete(physics, path)` — 删除前建议 `model_save_version`

### 求解器配置
- `solver_feature_list(sol_tag)` — solver 特征树(sol3: st1/v1/t1)
- `solver_feature_set(sol_tag, path, props)` — 实测:('sol3','t1',{'maxstepbdf':'0.05'}) ✅
- `solver_feature_toggle(sol_tag, path, enabled)`

### 后处理节点
- `results_node_create(group, type, properties)` — group∈{numerical,dataset,export,table};
  numerical type 例:'Global'({'expr':'Itot'})、'AveBoundary'、'IntSurface'(配 selection)
- `results_node_set/_delete(group, tag, ...)`
- `results_numerical_evaluate(tag, unit=None)` — 空结果带说明(数据集无解算数据时)
- `results_interpolate(exprs, coords, dataset, inner)` — **任意坐标求值**(mphinterp 等价):
  坐标用 **SI 米**(几何 mm 制自动换算);实现 = `model.evaluate` 全场 + scipy
  LinearNDInterpolator 客户端插值——绕开 COMSOL 服务端 at()/Interp 的坑
  (实测 at2/CutPoint+Interp 在 sst 模型上返回 NaN/"找不到源点",客户端插值稳定)
  网格外点返回 null。适合点探针、边界层剖面采样

## 完整闭环(沙箱实测脚本)

```
model_audit(改前)
→ physics_feature_create('tcd','ElectrodeReaction',parent='es2',dim=1,props={'Eeq_ref':'Eeq0_O2'})
→ physics_feature_set('tcd','es2/er_test',{'Eeq_ref':'1.5[V]','Vi0':['-2','0','0']})
→ physics_feature_toggle / solver_feature_set / results_node_create ...
→ model_audit(改后) → model_diff
   → "+1 节点(comp1/tcd/es2/er_test) +122 属性 2 处变化(maxstepbdf, hasbeenevaluated)"
```

## API 坑(改 MCP 代码时)

- client API feature 对象**无 `.get()`**;读属性用 `from mph.node import get`(getValueType+类型化getter)
- 遍历按 **tag**,勿按本地化 label;mph Node.children() 按 label,不可靠
- 仓库包名就是 `src`(`packages=["src"]`;`import src.tools.audit`)
- **改 MCP 代码先跑回归再同步**:回归测试是自包含的(临时目录建模型副本,
  import 真仓库,不写仓库盘)——导出机在 `C:\Users\fff\ZCodeProject\test_modify.py`
  (写路径 8 组断言)+ `test_interp.py`(插值/共享服务器),全绿再动真仓库。
  **本机未迁移这两个脚本**;要跑回归需先从导出机复制并改 `MODEL_SRC`/`SOLVED_SRC`
  与 `sys.path`(见 `E:\comsol-mcp-fork\INSTALL.md` § "目标机验证")
- 回滚真仓库(本机):**不能**简单 `git checkout -- src/...` —— 那会连带丢掉本机
  的 COMSOL 6.4 修复(`src/tools/session.py` client-server 模式、`src/server.py`
  环境变量门控预启动)。正确回滚:先应用仓库根的
  `local-mods-before-fork-20261011.patch` 恢复 6.4 修复,再
  `git checkout -- src/tools/__init__.py src/tools/physics.py`,
  删 `src/tools/{audit,modify}.py`,最后 `uv pip install -e . --python <repo>\.venv\Scripts\python.exe` 重装

## 相关文档

- 方法论总纲(导出机):`F:\comsol files\COMSOL理解与逆向工具箱.md`
- CLI 审计器(薄封装,复用包内实现,导出机):`C:\Users\fff\ZCodeProject\comsol_audit.py`
- 回归测试(导出机,本机未迁移):`C:\Users\fff\ZCodeProject\test_modify.py`(写路径)、
  `test_interp.py`(插值/共享服务器)、`_test_audit_module.py`(审计/diff)
- 本机 fork 增量包:`E:\comsol-mcp-fork\`(INSTALL.md + changes.patch + audit/modify.py)


## 与 LiveLink for MATLAB 的分工(2026-10-11)

- **MATLAB 侧保留**: 优化闭环(fmincon/ga/surrogateopt)、`mphmatrix` K/M/L 矩阵提取
  (ROM/状态空间,mli 实现在加密 .p 中不可移植)、Simulink 联合仿真、mphplot
- **MCP 侧已覆盖**: 审计/diff/java导出、`results_interpolate`(=mphinterp)、
  嵌套特征/求解器/后处理节点写路径
- **共享服务器模式(已实测)**: `comsolmphserver -port 2036 -multi on` 同时接
  MATLAB `mphstart` + MCP `comsol_connect(2036)`,两侧操作同一模型列表
- MATLAB 可 `jsondecode(fileread('<model>_audit.json'))` 直接消费 MCP 审计输出
- 详见 `comsol-livelink-matlab` skill
