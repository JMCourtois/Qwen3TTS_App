from __future__ import annotations

from pathlib import Path

import pytest

from qwen_local_tts.audio_utils import resolve_output_audio_path
from qwen_local_tts.config import AppConfig, ensure_default_config, load_config, save_config
from qwen_local_tts.errors import ValidationError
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
    config.default_output_format = "wav"
    save_config(project_paths, config)

    reloaded = load_config(project_paths)
    assert reloaded.preferred_backend == "cpu"
    assert reloaded.audio_output_path(project_paths.root) == project_paths.root / "custom" / "audio"
    assert reloaded.default_output_format == "wav"


def test_resolve_path_and_display(project_root: Path) -> None:
    target = resolve_path("outputs/audio", project_root)
    assert target == project_root / "outputs" / "audio"
    assert display_path(target, project_root) == "outputs/audio"


def test_safe_slug() -> None:
    assert safe_slug("My Voice!!") == "My-Voice"
    assert safe_slug("  ") == "item"


def test_default_output_path_uses_mp3(project_root: Path) -> None:
    resolved = resolve_output_audio_path(
        None,
        default_directory=project_root / "outputs" / "audio",
        default_stem="demo",
        default_extension="mp3",
        root=project_root,
    )

    assert resolved == project_root / "outputs" / "audio" / "demo.mp3"


def test_output_path_without_extension_gets_default_format(project_root: Path) -> None:
    resolved = resolve_output_audio_path(
        Path("outputs/audio/custom-name"),
        default_directory=project_root / "outputs" / "audio",
        default_stem="ignored",
        default_extension="mp3",
        root=project_root,
    )

    assert resolved == project_root / "outputs" / "audio" / "custom-name.mp3"


def test_output_path_accepts_wav_override(project_root: Path) -> None:
    resolved = resolve_output_audio_path(
        Path("outputs/audio/custom.wav"),
        default_directory=project_root / "outputs" / "audio",
        default_stem="ignored",
        default_extension="mp3",
        root=project_root,
    )

    assert resolved == project_root / "outputs" / "audio" / "custom.wav"


def test_output_path_rejects_unsupported_extension(project_root: Path) -> None:
    with pytest.raises(ValidationError):
        resolve_output_audio_path(
            Path("outputs/audio/custom.txt"),
            default_directory=project_root / "outputs" / "audio",
            default_stem="ignored",
            default_extension="mp3",
            root=project_root,
        )
