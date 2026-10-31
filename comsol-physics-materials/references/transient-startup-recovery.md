# Recovering a Stalled Coupled Transient Startup

Use this workflow when a TCD/species + turbulent Bubble Flow model remains in
the first transient solver percentage, repeatedly factorizes a very large
matrix, or never emits an accepted physical-time row.  Preserve the validated
baseline and build a complete, field-consistent startup state in separate
monitored stages.

## Contents

1. Diagnose the initialization chain
2. Inventory required fields
3. Solve the developed flow source
4. Compose mixed physics initial values
5. Create a low-current CDI seed
6. Configure the micro-time probe
7. Choose gas value and gas scale independently
8. Add ramps and lower limits
9. Validate every stage
10. Interpret repeated factorization
11. Failure patterns and corrections
12. Production handoff

## 1. Diagnose the initialization chain

Inspect both the study step and solver Variables node.  Do not assume a study
setting controls an already-generated solver sequence.

Record:

- transient study tag and time-step tag;
- transient solution tag;
- `v1.initmethod`, `v1.initsol`, `v1.notsolmethod`, and `v1.notsol`;
- every child state under `sol*/v1`;
- every segregated group and its `segvar` list;
- source-solution datasets;
- native dependent-variable scales.

The common silent failure is to solve only Bubble Flow in a stationary study
and then set the transient Variables node to that flow-only solution.  COMSOL
may carry or regenerate missing electrochemistry fields with poor values.  The
process remains active, but Cu/H or the global TotalCurrent potential state can
receive absurd scales and the first time step never converges.

## 2. Inventory required fields

Require a single transient source solution to contain every solved state.  A
typical TCD + Bubble Flow model needs at least:

```text
comp1_u
comp1_p
comp1_k
comp1_ep
comp1_rhogeff
comp1_Cu
comp1_H
comp1_phil
comp1_tcd_es1_phisext
```

Use the actual model tags; do not rename fields from memory.  The global
`phisext` state appears when an electrode uses `TotalCurrent` and must be
included in both the Variables node and the appropriate segregated group.

Reject a seed if any required state is missing, empty, NaN/Inf, or physically
invalid.  Check data, not only feature tags.

## 3. Solve the developed flow source

Create a separate stationary study with electrochemistry inactive and Bubble
Flow active.  Use the production inlet velocity so the transient does not
start by imposing a zero inlet on a developed nonzero field.

For a fast gas-free preflow:

```python
bf.feature("inlet1").set("U0in", "Vb")
bf.feature("init1").set("rhogeff", "0[kg/m^3]")
bf.feature("w_anode").set("GasBoundaryCondition", "NoGasFlux")
```

Run and verify finite `u`, `p`, `k`, `ep`, and `rhogeff`.  Require a nontrivial
velocity magnitude.  Keep the resulting solution tag; do not overwrite the
electrochemistry initialization solution.

Do not force inactive electrochemistry fields into this study merely to make
the solution look complete.  Derived variables owned by the inactive physics
can require undeclared intermediate variables such as `P_loss`, causing an
equation-compilation failure.

## 4. Compose mixed physics initial values

Use physics Initial Values expressions to combine validated source solutions:

```python
bf_init.set("u", [
    "withsol('sol_flow',u)",
    "withsol('sol_flow',v)",
    "withsol('sol_flow',w)",
])
bf_init.set("p", "withsol('sol_flow',p)")
bf_init.set("k", "max(withsol('sol_flow',k),1e-10[m^2/s^2])")
bf_init.set("ep", "max(withsol('sol_flow',ep),1e-12[m^2/s^3])")

tcd_init.set("initc", ["withsol('sol_cdi',Cu)", "0", "withsol('sol_cdi',H)"])
tcd_init.set("initphil", "withsol('sol_cdi',phil)")
```

This preserves developed flow and validated electrochemistry without claiming
that either partial source solution contains the other physics.

## 5. Create a low-current CDI seed

Avoid a strictly zero TotalCurrent algebraic start when the global electrode
potential becomes singular or badly scaled.  Add a small seed current, such as
1 A for a 4000 A target, and run an inexpensive
`CurrentDistributionInitialization` study.

Use the earlier CDI solution for fields solved by CDI and the mixed physics
initial expressions for fields not solved by CDI.  The resulting CDI solution
must carry all nine states listed above.

Use a regularized production current:

```text
I(t) = Iseed + (Itot-Iseed)*step1(t/tramp)
```

Choose `Iseed/Itot` small enough to be physically negligible but large enough
to give the global potential a stable order-one scale.  Log both values.

Point both solved and not-solved transient Variables settings to this complete
seed solution:

```python
v1.set("initmethod", "sol")
v1.set("initsol", "sol_seed")
v1.set("initsoluse", "current")
v1.set("notsolmethod", "sol")
v1.set("notsol", "sol_seed")
v1.set("notsoluse", "current")
```

Read the settings back before saving.

## 6. Configure the micro-time probe

Run a single small transient endpoint before the production interval.  Keep it
in its own process and monitor directory.

Robust diagnostic starting settings:

```python
t1.set("tlist", "range(0,1e-5,1e-5)")
t1.set("tstepsbdf", "intermediate")
t1.set("initialstepbdfactive", "on")
t1.set("initialstepbdf", "1e-6")
t1.set("maxstepconstraintbdf", "const")
t1.set("maxstepbdf", "1e-5")
t1.set("bdforder", "1")
t1.set("maxorder", "1")
t1.set("consistent", "off")
t1.set("rtol", "1e-3")
t1.set("keeplog", "on")
```

Treat these as diagnostic defaults, not universal production values.  Restore
higher BDF order or larger steps only after startup is proven.

## 7. Choose gas value and gas scale independently

Two valid startup strategies exist:

1. Use a small positive background `rhogeff` to regularize a phase equation
   that is singular at zero gas.
2. Use exactly zero gas to match a gas-free stationary flow source when
   `consistent=off` and the equation set tolerates zero gas.

Test them as an A/B pair.  Do not assume a positive floor is always better: a
positive transient seed can be inconsistent with a flow source solved at zero
gas and can force extra nonlinear sweeps.

Keep the numerical scale independent from the chosen physical value.  COMSOL
can assign a zero-valued gas state the fallback scale 1, which is often six
orders too large.  Set a manual scale and verify the native log:

```python
state = java_model.sol("sol3").feature("v1").feature("comp1_rhogeff")
state.set("scalemethod", "manual")
state.set("scaleval", "1e-6")
```

Expected native evidence:

```text
Effective gas density (comp1.rhogeff): 1e-06
```

The physical initial value may remain exactly zero while this numerical scale
is positive.

## 8. Add ramps and lower limits

Clamp the gas source to its physically allowed direction and cap extreme
startup current density before applying a time ramp:

```text
max(min(tcd.iloc_er1,1000[A/m^2]),0[A/m^2])
*Mw_O2/(4*F_const)*step1(t[1/s])
```

Apply nonnegativity/lower limits as one space-separated string:

```python
ll1.set(
    "lowerlimit",
    "comp1.k 0 comp1.ep 0 comp1.rhogeff 0 comp1.Cu 1.0 comp1.H 1e-3",
)
```

Match the `rhogeff` lower limit to the selected physical startup strategy.  Do
not use a positive lower limit with a zero seed unless that deliberate jump is
part of the test.

Add an absolute tolerance entry for the global TotalCurrent potential state if
it is absent.  Verify every changed expression and solver property by readback.

## 9. Validate every stage

Use these gates:

### Flow source

- stationary solve completes;
- `max(abs(u))` exceeds a project-appropriate nonzero threshold;
- all flow fields are finite;
- gas value matches the intended startup strategy.

### CDI seed

- all required fields exist in one solution;
- Cu/H are strictly positive;
- `phil` is not accidentally zeroed;
- developed velocity and pressure are retained;
- global `phisext` is present;
- field scales are physically plausible.

### Transient probe

- outer BDF table contains a numeric `Step`;
- `Time > 0` and `Stepsize > 0`;
- final accepted time reaches the micro-probe endpoint;
- no NaN/Inf/OOM/failure signature appears;
- solved model is saved.

Never call the probe successful because the process is healthy or the native
percentage changed.

## 10. Interpret repeated factorization

Count same-size direct factorizations before the first accepted time row.  One
factorization can be normal.  Multiple complete 80–100 GB factorizations with
no `Time > 0` indicate repeated nonlinear/segregated sweeps of the first step,
not a frozen operating-system process.

For diagnostic probes, set a bounded sweep budget.  After the budget is
exhausted, stop the exact target process, preserve logs, and change one item:

- source solution completeness;
- seed current;
- gas physical value;
- gas numerical scale;
- segregated grouping;
- linear solver.

Keep all other probe settings fixed.

### Audit existing linear-solver nodes before creating another one

Inspect the segregated electrochemistry/species group and every linear solver
already present below the same time-solver node.  Record node tag, method,
preconditioner, maximum iterations, and the group's active `linsolver` tag.
An imported model can contain valid but unused alternatives.

For a fixed micro-probe, compare candidates against two separate gates:

| Candidate behavior | Memory gate | Advancement gate | Decision |
|---|---:|---:|---|
| direct PARDISO repeatedly factors a very large block | fail or marginal | no accepted `Time > 0` | stop before another identical factorization |
| GMRES+algebraic multigrid lowers RSS but one linear solve is unbounded | pass | fail | reject that preconditioner for startup |
| GMRES+geometric multigrid lowers RSS and completes repeated linear solves | pass | pending until outer BDF row | keep only for a bounded outer-sweep trial |

Lower memory is not convergence.  A six-minute iterative linear solve that
eventually returns is evidence of solver activity, not proof of transient
advancement.  Accept the candidate only after the outer time table contains a
numeric row with `Time > 0` and the probe reaches its endpoint.

Reference field trial for scale only (do not copy timings as universal): a
3,717,301-DOF model plus 2,564,136 internal DOFs used roughly 90--97 GB per
PARDISO TCD/species factorization and repeated it without accepting time.
GMRES+SAAMG reduced resident memory to about 20 GB but left one linear solve
running for more than five minutes.  GMRES+GMG stayed near 20--26 GB and
returned from multiple linear solves, yet after 15 linear solves, 15 residual
assemblies, 13 multigrid constructions, and about 14 minutes it still had zero
accepted time rows.  All three therefore failed the advancement gate; GMG was
only the best bounded diagnostic candidate, not a converged solution.

If all linear candidates fail the advancement gate, run one diagnostic
`seed-hold` probe: keep total current exactly at the CDI seed value and set the
gas boundary to `NoGasFlux` over the micro-interval.  This isolates the
time/DAE machinery from the production current and gas ramps.  Restore the
production ramp and gas coupling only after that probe accepts a real time
step; label a seed-hold result as diagnostic, not production physics.

If seed-hold still cycles, repeat the same endpoint with only the TCD physics
active and carry the developed velocity, pressure, turbulence, and gas fields
as not-solved values from the complete seed.  This `tcd-only` probe separates
failure of the electrochemistry/species time block from failure of the outer
TCD--bubbly-flow segregated coupling.  Require the output Variables node to
retain the frozen fields and never use the result as a full-coupling production
solution.  First attempt the fully coupled sequence:

1. `seed-hold + tcd-only` accepts the micro-step;
2. full physics with seed-hold accepts from that staged solution;
3. full physics with production ramps accepts;
4. only then expand time range and BDF order.

If step 2 fails its bounded gate, do not keep calling it the next required
stage.  Diagnose BF as a closed subsystem.  When BF transient startup itself
fails, branch to the explicitly approximate checkpoint sequence:

1. `seed-hold + TCD+gas` with developed `u/p/k/ep` frozen;
2. TCD+gas with production current/gas ramps;
3. stationary BF update at the accepted checkpoint;
4. repeat short intervals and periodically retry full coupling.

When reusing a hand-edited solver sequence, changing only the study-step
`activate` array is insufficient.  The old Variables node and segregated steps
can still have flow fields hard-coded as solved variables.  For a TCD-only
probe, also set `solvefor=off` for velocity, pressure, turbulence, and gas
states; disable the corresponding segregated steps; keep their values sourced
from the complete seed; and leave only the TCD/species/global-potential group
active.  Otherwise COMSOL can terminate at `Time = 0` with singular matrices
and thousands of empty rows/columns for inactive `u` and `p` equations.

Reference staged success: after disabling BF `solvefor` states and segregated
groups `ss1`--`ss3`, a TCD-only seed-hold probe reduced solved DOFs from
3,717,301 to 2,825,809 and internal DOFs from 2,564,136 to 1,165,920.  It
accepted `t=1e-6`, `3e-6`, and `7e-6 s` with increasing BDF1 steps, generated
the requested `1e-5 s` output, and completed on an internal `1.5e-5 s` step.
Runtime was 868 s, peak physical memory was 26.74 GB, and `Tfail=NLfail=0`.
Finite-field gates passed for `phil`, `Cu`, `H`, carried `u`, and zero
`rhogeff`; the solved `.mph` was saved.  This is a validated diagnostic stage,
not yet a full TCD--BF production solution.

### Keep physics, field states, and segregated groups synchronized

Treat study activation, Variables-node `solvefor`, and segregated-step
activation as one atomic configuration.  Apply the rule in both directions:

| Intended stage | Study physics | `solvefor=on` | Active groups |
|---|---|---|---|
| TCD only | TCD on, BF off | `Cu`, `H`, `phil`, `phisext` | TCD group only |
| flow only | TCD off, BF on | `u`, `p` | flow group only |
| flow + turbulence | TCD off, BF on | `u`, `p`, `k`, `ep` | flow and turbulence groups |
| BF only | TCD off, BF on | `u`, `p`, `k`, `ep`, `rhogeff` | all BF groups |
| TCD + gas with frozen developed flow | TCD on, BF on | TCD states and `rhogeff` | TCD and gas groups |
| full coupling | TCD on, BF on | all required states | all groups |

For every `solvefor=off` state, set `notsolmethod=sol` and point `notsol` to a
solution that actually contains a finite value for that state.  Deactivating a
segregated step without turning its fields off gives singular/empty rows.
Turning a physics interface off while leaving its fields on gives the opposite
structural error: COMSOL reports that the segregated solver is missing those
dependent variables.  A flow-only trial, for example, must set
`solvefor=off` for `Cu`, `H`, `phil`, and `phisext`, not only deactivate the
TCD group.

Read back and log all three layers before `runAll()`:

```text
TRANSIENT_ACTIVE_PHYSICS ...
TRANSIENT_FIELD_MODE <field> solvefor=<on|off>
TRANSIENT_GROUP_MODE <group> active=<true|false>
```

### Diagnose the BF transient as a closed subsystem

Do not infer that flow is healthy merely because a stationary preflow exists.
When adding BF fields causes the first transient step to cycle, use this
closure ladder with the same endpoint and initial values:

1. `u/p` only;
2. `u/p+k/ep`;
3. complete BF `u/p+k/ep+rhogeff`;
4. only after a BF stage accepts, combine it with the already accepted TCD
   stage.

Compare the transient solver with the solver that produced the stationary
flow source.  Record at least `maxsegiter`, each group's `subdamp`, `subiter`,
`subntolfact`, linear-solver tag, and each iterative solver's `maxlinit`.
Solver settings generated for a generic transient can be much weaker than the
settings that actually converged the flow.  In one field case, the successful
stationary solver used `maxsegiter=400`, flow/turbulence/gas damping
`0.5/0.45/0.35`, turbulence/gas subiterations `3/2`, tolerance factors `1/1`,
and `maxlinit=1000`; the transient sequence used only `maxsegiter=10`, damping
`0.8/0.8/0.5`, and `maxlinit=100/200/200`.

Copying the stationary-compatible values is a justified diagnostic, but it is
still subject to the physical-time acceptance gate.  Do not call a larger
iteration budget successful merely because it continues past the old limit.
The same field case gave these bounded results, all with zero accepted time
rows:

| Stage | Relevant result before stop | Interpretation |
|---|---|---|
| TCD + `u/p`, seed-hold | 11 linear solves, 14 residual assemblies | adding flow reintroduced the stall |
| `u/p` only, original iterative solver | 13 linear solves, 14 residual assemblies | BF flow group itself did not accept |
| `u/p` only, PARDISO | 10 linear solves, 12 residual assemblies | not an iterative-linear accuracy problem |
| `u/p` from dedicated stationary `sol4` | 11 linear solves | not caused by selecting the staged `sol3` data set |
| `u/p` with backward-Euler consistent initialization | 10 linear/residual cycles | algebraic initialization alone did not fix it |
| `u/p` with stationary-compatible damping/iteration limits | 30 linear solves | old 10-iteration cap was not the only cause |
| `u/p+k/ep` | about 30 outer residual cycles | freezing gas did not close the transient |
| complete BF-only | about 30 outer residual cycles | current BF formulation still rejected BDF startup |

Before blaming source mismatch, numerically compare the carried fields across
the transient, stationary-flow, and CDI-seed solutions.  In the reference
case, `u`, `p`, `k`, `ep`, and zero `rhogeff` had identical min/max/mean/L2
statistics in `sol3`, `sol4`, and `sol5`; the BF failure therefore was not a
field-value mismatch.

### Quasi-steady checkpoint fallback

If TCD-only accepts but complete BF-only repeatedly fails the bounded
transient gate, use a deliberately labeled operator-split fallback instead of
pretending the full BDF solve is progressing:

1. keep the validated developed `u/p/k/ep` fields frozen;
2. advance TCD and the gas transport state `rhogeff` over a short monitored
   interval;
3. require accepted time rows and save that interval as a new checkpoint;
4. update the flow with a stationary BF solve using the checkpoint gas state;
5. rebuild the complete mixed seed and repeat the next short interval;
6. periodically retry the full coupled transient from an accepted checkpoint.

This is a quasi-steady/operator-split approximation, not equivalent to a fully
coupled transient.  State it explicitly in handoff material.  Choose checkpoint
spacing by a sensitivity study: halve the interval and require the quantities
of interest to change within the project's tolerance.  Do not use this
fallback when flow inertia or rapid two-way gas/flow feedback is itself the
quantity of interest.

For the TCD+gas stage, activate TCD and BF at the study level, but solve only
the TCD fields plus `rhogeff`; freeze `u/p/k/ep`; activate only the TCD and gas
segregated groups; retain the manual zero-gas numerical scale; and begin with
`seed-hold + NoGasFlux`.  Restore the current and gas-production ramps only
after that diagnostic accepts.

Reference TCD+gas checkpoint success: starting from the accepted TCD-only
stage, a `seed-hold + NoGasFlux` probe solved 2,953,165 DOFs plus 1,515,474
internal DOFs with `ss3` (gas) and `ss4` (TCD) active.  It accepted
`t=1e-6`, `3e-6`, and `7e-6 s`, generated the requested `1e-5 s` output, and
finished on an internal `1.5e-5 s` step with BDF1 step sizes
`1e-6/2e-6/4e-6/8e-6 s`.  Every row had `Tfail=NLfail=0`.  The gas group
needed zero linear iterations at zero gas; the TCD group accumulated 45 linear
iterations with final `LinErr=2.7e-4`.  Time-solver runtime was 451 s, peak
physical memory was 26.56 GB, all field gates passed, and the versioned model
was saved.  This proves the quasi-steady startup mechanism, but because current
was held at `Iseed` and gas flux was disabled, it remains a diagnostic
checkpoint rather than production electrolysis.

When a seed-hold checkpoint is saved, it contains `Itl=Iseed` and
`GasBoundaryCondition=NoGasFlux`.  A later run cannot restore production by
merely checking that the current expression contains the word `Iseed`; the
held expression passes that weak check.  Explicitly write and read back all
production couplings before solving:

```python
es1.set("Itl", "Iseed+(Itot-Iseed)*step1(t/4.0[s])")
w_anode.set("GasBoundaryCondition", "GasFlux")
w_anode.set(
    "Nrhogeff",
    "max(min(tcd.iloc_er1,1000[A/m^2]),0[A/m^2])"
    "*Mw_O2/(4*F_const)*step1(t[1/s])",
)
```

Log the three effective values.  Treat a run as production-ramp physics only
when all three readbacks exactly match the intended expressions.

If the restored `step1` production expressions turn the first TCD linear solve
into an unbounded operation, replace the startup segment with clamped linear
ramps that are provably zero at `t=0`:

```text
Iseed+(Itot-Iseed)*min(max(t/(4.0[s]),0),1)

max(min(tcd.iloc_er1,1000[A/m^2]),0[A/m^2])
*Mw_O2/(4*F_const)*min(max(t/(1.0[s]),0),1)
```

In the reference case, restoring the original `step1` expressions produced
four linear-solve markers but zero accepted rows; the fourth GMG solve ran for
more than five minutes at high CPU and was stopped by the preset single-solve
budget.  With the clamped linear ramps, the same TCD+gas production probe
accepted `t=1e-6`, `3e-6`, and `7e-6 s`, emitted the `1e-5 s` output, and
finished at internal `t=1.5e-5 s`; all rows had `Tfail=NLfail=0`.  Time-solver
runtime was 460 s, peak physical memory was 26.41 GB, final
`rhogeff.max=3.72e-15 kg/m^3`, all other field gates passed, and the model was
saved.  This is a production-ramp micro-checkpoint under the quasi-steady flow
approximation; the very short interval still represents current near `Iseed`,
not achievement of the 4000 A target.

For chained intervals, never restart the time list at zero.  Parameterize and
log absolute start/end/output times and BDF limits, for example:

```python
t1.set("tlist", "range(1e-5,1e-5,1e-4)")
t1.set("initialstepbdfactive", "on")
t1.set("initialstepbdf", "1e-6")
t1.set("maxstepconstraintbdf", "const")
t1.set("maxstepbdf", "1e-5")
```

Initialize from the accepted prior transient checkpoint and verify the first
new numeric row has `Time > previous_checkpoint_time`.  Resetting to `t=0`
would restart both ramps and invalidate claims of cumulative production-time
advancement.

Reference continuation evidence: a follow-on interval configured as
`range(1e-5,1e-5,1e-4)` initialized from `sol3, t=1e-5` and accepted its first
new row at `t=1.1e-5 s` with `Stepsize=1e-6 s` and
`Tfail=NLfail=0`.  This is the minimum evidence required before leaving a
longer interval running in the background.

### COMSOL Java/JPype mutation guards

Generated COMSOL nodes do not expose identical properties.  Inspect
`feature.properties()` before copying a property from a stationary step to a
transient step.  For example, a stationary segregated step can expose
`subddogrestartactive` while the transient step reports `Unknown property`.
Log such a setting as `unsupported` and continue with the properties that are
actually transferable.

JPype can treat a Python `int` as ambiguously matching COMSOL's boolean and
integer overloads.  Use an explicit Java integer for numerical properties:

```python
from jpype.types import JInt

segregated.set("maxsegiter", JInt(80))
iterative.set("maxlinit", JInt(1000))
group.set("subiter", JInt(3))
```

For activation, use the setter `feature.active(True/False)`; do not assume an
argument-free `active()` getter exists.  Always read back the effective string
or property value when the API provides a getter.

## 11. Failure patterns and corrections

| Symptom | Likely cause | Correction |
|---|---|---|
| Cu/H scales reach `1e7`–`1e8` | flow-only solution used for all fields | build complete low-current CDI seed |
| global potential scale is near zero | strict zero TotalCurrent start or missing state | add `Iseed`, include `phisext` |
| `P_loss must be declared` during preflow | inactive TCD derived variables forced into flow solve | keep partial solutions separate; combine with `withsol` |
| gas scale becomes 1 for zero gas | automatic fallback scaling | keep zero value, set manual scale such as `1e-6` |
| stationary preflow is extremely slow with tiny gas | positive background changes/regularizes a costly multiphase system | solve gas-free flow first; test background only in transient |
| curves show old convergence but BDF is empty | stationary and transient logs mixed | use separate monitor directories/processes |
| monitor reports `FAILED/SystemExit(0)` | wrapper mishandles successful Python exit | use updated monitor wrapper or return normally |
| iterative solver uses much less RAM but no BDF row | slow/stalled preconditioned linear or outer segregated cycling | bound by completed linear/outer sweeps; require `Time > 0` |
| fast-exit monitor misses final status/PNGs with `WinError 32` | periodic and final publishers share one temp filename | lock publication and use PID/thread-specific temp files |
| TCD-only study reports empty `u/p` equations | study physics disabled but old Variables/segregated groups still solve BF fields | turn BF `solvefor` off and deactivate its solver groups |
| flow-only study says TCD variables are missing from segregated steps | TCD physics/group disabled but TCD fields remain `solvefor=on` | turn `Cu/H/phil/phisext` solve-for off and source them as frozen values |
| `set(str, int)` has ambiguous boolean/integer overload | JPype cannot select the COMSOL overload | pass `jpype.types.JInt` for integer solver properties |
| property works on stationary group but is unknown on transient group | generated node types expose different property sets | inspect `properties()` and guard optional mutations |
| TCD-only passes but every closed BF transient stage has zero accepted rows | BF time formulation/DAE startup is the blocker | use a labeled TCD+gas quasi-steady checkpoint loop and stationary BF updates; retain full-coupling retry gates |

## 12. Production handoff

After the micro-probe passes:

1. Save the solved probe as a new baseline.
2. Start the next interval from that accepted solution.
3. Increase endpoint and maximum step gradually.
4. Restore production BDF order only after two successive interval gates pass.
5. Keep current and gas ramps active until their target values are reached.
6. Keep live residual/BDF monitoring stage-isolated.
7. Report accepted physical time, step size, failure counts, scales, peak
   memory, output model, and monitor artifacts.

Read `../../comsol-mcp-automation/references/solve-acceptance-gates.md` for the
runtime evidence and bounded stop/rebuild policy.
