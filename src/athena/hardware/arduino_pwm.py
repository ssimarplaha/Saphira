from __future__ import annotations

import json
import time
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any


class HardwareConfigError(ValueError):
    """Raised when the Arduino PWM bridge cannot be configured safely."""


def _clamp(value: float, lower: float, upper: float) -> float:
    return min(max(value, lower), upper)


def _lerp(value: float, input_a: float, input_b: float, output_a: float, output_b: float) -> float:
    span = input_b - input_a
    if abs(span) < 1e-12:
        return output_a
    alpha = (value - input_a) / span
    return output_a + (alpha * (output_b - output_a))


CALIBRATION_EPSILON = 1e-9


@dataclass(frozen=True)
class SerialSettings:
    baud: int = 115200
    startup_delay_s: float = 2.0
    write_timeout_s: float = 0.2
    read_ack: bool = False

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> SerialSettings:
        return cls(
            baud=int(raw.get("baud", cls.baud)),
            startup_delay_s=float(raw.get("startup_delay_s", cls.startup_delay_s)),
            write_timeout_s=float(raw.get("write_timeout_s", cls.write_timeout_s)),
            read_ack=bool(raw.get("read_ack", cls.read_ack)),
        )


@dataclass(frozen=True)
class OutputSettings:
    default_rate_hz: float = 20.0
    pwm_min_limit: int = 100
    pwm_max_limit: int = 600
    send_neutral_on_exit: bool = True

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> OutputSettings:
        settings = cls(
            default_rate_hz=float(raw.get("default_rate_hz", cls.default_rate_hz)),
            pwm_min_limit=int(raw.get("pwm_min_limit", cls.pwm_min_limit)),
            pwm_max_limit=int(raw.get("pwm_max_limit", cls.pwm_max_limit)),
            send_neutral_on_exit=bool(
                raw.get("send_neutral_on_exit", cls.send_neutral_on_exit),
            ),
        )
        if settings.default_rate_hz <= 0:
            raise HardwareConfigError("output.default_rate_hz must be greater than zero.")
        if settings.pwm_min_limit >= settings.pwm_max_limit:
            raise HardwareConfigError("output.pwm_min_limit must be less than pwm_max_limit.")
        return settings


@dataclass(frozen=True)
class JointPwmCalibration:
    joint_name: str
    channel: int
    enabled: bool
    input_min_rad: float
    input_center_rad: float
    input_max_rad: float
    pwm_min: int
    pwm_neutral: int
    pwm_max: int
    invert: bool = False

    @classmethod
    def from_dict(
        cls,
        raw: Mapping[str, Any],
        output_settings: OutputSettings,
    ) -> JointPwmCalibration:
        try:
            calibration = cls(
                joint_name=str(raw["joint_name"]),
                channel=int(raw["channel"]),
                enabled=bool(raw.get("enabled", False)),
                input_min_rad=float(raw["input_min_rad"]),
                input_center_rad=float(raw.get("input_center_rad", 0.0)),
                input_max_rad=float(raw["input_max_rad"]),
                pwm_min=int(raw["pwm_min"]),
                pwm_neutral=int(raw["pwm_neutral"]),
                pwm_max=int(raw["pwm_max"]),
                invert=bool(raw.get("invert", False)),
            )
        except KeyError as exc:
            raise HardwareConfigError(f"Missing joint calibration field: {exc.args[0]}") from exc
        except (TypeError, ValueError) as exc:
            raise HardwareConfigError(f"Invalid calibration for joint {raw!r}") from exc

        calibration.validate(output_settings)
        return calibration

    def validate(self, output_settings: OutputSettings) -> None:
        if not self.joint_name:
            raise HardwareConfigError("Each joint calibration needs a joint_name.")
        if not 0 <= self.channel <= 15:
            raise HardwareConfigError(f"{self.joint_name} channel must be between 0 and 15.")
        if not self.input_min_rad <= self.input_center_rad <= self.input_max_rad:
            raise HardwareConfigError(
                f"{self.joint_name} input range must be min <= center <= max.",
            )
        for label, pwm in (
            ("pwm_min", self.pwm_min),
            ("pwm_neutral", self.pwm_neutral),
            ("pwm_max", self.pwm_max),
        ):
            if not output_settings.pwm_min_limit <= pwm <= output_settings.pwm_max_limit:
                raise HardwareConfigError(
                    f"{self.joint_name} {label}={pwm} is outside the allowed PWM limits.",
                )

    def pwm_for_position(self, value_rad: float) -> int:
        clamped_value = _clamp(value_rad, self.input_min_rad, self.input_max_rad)
        low_pwm = self.pwm_max if self.invert else self.pwm_min
        high_pwm = self.pwm_min if self.invert else self.pwm_max
        lower_span = self.input_center_rad - self.input_min_rad
        upper_span = self.input_max_rad - self.input_center_rad

        if abs(clamped_value - self.input_center_rad) <= CALIBRATION_EPSILON:
            pwm: float = float(self.pwm_neutral)
        elif clamped_value < self.input_center_rad:
            if lower_span <= CALIBRATION_EPSILON:
                pwm = self.pwm_neutral
            else:
                pwm = _lerp(
                    clamped_value,
                    self.input_min_rad,
                    self.input_center_rad,
                    low_pwm,
                    self.pwm_neutral,
                )
        elif upper_span <= CALIBRATION_EPSILON:
            pwm = self.pwm_neutral
        else:
            pwm = _lerp(
                clamped_value,
                self.input_center_rad,
                self.input_max_rad,
                self.pwm_neutral,
                high_pwm,
            )
        return int(round(pwm))


@dataclass(frozen=True)
class HardwareConfig:
    serial: SerialSettings
    output: OutputSettings
    joints: tuple[JointPwmCalibration, ...]

    @classmethod
    def from_file(cls, path: Path) -> HardwareConfig:
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            raise HardwareConfigError(f"Hardware config was not found: {path}") from exc
        except json.JSONDecodeError as exc:
            raise HardwareConfigError(f"Hardware config is not valid JSON: {path}") from exc

        if not isinstance(raw, dict):
            raise HardwareConfigError("Hardware config must be a JSON object.")

        serial = SerialSettings.from_dict(_mapping(raw.get("serial", {}), "serial"))
        output = OutputSettings.from_dict(_mapping(raw.get("output", {}), "output"))
        raw_joints = raw.get("joints", [])
        if not isinstance(raw_joints, list):
            raise HardwareConfigError("Hardware config field 'joints' must be a list.")

        joints = tuple(
            JointPwmCalibration.from_dict(_mapping(item, "joint item"), output)
            for item in raw_joints
        )
        _validate_unique_channels(joints)
        return cls(serial=serial, output=output, joints=joints)

    @property
    def enabled_joints(self) -> tuple[JointPwmCalibration, ...]:
        return tuple(joint for joint in self.joints if joint.enabled)


@dataclass(frozen=True)
class PwmCommand:
    joint_name: str
    channel: int
    pwm: int

    def as_line(self, prefix: str = "P") -> str:
        return f"{prefix},{self.channel},{self.pwm}"


class ArduinoPwmBridge:
    def __init__(
        self,
        config: HardwareConfig,
        *,
        port: str | None,
        dry_run: bool = False,
        rate_hz: float | None = None,
    ) -> None:
        self.config = config
        self.port = port
        self.dry_run = dry_run
        self.rate_hz = rate_hz or config.output.default_rate_hz
        if self.rate_hz <= 0:
            raise HardwareConfigError("Arduino output rate must be greater than zero.")

        self._serial = None
        self._last_pwm_by_channel: dict[int, int] = {}
        self._next_send_at = 0.0
        self._closed = False

    @classmethod
    def from_config_file(
        cls,
        path: Path,
        *,
        port: str | None,
        dry_run: bool = False,
        baud: int | None = None,
        read_ack: bool | None = None,
        rate_hz: float | None = None,
    ) -> ArduinoPwmBridge:
        config = HardwareConfig.from_file(path)
        serial = config.serial
        if baud is not None:
            serial = replace(serial, baud=baud)
        if read_ack is not None:
            serial = replace(serial, read_ack=read_ack)
        return cls(
            replace(config, serial=serial),
            port=port,
            dry_run=dry_run,
            rate_hz=rate_hz,
        )

    @property
    def enabled_joint_names(self) -> tuple[str, ...]:
        return tuple(joint.joint_name for joint in self.config.enabled_joints)

    @property
    def connected(self) -> bool:
        return not self._closed and (self.dry_run or self._serial is not None)

    def summary(self) -> str:
        mode = "dry-run" if self.dry_run else f"serial:{self.port}"
        return (
            f"{mode}, {len(self.config.enabled_joints)} enabled joints, "
            f"{self.rate_hz:.1f} Hz"
        )

    def status_snapshot(self) -> dict:
        return {
            "enabled": True,
            "connected": self.connected,
            "dry_run": self.dry_run,
            "port": self.port,
            "rate_hz": self.rate_hz,
            "enabled_joint_count": len(self.config.enabled_joints),
            "enabled_joints": list(self.enabled_joint_names),
        }

    def connect(self) -> None:
        if self.dry_run:
            print(f"[arduino] dry-run bridge ready: {self.summary()}")
            return
        if not self.port:
            raise HardwareConfigError("Use --arduino-port when --arduino is enabled.")

        try:
            import serial
        except ImportError as exc:
            raise HardwareConfigError(
                "pyserial is required for Arduino output. Run: pip install -r requirements.txt",
            ) from exc

        try:
            self._serial = serial.Serial(
                self.port,
                baudrate=self.config.serial.baud,
                timeout=0.05,
                write_timeout=self.config.serial.write_timeout_s,
            )
        except Exception as exc:
            raise HardwareConfigError(
                f"Could not open Arduino serial port {self.port}: {exc}",
            ) from exc
        if self.config.serial.startup_delay_s > 0:
            time.sleep(self.config.serial.startup_delay_s)
        print(f"[arduino] connected: {self.summary()}")

    def close(self) -> None:
        if self._closed:
            return
        try:
            if self.config.output.send_neutral_on_exit:
                self.send_neutral(force=True)
        finally:
            self._closed = True
            if self._serial is not None:
                self._serial.close()
                self._serial = None

    def send_joint_targets(
        self,
        joint_targets_rad: Mapping[str, float],
        *,
        force: bool = False,
    ) -> list[PwmCommand]:
        now = time.monotonic()
        if not force and now < self._next_send_at:
            return []

        commands: list[PwmCommand] = []
        for calibration in self.config.enabled_joints:
            value_rad = joint_targets_rad.get(calibration.joint_name)
            if value_rad is None:
                continue
            pwm = calibration.pwm_for_position(float(value_rad))
            if not force and self._last_pwm_by_channel.get(calibration.channel) == pwm:
                continue
            command = PwmCommand(calibration.joint_name, calibration.channel, pwm)
            self._write_line(command.as_line())
            self._last_pwm_by_channel[calibration.channel] = pwm
            commands.append(command)

        if not commands:
            self._write_line("H")

        self._next_send_at = now + (1.0 / self.rate_hz)
        return commands

    def send_neutral(self, *, force: bool = False) -> None:
        for calibration in self.config.enabled_joints:
            command = PwmCommand(
                calibration.joint_name,
                calibration.channel,
                calibration.pwm_neutral,
            )
            if force or self._last_pwm_by_channel.get(command.channel) != command.pwm:
                self._write_line(command.as_line("N"))
                self._last_pwm_by_channel[command.channel] = command.pwm

    def stop_output(self) -> None:
        self._write_line("S")

    def _write_line(self, line: str) -> None:
        if self._closed:
            return
        if self.dry_run:
            if line != "H":
                print(f"[arduino dry-run] {line}")
            return
        if self._serial is None:
            raise HardwareConfigError("Arduino bridge has not been connected.")

        self._serial.write(f"{line}\n".encode("ascii"))
        if self.config.serial.read_ack:
            response = self._serial.readline().decode("ascii", errors="replace").strip()
            if response and not response.startswith(("OK", "PONG")):
                print(f"[arduino] {response}")


def _mapping(value: object, label: str) -> Mapping[str, Any]:
    if not isinstance(value, dict):
        raise HardwareConfigError(f"Hardware config field '{label}' must be an object.")
    return value


def _validate_unique_channels(joints: tuple[JointPwmCalibration, ...]) -> None:
    enabled_channels: dict[int, str] = {}
    for joint in joints:
        if not joint.enabled:
            continue
        existing_joint = enabled_channels.get(joint.channel)
        if existing_joint is not None:
            raise HardwareConfigError(
                f"Enabled joints {existing_joint} and {joint.joint_name} both use "
                f"channel {joint.channel}.",
            )
        enabled_channels[joint.channel] = joint.joint_name
