# Connection and Server Management

## 1. COMSOL Multiphysics Server Architecture

LiveLink for MATLAB communicates with the COMSOL Multiphysics Server via TCP/IP sockets.
Default listening port: `2036`.

### Server Launch Options (`comsolmphserver.exe`)

```cmd
comsolmphserver [options]
```

Key arguments:
- `-port <port>`: Port to listen on (default 2036).
- `-multi <on|off>`: If `on`, the server remains running after a client disconnects, allowing subsequent clients or repeated MATLAB reconnects. If `off` (default), the server exits as soon as MATLAB disconnects.
- `-login <info|force|never|auto>`:
  - `info`: Only asks for credentials if missing.
  - `never`: Do not ask for login (relies on existing credentials in `.comsol/v<ver>/login.properties`).
- `-silent`: Do not listen on standard input.
- `-tmpdir <path>`: Specify temporary scratch directory.

### Windows Background Launch Example (PowerShell)

```powershell
Start-Process -FilePath "$env:COMSOL_ROOT\bin\win64\comsolmphserver.exe" -ArgumentList "-port 2036 -multi on" -WindowStyle Minimized
```

## 2. In-MATLAB Automated Lifecycle

Instead of manually starting the server, use `mphstartcomsolmphserver`:

```matlab
% Launch server and capture assigned port and process handle
[port, pid, proc] = mphstartcomsolmphserver('hide', 'on', 'silent', 'on');

% Connect to the newly spawned server
mphstart(port);

% At the end of the script:
import com.comsol.model.util.*
ModelUtil.disconnect;
```

## 3. Login and Credentials

When connecting to the server for the first time, COMSOL requires a username and password. These are stored locally:
`C:\Users\<user>\.comsol\v<version>\login.properties`

If connecting programmatically with explicit credentials:
```matlab
mphstart('localhost', 2036, 'username', 'password');
```

## 4. Disconnecting and Cleaning Up

- `ModelUtil.disconnect`: Disconnects the current MATLAB session from the server without killing the server if `-multi on` was used.
- To shut down the server cleanly from MATLAB:
  ```matlab
  ModelUtil.disconnect;
  ```
  If the server was started with default `-multi off`, it will exit immediately upon disconnect.
