from __future__ import annotations

import json
from pathlib import Path

import pytest

from athena.hardware.arduino_pwm import (
    HardwareConfig,
    HardwareConfigError,
    JointPwmCalibration,
    OutputSettings,
)

ROOT = Path(__file__).resolve().parents[1]


def test_default_hardware_config_is_safe_by_default() -> None:
    config = HardwareConfig.from_file(ROOT / "config" / "robot_hardware.json")

    assert len(config.joints) == 12
    assert config.output.send_neutral_on_exit is True
    enabled_channels = [joint.channel for joint in config.enabled_joints]
    assert len(enabled_channels) == len(set(enabled_channels))
    assert all(0 <= joint.channel <= 15 for joint in config.joints)


def test_pwm_calibration_clamps_and_interpolates() -> None:
    output = OutputSettings(pwm_min_limit=100, pwm_max_limit=600)
    calibration = JointPwmCalibration(
        joint_name="left/L_Shoulder",
        channel=0,
        enabled=True,
        input_min_rad=-1.0,
        input_center_rad=0.0,
        input_max_rad=1.0,
        pwm_min=200,
        pwm_neutral=350,
        pwm_max=500,
    )
    calibration.validate(output)

    assert calibration.pwm_for_position(-2.0) == 200
    assert calibration.pwm_for_position(0.0) == 350
    assert calibration.pwm_for_position(0.5) == 425
    assert calibration.pwm_for_position(2.0) == 500


def test_duplicate_enabled_channels_are_rejected(tmp_path: Path) -> None:
    source = json.loads((ROOT / "config" / "robot_hardware.json").read_text(encoding="utf-8"))
    source["joints"][0]["enabled"] = True
    source["joints"][1]["enabled"] = True
    source["joints"][1]["channel"] = source["joints"][0]["channel"]
    config_path = tmp_path / "robot_hardware.json"
    config_path.write_text(json.dumps(source), encoding="utf-8")

    with pytest.raises(HardwareConfigError, match="both use channel"):
        HardwareConfig.from_file(config_path)


def test_output_settings_validate_rate_and_limits() -> None:
    with pytest.raises(HardwareConfigError, match="greater than zero"):
        OutputSettings.from_dict({"default_rate_hz": 0})
    with pytest.raises(HardwareConfigError, match="less than"):
        OutputSettings.from_dict({"pwm_min_limit": 600, "pwm_max_limit": 100})
