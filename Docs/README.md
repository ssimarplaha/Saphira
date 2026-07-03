# Athena

Athena is an educational robot dashboard project built around a dual-arm MuJoCo
robot model. The goal is to make robotics concepts visible: students can move
individual joints, move the tool center point, watch telemetry update, save
poses, replay motion, and connect each behavior back to the math used inside a
robot controller.

The active project is intentionally small. Older experiments, legacy XML files,
unused meshes, Arduino sketches, and backup scripts have been moved out of the
active project so this repository can focus on the dashboard and robot learning
flow.

## Focused Documentation

- [Dashboard documentation](dashboard.md) explains the dashboard modes, server
  API, telemetry flow, and screenshots.
- [Kinematics and math](kinematics.md) explains forward kinematics, inverse
  kinematics, Jacobians, orientation math, and flow charts.
- [Arduino PWM bridge](arduino.md) explains the optional real-hardware output
  path.

## Learning Goals

This project is useful for learning:

- How a robot is represented as links, joints, coordinate frames, and tool points.
- How joint commands become smooth simulated motion through MuJoCo actuators.
- How forward kinematics computes where the robot hand is.
- How inverse kinematics finds joint angles for a desired hand position.
- How Jacobians turn hand velocity commands into joint velocity commands.
- How a dashboard can communicate with a simulation through telemetry and command files.
- How safety concepts like joint limits, speed limits, deadbands, and command timeouts keep motion controlled.

## Quick Start

Install the Python dependencies:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Run the robot simulation and dashboard together:

```bash
./bin/athena sim
```

The teleop program starts the MuJoCo simulation, starts the local dashboard
server, and opens the dashboard in the browser.

For an installed app-style command, install the project in editable mode:

```bash
pip install -e .
athena sim
```

Run only the dashboard server when you already have telemetry files:

```bash
./bin/athena dashboard
```

The installed shortcut commands also work directly:

```bash
athena-sim
athena-dashboard
```

Run TCP kinematics from the command line:

```bash
python3 -m athena.kinematics.tcp_kinematics --side both
python3 -m athena.kinematics.tcp_kinematics --side left --qpos 0 -0.4 0.7 0 0.2 0
python3 -m athena.kinematics.tcp_kinematics --side left --target -0.06 -0.02 0.02
```

By default, Athena writes command and telemetry files to the repository `data/`
directory when running from a source checkout. Use `ATHENA_DATA_DIR` or
`--data-dir` to point the simulator and dashboard at a different local data
directory.

## Arduino PWM Bridge

The simulation can optionally mirror MuJoCo joint targets to an Arduino over USB
serial. The Arduino sketch receives line-based commands and writes PWM values to
a PCA9685 board or compatible motor-controller input.

The hardware path is disabled by default. Calibrate one joint at a time in
`config/robot_hardware.json`, set that joint's `enabled` value to `true`, then
dry-run before powering motors:

```bash
./bin/athena sim --dry-run-hardware
```

Run against a connected Arduino after the dry-run output looks correct:

```bash
./bin/athena sim --arduino --arduino-port /dev/cu.usbmodem1101
```

Useful hardware files:

| File | Purpose |
| --- | --- |
| `config/robot_hardware.json` | Joint-to-channel mapping and angle-to-PWM calibration. |
| `src/athena/hardware/arduino_pwm.py` | Python serial bridge used by `joint_teleop.py`. |
| `firmware/arduino/with_communication/with_communication.ino` | Arduino firmware for `P,channel,pwm`, `N,channel,pwm`, `H`, `S`, `OFF`, and `PING` commands. |

The firmware validates channel and PWM ranges, accepts heartbeat commands, and
returns all channels to the neutral PWM if commands stop arriving.

## Project Map

```text
.
|-- config/
|   `-- robot_hardware.json       # Real robot joint-to-PWM calibration
|-- dashboard/
|   `-- index.html                 # Legacy source UI kept for compatibility
|-- frontend/
|   `-- src/                       # Vite/TypeScript dashboard source
|-- data/
|   |-- logo.png                   # Dashboard logo
|   |-- joint_teleop_state.json    # Latest simulation snapshot, generated at runtime
|   |-- joint_teleop_history.jsonl # Telemetry history, generated at runtime
|   `-- joint_teleop_command.json  # Latest dashboard command, generated at runtime
|-- model/
|   |-- scene.xml                  # Active MuJoCo scene
|   |-- xerox.xml                  # Dual-arm robot body, joints, TCP sites, cameras, meshes
|   |-- joint_position_actuators.xml
|   |-- keyframe_ctrl.xml
|   `-- assets/                    # STL files referenced by the active XML
|-- firmware/
|   `-- arduino/with_communication # Arduino serial-to-PWM sketch
|-- src/
|   |-- athena/
|   |   |-- cli.py                 # Console script dispatcher
|   |   |-- paths.py               # Source/package resource and data-dir resolution
|   |   |-- dashboard/             # Local HTTP API, command normalization, static assets
|   |   |-- simulation/            # Main simulation, dashboard bridge, and control loop
|   |   |-- kinematics/            # FK, IK, Jacobian, orientation helpers
|   |   |-- hardware/              # Optional Arduino PWM bridge
|   |   `-- resources/             # Packaged model/config resources
|   |-- dashboard_server.py        # Compatibility wrapper
|   |-- hardware/                  # Compatibility wrappers
|   |-- mujoco/                    # Compatibility wrapper
|   `-- kinematics/                # Compatibility wrappers
|-- requirements.txt
|-- package.json
|-- Makefile
`-- pyproject.toml
```

## System Architecture

```mermaid
flowchart TD
    Student["Student"] --> Browser["Dashboard in browser"]
    Browser --> Server["Local dashboard server"]
    Server --> CommandFile["data/joint_teleop_command.json"]
    Sim["MuJoCo joint teleop"] --> StateFile["data/joint_teleop_state.json"]
    Sim --> HistoryFile["data/joint_teleop_history.jsonl"]
    Sim -. optional .-> Bridge["Arduino PWM bridge"]
    Bridge -. serial .-> Arduino["Arduino and PWM driver"]
    Server --> StateFile
    Server --> HistoryFile
    CommandFile --> Sim
    Sim --> Kinematics["TCP kinematics helper"]
    Kinematics --> Model["MuJoCo model and robot XML"]
    Model --> Sim
```

The dashboard is not directly controlling motors. It writes a structured command
file. The simulation reads that command, updates target joint positions, steps
MuJoCo forward, then writes telemetry back for the dashboard.

## Runtime Data Flow

```mermaid
sequenceDiagram
    participant User as Student
    participant UI as Dashboard
    participant API as athena.dashboard.server
    participant Files as data/*.json
    participant Sim as athena.simulation.joint_teleop
    participant MJ as MuJoCo

    User->>UI: Move slider, drag TCP, or press playback
    UI->>API: POST /api/command
    API->>Files: Write joint_teleop_command.json
    Sim->>Files: Poll latest command
    Sim->>Sim: Validate limits and mode
    Sim->>MJ: Step physics with position actuators
    MJ-->>Sim: Updated qpos, site poses, contacts, cameras
    Sim->>Files: Write state and history
    UI->>API: GET /api/state and /api/history
    API-->>UI: Latest robot telemetry
```

## Robot Model

The active robot is a simulated dual-arm system. Each arm has 6 controllable
hinge joints:

| Side | Joint chain |
| --- | --- |
| Left | `left/L_Shoulder`, `left/L_UpperArm`, `left/L_Elbow`, `left/L_LowerArm`, `left/L_Wrist`, `left/L_Hand` |
| Right | `right/R_Shoulder`, `right/R_UpperArm`, `right/R_Elbow`, `right/R_LowerArm`, `right/R_Wrist`, `right/R_Hand` |

Each gripper has a tool center point site:

- Left TCP: `left/tcp`
- Right TCP: `right/tcp`

The TCP is the point the dashboard treats as the robot hand or tool tip. TCP
control is easier to teach than raw joint control because students can think in
terms of "move the hand forward" instead of "rotate shoulder by this many radians".

```mermaid
flowchart TD
    Base["Robot base"] --> L1["Left shoulder"]
    L1 --> L2["Left upper arm"]
    L2 --> L3["Left elbow"]
    L3 --> L4["Left lower arm"]
    L4 --> L5["Left wrist"]
    L5 --> L6["Left hand"]
    L6 --> LTCP["left/tcp"]

    Base --> R1["Right shoulder"]
    R1 --> R2["Right upper arm"]
    R2 --> R3["Right elbow"]
    R3 --> R4["Right lower arm"]
    R4 --> R5["Right wrist"]
    R5 --> R6["Right hand"]
    R6 --> RTCP["right/tcp"]
```

## How The Robot Moves

The simulation keeps three important joint vectors:

| Vector | Meaning |
| --- | --- |
| `target_qpos` | Where the controller wants each joint to go. |
| `control_qpos` | The smoothed command sent to MuJoCo position actuators. |
| `data.qpos` | The actual simulated joint positions after physics steps. |

```mermaid
flowchart LR
    Command["Dashboard or keyboard command"] --> Target["target_qpos"]
    Target --> Smooth["Optional smoothing filter"]
    Smooth --> Control["control_qpos"]
    Control --> Actuators["MuJoCo position actuators"]
    Actuators --> Physics["MuJoCo physics step"]
    Physics --> Actual["data.qpos"]
    Actual --> Telemetry["Dashboard telemetry"]
```

The active model uses position actuators for all 12 joints. A position actuator
acts like a servo controller: it receives a target joint angle, then applies
simulated torque to move the joint toward that target. Joint limits from the XML
keep commanded angles inside legal ranges.

## Dashboard Modes

```mermaid
stateDiagram-v2
    [*] --> JointMode
    JointMode: Joint mode
    JointMode: Move individual joint sliders

    JointMode --> TCPMode: Select TCP
    TCPMode: TCP mode
    TCPMode: Jog the selected TCP in world or tool frame

    TCPMode --> CoBotMode: Select Co-Bot
    CoBotMode: Co-Bot mode
    CoBotMode: Drag TCP handle on XY, XZ, or YZ plane

    CoBotMode --> JointMode: Select Joint
    TCPMode --> JointMode: Select Joint
    JointMode --> Playback: Save and play positions
    Playback --> JointMode: Stop or complete
```

### Joint Mode

Joint mode teaches joint-space control. Each slider targets one hinge joint.
The command is simple:

```text
joint_id + desired_angle_rad -> target_qpos[joint_qpos_address]
```

Use this mode to see how each joint contributes to the final robot shape.

### TCP Mode

TCP mode teaches task-space control. The user chooses the left or right TCP and
commands motion in either:

- World frame: movement is relative to the room or scene axes.
- Tool frame: movement is relative to the current hand orientation.

The code uses the TCP Jacobian to convert desired TCP velocity into joint motion.

### Co-Bot Mode

Co-Bot mode turns the dashboard into a teaching interface for hand-guided robot
movement. The user drags the TCP handle on a 2D plane, such as XY, XZ, or YZ.
The dashboard sends a small Cartesian delta, and the simulation solves inverse
kinematics to find a new joint target.

### Playback

Playback teaches trajectory basics. The dashboard stores a list of full joint
positions, then the simulator moves from one waypoint to the next at a bounded
speed. This is not full industrial trajectory planning, but it introduces the
same idea: a robot path is often represented as timed or ordered robot states.

```mermaid
flowchart TD
    Save["Save current joint pose"] --> List["Saved position list"]
    List --> Play["Play sequence"]
    Play --> Waypoint["Current waypoint"]
    Waypoint --> Delta["Difference from target_qpos"]
    Delta --> Step["Move by max speed per timestep"]
    Step --> Reached{"Reached waypoint?"}
    Reached -- "No" --> Step
    Reached -- "Yes" --> Next{"More waypoints?"}
    Next -- "Yes" --> Waypoint
    Next -- "No, loop off" --> Stop["Stop playback"]
    Next -- "No, loop on" --> Waypoint
```

## Kinematics Used In This Project

Kinematics is the study of robot motion without focusing on forces. This project
uses several types of kinematics:

| Type | Question it answers | Where it appears |
| --- | --- | --- |
| Forward kinematics | "Given joint angles, where is the hand?" | TCP readout, telemetry, CLI helper |
| Inverse kinematics | "Given a desired hand position, what joint angles should reach it?" | Co-Bot drag and CLI targets |
| Differential kinematics | "Given desired hand velocity, how fast should joints move?" | TCP jogging |
| Joint-space interpolation | "How do we move from one pose to another smoothly?" | Saved position playback |
| Orientation math | "How is the hand rotated in 3D?" | Rotation matrices, quaternions, roll-pitch-yaw |

## Forward Kinematics

Forward kinematics starts with joint angles and computes the TCP pose:

```text
q = [joint_1, joint_2, ..., joint_6]
TCP_pose = FK(q)
TCP_pose = position + orientation
```

In the code, MuJoCo performs the transform chain after `mj_forward`. The helper
then reads:

- `data.site_xpos[site_id]` for TCP position in meters.
- `data.site_xmat[site_id]` for TCP orientation as a rotation matrix.
- A converted quaternion for compact orientation output.

```mermaid
flowchart LR
    Q["Joint angles q"] --> Frames["Link transforms from XML"]
    Frames --> Forward["MuJoCo mj_forward"]
    Forward --> SitePos["TCP position"]
    Forward --> SiteRot["TCP rotation matrix"]
    SiteRot --> Quat["Quaternion w, x, y, z"]
    SitePos --> Pose["TCP pose"]
    Quat --> Pose
```

Educational idea: every link is attached to the previous link by a joint. When a
joint rotates, every link after that joint moves with it. FK is the repeated
application of those transforms from base to hand.

## Inverse Kinematics

Inverse kinematics does the opposite of FK. The user gives a desired TCP target,
and the solver searches for joint angles that place the TCP near that target.

```text
target_position - current_position = position_error
joint_update = damped_least_squares(J, position_error)
q_next = q_current + joint_update
```

This project uses an iterative damped least-squares Jacobian method:

```text
delta_q = J.T * inv(J * J.T + damping * I) * error
```

Where:

- `J` is the Jacobian matrix.
- `error` is the TCP position error, and sometimes orientation error.
- `damping` reduces unstable jumps near singular configurations.
- `delta_q` is the small joint update for the next iteration.

```mermaid
flowchart TD
    Start["Start from current joint angles"] --> FK["Compute current TCP pose"]
    FK --> Error["Compute target error"]
    Error --> Done{"Error under tolerance?"}
    Done -- "Yes" --> Result["Return solved joint positions"]
    Done -- "No" --> Jacobian["Compute TCP Jacobian"]
    Jacobian --> DLS["Damped least-squares update"]
    DLS --> Limit["Clamp update and joint limits"]
    Limit --> Apply["Apply q = q + delta_q"]
    Apply --> FK
```

The solver can work as position-only IK or pose IK. Position-only IK moves the
TCP location. Pose IK also tries to match orientation. Orientation error is built
from rotation matrices, and the helper also supports quaternions and roll-pitch-yaw
inputs.

## Differential Kinematics And Jacobians

Differential kinematics explains small motion:

```text
tcp_velocity = J(q) * joint_velocity
```

The dashboard often asks for the opposite:

```text
desired_tcp_velocity -> desired_joint_velocity
```

Because `J` is not usually square or perfectly invertible, the code solves a
damped least-squares system. This gives stable approximate joint velocities even
when the robot is close to awkward poses.

```mermaid
flowchart LR
    Joystick["Dashboard TCP jog vector"] --> Frame{"World or tool frame?"}
    Frame -- "Tool" --> Rotate["Rotate velocity by TCP rotation matrix"]
    Frame -- "World" --> WorldVel["Use velocity directly"]
    Rotate --> WorldVel
    WorldVel --> J["TCP Jacobian"]
    J --> Qvel["Solve joint velocity"]
    Qvel --> Clamp["Clamp joint speed"]
    Clamp --> Integrate["q_next = q + qvel * timestep"]
    Integrate --> Actuators["Position actuator targets"]
```

The TCP jog controller also uses:

- Speed limits so the hand cannot move too quickly.
- Deadbands so tiny noisy commands become zero.
- A command timeout so movement stops when the dashboard stops sending commands.
- Orientation-hold weights so linear TCP movement does not freely spin the hand.

## Orientation Concepts

Robots need position and orientation. A hand pose is not only "where is the hand?"
but also "which way is the hand pointing?"

| Representation | Meaning | Why it is used |
| --- | --- | --- |
| Rotation matrix | 3 by 3 matrix describing local axes in world space | Good for transforms and Jacobians |
| Quaternion | 4-number orientation representation | Compact and avoids many Euler angle issues |
| Roll-pitch-yaw | Three human-readable angles | Easy for CLI input and teaching |

```mermaid
flowchart TD
    Rotation["Rotation matrix"] --> Quaternion["Quaternion wxyz"]
    Quaternion --> Rotation
    Euler["Roll, pitch, yaw"] --> Rotation
    Rotation --> Axes["Tool X, Y, Z axes"]
    Axes --> ToolFrame["Tool-frame jog commands"]
```

## Main Control Loop

The simulation loop runs continuously while the MuJoCo window is open.

```mermaid
flowchart TD
    Loop["Each frame"] --> Poll["Poll dashboard command file"]
    Poll --> Command{"New command?"}
    Command -- "Yes" --> Apply["Apply joint, TCP, Co-Bot, reset, or playback command"]
    Command -- "No" --> Playback["Advance playback if active"]
    Apply --> Playback
    Playback --> TCP["Advance TCP velocity target if active"]
    TCP --> Smooth["Smooth target if smoothing enabled"]
    Smooth --> Ctrl["Write actuator ctrl values"]
    Ctrl --> Step["MuJoCo mj_step"]
    Step --> Telemetry{"Telemetry due?"}
    Telemetry -- "Yes" --> Export["Write state/history JSON"]
    Telemetry -- "No" --> Render["Render MuJoCo window"]
    Export --> Render
    Render --> Loop
```

This loop demonstrates an important robotics pattern:

```text
sense -> decide -> command -> simulate or actuate -> publish state
```

In a physical robot, the "sense" step would come from encoders and sensors. In
this educational simulation, MuJoCo provides the state.

## Robotics Concepts Demonstrated

### Links And Joints

Links are rigid parts of the robot. Joints connect links and define how they can
move. This model mainly uses hinge joints, which rotate around one axis.

### Degrees Of Freedom

Each controlled hinge joint gives one degree of freedom. The active robot has 12
controllable hinge joints total: 6 on the left arm and 6 on the right arm.

### Joint Limits

Real robots cannot rotate forever. Each joint has a valid angular range. The
simulation clamps target commands to these ranges before applying them.

### Tool Center Point

The TCP is the point on the tool that the controller cares about. For a gripper,
it is usually near the fingertips. The dashboard teaches TCP motion because it
matches how operators think about robot movement.

### Coordinate Frames

The project uses world-frame and tool-frame movement:

- World frame: X, Y, and Z are fixed to the scene.
- Tool frame: X, Y, and Z rotate with the robot hand.

Tool-frame control is useful because "move forward" means forward from the
tool's current point of view.

### Actuators

The XML defines position actuators. These receive desired joint angles, and
MuJoCo simulates the physical response. This is close to teaching a servo-control
idea: target position goes in, controlled motion comes out.

### Telemetry

Telemetry is the robot state exported for display. This dashboard shows joint
values, targets, TCP positions, playback status, and history. The feedback loop
helps students connect a command to its result.

### Safety Limits

Even in simulation, the control code uses safety-like boundaries:

- Maximum TCP delta per drag command.
- Maximum TCP linear and angular speed.
- Maximum joint speed from TCP jogging.
- Joint range clamping.
- Dashboard command timeout.
- Deadband for near-zero movement.

These are simplified versions of real robot controller safeguards.

## How Each User Action Becomes Motion

```mermaid
flowchart TD
    UserAction["User action"] --> Type{"Action type"}
    Type -- "Joint slider" --> JointCmd["set_joint command"]
    Type -- "Reset" --> ResetCmd["reset_pose command"]
    Type -- "Saved positions" --> PlayCmd["play_sequence command"]
    Type -- "TCP joystick" --> JogCmd["set_tcp_jog command"]
    Type -- "Co-Bot drag" --> MoveCmd["move_tcp command"]

    JointCmd --> JointTarget["Directly update one target joint"]
    ResetCmd --> ResetTarget["Restore neutral qpos"]
    PlayCmd --> Waypoints["Create waypoint list"]
    JogCmd --> Jacobian["Jacobian velocity solve"]
    MoveCmd --> IK["Position IK solve"]

    JointTarget --> Actuators["Position actuators"]
    ResetTarget --> Actuators
    Waypoints --> Actuators
    Jacobian --> Actuators
    IK --> Actuators
    Actuators --> Motion["MuJoCo robot motion"]
```

## Educational Exercises

Try these small experiments:

1. Move one joint slider and observe which downstream links move.
2. Compare world-frame TCP jogging with tool-frame TCP jogging.
3. Save two different poses and play them back with different speeds.
4. Use the TCP kinematics CLI to compute the left TCP pose for custom joint values.
5. Try an IK target near the robot and then one too far away. Compare the solver result.
6. Change `--smoothing` and observe how target motion feels different.
7. Inspect `model/xerox.xml` and identify joint names, ranges, TCP sites, and mesh assets.

## Command And Telemetry Files

| File | Producer | Consumer | Purpose |
| --- | --- | --- | --- |
| `data/joint_teleop_command.json` | Dashboard server | MuJoCo teleop | Latest requested action |
| `data/joint_teleop_state.json` | MuJoCo teleop | Dashboard server and UI | Current robot state |
| `data/joint_teleop_history.jsonl` | MuJoCo teleop | Dashboard server and UI | Recent state history for charts |

This file-based bridge is simple on purpose. It makes the control loop easy to
inspect while learning.

## Active Source Files

| File | Role |
| --- | --- |
| `src/athena/simulation/joint_teleop.py` | Main app, MuJoCo window, dashboard bridge, command handling, playback, TCP control |
| `src/athena/dashboard/server.py` | Serves the dashboard and exposes `/api/state`, `/api/history`, `/api/command`, `/api/health` |
| `src/athena/kinematics/tcp_kinematics.py` | Forward kinematics, inverse kinematics, Jacobians, orientation conversions |
| `frontend/src/` | Browser interface source for controlling and visualizing the robot |
| `model/scene.xml` | Main MuJoCo scene wrapper |
| `model/xerox.xml` | Robot body tree, joint definitions, TCP sites, cameras, mesh references |

## Legacy Material

The current tree keeps only the active educational dashboard flow. Older
controller scripts, legacy MuJoCo runners, Arduino sketches, legacy XML variants,
unused STL meshes, and generated cache files were removed from the active
workspace so students can focus on the concepts used by the current robot.

## One-Screen Mental Model

```mermaid
flowchart TD
    Learn["Student learns robotics concepts"] --> UI["Dashboard controls"]
    UI --> Commands["Commands"]
    Commands --> Math["Kinematics math"]
    Math --> Targets["Joint targets"]
    Targets --> Sim["MuJoCo physics"]
    Sim --> Robot["Robot motion"]
    Robot --> Telemetry["Telemetry and charts"]
    Telemetry --> Learn
```

The project is a learning loop. A student changes a command, sees the robot move,
reads the telemetry, then connects that behavior to the underlying robotics
concept.
