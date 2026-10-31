# LiveLink for MATLAB Functions Cheat Sheet

This reference covers the most essential `mph*` commands provided by COMSOL LiveLink for MATLAB.

## 1. Model Loading, Creation, and Saving

```matlab
% Connect to server
mphstart;
import com.comsol.model.util.*

% Load model
model = mphload('path/to/model.mph');

% Create new model
model = ModelUtil.create('Model1');

% Save model
mphsave(model, 'path/to/saved_model.mph');

% Open in COMSOL GUI client
mphopen(model);
```

## 2. Parameter Manipulation

```matlab
% Get parameter value
val = model.param.get('L'); % Returns string, e.g. '10[mm]'

% Set parameter value
model.param.set('L', '15[mm]');
model.param.set('V0', '5[V]', 'Applied potential');

% List all parameters
params = model.param.labels;
```

## 3. Geometry and Mesh Operations

```matlab
% Run geometry sequence
model.geom('geom1').run;

% Visualize geometry in MATLAB figure
figure;
mphgeom(model, 'geom1');

% Build mesh
model.mesh('mesh1').run;

% Visualize mesh in MATLAB figure
figure;
mphmesh(model, 'mesh1');
```

## 4. Solving Studies

```matlab
% Solve study node
model.study('std1').run;

% Or run specific solver
model.sol('sol1').runAll;
```

## 5. Numerical Extraction and Postprocessing

### Scalar and Global Values (`mphglobal`)

```matlab
% Extract global expression (returns matrix matching parameter steps or time steps)
val = mphglobal(model, 'T_max');

% Extract across specific unit
val_degC = mphglobal(model, 'T_max', 'unit', 'degC');
```

### Spatial Evaluation (`mpheval`)

```matlab
% Evaluate expression on domain or boundary
data = mpheval(model, {'T', 'u'}, 'edim', 'domain', 'selection', 1);
% data.d1 : values of first expression
% data.p  : node coordinates
% data.t  : mesh simplex connectivity
```

### Point Interpolation (`mphinterp`)

```matlab
% Query value at specific [x; y; z] coordinates
coords = [0.01 0.02; 0.05 0.05; 0.0 0.0]; % 3 x N matrix
T_interp = mphinterp(model, 'T', 'coord', coords);
```

### Integrals and Statistics

```matlab
% Integral over boundary
I = mphint2(model, 'u*nx + v*ny', 'line', 'selection', 2);

% Mean value over domain
T_avg = mphmean(model, 'T', 'volume', 'selection', 1);

% Max and min over boundary
T_peak = mphmax(model, 'T', 'surface', 'selection', 4);
```

## 6. Plotting in MATLAB (`mphplot`)

```matlab
% Render COMSOL 2D/3D plot group in MATLAB figure
figure;
mphplot(model, 'pg1');
colormap('jet');
colorbar;
```

## 7. Model Navigator (`mphnavigator`)

```matlab
% Opens an interactive GUI window to explore model tree nodes, tags, and properties
mphnavigator;
```
