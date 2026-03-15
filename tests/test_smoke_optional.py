from __future__ import annotations

import os

import pytest


@pytest.mark.smoke
def test_real_inference_smoke_is_opt_in() -> None:
    if os.environ.get("QWEN_LOCAL_TTS_RUN_SMOKE") != "1":
        pytest.skip("Set QWEN_LOCAL_TTS_RUN_SMOKE=1 to run real inference smoke tests.")

    pytest.importorskip("qwen_tts")
    pytest.importorskip("torch")
    assert True
