# Read-Only Model Autopsy: Field Extraction, Margin Mapping & Solver Introspection

Battle-tested techniques from a **Cu electrowinning drum model** (COMSOL 6.3 +
MPh 1.3.1, 2026-08): extracting maximum knowledge from **already-solved .mph
files without running any solver and without saving anything**. Use this when
the task is "understand / diagnose / re-interpret an existing model" rather
than "build or run one". Pairs with `coupling-verification.md` (wiring audits)
and `transient-startup-recovery.md` (solve recovery).

---

## 0. Why autopsy instead of re-running

- Each transient re-run costs 45+ min; a solved model already contains the
  physics answer at every stored frame.
- Rule that motivates the whole workflow: **never launch a solve before you
  can state what question it answers.** Autopsy first; the needed run usually
  becomes obvious (and often unnecessary).
- Hard safety rules for the session: `client.load()` only, **never
  `model.save()`**, avoid creating persistent result features; if an in-memory
  dataset is created for probing, remove it and let the process exit without
  saving.

## 1. MPh session mechanics (gotchas)

- **One `mph.Client` per Python process.** Create it once in `main()` and pass
  it into worker functions; a second `mph.Client(...)` raises
  `NotImplementedError`.
- A 2.2 GB solved model loads in ~10–40 s; unload with `client.remove(model)`.
- **Dataset discovery**: `[(p.name(), p.type()) for p in (model/'datasets')]`.
  Display names are Chinese with a *double slash* separator
  (`研究 3 (0-100s 连续化)//解 3 (0-100s 连续化)`); the dataset *label* seen in
  the Java group uses a *single slash*. Match on names, not labels.
- The **default dataset may point at a t=0 steady solution** — enumerate
  datasets, evaluate `"t"` on each, pick the longest series (1-based `inner`
  indices: `idx = position_in_times + 1`).
- **Coordinates come back in the model's unit (often mm!)**. Sanity-check with
  `np.hypot(x,y).min()/max()` before building any geometry logic.
- Generic property dump for any feature/prop node:
  `obj.properties()` then `getString` / `getStringArray` / `getStringMatrix`
  with try/except fallbacks. Keys arrive as `java.lang.String` — cast `str()`
  before putting them in dicts destined for `json.dumps`.
- Print `getStringArray` results in full: default debug truncation hides that
  a list continues (a `segvar` that looks complete can be cut mid-name).
- Don't write long scripts via bash heredocs on Windows (silent truncation
  mid-string); write the file, then run it.

## 2. What a domain dataset can and cannot evaluate

- **Works on the domain dataset**: all volume fields (`cCu`, `comp1.phil`,
  `bf.phig`, `bf.muT`, `comp1.cH`, `sqrt(u^2+v^2)`, …) and **scalar
  projections** `tcd.Itot_es1/es2` (total electrode current),
  `tcd.phis_es1/es2` (applied electrode potential).
- **Fails with `FlException: Failed_to_evaluate_expression`**: any
  boundary-only field (`tcd.iloc_er1`, local current density, electrode
  overpotentials) — you cannot map `i_loc(x)` by naive evaluation.
- **Do not fight the result-dataset API** in 2D:
  `result().dataset().create(tag, "Surface")` creates a *parametric* surface
  (props `exprx/expry`), binding `data` to a Solution dataset throws
  `Invalid_dataset_type`, and `selection().set(...)` on the unbound node
  throws `Unsupported_geometry`. The productive escape is **domain-side
  inversion** (§3).
- **Variable-name archaeology**: harvest every expression that ever worked:
  `grep -rhoE "tcd\.[A-Za-z_0-9]+" scripts/ | sort | uniq -c`. Beware
  bare-name ambiguity (`phil` resolves differently across interfaces — prefer
  `comp1.phil` vs `bf.phil` explicitly).

## 3. Domain-side inversion toolkit (the workhorse)

1. One full-domain snapshot per frame: `x, y` → arc coordinate + distance to
   wall, plus the volume fields.
2. **Arc coordinate done right**: `theta = degrees(atan2(-y, x))` on
   0..180 — 0/180 at the two ends, 90 at the bottom center. Naive
   `sign(x)*arcsin(-y/r)` schemes silently lump both ends into one bin and
   split the bottom in two; always sanity-plot the binning.
3. **Near-wall bands** by distance-to-wall windows (mesh boundary layer
   ~0.5 mm first layer → e.g. 0–0.35 / 0.35–0.7 / 0.7–1.4 / 1.4–2.6 /
   2.6–6 mm), aggregated into arc bins (2° works).
4. **Local current density** `i(θ) = −σ · ∂φl/∂r|wall` from the band-pair
   φl gradient, with **σ calibrated by total-current closure**
   `Σ|i|·ΔA = |Itot_es2|`. Validation: three independent operating points
   calibrated to the same σ (66.6/66.8/66.1 S/m), matching literature
   conductivity of 1.4 M H2SO4 + 0.56 M CuSO4 at 20 °C → the whole inversion
   chain is trustworthy.
5. **Margin metric**: `M(θ) = c_ref / (c_ref − cw,min(θ))` with `c_ref` the
   *fresh inlet* concentration. Report **bin-min separately from bin-mean** —
   means wash hotspots out completely (a bin whose min is 76 can average 335).
6. **Concentration-gradient flux inversion is invalid at hotspots** (band
   nodal mixing + under-resolved wall profile; off by >100×). The φl-gradient
   channel is reliable because φl is smooth. Know which of your inversions is
   load-bearing.
7. Compute diffusivity numerically from the model's own parameter expression
   (e.g. the DCu empirical correlation) instead of assuming a constant.

## 4. Solver introspection (the "底层" layer)

```python
t1 = model.java.sol("sol4").feature("t1")       # BDF time stepper
se = t1.feature("se1")                          # Segregated
for g in se.feature().tags():                   # ss1, ss2, ss3, ll1 ...
    gd = se.feature(str(g))
    print(str(g), gd.getType(),
          list(gd.getStringArray("segvar")),    # full group membership
          gd.getString("linsolver"), gd.getString("subdamp"))
print(se.feature("ll1").getString("lowerlimit"))  # solver-level clips
```

- `ll1 LowerLimit` is **where the numerical protection kit lives**:
  `k≥0, ε≥0, rhogeff≥1e-6, cCu≥1.0`. This clipping is solver-side; it does
  *not* prevent kinetics singularities (see §5).
- Group semantics: within one BDF step, groups solve in order; later groups
  see earlier groups' fresh values, earlier groups see later groups'
  *previous-iteration* values (cross-group lag). Anderson acceleration on
  `se1` (`segstabacc=segaacc`, dim/mix/fact props) damps the loop.
- Sub-damping per group is a fossil record of past pain: the gas variable
  having its own group with the smallest subdamp (0.5) means gas update was
  the oscillation source.
- **Materials may be entirely absent** (`comp.material()` empty): conductivity
  synthesized in-physics via Nernst-Einstein on the `ice1 Electrolyte` feature
  (`MobilityModel`, `D_cCu=DCu` param references, `minput_temperature_src`).
  Check interface features before hunting material nodes.
- `SpeciesProperties.FromElectroneutrality = N` → the Nth ion is *algebraic*
  (charge balance), not a transported DOF.
- **Stored solver tree ≠ what a run injected.** Runner scripts may flip
  `maxstepconstraintbdf` to `const` at runtime; the saved file still shows the
  old value. Read both the file and the runner.
- BDF enum trap (repeated from coupling-verification.md): accepted values are
  `auto` / `const` / `expr`; the GUI label `manual` throws
  `Invalid_property_value`.

## 5. Failure-mode knowledge (bubbly flow + TCD electrowinning)

- **Singularity chain** for cathodic deposition with
  BV + `Eeq_mat=NernstEquation` (ln cCu term) + `i0Type=MassActionLaw` +
  `LimitingCurrentDensity=0` (switch OFF — `ilim` values 2000 A/m² may sit
  stored but unused; verify against actual mean current density):
  wall cCu → clip floor ⇒ Eeq diverges ⇒ group-1 Newton collapses ⇒
  `FlException: 已达到奇点`. **Forcing smaller steps (const) resolves the
  depletion trough and can reach the true singularity EARLIER than auto.**
- **Sato bubble-turbulence has two coefficients**: `C_kbf` (momentum μ_T) and
  `C_epsbf` (ε equation source). Any freeze/review of "the Sato coefficient"
  that only covers C_kbf sees half the knob.
- **End-junction localization**: with symmetric inlet/outlet geometry the
  failure zone is the narrow sector where the outlet cut meets the electrode
  arc — current density +20% above arc mean (from φl inversion), thickest
  anode gas blanket, lowest near-wall sweep velocity all coincide there.
  Elsewhere the wall layer stays fresh (margin >5×).
- **SlidingWall rotation relocates, not feeds**: rotating the cathode moves
  the depletion blob from one end to the other and can deepen it; it adds no
  mass-transfer supply.
- **Mass-BL resolution check (do this before trusting any wall concentration)**:
  estimate the physical concentration boundary layer from the actual current,
  `delta_BL = n*F*D*c_b / i_mean` (7–9 um in this project), and compare with
  the first mesh-cell height. In THIS interface family the check ends with a
  hard wall: **Bubbly Flow k-eps accepts `WallTreatment = WallFunctions`
  ONLY** (LowRe/Automatic rejected by the API — force-setting any other value
  throws `Invalid_parameter_value`). Consequences:
  - the first cell must stay in the log layer (y+ >= 30, i.e. first-layer
    height >= 30*nu/u_tau; for u_tau 0.03–0.06 m/s in water that is
    0.5–1.0 mm — a 0.335 mm first layer sits in the buffer layer at y+~11-21,
    already marginal);
  - a ~9 um species boundary layer is **irreducibly unresolved** inside this
    interface: wall concentrations are grid-smeared proxies and margins based
    on them are qualitative;
  - refining into the sublayer (y+~1) WITHOUT a low-Re treatment is
    hydrodynamically wrong — never do it just "to resolve the species BL";
  - the defensible ceiling/limiting-current answer must come from a
    **limiting-current-density BC** (wall-function compatible), not from
    mesh refinement;
  - probe enums by force-setting a candidate and READING THE FlException
    text (it lists accepted values); `getStringArray` may return only the
    current value.
  Corollaries: concentration-gradient flux inversion becomes garbage (>100x
  off); wall-region "parameter fingerprints" (e.g. Sato turbulence effects)
  are unreadable because wall values are grid-controlled. Topology
  conclusions survive; absolute numbers do not.
- **Acid/conductivity attribution**: decompose `i = -sigma(theta)*Grad(theta)`
  with sigma from Nernst-Einstein (`4*D_Cu*cCu + D_H*cH + D_HSO4*(2cCu+cH)`).
  If sigma varies only ~±10% across the arc while i varies >2x, conductivity
  (acid) distribution is a minor facilitator, not the cause of current
  crowding — the potential-gradient (geometry) carries it.
- **Kinetics cross-check**: predict `i = i0_ref*(cw/c0ref)^p *
  exp(alpha_c*F*|eta|/RT)` with `eta = -phil_wall - (E0 + RT/(nF)ln(cw/c0ref))`
  and compare shape to the φl inversion. The exponent p that minimizes the
  CV of the ratio recovers the model's MassActionLaw asymmetry (here
  p = alphaa_Cu = 1.455, CV ~17-26%) — validating inversion and kinetics in
  one shot. Large CV at rotated/deep-depletion cases flags local breakdown of
  the quasi-1D wall assumption.
- **Initial-field residue**: solved models restarted from old bases carry
  clipped cells at t=0 (global min = 1.0 / 33 / 72 across this project's
  models). Never read early-time minima as physics.
- **Parameter misnomers**: verify *where* a parameter is consumed. `Vb` in
  this model family is the inlet normal inflow velocity
  (`U0in = Vb*step1(t)`) — and *also* enters gas drift — not "bubble rise
  velocity" as its description claimed.
- **Geometry reality check**: the fluid domain may *be* the thin gap only
  (all node radii within [R, R+11 mm]); confirm from the coordinate range
  before reasoning about "the cell".

## 6. Read-only exploration playbook (six zero-solve analyses)

1. **Time evolution**: per-frame hotspot margin over all stored frames — is
   the end state quasi-steady or still drifting/oscillating?
2. **Acid attribution**: cH(θ) → σ_local(θ) shape (Nernst-Einstein with
   cHSO4 = 2cCu + cH) → decompose `i(θ) = −σ(θ)·G(θ)`: is current crowding
   geometry (gradient) or conductivity (acid) driven?
3. **Kinetics cross-check**: predict `i` from wall `cw`, `φl_wall` via BV +
   Nernst (`Eeq = E0 + RT/(nF)·ln(cw/c_ref)`) and compare shape against the
   φl inversion; a θ-independent ratio validates kinetics *and* inversion
   simultaneously.
4. **δ_film(θ) → i_lim(θ)**: wall gradient from local profile fit →
   `i_lim = nFD·c_b/δ` limiting-current map = the design-side margin file.
5. **Mass-balance closure**: bulk inventory slope vs Faraday consumption and
   through-flow — model-consistency last check.
6. **Failed-model autopsy**: failed `_failed.mph` files still store all
   pre-divergence frames; extract them to watch where cCu first touches the
   clip and how fast the near-wall profile collapses (informs whether a
   limiting-current BC would have produced a plateau).

Output pattern: per-model `.npz` snapshots + near-wall CSV + analysis JSON +
figures + a dated markdown report, all under one `margin_map_<date>/` folder;
per-frame metrics in a compact JSON for the time-axis studies.

---
*Derived from a real rotating-cathode high-voltage electrochemical diagnostic workflow (margin-map & limiting-current autopsy).*
