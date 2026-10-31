# COMSOL Physics & Materials (comsol-physics-materials)

This skill provides physics interface selection, multiphysics couplings, materials definition with temperature/concentration-dependent functions, and Application Library example discovery across COMSOL's major modules.

## Key Capabilities

- Search local COMSOL Application Libraries across 15 physics modules (`scripts/find_examples.py`).
- Guide physics interface and boundary condition selection.
- Define temperature-dependent ($k(T), Cp(T), \rho(T), \mu(T)$) and concentration-dependent ($D(c), \sigma(c)$) non-linear material properties and Arrhenius kinetics.
- Headless model reproduction from application libraries and papers.
- Diagnose transient startup solver divergence and provide initial value regularization.
