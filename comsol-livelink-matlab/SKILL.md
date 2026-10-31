---
name: comsol-livelink-matlab
description: "Use when the user wants to connect MATLAB and COMSOL Multiphysics via LiveLink for MATLAB (mphstart, mphload, mpheval, mphmatrix, ModelUtil), automate simulations from MATLAB scripts, run closed-loop optimization (fmincon, ga, surrogateopt) driving COMSOL models, extract finite element stiffness/mass matrices for state-space control or reduced-order modeling, perform co-simulation with Simulink, or batch-process .mph files with MATLAB on this Windows machine."
---

# COMSOL LiveLink for MATLAB

Drive, automate, and co-simulate COMSOL Multiphysics from MATLAB on this Windows machine using the official LiveLink for MATLAB interface (`mli`).

## Paths (Adaptation Points - Resolve Per Machine)

Resolve paths from environment variables first, falling back to the exporting-machine values
below. Every machine has its own canonical values: consult the `local-environment` skill of
whichever copy of the skills pack you are running (the cloud-synced repo template copy and the
installed-machine copy intentionally differ — do not merge them).

- `COMSOL_ROOT` - COMSOL Multiphysics root (exporting machine: `F:\comsol\COMSOL63\Multiphysics`, COMSOL 6.3)
  - LiveLink MLI: `%COMSOL_ROOT%\mli`
  - Server binary: `%COMSOL_ROOT%\bin\win64\comsolmphserver.exe`
  - GUI launcher: `%COMSOL_ROOT%\COMSOL Launchers\COMSOL Multiphysics Server 6.3.lnk`
- `MATLAB_EXE` - MATLAB executable (exporting machine: `D:\matlab\bin\matlab.exe`, R2024b)
- MATLAB Userpath: `%USERPROFILE%\Documents\MATLAB`
- COMSOL login profile: `%USERPROFILE%\.comsol\v63\login.properties` (credentials pre-configured on the exporting machine)

## Quick Start (Two Working Patterns)

### Pattern A: Self-Hosting from MATLAB (Recommended)

In MATLAB script or command window, automatically start the server and connect in one go without touching external command windows:

```matlab
% 1. Add COMSOL mli directory to search path (COMSOL_ROOT env var; fallback value in Paths section)
addpath(fullfile(getenv('COMSOL_ROOT'), 'mli'));

% 2. Automatically launch COMSOL Server in the background and connect
[port, pid] = mphstartcomsolmphserver;
mphstart(port);

% 3. Import COMSOL Java model utility
import com.comsol.model.util.*

% 4. Load or create model
model = mphload('my_model.mph');

% ... do work ...

% 5. Disconnect and release server when finished
ModelUtil.disconnect;
```

### Pattern B: Standalone Server with Multi-Session Support

If running long-running sweeps or multiple MATLAB sessions:

1. Launch COMSOL Server with persistent multi-session listening:
   ```powershell
   & "$env:COMSOL_ROOT\bin\win64\comsolmphserver.exe" -port 2036 -multi on
   ```
2. In MATLAB:
   ```matlab
   addpath(fullfile(getenv('COMSOL_ROOT'), 'mli'));
   mphstart; % Connects to default localhost:2036
   import com.comsol.model.util.*
   ```

To make `addpath` permanent so you never need to specify it again in MATLAB:
```matlab
addpath(fullfile(getenv('COMSOL_ROOT'), 'mli'));
savepath;
```

## Core LiveLink API Reference

| Category | Function | Description |
| :--- | :--- | :--- |
| Connection | `mphstart` | Connect MATLAB to running COMSOL server |
| Connection | `mphstartcomsolmphserver` | Launch server and obtain assigned port and PID |
| Model I/O | `mphload` | Load `.mph` file into MATLAB workspace |
| Model I/O | `mphopen` | Open model in COMSOL Desktop GUI connected to server |
| Model I/O | `mphsave` | Save model to `.mph` file |
| Model Mgmt | `ModelUtil.create('tag')` | Create new blank model |
| Model Mgmt | `ModelUtil.remove('tag')` | Free model memory from server |
| Model Mgmt | `ModelUtil.tags` | List all models currently loaded on server |
| Model Mgmt | `ModelUtil.clear` | Clear all models from server |
| Model Mgmt | `ModelUtil.disconnect` | Disconnect MATLAB from server |
| Evaluation | `mphglobal(model, expr)` | Extract global scalar values / time series |
| Evaluation | `mpheval(model, expr)` | Extract spatial field values on domains/boundaries |
| Evaluation | `mphinterp(model, expr, 'coord', P)` | Interpolate field values at specific coordinates |
| Evaluation | `mphmean`, `mphint2`, `mphmax` | Compute surface/volume integrals, means, extrema |
| Visualization | `mphplot(model, 'pgTag')` | Render COMSOL plot group directly inside MATLAB figure |
| Visualization | `mphgeom(model, 'geomTag')` | Plot 2D/3D geometry in MATLAB figure |
| Visualization | `mphmesh(model, 'meshTag')` | Plot mesh elements and quality in MATLAB figure |
| Advanced | `mphmatrix(model, 'solTag', ...)` | Extract system matrices (stiffness K, mass M, load L) |
| Inspection | `mphsolinfo(model)` | Inspect study solutions, parameter sweeps, time steps |
| Inspection | `mphnavigator` | Launch interactive GUI tree explorer for model nodes |

## Key Workflows

### 1. Closed-Loop Optimization (MATLAB driving COMSOL)

Combine MATLAB optimization algorithms (`fmincon`, `ga`, `bayesopt`, `surrogateopt`) with COMSOL physics evaluation:

```matlab
% Define objective function
function cost = objective(x, model)
    % Update COMSOL parameters
    model.param.set('width', sprintf('%g[mm]', x(1)));
    model.param.set('voltage', sprintf('%g[V]', x(2)));
    
    % Re-solve study
    model.sol('sol1').runAll;
    
    % Extract metric using mphglobal or mpheval
    maxT = mphglobal(model, 'T_max');
    cost = maxT; % e.g., minimize peak temperature
end
```

### 2. Matrix Extraction for Control and Reduced-Order Models (ROM)

Extract system finite element matrices directly into MATLAB sparse format:

```matlab
% Extract stiffness (K), mass (M), and load vector (L)
data = mphmatrix(model, 'sol1', 'Out', {'K', 'M', 'L'}, 'Null', 'on');
K = data.K;
M = data.M;
L = data.L;
% Direct conversion to state-space or eigenvalue analysis in MATLAB
```

## Critical Pitfalls and Memory Rules

1. Disable Model History in Loops:
   COMSOL records model change history by default. In optimization or repetitive loops, this causes massive memory growth. Always call:
   ```matlab
   model.hist.disable;
   ```
2. Free Unused Models:
   Call `ModelUtil.remove('ModelTag');` when a loop iteration finishes or when switching models to prevent Java heap exhaustion.
3. Server Lifecycle (`-multi` flag):
   By default, `comsolmphserver` terminates when the connected client exits. To keep it alive across multiple MATLAB runs, pass `-multi on`.
4. Headless Execution:
   For automated batch jobs without GUI windows, invoke MATLAB with:
   `%MATLAB_EXE% -nosplash -nodesktop -batch "run('my_script.m');"`

## Fit with the Other COMSOL Skills

- Model building / solve automation (MCP server or MPh): `comsol-mcp-automation`
- Live monitoring and diagnostics of background solves: `comsol-live-monitor` (toolkit root: `COMSOL_MONITOR_ROOT`)
- Domain-model shortlisting & physics setup: `comsol-physics-materials`
- This skill owns the MATLAB side: LiveLink connection, optimization loops, matrix extraction / ROM, Simulink co-simulation. Hand background/batch solves of the same model to `comsol-live-monitor`.

## Division of Labor vs the MCP Route (2026-10-11)

**Keep MATLAB for**: closed-loop optimization (`fmincon`/`ga`/`surrogateopt`), `mphmatrix`
K/M/L extraction for ROM/state-space/control, Simulink co-simulation, `mphplot` figures.
Matrix extraction in particular is MATLAB-only — the `mli` implementation is in encrypted
`.p` files (the `.m` files are documentation stubs), so it cannot be ported to Python.

**The MCP route now covers** most `mph*` read/inspection needs: `model_audit` (exhaustive
tree dump incl. nested electrode reactions), `model_diff`, `model_export_java`,
`results_interpolate` (mphinterp equivalent at arbitrary coordinates — implemented as
full-field eval + client-side scipy interpolation; SI-meter input, auto length-unit
conversion), and write-paths for nested physics features / solver configs / results
nodes. See `comsol-mcp-automation/references/audit-write-tools.md`.

**Shared-server pattern (AI + MATLAB on ONE model, verified 2026-10-11)**:
start `comsolmphserver.exe -port 2036 -multi on`, then attach BOTH sides:
- MATLAB: `mphstart` (connects to localhost:2036)
- MCP/AI: `comsol_connect(port=2036)` — both clients see the same model list
  (verified: two client processes, one server, shared `ModelUtil.tags`).
Use this when an optimization loop in MATLAB should operate on a model the AI
just built/audited via MCP, without re-exporting files.

**MATLAB can consume MCP audit output directly**: `jsondecode(fileread('<model>_audit.json'))`
gives the full model tree (params, nested features with all properties, boundary
selections, solver configs) inside MATLAB scripts — richer than `mphnavigator` for
programmatic checks.

## Detailed References

- [references/connection-and-server.md](references/connection-and-server.md): Server flags, ports, credentials, and network setup.
- [references/mph-functions-cheatsheet.md](references/mph-functions-cheatsheet.md): Complete parameter list and usage examples for all `mph*` commands.
- [references/optimization-closed-loop.md](references/optimization-closed-loop.md): Templates for `fmincon`, `ga`, and sensitivity sweeps.
- [references/matrix-extraction-and-rom.md](references/matrix-extraction-and-rom.md): Finite element system matrix extraction, state-space modeling, and ROM.
- [references/pitfalls-and-memory.md](references/pitfalls-and-memory.md): Troubleshooting connection timeouts, JVM memory tuning, and crash recovery.
