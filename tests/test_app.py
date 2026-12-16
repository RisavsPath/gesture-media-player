import numpy as np
import pytest

from app.gesture_worker import CATEGORIES, GestureWorker
from app.mediapipe.modules.voice import tools
from main import DEFAULT_MODEL


@pytest.mark.parametrize("shape", [(480, 640, 3), (120, 160, 3)])
def test_cnn_classifies_a_frame_of_any_size(shape):
    model, device = GestureWorker(DEFAULT_MODEL)._load_cnn()
    frame = np.random.default_rng(0).integers(0, 256, shape, dtype=np.uint8)
    gesture, confidence = GestureWorker._predict_cnn(model, device, frame)
    assert gesture in CATEGORIES
    assert 0 <= confidence <= 1


def test_voice_tools_only_start_safe_targets(monkeypatch):
    started = []
    monkeypatch.setattr(tools.sys, "platform", "win32")
    monkeypatch.setattr(tools.subprocess, "Popen", started.append)
    monkeypatch.setattr(tools.webbrowser, "open", started.append)
    tools.try_execute_tool_call("TOOL:open_app:C:\\bad.exe")
    tools.try_execute_tool_call("TOOL:open_url:file:///C:/bad.exe")
    assert started == []
    tools.try_execute_tool_call("TOOL:open_app:Notepad")
    tools.try_execute_tool_call("TOOL:open_url:https://example.com")
    assert started == [["notepad.exe"], "https://example.com"]
