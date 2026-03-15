from __future__ import annotations

import types
from pathlib import Path

from qwen_local_tts.config import DEFAULT_MODEL_ID, load_config
from qwen_local_tts.model_manager import ModelManager
from qwen_local_tts.paths import safe_slug


def test_resolve_model_source_prefers_cached_local_dir(project_paths, app_config) -> None:
    manager = ModelManager(project_paths, app_config)
    cached_dir = app_config.model_cache_path(project_paths.root) / safe_slug(DEFAULT_MODEL_ID)
    cached_dir.mkdir(parents=True, exist_ok=True)

    assert manager.resolve_model_source(DEFAULT_MODEL_ID) == str(cached_dir)


def test_set_default_persists_local_relative_path(project_paths, app_config) -> None:
    manager = ModelManager(project_paths, app_config)
    local_model_dir = app_config.model_cache_path(project_paths.root) / "local-model"
    local_model_dir.mkdir(parents=True, exist_ok=True)

    updated = manager.set_default(str(local_model_dir))
    reloaded = load_config(project_paths)

    assert updated.default_model == "cache/models/local-model"
    assert reloaded.default_model == "cache/models/local-model"


def test_pull_model_uses_huggingface_snapshot_download(monkeypatch, project_paths, app_config) -> None:
    calls = {}

    def fake_snapshot_download(*, repo_id: str, local_dir: str) -> None:
        calls["repo_id"] = repo_id
        calls["local_dir"] = local_dir
        Path(local_dir).mkdir(parents=True, exist_ok=True)

    fake_module = types.SimpleNamespace(snapshot_download=fake_snapshot_download)
    monkeypatch.setitem(__import__("sys").modules, "huggingface_hub", fake_module)

    manager = ModelManager(project_paths, app_config)
    target = manager.pull_model(DEFAULT_MODEL_ID)

    assert calls["repo_id"] == DEFAULT_MODEL_ID
    assert Path(calls["local_dir"]) == target
    assert target.exists()
