# comsol-mcp-automation

Use when the user wants to automate COMSOL Multiphysics on this Windows machine through an MCP server (140 upstream / 142 fork tools: geometry, physics, BCs, materials, mesh, solve, results, plus exhaustive model audit/diff, nested-feature/selection/geometry/solver/postprocessing write-paths, 7 session-free `static_catalog_*` tools, 3 `physicsbuilder_*` tools, and simulation knowledge tools `model_dossier` / `solver_recipe` / `knowledge_query`), MPh, Java export, or batch workflows: probe the local COMSOL environment, start or connect sessions, load or create models, change parameters, build geometry, assign physics or boundary conditions, mesh, solve, extract results, export artifacts, or search installed COMSOL documentation. Prefer this skill for direct automation and execution-path decisions between MCP server, MPh, Java export, and existing `.mph` batch runs. Combine with `comsol-physics-materials` when the task also needs physics interface selection, materials definition, or application library example matching, or `comsol-mesh-engineering` for advanced meshing.

## Portable Entry Point

- Start here if you are using this repository from a non-Codex agent.
- The original Codex-oriented source remains in `SKILL.md` for reference.
- Run bundled scripts relative to this folder, for example `./comsol-mcp-automation/scripts/...` from the repo root.

## Adapted Instructions

# COMSOL MCP Automation

## Quick Start

1. Probe the machine before assuming any COMSOL path, Python package, Java runtime, or local toolkit location.
2. Choose the runtime mode deliberately:
   - MCP server for comprehensive interactive control across geometry, physics, meshes, studies, model diff/audit, and postprocessing
   - direct MPh control for quick scripted iteration
   - Java export plus `comsolcompile` or `comsolbatch` for robust GUI-validated models
   - existing `.mph` batch runs when the model is already stable and only inputs or outputs change
3. If the user is still deciding which COMSOL example or coupling family to start from, combine this skill with `comsol-physics-materials` first.
4. Keep four items explicit in every automation task:
   - model source
   - parameters to change
   - study or solve target
   - required outputs

## Workflow

### 1. Probe the local environment first

Run the bundled probe script:

```powershell
python "<repo-root>\comsol-mcp-automation\scripts\probe_comsol_env.py"
python "<repo-root>\comsol-mcp-automation\scripts\probe_comsol_env.py" --json
```

If `python` is not on `PATH`, use the full interpreter path instead of the literal `python` command.

Use the probe results to answer these questions before you automate anything:

- Is COMSOL installed on this machine, and where is the best root path?
- Is `mph` importable in the current Python environment?
- Is Java available on `PATH` or via `JAVA_HOME`?
- Are COMSOL docs and the application library present under the detected root?
- Is there an existing local automation repo or toolkit worth reusing?

If COMSOL is not detected, stop guessing paths and ask the user for the install root or model location.

### 2. Choose the execution path

Read [references/runtime-modes.md](references/runtime-modes.md) and pick the lightest path that matches the task.

Default path selection:

- Use the MCP server when available for direct, fine-grained model interrogation, audit, diff, physics adjustments, or result export.
- Use direct MPh control when the user wants scripted model edits, sweeps, or result extraction and `mph` is available.
- Use Java export when the model has already been validated in COMSOL Desktop and reproducing exact tags, selections, or couplings matters more than fast iteration.
- Use `.mph` batch runs when the model already works and only parameters, studies, or export targets need to change.

### 3. Use the direct MCP or MPh sequence when possible

Read [references/workflow.md](references/workflow.md) for the detailed loop.

The canonical order is:

1. start or connect to a COMSOL session
2. load an existing model or create a new one
3. set parameters before rebuilding geometry
4. build geometry, add or inspect physics, and regenerate the mesh
5. solve the intended study - **MANDATORY RULE**: NEVER launch an unmonitored solve. Every solve script MUST hook native progress via `ModelUtil.showProgress(...)` or be executed with `comsol_live_monitor.py run ...`. This ensures real-time BDF time step tables, linear/nonlinear residuals (Res/Jac/Sol/LinErr/LinRes), and the auto-refreshing HTML dashboard (`solver_dashboard.html`) are streamed from the very first second.
6. evaluate or export results
7. save a versioned artifact if the state should be kept

If the user mentions MCP tools explicitly, mirror that same order with tool calls like `comsol_start`, `model_load`, `param_set`, `geometry_build`, `mesh_create`, `study_solve`, and `results_evaluate`.
If the user wants plain Python automation, mirror the same order through `mph.Client` and `model` methods.

### 4. Prefer Java export for fragile GUI-built models

Use Java export when one or more are true:

- the geometry tree is large or selection-sensitive
- the model depends on tags, named selections, or couplings that are tedious to recreate by hand
- a working Desktop model already exists
- the user needs a durable scripted baseline for future edits

Recommended path:

1. validate the `.mph` interactively in COMSOL Desktop
2. export Java from the validated model
3. patch the generated Java minimally instead of rewriting it from scratch
4. compile and run it through the local COMSOL toolchain
5. move parameter sweeps and output harvesting around that validated baseline

### 5. Use `.mph` batch mode for stable repeat runs

Prefer batch mode over rebuilding the full model if:

- the geometry and physics are already correct
- the task is a parameter sweep, study rerun, or export refresh
- the user cares more about throughput than interactive edits

In that path, preserve the baseline model, vary only the intended knobs, and keep outputs and run metadata predictable.

### 6. Use docs and knowledge only as needed

Read [references/mph-mcp-gotchas.md](references/mph-mcp-gotchas.md) when you hit API or execution edge cases.

For documentation:

- prefer the installed COMSOL docs under the detected COMSOL root
- use `pdf_search` to query the local PDF knowledge base (chunk count and PDF count vary by machine; verify via `pdf_search_status`; see `references/mcp-server.md` for paths and cross-machine portability notes)
- do not copy entire manuals into the skill; keep the skill lightweight and path-driven

### 7. Troubleshoot systematically

- If `mph` is missing but COMSOL exists, suggest installing `mph` in the active Python environment before writing a large wrapper.
- If direct scripting becomes fragile because of tags or selections, fall back to Desktop validation plus Java export.
- If boundary selections break after geometry edits or boolean operations, rebuild or re-inspect those selections before assuming the physics API is wrong.
- If long solves need progress, cancellation, or remote execution, prefer an async or batch path instead of blocking local scripting, and attach `comsol-live-monitor` to the detached run for live BDF/residual dashboards and stall adjudication.
- If the task starts with "which example should I adapt", hand off that decision to `comsol-physics-materials` before automating.

## References

- Read [references/mcp-server.md](references/mcp-server.md) for the 140-upstream / 142-fork MCP tool catalogue, install steps, and known limitations.
- Read [references/audit-write-tools.md](references/audit-write-tools.md) for the audit/diff/write-path workflow (`model_audit`, `model_diff`, `model_export_java`, `geometry_boundary_info`, `physics_feature_*`, `physics_set_*_selection`, `geometry_feature_delete`, `geometry_set_feature_selection`, `solver_feature_*`, `results_node_*`) - mandatory before/after modifying complex models.
- Read [references/runtime-modes.md](references/runtime-modes.md) to choose between MCP server, direct MPh, Java export, and `.mph` batch runs.
- Read [references/workflow.md](references/workflow.md) for the end-to-end automation sequence and handoff points.
- Read [references/mph-mcp-gotchas.md](references/mph-mcp-gotchas.md) for common MPh and MCP implementation pitfalls (StoreSolution dataset binding trap, mass flux vs molar flux units, stiff segregated solver maxsegiter tuning, material input scope, CFD 3D velocity volume vs streamline/slice visibility, COMSOL 6.2/6.3 modern InletBoundary/OutletBoundary deprecation upgrade, Fluent vs COMSOL CHT setup paradigm, and Form Union coplanar boundary merging).
- Read [references/comsol-native-plotting.md](references/comsol-native-plotting.md) for COMSOL native postprocessing and image export with the official COMSOL logo, anisotropic view scaling (1:15 for thin membranes/channels), and model persistence under GUI Results.
- Read [references/inspection-gotchas.md](references/inspection-gotchas.md) for verifying real physics settings stored in `.mph` files (vector property blind spots, XML extraction, hardcoded uncoupling audit, long transient solves on Windows, MPh inner-index and dataset-mapping traps, interface-level `.prop()` accessor for turbulence-model switches, boundary-variable evaluation limits, mesh-wall-treatment y+ consistency check, radial concentration-profile diagnosis, isActive/disabled-feature gating, dormant-property false-alarm avoidance in MassActionLaw kinetics).
- Combine with `comsol-live-monitor` (`%SKILLS_ROOT%\comsol-live-monitor\SKILL.md`, toolkit root from `COMSOL_MONITOR_ROOT`) for real-time progress parsing, BDF step tracking, Segregated residual plotting, and HTML dashboard serving during execution.

## Resource Map

### Scripts
- `scripts/probe_comsol_env.py`

### References
- `references/mcp-server.md`
- `references/audit-write-tools.md`
- `references/runtime-modes.md`
- `references/workflow.md`
- `references/mph-mcp-gotchas.md`
- `references/comsol-native-plotting.md`
- `references/inspection-gotchas.md`

## Portability Notes

- Use repository-relative paths or set `SKILLS_ROOT` instead of relying on a platform-specific install path.
- Review Windows absolute paths before running. Replace them with local paths or environment variables.
- This skill assumes Windows-native tools. Validate tool availability before use on other systems.

## Source

- Original skill definition: `SKILL.md`
