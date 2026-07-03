# Athena

Athena is an educational robotics workspace for learning how a robot controller
connects a browser dashboard, MuJoCo physics, kinematics, telemetry, saved
motion programs, and optional Arduino PWM hardware output.

The project is designed for students and builders who want to see the full loop:
move a joint, move a tool center point, watch the robot respond, inspect the
math, and understand how the dashboard command becomes simulated robot motion.

![Athena dashboard joint mode](Docs/assets/dashboard-joint-mode.png)

## What You Can Learn

- Joint-space control with position actuators.
- Tool center point control in world and tool frames.
- Forward kinematics, inverse kinematics, and Jacobian velocity control.
- Robot telemetry, charts, command files, and state history.
- Saved position playback with speed and loop control.
- Co-Bot style direct TCP dragging for teaching robot motion.
- Optional Arduino/PCA9685 PWM output for hardware experiments.

## Quick Start

Create a virtual environment and install the dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Run the robot simulation and dashboard:

```bash
./bin/athena sim
```

The simulator starts MuJoCo, starts the local dashboard server, and opens the
dashboard in the browser.

Run only the dashboard server:

```bash
./bin/athena dashboard
```

If the package is installed in editable mode, the app-style command is:

```bash
athena sim
```

## Project Map

```text
.
|-- bin/
|   `-- athena                    # Repo-local command launcher
|-- config/
|   `-- robot_hardware.json       # Joint-to-PWM calibration for real hardware
|-- dashboard/
|   `-- index.html                # Compatibility note; source lives in frontend/
|-- frontend/
|   `-- src/                      # Vite/TypeScript dashboard source
|-- data/
|   |-- logo.png
|   |-- mujoco_view.png           # Latest browser-view simulation frame
|   |-- joint_teleop_state.json   # Latest simulator state
|   |-- joint_teleop_history.jsonl
|   `-- joint_teleop_command.json
|-- Docs/
|   |-- README.md                 # Long educational overview
|   |-- dashboard.md              # Dashboard documentation
|   |-- kinematics.md             # Kinematics and math documentation
|   `-- arduino.md                # Hardware bridge notes
|-- firmware/
|   `-- arduino/
|-- model/
|   |-- scene.xml
|   |-- xerox.xml
|   `-- joint_position_actuators.xml
|-- src/
|   |-- athena/
|   |   |-- cli.py
|   |   |-- paths.py
|   |   |-- dashboard/            # HTTP server, command normalization, static assets
|   |   |-- simulation/           # MuJoCo teleop loop and dashboard bridge
|   |   |-- kinematics/           # FK, IK, Jacobian, and orientation helpers
|   |   |-- hardware/             # Arduino/PWM bridge
|   |   `-- resources/            # Packaged model/config resources
|   |-- dashboard_server.py       # Compatibility wrapper
|   |-- hardware/                 # Compatibility wrappers
|   |-- kinematics/               # Compatibility wrappers
|   `-- mujoco/                   # Compatibility wrapper for old script path
|-- pyproject.toml
|-- package.json
|-- Makefile
`-- requirements.txt
```

## System Flow

```mermaid
flowchart TD
    User["Student or operator"] --> Dashboard["Browser dashboard"]
    Dashboard --> Server["Local dashboard server"]
    Server --> CommandFile["data/joint_teleop_command.json"]
    CommandFile --> Sim["MuJoCo teleop loop"]
    Sim --> Kinematics["Kinematics helpers"]
    Kinematics --> Model["MuJoCo model"]
    Model --> Physics["MuJoCo physics step"]
    Physics --> StateFile["data/joint_teleop_state.json"]
    Physics --> HistoryFile["data/joint_teleop_history.jsonl"]
    StateFile --> Server
    HistoryFile --> Server
    Server --> Dashboard
    Sim -. optional .-> Arduino["Arduino PWM bridge"]
```

## Main Features

| Feature | What it teaches | Main files |
| --- | --- | --- |
| Joint mode | Joint-space motion and actuator targets | `frontend/src/`, `src/athena/simulation/joint_teleop.py` |
| TCP mode | World/tool frame jogging and Jacobian control | `src/athena/kinematics/tcp_kinematics.py` |
| Co-Bot mode | Direct hand-guided TCP dragging | `frontend/src/`, `src/athena/simulation/joint_teleop.py` |
| Playback | Saved poses, speed limits, and sequence replay | `data/*.json`, dashboard playback controls |
| Telemetry | Feedback loop from simulator to UI | `src/athena/dashboard/server.py` |
| Hardware bridge | Simulation targets mirrored to PWM commands | `src/athena/hardware/arduino_pwm.py`, `firmware/arduino/` |

## Documentation

- [Dashboard documentation](Docs/dashboard.md)
- [Kinematics and math](Docs/kinematics.md)
- [Arduino PWM bridge](Docs/arduino.md)
- [Extended educational README](Docs/README.md)

## Useful Commands

```bash
# Run the full simulator and dashboard
./bin/athena sim

# Run with native MuJoCo window and browser dashboard
./bin/athena sim --viewer both

# Run dashboard only
./bin/athena dashboard

# Use a custom telemetry/command directory
ATHENA_DATA_DIR=/tmp/athena-data ./bin/athena dashboard
./bin/athena sim --data-dir /tmp/athena-data

# Inspect TCP kinematics
python3 -m athena.kinematics.tcp_kinematics --side both

# Dry-run hardware commands before powering motors
./bin/athena sim --dry-run-hardware

# Run the local quality gate when development dependencies are installed
make check
```

## Educational Mental Model

```mermaid
flowchart LR
    Command["Command"] --> Target["Joint or TCP target"]
    Target --> Math["Kinematics math"]
    Math --> Actuator["Position actuator target"]
    Actuator --> Physics["MuJoCo physics"]
    Physics --> Robot["Robot motion"]
    Robot --> Telemetry["Telemetry"]
    Telemetry --> Dashboard["Dashboard feedback"]
    Dashboard --> Command
```

Athena is intentionally transparent. The command files, telemetry files, XML
model, Python control loop, and dashboard are all visible so the project can be
used as a teaching tool instead of a black-box robot demo.
