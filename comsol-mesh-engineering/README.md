# COMSOL Mesh Engineering & Boundary Layer Tuning

This skill provides comprehensive instructions, best practices, and code generation templates for COMSOL Multiphysics mesh engineering, boundary layer mesh configuration, refinement topology protection, transition smoothing control, and mesh quality diagnostics.

## Structure

- `SKILL.md`: Main entrypoint with quickstart, rules of thumb, physics matrix, and API examples.
- `references/`:
  - `boundary-layer-tuning.md`: Technical analysis derived from official COMSOL tutorials, mathematical derivations, corner handling, and deformation depth control.
  - `mesh-type-selection.md`: Mesh topology selection across CFD, RF, acoustics, and structural mechanics.
  - `mesh-quality-and-diagnostics.md`: Quality metrics thresholds (skewness, growth rate) and diagnostics for negative Jacobian / inverted elements.
  - `comsol-api-mesh-reference.md`: Direct mapping of COMSOL Java / MPh mesh node tags and property keys.
- `scripts/`:
  - `comsol_mesh_helper.py`: CLI tool for calculating boundary layer progressions and emitting copy-paste COMSOL MPh/Java code.
