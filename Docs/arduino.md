# Arduino PWM Bridge

This document describes the Arduino and real-robot hardware features added to
Athena. The hardware path lets the MuJoCo simulation send joint movement targets
to an Arduino over USB serial. The Arduino then writes PWM values to the motor
controller or PCA9685 servo driver.

The hardware output is opt-in. Nothing is sent to the Arduino unless the Python
script is run with `--arduino` or `--dry-run-hardware`.

## Files Added

| File | Purpose |
| --- | --- |
| `firmware/arduino/with_communication/with_communication.ino` | Arduino sketch to upload to the Arduino. |
| `src/athena/hardware/arduino_pwm.py` | Python bridge that converts MuJoCo joint values to PWM commands. |
| `config/robot_hardware.json` | Calibration file for joint names, Arduino channels, PWM values, and safety limits. |
| `src/athena/hardware/__init__.py` | Marks the hardware bridge as an importable Python package. |
| `requirements.txt` | Adds `pyserial==3.5` for USB serial communication. |
| `src/athena/simulation/joint_teleop.py` | Adds optional Arduino output while the simulation runs. |

## Phase 1: Hardware Config

The hardware calibration lives in:

```text
config/robot_hardware.json
```

The config defines serial settings:

```json
{
  "baud": 115200,
  "startup_delay_s": 2.0,
  "write_timeout_s": 0.2,
  "read_ack": false
}
```

It also defines output safety settings:

```json
{
  "default_rate_hz": 20.0,
  "pwm_min_limit": 100,
  "pwm_max_limit": 600,
  "send_neutral_on_exit": true
}
```

Each joint has a calibration entry:

```json
{
  "joint_name": "left/L_Shoulder",
  "channel": 0,
  "enabled": false,
  "input_min_rad": -2.0944,
  "input_center_rad": 0.0,
  "input_max_rad": 1.5708,
  "pwm_min": 110,
  "pwm_neutral": 375,
  "pwm_max": 550,
  "invert": false
}
```

Fields:

| Field | Meaning |
| --- | --- |
| `joint_name` | MuJoCo joint name. Must match the simulation joint exactly. |
| `channel` | PCA9685 or motor-controller channel, from `0` to `15`. |
| `enabled` | Whether Python is allowed to send this joint to real hardware. |
| `input_min_rad` | Minimum MuJoCo joint angle in radians. |
| `input_center_rad` | Center or neutral joint angle in radians. |
| `input_max_rad` | Maximum MuJoCo joint angle in radians. |
| `pwm_min` | PWM value for the minimum joint angle. |
| `pwm_neutral` | PWM value for the center or stop position. |
| `pwm_max` | PWM value for the maximum joint angle. |
| `invert` | Set to `true` if the real motor moves opposite the simulation. |

Keep untested joints disabled:

```json
"enabled": false
```

Enable only calibrated joints. When bringing up new hardware, enable one new
joint at a time and verify dry-run output before powering motors.

## Phase 2: Python Arduino Bridge

The bridge lives in:

```text
src/athena/hardware/arduino_pwm.py
```

It adds:

- JSON config loading.
- Joint calibration validation.
- Duplicate enabled-channel detection.
- Radian-to-PWM conversion.
- PWM clamping.
- Output rate limiting.
- Dry-run mode.
- Serial connection setup.
- Optional Arduino acknowledgement reading.
- Neutral-on-exit behavior.
- Serial write failure handling.

The bridge converts a MuJoCo joint target like this:

```text
joint radians -> calibrated PWM -> serial line -> Arduino
```

Example serial line:

```text
P,0,375
```

That means:

| Part | Meaning |
| --- | --- |
| `P` | Active PWM command. |
| `0` | Arduino/PCA9685 channel. |
| `375` | PWM pulse value. |

On shutdown, the Python bridge sends neutral commands for enabled joints:

```text
N,0,375
```

## Phase 3: MuJoCo Teleop Integration

The main simulation script now supports optional hardware output:

```text
src/athena/simulation/joint_teleop.py
```

Added command-line flags:

| Flag | Purpose |
| --- | --- |
| `--arduino` | Enable real Arduino serial output. |
| `--arduino-port` | Select the Arduino USB serial port. |
| `--arduino-baud` | Override baud rate from the config file. |
| `--arduino-config` | Use a different hardware config JSON file. |
| `--arduino-rate-hz` | Override hardware update rate. |
| `--arduino-ack` | Read `OK` or `ERR` responses from Arduino. |
| `--dry-run-hardware` | Print PWM commands without opening serial. |

Dry-run command:

```bash
./bin/athena sim --dry-run-hardware
```

Real Arduino command:

```bash
./bin/athena sim --arduino --arduino-port /dev/cu.usbmodem1101
```

The real hardware follows `control_qpos`, which is the same smoothed target used
by the MuJoCo position actuators. That means the Arduino can follow dashboard
slider movements, keyboard joint movement, TCP jogging, Co-Bot movement, and
playback sequences.

The simulation telemetry now also includes a `hardware` block with hardware
status, enabled joint count, dry-run state, and enabled joint names.

## Phase 4: Arduino Firmware

Upload this sketch to the Arduino:

```text
firmware/arduino/with_communication/with_communication.ino
```

Required Arduino library:

```text
Adafruit PWM Servo Driver Library
```

The firmware initializes:

- USB serial at `115200` baud.
- I2C with `Wire.begin()`.
- PCA9685 output at `50 Hz`.
- All channels to neutral PWM at startup.

Startup response:

```text
OK,READY
```

## Arduino Serial Protocol

The Arduino receives one command per line.

| Command | Meaning |
| --- | --- |
| `P,channel,pwm` | Set one channel to an active PWM command. |
| `N,channel,pwm` | Set one channel to neutral/safe PWM without marking output active. |
| `H` | Heartbeat. Keeps serial communication alive. |
| `S` | Set all channels to neutral PWM. |
| `OFF` | Turn all PWM outputs off. |
| `PING` | Arduino replies with `PONG`. |

Examples:

```text
P,0,375
N,0,375
H
S
OFF
PING
```

Arduino success responses:

```text
OK,P,0,375
OK,N,0,375
OK,H
OK,S
OK,OFF
PONG
```

Arduino error responses:

```text
ERR,LINE_TOO_LONG
ERR,UNKNOWN_COMMAND
ERR,BAD_PWM_COMMAND
ERR,BAD_CHANNEL
ERR,BAD_PWM
ERR,TIMEOUT
```

## Safety Features

Python-side safety:

- Hardware output is disabled unless `--arduino` or `--dry-run-hardware` is used.
- Untested joints should stay `enabled: false` in the config.
- Duplicate enabled channels are rejected.
- PWM values are clamped to configured limits.
- Serial output is rate-limited.
- `--dry-run-hardware` prints commands without moving hardware.
- Enabled joints are sent to neutral on shutdown.
- Hardware output disables itself after serial write errors.

Arduino-side safety:

- Channel must be between `0` and `15`.
- PWM must be between `100` and `600`.
- Bad commands are rejected.
- Overlong serial lines are rejected.
- `S` neutralizes all channels.
- `OFF` turns all PWM outputs off.
- Watchdog timeout returns all channels to neutral if active commands stop.

## Recommended Test Flow

1. Upload `firmware/arduino/with_communication/with_communication.ino`.
2. Keep motor power disconnected.
3. Install Python dependencies:

```bash
pip install -r requirements.txt
```

4. Edit `config/robot_hardware.json`.
5. Enable only one new calibrated joint at a time:

```json
"enabled": true
```

6. Dry-run from Python:

```bash
./bin/athena sim --dry-run-hardware
```

7. Connect Arduino over USB and test with motor power still disconnected:

```bash
./bin/athena sim --arduino --arduino-port /dev/cu.usbmodem1101 --arduino-ack
```

8. Power the motor controller and test small movements.
9. Enable more joints only after each one is calibrated.

## Current Joint Mapping

The default config maps the 12 simulated joints to channels `0` through `11`:

| Joint | Channel |
| --- | --- |
| `left/L_Shoulder` | `0` |
| `left/L_UpperArm` | `1` |
| `left/L_Elbow` | `2` |
| `left/L_LowerArm` | `3` |
| `left/L_Wrist` | `4` |
| `left/L_Hand` | `5` |
| `right/R_Shoulder` | `6` |
| `right/R_UpperArm` | `7` |
| `right/R_Elbow` | `8` |
| `right/R_LowerArm` | `9` |
| `right/R_Wrist` | `10` |
| `right/R_Hand` | `11` |

These channel numbers are placeholders until the real wiring is confirmed.

## Notes

- Use the Arduino serial port shown by the Arduino IDE or `ls /dev/cu.*`.
- On macOS the port usually looks like `/dev/cu.usbmodem1101` or
  `/dev/cu.usbserial...`.
- If a motor moves in the wrong direction, set that joint's `invert` value to
  `true` in `config/robot_hardware.json`.
- If a motor range is wrong, adjust `pwm_min`, `pwm_neutral`, and `pwm_max`.
- Keep every untested joint disabled.
