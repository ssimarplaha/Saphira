# Athena Dashboard

The Athena dashboard is the browser control surface for the MuJoCo robot. It is
served by `src/athena/dashboard/server.py`, rendered from packaged static assets
in `src/athena/dashboard/static/`, and communicates with the simulator through
local JSON files under `data/` by default.

## Screenshots

### Joint Mode

![Dashboard joint mode](assets/dashboard-joint-mode.png)

### TCP Mode

![Dashboard TCP mode](assets/dashboard-tcp-mode.png)

### Co-Bot Mode

![Dashboard Co-Bot mode](assets/dashboard-cobot-mode.png)

## High-Level Purpose

The dashboard exists to make robot control visible. Instead of hiding the robot
behind a terminal, it shows the command controls, live robot view, joint values,
TCP values, saved positions, playback state, and teaching controls in one place.

```mermaid
flowchart TD
    Student["Student"] --> UI["Dashboard UI"]
    UI --> API["athena.dashboard.server"]
    API --> Command["data/joint_teleop_command.json"]
    Command --> Sim["athena.simulation.joint_teleop"]
    Sim --> State["data/joint_teleop_state.json"]
    Sim --> History["data/joint_teleop_history.jsonl"]
    Sim --> Frame["data/mujoco_view.png"]
    State --> API
    History --> API
    Frame --> API
    API --> UI
```

## Main Areas

| Area | What it does |
| --- | --- |
| Brand bar | Shows the Openaxis/Saphira identity and stays polished for demos |
| Saved Positions | Save, import, export, play, stop, loop, and clear robot pose sequences |
| Control modes | Switch between Joint, TCP, and Co-Bot workflows |
| Saphira Viewer | Shows the live MuJoCo browser frame from `data/mujoco_view.png` |
| Telemetry panels | Show joint values, TCP values, command status, and playback status |

## Mode Navigation

```mermaid
stateDiagram-v2
    [*] --> Joint
    Joint: Joint sliders and joint table
    Joint --> TCP: Click TCP
    TCP: Joystick TCP jogging
    TCP --> CoBot: Click Co-Bot
    CoBot: Direct TCP dragging and teach controls
    CoBot --> Joint: Click Joint
    TCP --> Joint: Click Joint
```

## Joint Mode

Joint mode teaches joint-space control. Each slider maps to one controllable
MuJoCo hinge joint. Moving a slider sends a `set_joint` command with:

```json
{
  "command": "set_joint",
  "joint_id": 1,
  "value_rad": 0.25
}
```

The simulator clamps the target to the actuator range, updates `target_qpos`,
and lets MuJoCo position actuators move the robot smoothly.

```mermaid
flowchart LR
    Slider["Joint slider"] --> Command["set_joint"]
    Command --> Server["POST /api/command"]
    Server --> File["joint_teleop_command.json"]
    File --> Sim["poll_dashboard_command"]
    Sim --> Target["target_qpos"]
    Target --> Actuator["position actuator"]
```

## TCP Mode

TCP mode teaches task-space jogging. The user selects left or right TCP, chooses
linear or reorient motion, chooses world or tool frame, then moves the joystick.

The dashboard sends `set_tcp_jog` commands:

```json
{
  "command": "set_tcp_jog",
  "side": "left",
  "mode": "linear",
  "frame": "world",
  "linear_velocity_mps": [0.02, 0.0, 0.0],
  "angular_velocity_rad_s": [0.0, 0.0, 0.0]
}
```

The simulator converts TCP velocity into joint velocity with the Jacobian and
then updates actuator targets.

```mermaid
flowchart LR
    Joystick["TCP joystick"] --> Velocity["TCP velocity"]
    Velocity --> Frame{"World or tool frame"}
    Frame --> Command["set_tcp_jog"]
    Command --> Jacobian["Jacobian solve"]
    Jacobian --> JointTargets["Joint targets"]
```

## Co-Bot Mode

Co-Bot mode is the hand-guided teaching view. The user drags the TCP point on a
2D teaching plane. The dashboard converts the screen movement into a small
Cartesian delta and sends `move_tcp`.

```json
{
  "command": "move_tcp",
  "side": "left",
  "delta_m": [0.01, 0.0, 0.0]
}
```

The simulator solves inverse kinematics for the new TCP target and applies the
result as joint targets.

```mermaid
flowchart LR
    Drag["Drag TCP handle"] --> Plane["XY, XZ, or YZ plane"]
    Plane --> Delta["delta_m"]
    Delta --> Command["move_tcp"]
    Command --> IK["Inverse kinematics"]
    IK --> ActuatorTargets["Actuator targets"]
```

## Saved Position Playback

Saved positions are full joint snapshots stored in browser local state and sent
to the simulator when playback starts.

```mermaid
flowchart TD
    Save["Save Position"] --> List["Saved position list"]
    List --> Play["Play"]
    Play --> Command["play_sequence"]
    Command --> Waypoint["Current waypoint"]
    Waypoint --> Move["Move toward target at speed limit"]
    Move --> Reached{"Reached waypoint?"}
    Reached -- "No" --> Move
    Reached -- "Yes" --> Next{"More waypoints?"}
    Next -- "Yes" --> Waypoint
    Next -- "No, loop on" --> Waypoint
    Next -- "No, loop off" --> Stop["Stop playback"]
```

The Loop button can be changed while playback is running. If loop is turned off
in the middle of a loop, the simulator finishes the current sequence and then
stops.

## Server API

| Endpoint | Method | Purpose |
| --- | --- | --- |
| `/` or `/index.html` | `GET` | Serves the dashboard |
| `/api/state` | `GET` | Returns latest simulator state |
| `/api/history?limit=240` | `GET` | Returns recent telemetry history |
| `/api/view/frame.png` | `GET` | Returns latest MuJoCo browser frame |
| `/api/health` | `GET` | Simple server health check |
| `/api/command` | `POST` | Writes a normalized dashboard command |

The data directory can be changed with `ATHENA_DATA_DIR` or `--data-dir`.
Both the simulator and dashboard must point at the same directory when they run
as separate processes.

## Command Types

| Command | Used by | Meaning |
| --- | --- | --- |
| `set_joint` | Joint sliders | Set one joint target in radians |
| `reset_pose` | Reset buttons | Move back toward the neutral pose |
| `stop_motion` | Co-Bot safety stop | Stop active motion commands |
| `play_sequence` | Playback | Play saved joint snapshots |
| `stop_playback` | Playback | Stop the active sequence |
| `set_playback_speed` | Speed slider | Update playback speed |
| `set_playback_loop` | Loop button | Enable or disable sequence looping |
| `set_arduino_output` | Arduino toggle | Enable or disable an already configured hardware bridge |
| `move_tcp` | Co-Bot drag | Move TCP by a small Cartesian delta |
| `set_tcp_velocity` | Legacy TCP velocity path | Set TCP velocity directly |
| `set_tcp_jog` | TCP joystick | Jog TCP with linear/angular velocity |

## Telemetry Shape

The simulator writes a state snapshot with:

- Robot joint values and targets.
- Actuator control values.
- Selected joint.
- TCP positions and quaternions.
- Arm link points for the Co-Bot visualization.
- Playback status.
- Hardware bridge status.
- Browser-view frame metadata.

```mermaid
flowchart TD
    Sim["athena.simulation.joint_teleop"] --> Snapshot["build_snapshot"]
    Snapshot --> Joints["joints[]"]
    Snapshot --> TCP["tcp.left and tcp.right"]
    Snapshot --> Arms["arms.left and arms.right"]
    Snapshot --> Playback["playback"]
    Snapshot --> Hardware["hardware"]
    Snapshot --> StateFile["joint_teleop_state.json"]
    Snapshot --> HistoryFile["joint_teleop_history.jsonl"]
```

## Frontend Refresh Loop

The dashboard repeatedly fetches state, history, and the current MuJoCo frame.
This keeps the UI live while the user moves sliders, jogs TCP, or plays saved
positions.

```mermaid
sequenceDiagram
    participant UI as Dashboard
    participant API as athena.dashboard.server
    participant Sim as athena.simulation.joint_teleop

    UI->>API: GET /api/state
    API-->>UI: latest state
    UI->>API: GET /api/history
    API-->>UI: recent history
    UI->>API: GET /api/view/frame.png
    API-->>UI: latest MuJoCo frame
    UI->>API: POST /api/command
    API->>Sim: command file is updated
```

## Running The Dashboard

Run the full simulator and dashboard:

```bash
./bin/athena sim
```

Run only the dashboard server:

```bash
./bin/athena dashboard
```

Run the dashboard against a custom command/telemetry directory:

```bash
./bin/athena dashboard --data-dir /tmp/athena-data
```

Open the dashboard at:

```text
http://127.0.0.1:8765
```

## Files To Know

| File | Role |
| --- | --- |
| `frontend/src/` | Vite/TypeScript dashboard source |
| `src/athena/dashboard/static/` | Packaged dashboard build output served by Python |
| `dashboard/index.html` | Compatibility note; maintained dashboard source is in `frontend/` |
| `src/athena/dashboard/server.py` | Local HTTP server |
| `src/athena/dashboard/commands.py` | Dashboard command normalizer |
| `src/athena/simulation/joint_teleop.py` | Simulator loop, command polling, telemetry export |
| `src/athena/kinematics/tcp_kinematics.py` | TCP pose, Jacobian, FK, and IK helpers |
| `data/joint_teleop_command.json` | Latest command from dashboard to simulator |
| `data/joint_teleop_state.json` | Latest simulator snapshot |
| `data/joint_teleop_history.jsonl` | Recent telemetry timeline |
| `data/mujoco_view.png` | Latest rendered browser-view frame |
