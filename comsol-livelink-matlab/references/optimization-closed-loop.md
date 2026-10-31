# Closed-Loop Optimization with MATLAB and COMSOL

One of the greatest advantages of LiveLink for MATLAB is driving COMSOL finite element evaluations inside MATLAB's optimization algorithms (`fmincon`, `ga`, `surrogateopt`, `particleswarm`).

## 1. Complete fmincon Template

```matlab
function run_comsol_optimization()
    % Setup path and connection
    addpath(fullfile(getenv('COMSOL_ROOT'), 'mli'));
    [port, ~] = mphstartcomsolmphserver;
    mphstart(port);
    import com.comsol.model.util.*

    % Load model
    model = mphload('thermal_design.mph');

    % CRITICAL: disable history recording to prevent memory explosion
    model.hist.disable;

    % Initial guess: [width_mm, thickness_mm]
    x0 = [10, 2];
    lb = [5, 1];
    ub = [20, 5];

    % Optimization options
    options = optimoptions('fmincon', ...
        'Display', 'iter', ...
        'Algorithm', 'sqp', ...
        'MaxIterations', 50, ...
        'StepTolerance', 1e-4);

    % Run optimization
    x_opt = fmincon(@(x) cost_function(x, model), x0, [], [], [], [], lb, ub, [], options);

    fprintf('Optimal parameters: width = %f mm, thickness = %f mm\n', x_opt(1), x_opt(2));

    % Save optimized model
    mphsave(model, 'thermal_design_optimized.mph');

    % Clean up
    ModelUtil.disconnect;
end

function cost = cost_function(x, model)
    try
        % 1. Update parameters in COMSOL
        model.param.set('W', sprintf('%g[mm]', x(1)));
        model.param.set('H', sprintf('%g[mm]', x(2)));

        % 2. Rebuild geometry and mesh if parameterized
        model.geom('geom1').run;
        model.mesh('mesh1').run;

        % 3. Run solver
        model.sol('sol1').runAll;

        % 4. Extract objective value (e.g., maximum temperature)
        cost = mphglobal(model, 'T_max');

    catch ME
        % Penalize solver failure (e.g. geometric self-intersection)
        warning('Solver failed at x = [%g, %g]: %s', x(1), x(2), ME.message);
        cost = 1e6;
    end
end
```

## 2. Surrogate and Global Optimization (`surrogateopt`, `ga`)

For expensive multiphysics models where gradients are noisy or unavailable:

```matlab
% Surrogate optimization is ideal for computationally heavy COMSOL models
opt = optimoptions('surrogateopt', 'MaxFunctionEvaluations', 100, 'PlotFcn', 'surrogateoptplot');
x_opt = surrogateopt(@(x) cost_function(x, model), lb, ub, opt);
```
