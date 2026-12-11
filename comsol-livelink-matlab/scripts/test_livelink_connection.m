% test_livelink_connection.m
% Validates COMSOL LiveLink for MATLAB environment on this Windows machine.

fprintf('=== Testing COMSOL LiveLink for MATLAB ===\n');

% 1. Set MLI path (COMSOL_ROOT env var first, candidate auto-detection fallback)
comsolRoot = getenv('COMSOL_ROOT');
if isempty(comsolRoot)
    candidates = { ...
        'C:\Program Files\COMSOL\COMSOL64\Multiphysics', ...
        'C:\Program Files\COMSOL\COMSOL63\Multiphysics', ...
        'D:\Program Files\COMSOL\COMSOL64\Multiphysics', ...
        'D:\Program Files\COMSOL\COMSOL63\Multiphysics' ...
    };
    for i = 1:numel(candidates)
        if exist(fullfile(candidates{i}, 'mli'), 'dir')
            comsolRoot = candidates{i};
            break;
        end
    end
    if isempty(comsolRoot)
        error('COMSOL_ROOT is not set and no standard COMSOL installation was found. Set COMSOL_ROOT environment variable.');
    end
end
comsol_mli = fullfile(comsolRoot, 'mli');
if ~exist(comsol_mli, 'dir')
    error('COMSOL mli directory not found at: %s', comsol_mli);
end
addpath(comsol_mli);
fprintf('[1/4] MLI path verified: %s\n', comsol_mli);

% 2. Launch or connect to server
fprintf('[2/4] Launching/connecting to COMSOL server...\n');
try
    % Check if already running on port 2036
    mphstart('localhost', 2036);
    fprintf('Connected to existing server on port 2036.\n');
catch
    % Auto-launch server
    fprintf('No active server detected. Spawning via mphstartcomsolmphserver...\n');
    [port, pid] = mphstartcomsolmphserver('hide', 'on');
    mphstart(port);
    fprintf('Successfully started and connected to server on port %d (PID: %d).\n', port, pid);
end

% 3. Model operations
fprintf('[3/4] Testing ModelUtil lifecycle...\n');
import com.comsol.model.util.*
model = ModelUtil.create('TestModel');
fprintf('Created model tag: %s\n', char(model.tag));

model.param.set('L_test', '10[mm]');
val = model.param.get('L_test');
fprintf('Parameter set and get verified: L_test = %s\n', char(val));

ModelUtil.remove('TestModel');
fprintf('Removed test model cleanly.\n');

% 4. Disconnect
ModelUtil.disconnect;
fprintf('[4/4] Disconnected cleanly.\n');
fprintf('=== ALL TESTS PASSED SUCCESSFULLY ===\n');
