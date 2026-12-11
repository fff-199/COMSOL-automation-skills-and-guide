# Live Background Solve Monitoring

Use this reference for unattended COMSOL solves that need native solver progress,
resource telemetry, failure detection, and COMSOL/Fluent-style convergence plots.
It applies to MPh scripts, Java API scripts, and existing `.mph` workflows whose
solve call blocks for minutes or hours.

## Contents

1. [Monitoring contract](#1-monitoring-contract)
2. [Architecture](#2-architecture)
3. [Non-negotiable COMSOL API rules](#3-non-negotiable-comsol-api-rules)
4. [Bundled files and installation](#4-bundled-files-and-installation)
5. [Launch a new monitored solve](#5-launch-a-new-monitored-solve)
6. [Attach to an existing progress stream](#6-attach-to-an-existing-progress-stream)
7. [Explicit integration in an MPh script](#7-explicit-integration-in-an-mph-script)
8. [Artifacts and data contracts](#8-artifacts-and-data-contracts)
9. [Residual and time-step curve semantics](#9-residual-and-time-step-curve-semantics)
10. [Health states and thresholds](#10-health-states-and-thresholds)
11. [Failure propagation](#11-failure-propagation)
12. [Operational verification](#12-operational-verification)
13. [Troubleshooting](#13-troubleshooting)
14. [Handoff checklist](#14-handoff-checklist)

## 1. Monitoring contract

Before launching, identify and record:

- absolute source model path;
- absolute solve-script path;
- intended study/solver tags and expected stages;
- output model path, including the failure-snapshot policy;
- dedicated monitor output directory for this run;
- Python interpreter that imports `mph`, `psutil`, and `matplotlib`;
- core count;
- memory warning and critical thresholds;
- stale-progress threshold;
- output time range or stationary target.

Use a new monitor directory for every production run. Do not mix artifacts from
different runs, because an old progress file or PNG can make a dead run appear
healthy.

Monitoring does not repair a bad model. Preserve the validated model physics,
study sequence, solver settings, and initial-value inheritance unless the user
also asked for numerical changes.

## 2. Architecture

The bundled workflow separates model control from observation:

```text
Start-ComsolMonitored.ps1
  -> detached hidden Python process
     -> comsol_live_monitor.py run
        -> wraps mph.Client(...)
        -> enables ModelUtil.showProgress(<absolute file>)
        -> runs the original solve script unchanged
        -> monitor thread reads files and OS process metrics only

COMSOL native progress stream
  -> comsol_progress.log
  -> English/Chinese parser
  -> solver_status.json + solver_history.csv + solver_series.json
  -> residual_plot.png + step_size_plot.png
  -> solver_dashboard.html
```

The monitor thread must not call the COMSOL Java API. MPh/JPype access is
thread-sensitive; observing a disk file avoids cross-thread JVM calls while the
main thread is blocked inside `run()`, `runAll()`, or `model.solve()`.

## 3. Non-negotiable COMSOL API rules

### Use the filename overload

After the JVM has started, enable progress with a string path:

```python
from pathlib import Path
from com.comsol.model.util import ModelUtil

progress = Path("monitor/comsol_progress.log").resolve()
progress.parent.mkdir(parents=True, exist_ok=True)
ModelUtil.showProgress(str(progress))
```

Never use:

```python
ModelUtil.showProgress(True)
```

The Boolean overload requests a Swing progress window and may fail headlessly
with `No toolkit factory 'swing' found`.

### Do not assume `se1.log` exists

`keeplog` on a time-solver node is commonly valid:

```python
t1 = model.java.sol("sol3").feature("t1")
t1.set("keeplog", "on")
```

The Segregated node property `log` is not portable across COMSOL versions or
solver layouts. Only set it when it appears in `se1.properties()`. Native group
residuals should normally be read from `ModelUtil.showProgress(String)`.

### Enable progress after `mph.Client`

The JVM and COMSOL classes do not exist before `mph.Client(...)` returns. The
bundled `run` wrapper monkey-patches `mph.Client`, enables the progress stream
immediately after the real client is created, and then executes the original
script with `runpy`.

## 4. Toolkit location and installation

The monitor scripts live in the standalone toolkit, whose root is the
`COMSOL_MONITOR_ROOT` environment variable (older copies once bundled
under `comsol-mcp-automation/scripts/` are obsolete — always use the toolkit):

```text
%COMSOL_MONITOR_ROOT%\
  comsol_live_monitor.py
  Start-ComsolMonitored.ps1
  requirements.txt
```

Install into the interpreter selected by `probe_comsol_env.py`:

```powershell
$toolkit = if ($env:COMSOL_MONITOR_ROOT) { $env:COMSOL_MONITOR_ROOT } else { Join-Path $env:SKILLS_ROOT 'comsol-live-monitor\scripts' }
& "<path-to-python.exe>" -m pip install -r (Join-Path $toolkit "requirements-monitor.txt")
```

The requirements are:

- `mph>=1.3.1` for COMSOL control;
- `psutil>=5.9` for process-tree, CPU, and memory telemetry;
- `matplotlib>=3.5.0` for headless PNG charts.

Do not install into an arbitrary Python environment when the probe already
identified the interpreter that can import `mph`.

## 5. Launch a new monitored solve

Prefer the PowerShell wrapper for unattended Windows runs. It launches a hidden
independent process, redirects standard streams, writes `launch.json`, and opens
the dashboard unless `-NoOpenDashboard` is supplied.

```powershell
$toolkit = if ($env:COMSOL_MONITOR_ROOT) { $env:COMSOL_MONITOR_ROOT } else { Join-Path $env:SKILLS_ROOT 'comsol-live-monitor\scripts' }
$launcher = Join-Path $toolkit "Start-ComsolMonitored.ps1"

& $launcher `
  -Python "D:\path\to\python.exe" `
  -Script "D:\project\solve_model.py" `
  -OutputDir "D:\project\monitor_run_20260803_201546" `
  -Title "Production COMSOL live monitor" `
  -Interval 5 `
  -WarningFreeGB 20 `
  -CriticalFreeGB 8 `
  -StaleAfterSeconds 600
```

Pass original solve-script arguments through `-ScriptArgs`:

```powershell
& $launcher `
  -Python "D:\Python\python.exe" `
  -Script "D:\project\solve_model.py" `
  -OutputDir "D:\project\monitor_voltage_3p7" `
  -ScriptArgs @("--voltage", "3.7", "--cores", "8")
```

The wrapper uses `Start-Process -WindowStyle Hidden`. Do not run a production
solve as a foreground shell command that will be killed when a tool call times
out. If a host job controller still terminates child processes, use WMI process
creation as the fallback described in `inspection-gotchas.md`.

The launcher PID in `launch.json` may be a virtual-environment shim. The
`target_pid` in `solver_status.json` is the Python process actually executing
the monitor and in-process COMSOL runtime. Report both when they differ.

## 6. Attach to an existing progress stream

Use `watch` only when another process already enabled the filename progress
stream and its PID is known:

```powershell
$tk = if ($env:COMSOL_MONITOR_ROOT) { $env:COMSOL_MONITOR_ROOT } else { Join-Path $env:SKILLS_ROOT 'comsol-live-monitor\scripts' }
$tool = Join-Path $tk "comsol_live_monitor.py"

python $tool watch `
  --progress "D:\run\comsol_progress.log" `
  --pid 12345 `
  --output-dir "D:\run\monitor" `
  --interval 5 `
  --warning-free-gb 20 `
  --critical-free-gb 8 `
  --stale-after 600
```

`watch` cannot create native solver output retroactively. If the target process
never called `ModelUtil.showProgress(<file>)`, restart it through the `run`
wrapper or modify the solve script explicitly.

For a one-time parser check:

```powershell
python $tool parse "D:\run\comsol_progress.log"
```

## 7. Explicit integration in an MPh script

Use explicit integration when monkey-patching is undesirable:

```python
from pathlib import Path
import mph

from comsol_live_monitor import enable_comsol_progress, configure_time_solver

client = mph.Client(cores=16)
enable_comsol_progress(Path("monitor/comsol_progress.log"))

model = client.load("baseline.mph")
t1 = model.java.sol("sol3").feature("t1")
settings = configure_time_solver(t1)
print(settings, flush=True)
model.java.sol("sol3").runAll()
```

If importing from the skill directory, insert the script directory explicitly
or copy the reusable monitor module next to the project script. Keep project
physics code outside the skill.

## 8. Artifacts and data contracts

Each monitor directory contains:

| Artifact | Purpose |
|---|---|
| `launch.json` | Launcher PID, interpreter, script, thresholds, and paths |
| `comsol_progress.log` | Authoritative native COMSOL solver stream |
| `solver_status.json` | Latest parsed state, health, process tree, and artifact ages |
| `solver_history.csv` | One telemetry row per monitor interval |
| `solver_series.json` | Full parsed residual and time-step series used by plots |
| `residual_plot.png` | Log-scale residual/error convergence plot |
| `step_size_plot.png` | Physical time vs BDF step size, plus NLfail when present |
| `solver_dashboard.html` | Auto-refreshing overview with charts, tables, and log tail |
| `solve_stdout.log` | Wrapped Python standard output |
| `solve_stderr.log` | Wrapped Python standard error |

All JSON, HTML, and PNG outputs use atomic replacement. Readers should never
observe a partially-written status file or image.

The original progress log is the ground truth. Generated JSON and plots are
derived views; diagnose parser discrepancies against the raw log tail.

## 9. Residual and time-step curve semantics

### Stationary stages

Stationary segregated solves do not have transient Step or physical-time rows.
Plot each group residual against a per-group residual sample number. Also plot
iteration `ResEst` against sequential observation count. A missing physical
time during a stationary pre-solve is expected, not a monitoring failure.

### Transient stages

Parse the outer table separately from inner nonlinear iteration tables:

```text
Step Time Stepsize Res Jac Sol Order Tfail NLfail [LinErr LinRes]
```

Use this table for:

- `simulation_time_s`;
- BDF `step_size_s` and `bdf_order`;
- `Tfail` and `NLfail`;
- accumulated `Res/Jac/Sol` counts.

Inner rows commonly contain:

```text
Iter SolEst ResEst Damping Stepsize #Res #Jac #Sol [LinIt] LinErr LinRes
```

Never let an inner iteration row overwrite the outer physical time. Their
numeric shapes are similar and a naive parser produces believable but wrong
time values.

### Interpreting curves

- Downward residual trends indicate convergence, but plateaus can be normal
  during strongly coupled variable-block transitions.
- A rapidly shrinking BDF step signals a difficult transient region.
- Increasing `NLfail` means repeated nonlinear rollback/retry.
- Increasing `Tfail` means time-step failure and recovery.
- A high residual isolated to one Segregated Group identifies the difficult
  variable block.
- COMSOL progress percent describes the current solver activity; it is not a
  reliable fraction of requested physical time. Prefer `simulation_time_s`.

## 10. Health states and thresholds

The dashboard exposes these states:

| State | Meaning |
|---|---|
| `HEALTHY` | Process is alive; memory and progress age are within limits |
| `LOW_MEMORY` | Available RAM is below the warning threshold |
| `CRITICAL_LOW_MEMORY` | Available RAM is below the critical threshold |
| `STALE_PROGRESS` | Native progress file exists but has not changed in time |
| `NO_PROGRESS_LOG` | Process is alive but no native progress file appeared |
| `PROCESS_EXITED` | Watched process is no longer alive |
| `COMPLETED` | Wrapped script returned normally |
| `FAILED` | Wrapped script raised or exited nonzero |

Final states override transient resource warnings.

Choose thresholds for the machine, not the project copied from another host:

- portable defaults: warning 4 GB, critical 2 GB, stale 300 s;
- 128 GB production workstation: warning 20 GB, critical 8 GB, stale 600 s;
- on a 32 GB workstation, do not copy the 20 GB warning threshold blindly.

A stale warning does not prove deadlock. Sparse output during a large direct
factorization can be legitimate. Correlate progress age with CPU, process RSS,
memory changes, and the raw activity line before stopping anything.

## 11. Failure propagation

The wrapper marks a script `COMPLETED` only when it returns normally. Therefore
every caught solver failure must escape the script:

```python
try:
    model.java.sol("sol3").runAll()
except Exception as error:
    save_failure_snapshot_if_safe()
    print(f"solve failed: {error}", flush=True)
    disconnect_if_safe()
    raise
```

Alternatively use `sys.exit(1)` after logging and saving. Never catch a solver
exception, print it, and fall through to the end of the script; that converts a
numerical failure into a false `COMPLETED` status.

The bundled wrapper treats `SystemExit(None)` and `SystemExit(0)` as successful
completion, so the conventional `raise SystemExit(main())` entry point is safe.
It treats nonzero and string exit codes as failures.

Use a versioned failure snapshot. Avoid overwriting the validated baseline or a
previous diagnostic snapshot unless the user explicitly chose that policy.

## 12. Operational verification

Before production launch:

1. Run `probe_comsol_env.py --json` and select the reported MPh interpreter.
2. Compile the monitor and solve script with `python -m py_compile`.
3. Confirm `mph`, `psutil`, and `matplotlib` import in that interpreter.
4. Confirm the source model, study tag, output path, and monitor directory.
5. Confirm no duplicate production solve already owns the same output paths.
6. After changing the wrapper, run two fast-exit smoke tests: one script that
   raises `SystemExit(0)` and one that raises `SystemExit(3)`.  Require wrapper
   exit codes 0 and 3 respectively, final health `COMPLETED` and `FAILED`, and
   the presence of `solver_status.json`, dashboard HTML, both PNGs, and series
   JSON.  A successful compile alone does not test final-state publication.

After launch, verify at least two monitor intervals:

1. launcher PID exists;
2. `solver_status.json` reports an alive target process;
3. `comsol_progress.log` starts with the COMSOL version banner;
4. progress file size or modification time changes;
5. status timestamp advances;
6. residual PNG and series JSON update after residual rows appear;
7. raw progress tail shows the expected study/solver stage;
8. error scan finds no `Traceback`, OOM, NaN, or solver-failure signature.
9. Feed one real outer row through both the snapshot parser and history parser.
   COMSOL 6.4 transient rows can end with three fields, `LinIt LinErr LinRes`,
   and `LinRes` may be `-`.  Do not use an older two-field regex: it silently
   leaves physical time and both live PNGs empty even while the solve advances.

Useful snapshot command:

```powershell
$s = Get-Content "D:\run\monitor\solver_status.json" -Raw | ConvertFrom-Json
[pscustomobject]@{
  Health       = $s.health
  Timestamp    = $s.timestamp
  Activity     = $s.solver_progress.activity
  Progress     = $s.solver_progress.progress_percent
  PhysicalTime = $s.solver_progress.simulation_time_s
  StepSize     = $s.solver_progress.step_size_s
  NLfail       = $s.solver_progress.nonlinear_failures
  FreeGB       = $s.system.memory_available_gb
  ProgressAge  = $s.artifacts.comsol_progress.age_s
  TargetPid    = $s.target_pid
} | Format-List
```

Error scan:

```powershell
Select-String `
  -LiteralPath "D:\run\monitor\comsol_progress.log", `
               "D:\run\monitor\solve_stderr.log" `
  -Pattern "Traceback|OutOfMemory|Failed to find a solution|Nonlinear solver did not converge|NaN"
```

Do not block an agent tool call for the entire solve. Hand the live dashboard
and status paths back to the user while the detached process continues.

When working in the Codex desktop app, return the dashboard as a clickable
absolute local-file link.  If the in-app browser rejects `file://` navigation,
do not start an HTTP server or switch browsers merely to bypass that security
boundary.  Inspect `solver_status.json`, the raw progress log, and the two PNGs
directly, and let the user open the local HTML link in the host shell.

## 13. Troubleshooting

### No progress file

- Confirm `mph.Client(...)` actually ran.
- Confirm the wrapper options appear before the positional solve-script path.
- Confirm the directory is writable.
- Confirm the script did not replace or bypass the patched `mph.Client` symbol.
- For explicit integration, confirm `enable_comsol_progress()` runs after the
  client starts and before the solve.

### `No toolkit factory 'swing' found`

The Boolean overload was called. Replace it with an absolute filename string.

### Empty stdout/stderr but active native progress

Some solve scripts call `os.dup2()` and redirect C-level descriptors to their
own engine log. Treat `comsol_progress.log` as the solver source of truth and
record the extra engine-log path separately.

### Curves say “waiting for data”

- Equation compilation, matrix assembly, and factorization may precede the
  first residual row.
- A stationary stage has no BDF curve; only the residual curve should populate.
- Confirm `solver_series.json` contains `iterations.res_est` or segregated
  groups.
- Inspect raw rows before changing the parser.
- Count raw assembly/linear/multigrid activity to distinguish active first-step
  cycling from a dead process, but do not plot those counts as residual norms.
- Do not invent a Fluent-like residual value when COMSOL has not emitted one.
  The honest chart state before a parseable residual/error row is “waiting for
  data”.  Physical-time and BDF curves must remain empty until a numeric outer
  row has `Time > 0`.

### The dashboard watcher died but the COMSOL solve is still alive

Preserve the original progress stream and attach a fresh watcher in a new
output directory.  Do not restart the expensive solve merely because a JSON or
PNG publisher failed:

```powershell
python comsol_live_monitor.py watch `
  --progress "D:\run\original-monitor\comsol_progress.log" `
  --pid 12345 `
  --output-dir "D:\run\corrected-watcher" `
  --title "Corrected live monitor" `
  --interval 5 `
  --stdout-log "D:\run\original-monitor\solve_stdout.log" `
  --stderr-log "D:\run\original-monitor\solve_stderr.log" `
  --warning-free-gb 20 `
  --critical-free-gb 8 `
  --stale-after 600
```

Verify the supplied PID from its full command line before attaching.  A watch
process can report only whether the target remains alive; it does not own the
target's exit code.  Use the original wrapped monitor's final state and solve
logs to distinguish normal completion from failure.  Label the replacement
directory clearly so users do not open the stale dashboard.

### Plot generation fails

- Import `matplotlib` in the selected interpreter.
- Use the bundled requirements file.
- Keep the `Agg` backend; do not request a GUI backend in a hidden process.
- If a very short wrapped script raises `WinError 32` while replacing
  `residual_plot.tmp.png`, the periodic publisher and final publisher raced on
  one temporary filename.  Serialize `_publish()` with a per-monitor lock and
  use temporary names containing both process ID and thread ID before the
  atomic `replace()`.  Apply the same rule to text/JSON writes.
- A browser, antivirus scanner, or concurrent reader can briefly deny an
  otherwise-correct `os.replace()` with `WinError 5`.  Retry atomic replacement
  with bounded subsecond backoff.  Catch publication errors inside the periodic
  monitor loop so one transient file lock cannot kill live monitoring; print
  the error and retry on the next interval.  Final publication failure must not
  convert a successful COMSOL solve into a failed solve.

### Python `SystemExit` is classified incorrectly

`runpy.run_path()` propagates `SystemExit`; it is not an ordinary `Exception`.
Catch it explicitly.  Treat `code is None` and numeric zero as normal
completion, and propagate nonzero/string codes as failure.  Always let the
monitor publish its final state after the wrapped script exits.

### Process RSS looks too small

The launcher may be a venv shim. Read `target_pid` and the `process_tree` in
`solver_status.json`. In standalone MPh mode, COMSOL may be loaded in-process
inside the target Python rather than appearing as a separate Java executable.

### Health is stale while CPU is high

Do not terminate immediately. Large sparse/direct linear solves can run without
new text output. Check whether RSS, CPU time, and system memory continue to
change; wait for another bounded observation window.

## 14. Handoff checklist

Report these items when leaving a solve running:

- current stage, activity, native progress percent, and physical time if any;
- launcher PID and target PID;
- health, free memory, CPU, process RSS, and progress-file age;
- residual sample count and whether the PNG has real data;
- dashboard, status JSON, raw progress log, history CSV, and curve JSON paths;
- output model and failure-snapshot paths;
- exact warning/critical/stale thresholds;
- verification duration and error-scan result;
- the expected next stage, especially when physical time is blank during a
  stationary pre-solve.

Leave the solve running unless the user asked to stop it or a confirmed failure
requires intervention.

When a transient stays at one native percentage, read
[solve-acceptance-gates.md](solve-acceptance-gates.md) before calling it stuck or
claiming progress.  Require an accepted outer row with `Time > 0`.
