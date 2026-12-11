---
name: comsol-live-monitor
description: "COMSOL 后台求解全流程实时监控与诊断规范（Windows + Python/MPh + comsol_live_monitor）。Use when launching any COMSOL solve in background, batch, or headless mode, attaching the live dashboard (solver_dashboard.html), tracking real-time BDF time steps, step sizes, Res/Jac/Sol counters, segregated group linear residuals, memory footprint, dependent variable scaling (缩放因变量), or diagnosing solver stalls, divergence, OOM, and kernel/monitor failure recovery."
---

# COMSOL Live Monitor Skill（COMSOL 后台求解全流程监控规范）

## 核心原则

> **模型解析必须 1:1 打通底层偏微分方程 (Model Tree to PDE 1:1 Mapping)**。
> 严禁在技术报告、文档或答复中对 COMSOL 物理场进行空洞泛泛、不经验证的主观臆测。必须严格遵循 COMSOL 软件底层偏微分方程，将模型树中的每一个接口节点、子特征（如固体力学的线弹性材料、热膨胀本征应变、边界载荷、辊支撑；系数形式偏微分方程的系数代换、通量/源；电流场的固体电流守恒、接地、法向电流密度等）与底层控制方程、弱形式边界条件、几何作用域及真实物理机理进行 1:1 对齐呈现。

> **进程活着 != 求解在推进**。
> 严禁仅凭 PID 存在、CPU 占用率高或任务管理器显示活跃就断定求解正常。必须依据 COMSOL 原生日志中的数值证据（已接受的 BDF 时间步 `Time > 0`、缩放因变量变化趋势、内存水位与残差对数曲线）进行事实判定。

> **无监控注入 = 严禁启动求解 (Zero Unmonitored Solves)**。
> 严禁直接裸写无 `ModelUtil.showProgress` 挂载的 `.run()` 或 `sol.runAll()`。所有 COMSOL 脚本在调用求解前，必须强制注入原生残差与时间步进度流（在 Python 脚本中显式调用 `ModelUtil.showProgress(str(os.path.abspath(progress_log)))` 或统一通过 `comsol_live_monitor.py run` 启动），确保每一步的 BDF 步长、Res/Jac/Sol 计数与分离组对数残差从第 1 秒起实时可见。

---

## 0. 资产清单与运行基线

| 资产类型 | 相对路径 / 环境变量 | 说明 |
|---|---|---|
| 核心监控器 | `scripts/comsol_live_monitor.py` | 纯 Python 实时解析器，不侵入 JVM，生成 HTML 看板与残差/步长图 |
| PowerShell 启动脚本 | `scripts/Start-ComsolMonitored.ps1` | 一键隐藏式启动求解器并附带监控器 |
| 求解 Worker 模板 | `templates/run_template.py` | 具备分阶段求解、失败自动快照、字段质量门质检的标准脚本模板 |
| 依赖声明 | `scripts/requirements-monitor.txt` | `mph>=1.3.1`, `psutil>=5.9.0`, `matplotlib>=3.5.0`, `numpy>=1.20.0` |
| 详细监控手册 | `references/live-solve-monitoring.md` | 数据契约、日志解析原理、解析器正则规范与生命周期状态机 |
| 验收门槛规范 | `references/solve-acceptance-gates.md` | 瞬态/稳态推进证据、分解扫描台账（Factorization Sweep Ledger）、变量尺度门 |

*环境路径自适应*：
- 环境约定：Python 解释器优先使用 PATH 或项目虚拟环境（如 `<venv>\Scripts\python.exe`）；推荐将 `COMSOL_TEMP` 指向高速非系统盘临时目录（如 `<fast-disk>\comsol_temp`，避免 C 盘空间溢出）。
- 跨机器使用时，监控脚本根目录可通过环境变量 `$env:COMSOL_MONITOR_ROOT` 或相对路径解析。

---

## 1. 监控产物与看板体系

在仿真工作目录下创建专用监控目录（例如 `monitor_<主题>_<YYYYMMDD>`），监控器将在该目录下实时生成并刷新以下产物：

```text
monitor_xxx/
├── solver_dashboard.html # 实时 Web 监控看板（meta-refresh 自动刷新，发给用户的权威直链）
├── solver_status.json    # 当前瞬时快照（健康状态、物理时间、步长、Tfail/NLfail、内存）
├── solver_series.json    # 历史时序数据（残差序列、物理时间序列、迭代收敛曲线）
├── solver_history.csv    # 每次被接受的 BDF 步长与误差明细表
├── residual_plot.png     # 对数残差/误差收敛动态曲线（自动绘制）
├── step_size_plot.png    # BDF 自适应步长演化与 NLfail 曲线（自动绘制）
├── progress_<TS>.log     # ModelUtil.showProgress 输出的 COMSOL 原生日志流
├── run_stdout.log        # Worker 脚本的 stdout/stderr（包含 RESULT: SUCCESS/FAILED 判决）
└── launch.json           # 启动元数据（PID、启动时间、配置阈值）
```

---

## 2. 标准执行流程（推荐两步分离模式）

对于长求解、多阶段求解（如稳态预流动/CDI -> 瞬态仿真），推荐使用 **Worker 求解 + Watch 监控分离模式**。

### 第一步：编写/配置求解 Worker 脚本

基于 [`templates/run_template.py`](templates/run_template.py) 派生任务脚本（如 `_run_case.py`）。脚本必须满足以下规范：

1. **环境与编码**（在 `import mph` 前注入）：
   ```python
   import os
   temp_dir = os.environ.get("COMSOL_TEMP", r"<fast-disk>\comsol_temp")
   os.environ["COMSOL_TEMP"] = temp_dir
   os.environ["TMP"] = temp_dir; os.environ["TEMP"] = temp_dir
   os.environ["PYTHONIOENCODING"] = "utf-8"
   ```
2. **启动内核**：`client = mph.start(cores=N)`（**切勿添加 version= 参数**，避免 COMSOL 6.x 触发 `LookupError`）。
3. **挂载原生进度流**（在 `study.run()` 前执行）：
   ```python
   from com.comsol.model.util import ModelUtil
   ModelUtil.showProgress(str(os.path.abspath(PROGRESS_LOG_PATH)))  # 必须传 str 绝对路径
   ```
4. **分阶段 try-except 保护与失败快照**：
   ```python
   try:
       model.java.study("std1").run()
   except Exception:
       traceback.print_exc()
       model.save(BAD_SNAPSHOT_PATH)  # 即使失败也保存现场模型供诊断
       print("RESULT: FAILED", flush=True)
       sys.exit(1)
   ```
5. **求解后数值质量门检查（Field Quality Gates）**：
   使用 `numpy` 对关键变量（如 `phil`, `cCu`, `u`, `p`）进行 `model.evaluate()`，检查 `NaN` 计数必须为 0，确认极值在物理合理区间内。全部通过方打印 `RESULT: SUCCESS`。

启动 Worker（后台运行）：
```powershell
python _run_case.py > monitor_case/run_stdout.log 2>&1
```

### 第二步：获取 COMSOL 内核 PID

启动 Worker 约 30~60 秒后，通过 PowerShell 查询运行中的 `comsolmphserver` 进程：
```powershell
Get-Process comsolmphserver -ErrorAction SilentlyContinue | Select-Object Id, WS, CPU
```
*(若有多个残留内核，选取内存工作集 WS 最大的当前活跃内核)*。

### 第三步：挂载实时监控器（Watch 模式）

```powershell
python "<skills_root>/comsol-live-monitor/scripts/comsol_live_monitor.py" watch `
  --progress "E:\model_dir\monitor_case\progress_20260816.log" `
  --pid <内核PID> `
  --output-dir "E:\model_dir\monitor_case" `
  --title "3D Case Transient Simulation" `
  --interval 3 `
  --stdout-log "E:\model_dir\monitor_case\run_stdout.log"
```

### 第四步：提供监控看板链接

向用户汇报实时 Web 链接（本地文件直链，URL 中空格转为 `%20`）：
```text
file:///E:/model_dir/monitor_case/solver_dashboard.html
```

---

## 3. 一体化封装运行模式（单命令版）

对于单阶段或标准批处理任务，可直接使用封装脚本自动注入 `showProgress` 并启动监控：

```powershell
# 方式 A：使用 Python 监控器 run 子命令
python "<skills_root>/comsol-live-monitor/scripts/comsol_live_monitor.py" run `
  "_run_case.py" `
  --output-dir "monitor_case" `
  --title "Monitored Simulation" `
  --interval 3

# 方式 B：使用 PowerShell 启动器
& "<skills_root>/comsol-live-monitor/scripts/Start-ComsolMonitored.ps1" `
  -Script "_run_case.py" `
  -OutputDir "monitor_case" `
  -Title "Monitored Simulation"
```

---

## 4. 关键信号判读优先级（巡检必看）

巡检日志时必须按以下优先级依次检查：

### 4.1 缩放因变量块（Scaling Dependent Variables - 发散最早预警）
求解器装配时输出的尺度信息：
```text
缩放因变量 / Scaling dependent variables:
浓度 (comp1.cCu): 6.3e+07     ← 正常量级应等于当前解的物理尺度（如 1e2 ~ 1e4）
```
- **判读**：若某变量尺度较上一步**暴涨数个数量级**（如 $10^4 \rightarrow 10^{20}$），表明牛顿迭代正在发散。
- **动作**：**立即中止运行**，不要等待最终报 NaN。检查边界条件一致性或初始值阶跃。

### 4.2 BDF 时间步进表（瞬态推进唯一确凿证据）
```text
Step  Time  Stepsize  Res  Jac  Sol  Order  Tfail  NLfail  LinErr  LinRes
   1  0.94  1.0000000  0.94   1    1     1    5e-15   6.2e-16
```
- **判读**：`Time > 0` 且不断递增的行代表**已被求解器接受的物理时间步**。
- **注意**：`0 0 - out` 仅代表初始一致性条件完成，不代表时间步已向前推进。
- **步长崩溃（Step Size Collapse）**：若 `Stepsize < 1e-8` 且 `Tfail / NLfail` 激增，说明遭遇非线性刚性或奇异性。

### 4.3 内存水位与虚拟内存（OOM 预警）
```text
Memory: <物理用>/<物理限> <虚拟用>/<虚拟限>     （MB）
```
- **判读**：Windows 提交内存/虚拟内存逼近物理提交上限（如 >120 GB）时，COMSOL 极易报 `内存不足` 或 JVM 直接触发 `NullPointerException` 崩溃。
- **动作**：虚拟内存超高时提前准备降阶次（二次单元改线性单元）或粗化网格方案。

### 4.4 错误签名排查
在 `run_stdout.log` 和 `progress.log` 中检索：`未定义`（NaN）、`找不到一致的初始值`、`内存不足`、`无法计算`、`NullPointerException`。

---

## 5. 健康判读速查表

| 现象 | 诊断结论 | 应对动作 |
|---|---|---|
| 缩放值稳定 + BDF `Time > 0` 行持续增加 | **收敛推进正常** | 保持观察，定期向用户汇报推进百分比 |
| 缩放因变量暴涨（跨多个数量级） | **牛顿迭代发散** | 立即终止；检查动力学参数/边界过约束 |
| BDF 步长跌破 $10^{-8}\,\text{s}$ 且 Tfail 递增 | **时间步长崩溃** | 检查相积分分母是否为 0、浓度是否无下限约束，引入阻尼平滑阶跃 |
| `0 0 - out` 后虚拟内存飙升并崩溃 | **首个时间步装配 OOM** | 降低单元阶次（如二次单元转线性单元）、裁剪存储步数 |
| 进程占用 CPU 且持续更新分解日志，但无 BDF 行 | **处于大型稀疏矩阵分解中** | 查阅分解扫描台账；单次分解耗时属正常，切勿误杀 |
| progress 日志超 300s 无更新且 CPU = 0% | **内核已挂起/僵死** | 检查 `run_stdout.log` 异常栈，终止并重启 |

---

## 6. Windows 实战踩坑与故障恢复

1. **监控器报 `WinError 1455 页面文件太小`**：
   - *原因*：系统提交内存耗尽时，`psutil` 遍历进程会抛出 OS 错误。
   - *应对*：监控器已内置安全捕获；若监控器意外退出但 `comsolmphserver` 内核仍在运行，重新挂载监控即可，切勿盲目杀死求解器。
2. **Git Bash `cygheap child_copy failed` fork 失败**：
   - *原因*：Windows 内存极高负载下，MSYS/Cygwin 无法 fork 新子进程。
   - *应对*：**所有运维检查、进程查询一律使用轻量级 PowerShell 命令**（`powershell.exe -NoProfile -Command "..."`）。
3. **`mph.start(version='6.x')` 抛出 `LookupError`**：
   - *原因*：MPh 内部版本映射字典机制。
   - *应对*：统一使用 `mph.start(cores=N)`，省略 `version` 参数即可自动识别。
4. **`ModelUtil.showProgress` 无效或崩溃**：
   - *应对*：严禁调用 `ModelUtil.showProgress(True)`（会尝试打开 Swing 窗口而在 headless 模式崩溃）。必须传入绝对路径字符串：`ModelUtil.showProgress(str(abs_path))`。
5. **多代内核残留**：
   - 每次 `mph.start()` 都会拉起新的 `comsolmphserver.exe`。每次启动新计算前，核对并清理无用僵尸内核：`Stop-Process -Id <旧PID>`。
6. **Evaluate Dataset 报错 `"Dataset must be a dataset name"`**：
   - *应对*：对 Java 求解结果做数值计算时，使用 Java 数值节点 `Eval`/`EvalGlobal` 或全局 evaluate，不要直接向 mph 传未定义的 dataset 字符串。

---

## 7. 技能协同关系

- **`comsol-mcp-automation`**（上游拉起与动作执行）：负责模型建立、网格划分、参数配置及发起 `study_solve_async`。当本监控器报告 `STALE` 或 `FAILED` 时，交回给自动化工具执行取消、调参或重启。
- **`comsol-physics-materials`**（物理场收敛诊断）：当监控器发现无法起步、物理场不收敛时，参考其 `references/transient-startup-recovery.md`（初始全状态投影、CDI 阶段链、小电流正则化、因变量手动缩放）。
- **`comsol-mcp-server-setup`**（环境基础设施）：若 MCP 工具调用本身出现 JVM 卡死或环境连接失败，优先使用该技能修复环境。
