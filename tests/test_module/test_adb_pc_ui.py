"""ADB + pc_1080 移动端桌面界面适配：任务准入、分辨率与多指触控映射。"""
import os
import types
from unittest.mock import MagicMock

import pytest

from module.automation.adb_pc_input import AdbPCInput, CONTACT_BUTTON, CONTACT_JOYSTICK, CONTACT_TAP
from module.automation.adb_pc_phase import TouchPhase
from module.connection_values import adb_resolution, configured_mobile_desktop, configured_profile
from utils.tasks import task_is_supported


@pytest.fixture
def mobile_desktop(monkeypatch):
    monkeypatch.setenv("M7A_ADB_PC_UI", "1")
    return types.SimpleNamespace(control_backend="adb", ui_profile="pc_1080")


def test_gating_and_resolution(mobile_desktop, monkeypatch):
    from module.config import cfg
    monkeypatch.setattr(cfg, "control_backend", "adb", raising=False)
    monkeypatch.setattr(cfg, "ui_profile", "pc_1080", raising=False)
    assert configured_mobile_desktop(mobile_desktop)
    assert configured_profile(mobile_desktop) == "pc_1080"
    assert adb_resolution() == (1920, 1080)
    assert task_is_supported("currencywars", mobile_desktop)
    assert task_is_supported("divergent", mobile_desktop)


def test_touch720_unchanged(monkeypatch):
    monkeypatch.delenv("M7A_ADB_PC_UI", raising=False)
    cfg = types.SimpleNamespace(control_backend="adb", ui_profile="touch_720")
    assert not configured_mobile_desktop(cfg)
    assert configured_profile(cfg) == "touch_720"
    assert adb_resolution() == (1280, 720)
    assert not task_is_supported("currencywars", cfg)


def test_adb_pc_input_touch_and_keys():
    game = MagicMock()
    game.send_input.return_value = True
    game.to_touch.side_effect = lambda x, y: (x, y)
    game.capture_frame.return_value = False
    handler = AdbPCInput(game, MagicMock())

    assert handler.tap(100, 200)
    actions = [call.kwargs["action"] for call in game.send_input.call_args_list]
    assert actions == ["down", "up"]
    assert game.send_input.call_args_list[0].kwargs["pointer_id"] == CONTACT_TAP
    assert game.send_input.call_args_list[0].kwargs["x"] == 100.0

    handler.press_key("f", 0.1)
    assert any(call.kwargs.get("pointer_id") == CONTACT_BUTTON for call in game.send_input.call_args_list)

    handler.press_key_down("w")
    assert any(call.kwargs.get("pointer_id") == CONTACT_JOYSTICK for call in game.send_input.call_args_list)
    handler.press_key_up("w")
    assert game.send_input.call_args_list[-1].kwargs["action"] == "up"
