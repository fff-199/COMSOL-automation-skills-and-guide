# MPh and MCP Gotchas

Use this file when direct COMSOL automation starts failing for non-obvious reasons.

## 1. One Client Per Python Process

Treat the COMSOL client as effectively singleton-like within one Python process.

- avoid creating multiple clients in the same process
- prefer clearing models or reusing the active client
- if the session gets into a bad state, restart the process cleanly

## 2. Prefer Validated Model Structure Over Rebuilding Blindly

If the Desktop model already works:

- inspect it first
- preserve tags, selections, studies, and couplings
- use Java export when a hand-written reconstruction becomes fragile

## 3. Common Boundary Property Names

These names are easy to misremember:

- heat flux often uses `q0`
- fixed temperature often uses `T0`
- laminar-flow inlet velocity often uses `U0`
- laminar-flow outlet pressure often uses `p0`
- convective heat flux commonly uses `h` and `Text`

If a boundary condition call fails, verify the exact property names before assuming the selection is wrong.

## 4. Selections Drift After Geometry Changes

After boolean operations, imports, or major geometry edits:

- boundary numbers may change
- named selections may need rebuilding
- physics assignments may silently point to the wrong entities

Re-check selections whenever geometry structure changes.

## 5. `model.java` Is an Object, Not a Callable

When dropping to the Java bridge in MPh:

- use `model.java`
- do not call `model.java()`

Use the Java bridge only when the higher-level API is insufficient.

## 6. Time and Sweep Results Need Explicit Indexing

For postprocessing:

- use inner indices for time-dependent solutions
- use outer indices for parametric sweeps
- keep dataset names explicit when multiple solutions exist

Do not assume the default dataset always points at the result the user wants.

## 7. Save Milestones

For nontrivial automation:

- save a clean baseline before structural edits
- save after physics and study configuration stabilize
- save again after a successful solve if the result should be reused

This makes fallbacks much cheaper when a later edit breaks the model.

## 8. Documentation Strategy

Prefer this lookup order:

1. installed COMSOL docs under the detected COMSOL root
2. local example models and exported Java from validated baselines
3. `pdf_search` MCP tool — queries the local ChromaDB knowledge base. Chunk 数与 PDF 数随机器变化,以 `pdf_search_status` 实测为准(本机 36,798 chunks)。数据存放路径见 `comsol-mcp-automation/references/mcp-server.md` § "Data paths"(⚠️ 本机专用,跨机器需重新探测)

Do not bloat the skill by bundling manuals that should stay on disk.

## 9. JPype JVM Startup Hang inside FastMCP Server

When running the COMSOL MCP server in stdio mode (which uses FastMCP and anyio under the hood):
- **Issue**: Calling `jpype.startJVM()` or `mph.Client()` inside a synchronous tool handler (like `comsol_start`) causes the server process to hang indefinitely.
- **Cause**: FastMCP executes synchronous tool functions in a background thread of a thread pool. JPype JVM initialization will deadlock or hang when called inside these worker threads on Windows.
- **Solution**: Pre-initialize the COMSOL session (and the JVM) on the main thread in the server entry point (e.g. `main()` in `src/server.py`) before `mcp.run()` starts the event loop. Subsequent tool calls will interact with the already-started JVM safely and return immediately.

## 10. StoreSolution Auxiliary Solution Binding Trap in Staged Studies

In multi-stage studies (e.g. `cdi` initialization -> `cdi2` -> `stat` flow -> `time` coupled solve):
- **Issue**: COMSOL automatically generates auxiliary solution nodes (`sol4`, `sol5`, `sol6`) for intermediate steps (`su1`, `su2`).
- **Trap**: Iterating through `j.sol().tags()` and matching by `study().toString() == "std1"` often grabs the LAST auxiliary solution (frequently `sol4`, which only holds preliminary potential without flow fields). This causes exported fields to show $U \equiv 0$ and unreacted concentration profiles, creating a false impression of model failure!
- **Solution**: Filter solution nodes specifically for the target solver feature tag:
  ```python
  sols = [str(x) for x in j.sol().tags()]
  sol_tag = next(s for s in sols if "t1" in [str(f) for f in j.sol(s).feature().tags()])
  ds = j.result().dataset().create("dsCustom", "Solution")
  ds.set("solution", sol_tag)
  ```

## 11. Concentrated Species / Mass Flux vs Molar Flux Trap (`tflux`)

- **Trap**: In `HydrogenFuelCell` and `ConcentratedSpecies` interfaces, `fc.tflux<Species>` is **mass flux** $[kg/(m^2\cdot s)]$, NOT molar flux $[mol/(m^2\cdot s)]$.
- **Consequence**: When performing first-principles Faraday conservation checks ($\Delta \dot{m}_{O_2} = \frac{M_{O_2}}{4F} \int |nIl| dx$), integrating `fc.tfluxO2` without dividing by molar mass ($M_{O_2} = 0.032\ kg/mol$) or confusing mass and molar units yields false closure errors of orders of magnitude. With proper mass-flux conversion and normal direction sign, Faraday closure error closes to $< 1.02\%$.

## 12. Segregated Solver Tuning for Reactive / Phase-Change Stiff Sources

- **Issue**: Strong phase-change condensation/evaporation ($Q_l = k_w(a_w - 1)$) or steep reaction kinetics cause segregated solvers to stall or diverge at early transient time steps (e.g. $t \approx 3.88\ \text{s}$).
- **Trap**: Default segregated iteration limit `maxsegiter = 10` is too low for stiff coupled sources. Increasing Newton iterations in the segregated group alone does not fix outer segregated non-convergence.
- **Solution**:
  1. Increase outer segregated step limit: `se1.set("maxsegiter", 50)`.
  2. Constrain maximum BDF time step to avoid large leap over sudden condensation spikes: `t1.set("maxstepbdf", 0.1)`.
  3. This ensures smooth, lightning-fast convergence across full 60s transient two-phase simulations.

## 13. Material Input Variable Scope Trap (`minput.*`)

- **Issue**: Material properties depending on model inputs (e.g. Nafion water content `mat1.pewt.lambda` depending on relative humidity `minput.phi`) throw "Undefined variable minput.phi" when evaluated globally via `EvalGlobal`.
- **Cause**: Input variables like `minput.phi` are strictly defined within the physical domain where the material is assigned (e.g. the 9 µm membrane domain).
- **Solution**: Evaluate such material variables using domain-level evaluation nodes (`Eval` on domain selection 3), rather than global evaluators.

## 14. Native Plotting, Official Logo, and 3D/2D View Scaling (`Image3D` / `Image2D`)

- **Publication-grade Exports**: Drive COMSOL native `Image3D` and `Image2D` exporters with `logo3d = on` / `logo2d = on`, `options3d = on` / `options2d = on`, `title3d = on` / `title2d = on`, `legend3d = on` / `legend2d = on`, `axes2d = on`, and `axisorientation = on` (for 3D spatial orientation triad).
- **Exporter Node Selection**: Always create `Image3D` (for 3D) or `Image2D` (for 2D) under `j.result().export()`. Never use `Plot` export nodes (`exp.create("p1", "Plot")`) for rendered bitmap graphics -- `Plot` is for polygon geometry or raw data (STL/PLY/WAV) and lacks `size`, `logo`, and `options3d` properties.
- **Anisotropic View Scaling**: For high-aspect-ratio thin domains (membranes, micro-channels, thin-film heaters with length-to-thickness ratio > 15:1), unscaled 2D views collapse channels into 1-pixel hairlines. Configure manual anisotropic scaling: `view.axis().set("viewscaletype", "manual")`, `axis.set("xscale", 8)` or `axis.set("yscale", 15)`.
- **3D Feature Quirks**:
  - `Surface` in 3D: omit `selection()` call (uninitialized selection throws `FlException: 实体没有选择`).
  - `Streamline`: configure `color = "cyan"` (do not set `colortable` directly on Streamlines).
  - `ArrowVolume`: set `expr = ["ht.tfluxx", "ht.tfluxy", "ht.tfluxz"]`, `color = "magenta"`.
  - `Isosurface` / `Slice`: wrap integer counts with `jpype.JInt(N)` or string to avoid Java overload ambiguity between `(String, int)` and `(String, boolean)`.
  - Unit Conversion: set `expr = "T"` and `unit = "degC"`. Never write `expr = "T - 273.15"` + `unit = "degC"` because COMSOL will subtract 273.15 twice (-234 degC).
- See detailed recipe, color tables, and full scripts in [references/comsol-native-plotting.md](references/comsol-native-plotting.md).

## 15. CFD 3D Velocity Visualization: Opaque Volume vs Streamline and Slice (No-Slip Wall Occlusion)

- **Issue**: Visualizing velocity magnitude `spf.U` using an opaque 3D `Volume` feature renders the entire fluid domain as a solid dark-purple/black block with no discernible flow, giving the false impression that flow stalled or failed to solve.
- **Root Cause**: On all fluid-solid walls, fluid velocity satisfies the No-Slip boundary condition (u = 0 m/s). An opaque 3D `Volume` plot colors the outermost boundary faces of the fluid domain elements. Since the outer skin has u = 0 m/s, it completely occludes the internal high-speed core (e.g. 2 - 5 m/s) flowing inside the microchannels and manifolds.
- **Solution**: Never rely on raw opaque `Volume` for 3D velocity fields. Always use:
  1. `Slice`: Insert horizontal (`xy`) or vertical (`yz`/`zx`) planar slices through channel mid-heights (e.g. `slc.set("quickplane", "xy")`, `slc.set("quickznumber", "5")`).
  2. `Streamline`: Add 3D streamlines (`str = pg.create("str1", "Streamline")`, `str.set("number", "80")`) with a child `Color` feature (`col = str.create("col1", "Color")`, `col.set("expr", "spf.U")`).
  3. `CutPlane`: Create 2D CutPlane surfaces at key functional elevations (e.g. microchannel mid-plane, manifold mid-plane).
  4. In COMSOL GUI, click the "Transparency" (深度透明) button on the graphics toolbar to see through the zero-velocity boundary skin.

## 16. COMSOL 6.2/6.3 Deprecated Flow Boundaries: `InletBoundary` / `OutletBoundary` vs Legacy `Inlet` / `Outlet`

- **Issue**: Creating `Inlet` or `Outlet` via Java API (`spf.create('inl1', 'Inlet', 2)`) in COMSOL 6.2/6.3 triggers a persistent yellow warning triangle in the GUI: *"本特征已过时，将在后续版本中停止使用，请考虑使用物理场设置的边界栏中的新入口特征。"*
- **Cause**: COMSOL 6.2+ modernized single-phase flow boundary conditions, deprecating legacy feature type tags `Inlet` and `Outlet`. The modern features support multi-inlet management (`multipleInlets`), automatic backflow suppression (`SuppressBackflow`), fully developed flow profiles, and enhanced turbulence options.
- **Solution**: Use the modern feature type names in Python / MPh / Java:
  ```python
  # Modern COMSOL 6.2/6.3 Inlet
  inl = spf.create("inl1", "InletBoundary", 2)
  inl.selection().set([bnd_inlet_id])
  inl.set("U0in", "v_in")  # or "p0", "mfr"

  # Modern COMSOL 6.2/6.3 Outlet
  outl = spf.create("out1", "OutletBoundary", 2)
  outl.selection().set([bnd_outlet_id])
  outl.set("p0", "0[Pa]")
  ```
  This eliminates all deprecation warning sub-nodes in the model tree and ensures future version compatibility.

## 17. Conjugate Heat Transfer (CHT) Setup: Fluent vs COMSOL Multiphysics Paradigm

- **Contrast**:
  - **ANSYS Fluent (CFD-centric single solver paradigm)**: Solid is treated as a zero-velocity fluid zone. Enabling `Energy [On]` applies the universal energy equation across both fluid and solid cell zones; conformal interfaces automatically pair as coupled `wall / wall-shadow`.
  - **COMSOL Multiphysics (Modular PDE coupling paradigm)**: Momentum PDE (`spf`) and Thermal Energy PDE (`ht`) are distinct physical interfaces.
- **The Coupling Bridge**: To couple flow and heat transfer in COMSOL, the `NonIsothermalFlow` (`nitf`) multiphysics node must be present. It performs three automated operations:
  1. Injects the velocity field `u` and pressure `p` from `spf` into the convective term of `ht` (`rho*Cp*u*grad(T)`).
  2. Feeds the temperature field `T` from `ht` back to `spf` for temperature-dependent fluid properties (`rho(T)`, `mu(T)`).
  3. Enforces temperature continuity and heat flux conservation across fluid-solid internal boundaries.
- **One-Click Setup**: In COMSOL Model Wizard, directly select `Fluid Flow -> Nonisothermal Flow -> Laminar Flow` or `Heat Transfer -> Conjugate Heat Transfer`. This automatically scaffolds `spf`, `ht`, and `nitf` with all cross-couplings pre-wired, replicating Fluent's one-click simplicity while preserving modular PDE extensibility.

## 18. Coincident Exterior Face Merging in Form Union (Backside Port Isolation)

- **Issue**: In 3D CHT models where a fluid network is embedded inside a solid substrate block, if fluid inlet/outlet ports share coplanar exterior faces (e.g. bottom face Z = 0), COMSOL's default `Form Union` merges all coincident coplanar faces into a single unified boundary covering the entire bottom, preventing individual port boundary selection.
- **Cause**: Coplanar touching exterior boundaries of separate primitives are merged into contiguous boundary entities during Form Union unless isolated by geometry or topology.
- **Solution**:
  1. Add a perimeter solid margin (e.g. 20 um silicon border) so lateral die walls remain fully enclosed solid silicon.
  2. In Form Union, domain ordering shifts: always inspect domain volumes via `IntVolume` to identify which domain index corresponds to fluid (e.g. Domain 4) vs solid substrate (Domain 1).
  3. Inspect `spf.feature("wallbc1").selection().entities()` to identify the exact sub-boundaries that bound the fluid domain at Z = 0.


