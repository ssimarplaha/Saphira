# Athena Kinematics

This document explains how Athena moves from joint angles to tool positions, and
from dashboard tool commands back to joint targets. The implementation lives in
`src/athena/kinematics/tcp_kinematics.py` and is used by
`src/athena/simulation/joint_teleop.py`. The old
`src/kinematics/tcp_kinematics.py` path remains as a compatibility wrapper.

## Robot Chain

Each side of the robot has six controlled hinge joints. The dashboard treats the
end of each arm as a tool center point, or TCP.

| Side | Joint chain | TCP site |
| --- | --- | --- |
| Left | `left/L_Shoulder`, `left/L_UpperArm`, `left/L_Elbow`, `left/L_LowerArm`, `left/L_Wrist`, `left/L_Hand` | `left/tcp` |
| Right | `right/R_Shoulder`, `right/R_UpperArm`, `right/R_Elbow`, `right/R_LowerArm`, `right/R_Wrist`, `right/R_Hand` | `right/tcp` |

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

## Coordinate Frames

A frame is a local coordinate system. Athena uses two important frame types:

| Frame | Meaning | Dashboard use |
| --- | --- | --- |
| World frame | Fixed to the MuJoCo scene | Move along scene X, Y, Z |
| Tool frame | Attached to the current TCP orientation | Move forward, sideways, or up relative to the hand |

```mermaid
flowchart LR
    World["World frame"] --> TCPPose["TCP pose"]
    TCPPose --> Position["Position: x, y, z"]
    TCPPose --> Orientation["Orientation: rotation matrix or quaternion"]
    Orientation --> ToolFrame["Tool frame axes"]
    ToolFrame --> ToolJog["Tool-frame jog command"]
```

## Forward Kinematics

Forward kinematics answers:

```text
Given the joint angles q, where is the TCP?
```

For one arm:

```text
q = [q1, q2, q3, q4, q5, q6]
tcp_pose = FK(q)
tcp_pose = [position, orientation]
```

Conceptually, each joint contributes a transform. A transform contains rotation
and translation. The TCP pose is the product of all transforms from the base to
the tool:

```text
T_base_tcp = T_base_1(q1) * T_1_2(q2) * T_2_3(q3) * ... * T_6_tcp(q6)
```

The final transform has this shape:

```text
T = [ R  p ]
    [ 0  1 ]
```

Where:

- `R` is a 3 by 3 rotation matrix.
- `p` is the 3D TCP position `[x, y, z]`.

In the code, MuJoCo evaluates the transform chain with `mj_forward`. Athena then
reads:

- `data.site_xpos[site_id]` for TCP position in meters.
- `data.site_xmat[site_id]` for TCP orientation as a rotation matrix.
- A converted quaternion `[w, x, y, z]` for compact orientation output.

```mermaid
flowchart LR
    JointAngles["Joint angles q"] --> XML["MuJoCo XML body and joint tree"]
    XML --> Forward["mj_forward"]
    Forward --> SitePosition["data.site_xpos"]
    Forward --> SiteRotation["data.site_xmat"]
    SiteRotation --> Quaternion["quaternion wxyz"]
    SitePosition --> TcpPose["TCP pose"]
    Quaternion --> TcpPose
```

## Inverse Kinematics

Inverse kinematics answers:

```text
Given a desired TCP target, what joint angles should reach it?
```

Athena uses iterative Jacobian inverse kinematics. It starts from the current
joint angles, computes the current TCP pose, measures the error, then applies a
small joint update. This repeats until the error is small enough or the
iteration limit is reached.

Position error:

```text
e_pos = p_target - p_current
```

For pose IK, orientation error is also included. Athena computes an orientation
error vector from the current and target rotation matrices:

```text
e_rot = 0.5 * sum(cross(R_current_axis_i, R_target_axis_i))
```

The combined error is:

```text
e = [ position_weight * e_pos
      orientation_weight * e_rot ]
```

```mermaid
flowchart TD
    Start["Start from current q"] --> FK["Run forward kinematics"]
    FK --> Error["Compute position and optional orientation error"]
    Error --> Done{"Error under tolerance?"}
    Done -- "Yes" --> Result["Return solved joint positions"]
    Done -- "No" --> Jacobian["Compute TCP Jacobian"]
    Jacobian --> Update["Damped least-squares joint update"]
    Update --> Clamp["Clamp step size and joint limits"]
    Clamp --> Apply["q = q + delta_q"]
    Apply --> FK
```

## Jacobian

The Jacobian connects joint velocity to TCP velocity:

```text
v_tcp = J(q) * q_dot
```

Where:

- `v_tcp` is TCP linear and/or angular velocity.
- `J(q)` is the Jacobian at the current joint angles.
- `q_dot` is joint velocity.

MuJoCo provides the site Jacobian through `mj_jacSite`:

```text
jacp = linear position Jacobian
jacr = angular rotation Jacobian
```

Athena selects only the columns for the active arm joints, so a left TCP solve
does not command the right arm joints.

## Damped Least-Squares Math

The basic problem is:

```text
J * delta_q = error
```

Most robot Jacobians are not perfectly square and can become unstable near
singular poses. Athena uses damped least squares:

```text
delta_q = J.T * inverse(J * J.T + lambda * I) * error
```

Where:

- `J.T` is the Jacobian transpose.
- `lambda` is the damping value.
- `I` is the identity matrix.
- `error` is the TCP position or pose error.
- `delta_q` is the joint update.

Damping makes the solver less jumpy when the arm is stretched, folded, or close
to a configuration where a small TCP movement would require very large joint
changes.

## TCP Jogging

TCP mode is velocity-based. The dashboard sends a desired TCP velocity, and the
simulator converts it into joint velocity.

```text
desired_tcp_velocity -> solve q_dot -> q_next = q_current + q_dot * dt
```

```mermaid
flowchart LR
    Joystick["Dashboard joystick"] --> Command["set_tcp_jog command"]
    Command --> Frame{"World or tool frame?"}
    Frame -- "Tool" --> Rotate["Rotate local velocity into world frame"]
    Frame -- "World" --> WorldVel["Use velocity directly"]
    Rotate --> WorldVel
    WorldVel --> Jacobian["TCP Jacobian"]
    Jacobian --> DLS["Damped least-squares velocity solve"]
    DLS --> Clamp["Clamp joint speed"]
    Clamp --> Integrate["q_next = q + q_dot * dt"]
    Integrate --> Actuators["Position actuator targets"]
```

The jog controller uses:

- Linear speed limits.
- Angular speed limits.
- Joint speed limits.
- Deadbands for near-zero joystick input.
- A command timeout so motion stops if the dashboard stops sending jog commands.

## Co-Bot Dragging

Co-Bot mode is target-position based. The dashboard draws an arm teaching plane
and sends a small TCP delta when the user drags the TCP handle.

```text
target_position = current_position + delta_m
joint_target = IK(target_position)
```

```mermaid
flowchart TD
    Drag["User drags TCP handle"] --> Plane["Map screen drag to XY, XZ, or YZ plane"]
    Plane --> Delta["Create delta_m"]
    Delta --> Command["move_tcp command"]
    Command --> Target["target TCP position"]
    Target --> IK["Position IK"]
    IK --> JointTarget["Joint target q"]
    JointTarget --> Actuators["MuJoCo position actuators"]
```

## Orientation Representations

Athena uses multiple orientation forms because each is useful for a different
teaching or control task.

| Representation | Shape | Used for |
| --- | --- | --- |
| Rotation matrix | `3 x 3` | Frame transforms, tool axes, Jacobian orientation error |
| Quaternion | `[w, x, y, z]` | Compact orientation telemetry and CLI input |
| Roll-pitch-yaw | `[roll, pitch, yaw]` | Human-readable CLI input and teach data |

Roll-pitch-yaw is converted into a matrix as:

```text
R = Rz(yaw) * Ry(pitch) * Rx(roll)
```

## Joint Limits And Step Limits

Every solve is bounded before it reaches the actuator targets:

```text
q_next = clip(q_current + delta_q, joint_min, joint_max)
```

Athena also clips the largest joint update per IK iteration:

```text
if max(abs(delta_q)) > max_joint_step:
    delta_q = delta_q * max_joint_step / max(abs(delta_q))
```

These limits keep the educational controller understandable and reduce sudden
motion from aggressive IK targets.

## Full Kinematics Path

```mermaid
flowchart TD
    UI["Dashboard control"] --> Mode{"Control mode"}
    Mode -- "Joint slider" --> Direct["Direct joint target"]
    Mode -- "TCP joystick" --> Velocity["Jacobian velocity solve"]
    Mode -- "Co-Bot drag" --> PositionIK["Position IK solve"]
    Direct --> TargetQ["target_qpos"]
    Velocity --> TargetQ
    PositionIK --> TargetQ
    TargetQ --> ControlQ["control_qpos"]
    ControlQ --> Actuator["MuJoCo actuator ctrl"]
    Actuator --> Step["mj_step"]
    Step --> FK["Forward kinematics"]
    FK --> Telemetry["TCP pose and joint telemetry"]
    Telemetry --> UI
```

## CLI Examples

Inspect both TCP poses:

```bash
python3 -m athena.kinematics.tcp_kinematics --side both
```

Run forward kinematics with custom left-arm joint values:

```bash
python3 -m athena.kinematics.tcp_kinematics --side left --qpos 0 -0.4 0.7 0 0.2 0
```

Solve a left TCP target:

```bash
python3 -m athena.kinematics.tcp_kinematics --side left --target -0.06 -0.02 0.02
```

Use degrees for easier teaching input:

```bash
python3 -m athena.kinematics.tcp_kinematics --side left --degrees --qpos 0 -20 35 0 10 0
```
