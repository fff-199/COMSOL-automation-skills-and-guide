# Pitfalls and Memory Management

## 1. Memory Leaks in Iterative Loops

### The Problem
During long-running parameter sweeps, Monte Carlo analyses, or optimization loops, MATLAB memory or Java heap usage steadily climbs until MATLAB crashes or throws `OutOfMemoryError`.

### Causes and Solutions

1. Model Change History:
   COMSOL tracks every parameter edit and operation in its undo history by default. In a loop with hundreds of iterations, this inflates the model object.
   - Solution: Call `model.hist.disable;` immediately after creating or loading the model.

2. Lingering Model Objects:
   Each call to `ModelUtil.create` or repeated `mphload` keeps an active reference on the COMSOL server.
   - Solution:
     ```matlab
     ModelUtil.remove('ModelTag'); % Free specific model
     % Or at loop intervals:
     ModelUtil.clear;              % Remove all loaded models
     ```

3. Java Garbage Collection:
   Because LiveLink communicates via a Java bridge, MATLAB's native garbage collector does not always trigger JVM cleanup promptly.
   - Solution:
     ```matlab
     java.lang.System.gc();
     ```

## 2. Server Disconnect on Client Exit (`-multi off`)

By default, `comsolmphserver` runs in single-client mode. When MATLAB exits or calls `ModelUtil.disconnect`, the server process shuts down automatically.

- If you want the server to remain alive across multiple MATLAB script runs, launch it with:
  ```cmd
  comsolmphserver.exe -port 2036 -multi on
  ```

## 3. "Connection Refused" Error

- Cause: No COMSOL Multiphysics Server is listening on the target port (default 2036).
- Solution:
  - Either start the server before running MATLAB, or use `[port, pid] = mphstartcomsolmphserver;` inside MATLAB.
  - Check whether another process has occupied port 2036:
    ```powershell
    Get-NetTCPConnection -LocalPort 2036
    ```

## 4. Graphics and Rendering in Headless Mode

- If `mphplot` or `mphgeom` errors out on servers or headless environments without dedicated GPUs:
  - Configure software rendering:
    ```cmd
    comsolmphserver.exe -3drend sw
    ```
  - In MATLAB, use invisible figures:
    ```matlab
    f = figure('Visible', 'off');
    mphplot(model, 'pg1');
    saveas(f, 'plot_output.png');
    close(f);
    ```
