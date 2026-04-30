# Athena Co-Bot Feature Summary

This document tracks the Co-Bot dashboard upgrades added across the four implementation phases.

## Phase 1: Production-Grade Controls

The Co-Bot mode now has a dedicated safety and status layer in the dashboard.

### Safety and Status Panel

- Added a Co-Bot safety/status panel inside the Co-Bot control area.
- Shows the current operating state:
  - `Waiting`: telemetry is not available yet.
  - `Live`: telemetry is available and the robot is idle.
  - `Moving`: the user is actively dragging the TCP or a joint.
  - `Limit Watch`: one of the selected arm joints is close to its configured limit.
- Added a colored status pill so the mode feels closer to a robot control station.
- Added live command state feedback:
  - `Idle`
  - `Sending`
  - `Dragging TCP`
  - `Dragging joint`
  - `Moving gripper`
  - `TCP target sent`
  - `Joint target sent`
  - `Holding position`
  - `Reset pose sent`

### Reach and Limit Readouts

- Added live reach measurement from the selected shoulder anchor to the TCP.
- Added joint-limit watch for the selected side arm.
- Added limit text that identifies which joint is close to its limit.
- The gripper hand joint is excluded from the main arm limit warning so normal gripper closure does not create false arm-limit warnings.

### Stop Motion

- Added a `Stop Motion` button in Co-Bot mode.
- Added a dashboard command named `stop_motion`.
- The simulator handles `stop_motion` by:
  - stopping playback,
  - stopping active TCP velocity control,
  - copying the current simulated joint pose into the target pose,
  - holding the robot where it is.
- This is different from only stopping the UI. The robot target itself is updated to the current pose.

### Reset Pose

- Added a Co-Bot `Reset Pose` button.
- It uses the existing reset command path.
- It clears active Co-Bot movement state and sends the reset command to the simulator.

## Phase 2: Fun Live Visuals

The Co-Bot view now gives stronger visual feedback while the user moves the robot.

### TCP Ghost Preview

- Added a dashed ghost arm preview while dragging the TCP.
- The solid arm shows the current robot pose.
- The dashed ghost shows where the TCP drag is trying to move the arm.
- This makes the control feel more direct because the target is visible before telemetry catches up.

### Drag Vector

- Added a live vector line from the current TCP to the preview TCP.
- The vector makes direction and distance clearer while dragging.

### TCP Motion Trail

- Added fading TCP trail dots in the Co-Bot SVG.
- The trail follows the TCP during motion.
- This gives the user a quick visual history of recent movement.

### Gripper Feedback

- Added a gripper meter under the Co-Bot gripper slider.
- The meter shows how far the gripper is from open to closed.
- Added visual states for:
  - gripper moving,
  - mostly closed.
- The gripper slider still works even when the Co-Bot `Joint` toggle is off.

## Phase 3: Robot Teaching Data

The Co-Bot mode now exposes more real robot information for learning and debugging.

### TCP Orientation

- Added TCP orientation readouts:
  - Roll
  - Pitch
  - Yaw
- The dashboard converts the TCP quaternion telemetry from MuJoCo into degrees.
- This makes orientation visible, not only TCP position.

### Frame and Plane Labels

- Added a live frame label such as `World frame / XZ plane`.
- Added plane detail text such as `Axes X-Z in world frame`.
- Added SVG axis labels that update when switching:
  - `XY`
  - `XZ`
  - `YZ`

### Side-Joint Readout

- Added a live joint readout for the selected arm side.
- Each row shows:
  - joint name,
  - current target angle in degrees,
  - a limit bar showing where the joint sits inside its allowed range.
- The active dragged joint is highlighted.
- Joints near limits are highlighted with a warning style.

### Nearest-Limit Detail

- Added a nearest-limit detail line.
- It reports how many degrees the closest selected-side joint is from its nearest limit.
- This helps teach joint limits and makes debugging easier.

## Phase 4: Realistic High-Effort Behavior

The Co-Bot mode now has more realistic robot-workflow features.

### Path Recorder

- Added a `Path Recorder` panel.
- Added controls:
  - `Record`
  - `Stop`
  - `Play Path`
  - `Clear`
- While recording, Co-Bot samples the current joint targets and TCP position.
- Samples are throttled by time and TCP distance so the path does not fill with duplicate points.
- Recording is capped to a maximum number of points to keep the dashboard responsive.

### Path Playback

- Recorded paths replay through the existing `play_sequence` command.
- This means path playback uses the same simulator target pipeline as saved positions.
- Playback uses the current playback speed slider.
- Recorded Co-Bot paths are session-only in the dashboard right now.

### Recorded Path Drawing

- Added a drawn path in the Co-Bot arm SVG.
- The recorded TCP path appears in the selected plane.
- The path updates for the selected arm side and selected plane.

### Workspace Zones

- Added workspace rings/zones to the Co-Bot SVG:
  - comfort reach zone,
  - max reach warning zone.
- These zones are drawn around the shoulder anchor in the selected view plane.
- They make the robot's reachable workspace easier to understand visually.

### Depth-Style Arm View

- Added a depth-style arm shadow.
- The shadow offsets based on the hidden axis for the selected plane.
- This keeps the SVG lightweight while making the arm feel less flat.

### Recording Safety Behavior

- Recording automatically stops when:
  - leaving Co-Bot mode,
  - pressing `Stop Motion`,
  - pressing `Reset Pose`.
- This prevents background recording after the user changes mode or stops the robot.

## Current Notes

- Co-Bot path recording is stored only in dashboard memory for the current session.
- The realistic view is still SVG-based. It adds depth cues and workspace overlays, but it is not a full Three.js 3D robot scene yet.
- The control path still uses the existing simulator command architecture:
  - TCP drag uses `move_tcp`,
  - joint drag and gripper use `set_joint`,
  - path replay uses `play_sequence`,
  - stop uses `stop_motion`.

