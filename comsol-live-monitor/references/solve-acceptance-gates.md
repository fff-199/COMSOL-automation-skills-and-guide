# COMSOL Solve Acceptance Gates

Use these gates when a background COMSOL run appears stuck, especially when
the native percentage remains at 4% during a large transient solve.  Do not
equate process health, numerical activity, and physical-time advancement.

## Contents

1. Three independent claims
2. Transient acceptance gate
3. Stationary acceptance gate
4. Factorization-sweep ledger
5. Variable-scale gate
6. Bounded stop/rebuild rule
7. Stage-isolated monitoring
8. Handoff evidence

## 1. Three independent claims

Report each claim separately:

| Claim | Required evidence |
|---|---|
| Process is alive | target PID exists and CPU/RSS or native progress changes |
| Solver is active | raw COMSOL log shows assembly, factorization, residual, or linear solves |
| Physics advances | transient outer table contains an accepted row with `Time > 0` |

Treat `HEALTHY` as an operating-system/resource statement only.  A healthy
process can repeatedly rebuild the first Newton matrix without accepting a
single physical time step.

Treat native progress percent as a stage indicator.  COMSOL can remain at 4%
through equation assembly, several segregated sweeps, and multiple direct
factorizations.  Do not convert 4% into elapsed physical time or ETA.

## 2. Transient acceptance gate

Find the outer time table:

```text
Step Time Stepsize Res Jac Sol Order Tfail NLfail ...
```

Accept startup only when all of these are true:

1. Parse a real data row rather than the initial placeholder
   `- 0 - out`.
2. Confirm `Step` is numeric.
3. Confirm `Time > 0`.
4. Confirm `Stepsize > 0`.
5. Confirm `Time`, `Stepsize`, and the requested probe interval have compatible
   units.
6. Confirm no NaN, Inf, OOM, nonlinear-failure, or traceback signature follows
   the row.
7. For a micro-probe, confirm the final accepted time reaches its requested
   endpoint and save a versioned solved `.mph` file.

COMSOL may emit a requested output/interpolation row such as
`- 1e-05 - out`, followed by a later numeric internal step that passes beyond
the requested output time.  Treat the `out` row as evidence that the requested
output was generated, not as a numeric accepted integrator step by itself.
Accept the endpoint only when numeric accepted rows exist, the time solver ends
normally, the saved dataset contains the requested output time, field gates
pass, and the solved model is saved.

Do not accept these as proof of time advancement:

- a version banner;
- a live PID;
- 4%, 10%, or another native percentage;
- high CPU;
- increasing RSS;
- a completed sparse factorization;
- the placeholder row at `Time = 0`;
- a stationary residual curve from an earlier stage.

## 3. Stationary acceptance gate

For a stationary preflow or seed study, require:

1. the stationary solver section reaches its normal end marker;
2. the wrapped script returns zero;
3. the expected solution tag and dataset exist;
4. required fields are finite;
5. physical field gates pass, such as nonzero developed velocity, positive
   concentrations, and bounded pressure;
6. the versioned model is saved.

Do not require a BDF step-size curve for a stationary stage.

## 4. Factorization-sweep ledger

Record every large direct factorization before deciding a solve is frozen.
For each one, capture:

- start and finish timestamps;
- process CPU-time delta;
- peak RSS and minimum available RAM;
- the variable block immediately preceding the factorization;
- whether an accepted outer time row appeared afterward.

Use a compact ledger:

| Sweep | Block | Start | End | Peak RSS | Accepted time afterward |
|---|---|---|---|---|---|
| 1 | TCD/species | ... | ... | ... | no |
| 2 | TCD/species | ... | ... | ... | no |

A direct factorization can legitimately produce no progress text for minutes.
Correlate stale text with CPU-time and memory changes.  Conversely, repeated
full-size factorizations with no accepted row prove expensive first-step
nonlinear cycling even though the process remains healthy.

Apply the same ledger to iterative solvers.  Count completed linear solves,
residual assemblies, multigrid hierarchy builds, and sparse-pattern rebuilds.
Lower RSS and a return from each GMRES call prove activity and memory relief,
but not physical progress.  If a bounded trial completes many such cycles with
zero accepted outer rows, record an advancement-gate failure and change the
startup coupling or initialization instead of merely raising iteration limits.

Set the stop threshold before launching a diagnostic probe.  A practical gate
for a memory-heavy model is: stop after two complete same-size factorization
sweeps without `Time > 0`, or immediately before a third, then change one
initialization or solver variable at a time.  Increase this allowance only when
the user explicitly accepts the additional time and memory cost.

For segregated iterative trials, distinguish raw operation counts from solver
table counters.  Before the first accepted outer row, COMSOL often does not
emit `Res/Jac/Sol/LinIt`, so dashboard fields remain empty.  Count operation
markers directly from the native progress stream:

```powershell
$text = Get-Content -LiteralPath $progress -Raw
([regex]::Matches($text, '求解线性方程组')).Count
([regex]::Matches($text, '正在组装残差')).Count
([regex]::Matches($text, '正在创建多重网格层')).Count
```

Use localized English markers on English installations.  These counts are a
bounded-activity ledger, not a residual norm and not a physical-time row.  One
outer segregated sweep can contain several linear solves because multiple
groups and group subiterations are active; record the active groups before
interpreting the ratio.

## 5. Variable-scale gate

Read every native `Scaling dependent variables` / `缩放因变量` block before a
large factorization.  Compare scales against the validated source solutions.

Flag:

- concentration scales many orders above the physical concentration;
- a global current/potential state scaled near zero when its physical range is
  order one;
- a zero-valued phase state assigned COMSOL's fallback scale of 1;
- the same field changing by orders of magnitude between A/B probes.

Keep physical initialization and numerical scaling separate.  A physically
valid zero state may need a small manual solver scale:

```python
state = model.java.sol("sol3").feature("v1").feature("comp1_rhogeff")
state.set("scalemethod", "manual")
state.set("scaleval", "1e-6")
```

Verify the next native log prints the requested scale.  Setting a property is
not sufficient evidence by itself.

## 6. Bounded stop/rebuild rule

Before stopping, verify exact target and launcher PIDs and preserve the input
model, logs, and monitor directory.  Stop only the scoped run.  Do not overwrite
the baseline or claim a solved output exists after forced termination.

Change one principal cause per A/B probe, for example:

1. full-state seed instead of flow-only seed;
2. low-current algebraic seed instead of strict zero current;
3. zero phase value versus small background phase value;
4. manual variable scale versus automatic scale;
5. direct versus iterative linear solver.

Keep the same micro-time endpoint, BDF settings, core count, and monitoring
thresholds so the comparison remains interpretable.

When a staged physics trial is used, synchronize all three generated-solver
layers: study physics activation, Variables-node `solvefor`, and segregated
step activation.  A physics interface set to off can still leave generated
fields marked for solution; a segregated step set inactive can still leave its
fields on.  Either mismatch is a structural setup error, not a convergence
result.

Use a closure ladder rather than arbitrary field combinations:

1. isolate a group already known to accept;
2. add the smallest physically closed subsystem;
3. if a partial subsystem fails, test the complete owning physics subsystem;
4. compare its transient settings with the stationary solver that produced
   the source state;
5. only then consider a labeled quasi-steady/operator-split fallback.

For turbulent Bubble Flow, `u/p` alone may not be a closed diagnostic because
momentum depends on turbulence and phase fields.  Progress through
`u/p`, `u/p+k/ep`, then complete BF including `rhogeff`.  If all bounded BF
transient stages have zero accepted rows while TCD-only accepts, report the BF
time formulation as the blocker.  A fallback that freezes developed flow,
advances TCD+gas, and updates flow stationarily at checkpoints must be labeled
as an approximation and must pass a checkpoint-size sensitivity test.

## 7. Stage-isolated monitoring

Use a fresh monitor directory and process for each expensive stage:

```text
monitor_flow_<timestamp>/
monitor_seed_<timestamp>/
monitor_transient_probe_<timestamp>/
```

Do not append a stationary preflow and transient probe to one native progress
file.  Otherwise a live residual PNG can show converged stationary data while
the transient has not produced a single row.

Allow residual and BDF PNGs to display “waiting for data”.  Empty curves are
truthful before COMSOL emits parseable rows.

## 8. Handoff evidence

For a claimed transient startup success, return:

- the accepted `Step`, `Time`, and `Stepsize` row;
- probe endpoint and elapsed wall time;
- factorization count and peak memory;
- final solver scales;
- solved model path;
- dashboard, status JSON, raw progress, history CSV, and curve JSON paths.

For a stopped diagnostic, return the exact failed acceptance gate, the number
of completed sweeps, whether the process was healthy, and the single variable
chosen for the next A/B probe.
