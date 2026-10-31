# Headless From-Scratch Reproduction Pipeline (Battery Plating / SEI / Thermal Runaway)

Battle-tested workflow from a 2026-10 lithium-ion project that **rebuilt three
frontier physics models from scratch** (fast-charge Li plating P2D, Pinson–Bazant
SEI aging, Hatchard 0D thermal runaway) as fully scripted MPh pipelines —
12+3+40 parametric cases, zero manual GUI steps, all validated against
literature signatures. Use this file when you need to **reproduce a published
model or an Application Library case as a from-scratch scripted build**, or when
a headless build fails in ways the error message does not explain.

Companion assets that actually ran (copy patterns from them):
`F:\comsol files\电化学\frontier_battery\` — `build_*.py` / `export_*.py` /
`analyze_*.py` / `comsol_csv.py` / `README_复现报告.md`.

---

## 1. Recon phase: read these BEFORE writing any build code

Order matters — each step feeds the next:

1. **`<case>_parameters.txt` ships next to most Application Library cases**
   (`.../Battery_Design_Module/<folder>/<case>_parameters.txt`). It is the
   complete parameter dictionary with descriptions — transcribe from it instead
   of re-typing from a PDF. Verify nothing is dropped (see §4: one dropped
   `sigmas_pos` cost four debug cycles).
2. **`physics_list_features` (recursive) → feature tree**, then
   **`physics_feature_info` per nested feature** (e.g. `liion/pce1/per2`) for
   exact kinetics expressions, stoichiometry arrays (`Vib`), and property
   values. Copy expressions verbatim — "almost the same" kinetics silently
   changes physics.
3. **`model_export_java` (decode_unicode)** → parse material-definition
   statements and **replay** them into freshly created `material()` nodes
   (bracket-balanced call-chain parser; see the `replay()`/`split_calls()`
   helpers in `build_plating_fastcharge.py`).
4. Export everything to a `ref_official/` folder next to the project so the
   build script is re-runnable without COMSOL GUI.

The official `.mph` stays **read-only forever**. The discipline: empty
`client.create()` → new component/geometry/physics → replay materials →
transcribe kinetics → own mesh/solver/study design.

## 2. Error-message asymmetry: diagnose through MCP, build through MPh

A failing `study.run()` inside an MPh **script** surfaces as a truncated Java
exception tail (`无法计算表达式的雅可比矩阵` on `Isx*test(phisx)`), which points
nowhere. The **same model loaded in the MCP session and solved via
`study_solve` returns the full chained cause**:

```
未定义变量: sigmas_pos - 域: 3
  → comp1.liion.sigmaxx → comp1.liion.isx → comp1.liion.Isx → Jacobian fail
```

That one interactive solve identified the root cause that four scripted
debug rounds had missed. **Workflow: when a scripted solve fails opaquely,
save/load the model in the MCP session and run the study there for the real
error chain.** If the model dies before its first save, add a temporary
pre-solve `model.save(..._pre.mph)` (but remember §5 locking).

Second pattern that worked: **bisect with env-var feature toggles**
(`USE_CDC/USE_PER2/USE_SOC` switching cdc1 vs. simple current BC, plating
reaction on/off, SOC init on/off) in one parametrized debug script — six runs
localized a three-way interaction.

## 3. Build-phase rules (each one was a real failure here)

| # | Rule | Failure it prevents |
|---|---|---|
| 1 | A fresh `liion` interface has **no** `PorousElectrode` — explicitly `create()` it and its nested `pin1`/`per1` (try-create/except-feature) | `未知物理场特征 pce1` |
| 2 | Surface species (`setIndex("Species", ...)`) **only on the electrode hosting the side reaction**. Renamed species inherit the default reaction's stoichiometry → main reaction starts "plating" → Jacobian singularity | Silent wrong physics / singular at t≈0 |
| 3 | `socicd1` sub-selections `neges1`/`poses1` must be assigned **even when the SOC feature is otherwise unused** | `选择为空` compile error |
| 4 | Post-processing operators (`intneg`/`minop` couplings) must exist **before the first solve** — later ones are unknown to the dataset (`未知函数或算子`) | Export crashes after successful solve |
| 5 | liion current sign: **positive = charge**, negative = discharge (`Crate_dch=-C_rate`) | Charging an empty cell / instant singularity |
| 6 | `ElectrodePotential` BC potential property is **`Evsref0`** (not `phis0`) | `未知参数` |
| 7 | Global ODE interface type string is **`"GlobalEquations"`**; 0D component via `component().create(tag, 0)` (geom dim 0 is rejected); equation properties are `name` / `equation` (f=0 form) / `initialValueU` | `未知物理场接口: 常微分方程` |
| 8 | MCP session holds a lock on any `.mph` it has loaded — `model_remove` (or disconnect) before a script saves to that path | `文件已被其他程序锁定` |
| 9 | Set `Nel`, boolean-style flags as **strings** (`"5"`, not int) when MPh reports ambiguous overloads | `Ambiguous overloads` |
| 10 | `pin1`/`per` feature `StudyStep` property auto-links to the running study — no manual wiring needed for `cdc1` built-in events | — |
| 11 | Bind the common model input temperature: `J.common("cminpt").set("modified", [["temperature", "T"]])` when the model is other-than-default isothermal. Material properties can take T via the **common input** (electrolyte κ/D groups) even when other expressions use a `T` param directly — skipping the binding silently freezes those at 293.15 K. Invisible at 298 K (5 K error), badly wrong at low temperature. Also check the source model's Java export for `common("cminpt")` and transcribe it | Silent wrong physics: less electrolyte polarization at low T → delayed CV/plating |
| 12 | Application-Library cases ship **parametric datasets that `Data` export silently refuses** (`run()` no-ops, `anythingwritten=off`). Re-run the physics in memory with a **fresh clean study** (cdi+time) and export its new dataset; note the case's own studies may contain leftover `param` steps that hijack re-runs into parametric datasets again | Exports that "succeed" but write no file |
| 13 | Multi-stage study `StoreSolution` trap: `study().run()` creates auxiliary solution nodes (`sol4`/`sol5`) for intermediate steps (`su1`/`su2`). Iterating solutions by study name grabs the wrong solver state (giving $U \equiv 0$). | Filter solution nodes containing `'t1'` feature explicitly when creating the export dataset |
| 14 | Concentrated species `fc.tflux<Species>` is mass flux $[kg/(m^2\cdot s)]$, not molar flux. | Divide by molar mass ($M_{O2}=0.032$) when evaluating Faraday closure |
| 15 | Reactive/phase-change stiff source terms ($Q_l = k_w(a_w-1)$) stall segregated solvers. | Set `se1.set("maxsegiter", 50)` and `t1.set("maxstepbdf", 0.1)` for robust convergence |


## 4. Solve/export orchestration (the pipeline skeleton)

```python
# 1) build model, mesh, study  →  2) create couplings/numericals BEFORE solving
# 3) per case: set params → run → EXPORT IMMEDIATELY → next case
# 4) model.save() only at the very end
```

- **Export immediately after each solve, inside the loop.** Re-running a study
  **overwrites its dataset** (`研究 X/解 N` keeps only the last run) — solutions
  from earlier sweep points are silently lost otherwise (this cost one full
  re-run of the oven sweep).
- Export node tags must be **unique per file** — `"exp_" + str(abs(hash(fname)) % 10**8)`;
  duplicate tags abort the second export (`已存在具有给定名称的对象`).
- Expressions referencing a **feature disabled in that study** are undefined in
  its dataset (calendar float study disables `cdc1` → `liion.cdc1.phis0`
  unresolvable). Maintain two export expression sets per dual-study model.
- `Data` export's `header` property is an **on/off switch**, not a column-name
  list; set `expr`/`unit`/`filename` only.
- Log full output to a file (`python build_x.py > run_x.log 2>&1`) — piping
  through `tail` discards the traceback body you will need.

## 5. Post-processing: the wide-CSV contract

COMSOL `Data` exports are **wide tables**: one row per mesh node, columns =
expressions grouped by time (`expr1 @ t=0, expr2 @ t=0, ..., expr1 @ t=1, ...`),
`% x,<col>@t=...` header after `%` preamble lines. **0D datasets have no x
column** (first data column is already data). Reusable parser:
`comsol_csv.py::load_comsol_export(fp) → (times, names, data[nrows, ntimes, nexpr])`.

Always re-derive derived quantities from **currents/integrals, not from
accelerated state variables**: a `Vib=t_factor` species accumulates 100× its
physical amount — reading film thickness straight from `c_sei` gave 8 cm of SEI
before the `/t_factor` bookkeeping fix (44 nm after). Physical-sanity-check every
derived magnitude once against a hand estimate.

## 6. Validation design that made the reproduction credible

- Anchor at least one **dimensional sanity check** to a known literature
  signature: the Hatchard reactant masses were pinned by requiring SEI
  self-heating to cross 0.02 °C/min at 90 °C.
- Extract **quantitative signatures**, not just "it converged": stage
  temperatures (141/201/163 °C), √t log-log slopes (0.42–0.48), plating onset
  times vs. the analytic scaling law (localization factor γ = i_eff/i_avg).
- Design one **parameter study the source never ran** (here: F-K size sweep) —
  it turns a reproduction into a demonstration.
- Write `*_summary.txt` metric files from the analyzer so the report cites
  numbers traceably.

## 7. Reference implementation map

| Model | Build | Non-obvious bits |
|---|---|---|
| Plating P2D (12 cases) | `build_plating_fastcharge.py` + `run_plating_extra.py` | dual `PorousElectrodeReaction` with CR-coverage-limited stripping; `LiMetal`/`LiDead` species; `cdc1` CC-CV state machine; voltage-window `socicd1` |
| SEI aging (3+1 studies) | `build_sei_aging.py` | Pinson–Bazant user kinetics on `per2` (`ilocmat`), `sf0`/`sigmaf` film resistance, `t_factor` stoichiometry trick, dual BC (cdc1 + ElectrodePotential) toggled per study via step `disabledphysics` |
| Thermal runaway 0D (40 cases) | `build_thermal_runaway.py` | 0D component + `GlobalEquations`, 5 state vars, sigmoid separator melt as effective Cp, parametric oven/size sweeps with in-loop export |
| Two-Phase PEMFC 2D (5 polarization pts + 60s flooding) | `build_two_phase_pemfc.py` + `export_comsol_native_figures.py` | `HydrogenFuelCell` interface, automatic phase feature deduction, Thin GDE, potentiostatic 2D BC, staged solver sequence (`cdi` -> `cdi2` -> `stat` -> `time`), StoreSolution auxiliary solution filtering (`'t1'`), Faraday mass-flux closure (<1.02%), segregated solver tuning (`maxsegiter=50`), native `Image2D` with official logo and 1:15 anisotropic scale |

