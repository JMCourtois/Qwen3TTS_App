from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from qwen_local_tts.cli import app
from qwen_local_tts.config import ensure_default_config, load_config
from qwen_local_tts.paths import ProjectPaths
from qwen_local_tts.voice_store import VoiceStore

runner = CliRunner()


def test_init_command_creates_expected_files(tmp_path: Path) -> None:
    result = runner.invoke(app, ["--root", str(tmp_path), "init"])

    assert result.exit_code == 0
    assert (tmp_path / "config" / "config.toml").exists()
    assert (tmp_path / "outputs" / "audio").exists()
    assert "Initialization Summary" in result.stdout
    assert "Generated audio: outputs/audio" in result.stdout


def test_config_path_command(tmp_path: Path) -> None:
    project_paths = ProjectPaths.from_root(tmp_path)
    project_paths.init_structure()
    ensure_default_config(project_paths)

    result = runner.invoke(app, ["--root", str(tmp_path), "config", "path"])

    assert result.exit_code == 0
    assert "config/config.toml" in result.stdout


def test_voices_list_shows_existing_voice(tmp_path: Path) -> None:
    project_paths = ProjectPaths.from_root(tmp_path)
    project_paths.init_structure()
    ensure_default_config(project_paths)
    config = load_config(project_paths)
    store = VoiceStore(project_paths, config)
    audio = config.reference_audio_path(project_paths.root) / "narrator.wav"
    audio.write_bytes(b"placeholder")
    store.create_profile(
        name="Narrator",
        reference_audio_path=audio,
        transcript_text="Hello world.",
        transcript_source="manual",
        language="English",
        x_vector_only_mode=False,
    )

    result = runner.invoke(app, ["--root", str(tmp_path), "voices", "list"])

    assert result.exit_code == 0
    assert "Narrator" in result.stdout


def test_speak_requires_exactly_one_text_source(tmp_path: Path) -> None:
    result = runner.invoke(
        app,
        [
            "--root",
            str(tmp_path),
            "speak",
            "--voice",
            "demo",
            "--text",
            "hello",
            "--text-file",
            "inputs/text/example.txt",
        ],
    )

    assert result.exit_code == 1
    assert "Use either `--text` or `--text-file`." in result.stdout


def test_speak_help_mentions_mp3_default_output() -> None:
    result = runner.invoke(app, ["speak", "--help"])

    assert result.exit_code == 0
    assert "outputs/audio/<generated-name>.mp3" in result.stdout
    assert "`.wav` or `.mp3`" in result.stdout
