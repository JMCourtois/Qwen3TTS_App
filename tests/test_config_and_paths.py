from __future__ import annotations

from pathlib import Path

from qwen_local_tts.config import AppConfig, ensure_default_config, load_config, save_config
from qwen_local_tts.paths import ProjectPaths, display_path, resolve_path, safe_slug


def test_init_structure_and_default_config(project_root: Path) -> None:
    paths = ProjectPaths.from_root(project_root)
    created = paths.init_structure()

    assert paths.config_dir in created
    assert paths.outputs_audio.exists()

    config, created_config = ensure_default_config(paths)
    assert created_config is True
    assert paths.config_file.exists()

    loaded = load_config(paths)
    assert loaded.default_model == config.default_model


def test_save_and_reload_config(project_paths: ProjectPaths) -> None:
    config = load_config(project_paths)
    config.preferred_backend = "cpu"
    config.audio_output_dir = "custom/audio"
    save_config(project_paths, config)

    reloaded = load_config(project_paths)
    assert reloaded.preferred_backend == "cpu"
    assert reloaded.audio_output_path(project_paths.root) == project_paths.root / "custom" / "audio"


def test_resolve_path_and_display(project_root: Path) -> None:
    target = resolve_path("outputs/audio", project_root)
    assert target == project_root / "outputs" / "audio"
    assert display_path(target, project_root) == "outputs/audio"


def test_safe_slug() -> None:
    assert safe_slug("My Voice!!") == "My-Voice"
    assert safe_slug("  ") == "item"
