# Finite Element Matrix Extraction and Reduced-Order Modeling (ROM)

COMSOL LiveLink for MATLAB uniquely enables direct access to the assembled finite element system matrices via `mphmatrix`.

## 1. Extracting Assembled Matrices

COMSOL assembles the discretized PDE system:
$$M \ddot{u} + D \dot{u} + K u = L$$

To extract these matrices as MATLAB `sparse` objects:

```matlab
% Extract stiffness (K), mass (M), damping (D), and load vector (L)
data = mphmatrix(model, 'sol1', ...
    'Out', {'K', 'M', 'D', 'L'}, ...
    'Null', 'on');

K = data.K; % Sparse stiffness matrix (unconstrained or reduced)
M = data.M; % Sparse mass matrix
L = data.L; % Load vector
Null = data.Null; % Null space matrix for Dirichlet constraints
ud = data.ud; % Particular solution for inhomogeneous Dirichlet BCs
```

## 2. Degree of Freedom (DOF) Mapping

To relate matrix indices to physical variables and spatial coordinates:

```matlab
% Get DOF coordinates and variable names
info = mphxmeshinfo(model, 'soltag', 'sol1');

% Coordinates of each DOF
dof_coords = info.nodes.coords;

% Variable associated with each DOF
dof_names = info.dofs.names;
```

## 3. Building State-Space Models for Control (`ss`)

Convert second-order structural or thermal FEM matrices into a linear time-invariant (LTI) state-space model in MATLAB Control System Toolbox:

```matlab
% For first-order system: M*dx/dt + K*x = B*u, y = C*x
% Convert to dx/dt = A*x + B_sys*u
A = - (M \ K);
B_sys = M \ L;
C = sparse(1, size(A, 1)); C(target_dof) = 1;
D_sys = 0;

sys = ss(full(A), full(B_sys), full(C), D_sys);

% Frequency response and Bode plot in MATLAB
bode(sys);
```

## 4. Modal and Reduced-Order Modeling (ROM)

Perform modal decomposition or Proper Orthogonal Decomposition (POD) directly using MATLAB's linear algebra routines (`eigs`, `svds`):

```matlab
% Compute first 10 eigenmodes
[V, D_eig] = eigs(K, M, 10, 'sm');

% Project to reduced coordinates: K_rom = V' * K * V
K_rom = V' * K * V;
M_rom = V' * M * V;
```
