# Athena

Robotics control and MuJoCo simulation workspace.

## Repository Layout

```text
.
├── src/                   # Python application, simulation, and utility code
├── model/                 # Active MuJoCo scene, robot XML, and STL assets
├── model/legacy/          # Older XML model variants kept for reference
├── firmware/arduino/      # Arduino sketches, one sketch per Arduino folder
├── data/                  # Runtime controller data such as Xerox_Data.json
└── requirements.txt       # Python runtime dependencies
```

## Running Python Modules

Install dependencies first:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Run the MuJoCo joint teleop. This also starts the dashboard on localhost and
opens it in your browser:

```bash
python3 src/mujoco/joint_teleop.py
```

By default the dashboard uses MuJoCo's native position actuators for the same
kind of response as the built-in joint controls. If you want extra filtering on
the target commands, tune the smoothing value:

```bash
python3 src/mujoco/joint_teleop.py --smoothing 24
```

The dashboard can still be run separately if needed:

```bash
python3 src/dashboard_server.py
```

The active MuJoCo scene is `model/scene.xml`. Live telemetry is written to
`data/joint_teleop_state.json` and `data/joint_teleop_history.jsonl`. Dashboard
slider commands are written to `data/joint_teleop_command.json` and applied by
the running MuJoCo teleop process. The dashboard sliders update actuator target
positions, and MuJoCo's position controllers move the robot toward those targets.
The dashboard can also save full robot positions, play them back in order, loop
the saved move sequence, and adjust playback speed while the sequence is running.
Use **Joint** mode for individual joint sliders, **TCP** mode to move either
arm from its TCP with ABB-style joystick jogging, or **Co-Bot** mode to grab the
dashboard TCP handle and drag the arm through the selected XY, XZ, or YZ plane.
In Co-Bot mode, toggle **Joint** to also drag individual joint handles; leave it
off for TCP-only movement.
TCP mode supports Linear and Reorient motion, world-frame and tool-frame jogging,
X/Y/Z direction locks, and automatic stop if dashboard commands stop arriving.

## TCP Kinematics

The active model defines TCP sites at `left/tcp` and `right/tcp`, fixed to the
tips of the left and right grippers. Run forward kinematics for both TCPs:

```bash
python3 src/kinematics/tcp_kinematics.py --side both
```

Run forward kinematics for one arm with side-specific joint values:

```bash
python3 src/kinematics/tcp_kinematics.py --side left --qpos 0 -0.4 0.7 0 0.2 0
```

Solve a position-only IK target for one arm:

```bash
python3 src/kinematics/tcp_kinematics.py --side left --target -0.06 -0.02 0.02
```

Solve a pose IK target by adding a TCP orientation quaternion:

```bash
python3 src/kinematics/tcp_kinematics.py --side left --target -0.03810301 0.01284061 0.02186440 --target-quat 0.59085353 -0.50556676 0.42549693 -0.46286792
```
