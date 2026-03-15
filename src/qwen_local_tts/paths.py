"""Project path helpers."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable

APP_ROOT_ENV_VAR = "QWEN_LOCAL_TTS_ROOT"


def resolve_project_root(start: Path | None = None) -> Path:
    """Resolve the project root from the current directory or an override."""
    import os

    env_override = os.environ.get(APP_ROOT_ENV_VAR)
    if env_override:
        return Path(env_override).expanduser().resolve()

    current = (start or Path.cwd()).expanduser().resolve()
    for candidate in [current, *current.parents]:
        if (candidate / "pyproject.toml").exists() and (candidate / "src" / "qwen_local_tts").exists():
            return candidate
        if (candidate / "config" / "config.toml").exists() and (candidate / "cache").exists():
            return candidate
    return current


def resolve_path(value: str | Path, root: Path) -> Path:
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = root / path
    return path.resolve()


def display_path(path: Path, root: Path) -> str:
    try:
        return str(path.resolve().relative_to(root.resolve()))
    except ValueError:
        return str(path.resolve())


def store_path(path: Path, root: Path) -> str:
    try:
        return str(path.resolve().relative_to(root.resolve()))
    except ValueError:
        return str(path.resolve())


def ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def safe_slug(value: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", value.strip())
    slug = re.sub(r"-{2,}", "-", slug).strip("-._")
    return slug or "item"


def timestamp_slug(now: datetime | None = None) -> str:
    current = now or datetime.now()
    return current.strftime("%Y%m%d-%H%M%S")


def suggested_output_stem(voice_name: str, prefix: str = "speech") -> str:
    return f"{safe_slug(voice_name)}-{prefix}-{timestamp_slug()}"


@dataclass(frozen=True)
class ProjectPaths:
    root: Path
    config_dir: Path
    config_file: Path
    config_example_file: Path
    assets_reference_audio: Path
    inputs_text: Path
    inputs_batch: Path
    outputs_audio: Path
    outputs_metadata: Path
    cache_models: Path
    cache_voices: Path
    logs: Path
    docs: Path
    tests: Path

    @classmethod
    def from_root(cls, root: Path) -> "ProjectPaths":
        return cls(
            root=root.resolve(),
            config_dir=root / "config",
            config_file=root / "config" / "config.toml",
            config_example_file=root / "config" / "config.example.toml",
            assets_reference_audio=root / "assets" / "reference_audio",
            inputs_text=root / "inputs" / "text",
            inputs_batch=root / "inputs" / "batch",
            outputs_audio=root / "outputs" / "audio",
            outputs_metadata=root / "outputs" / "metadata",
            cache_models=root / "cache" / "models",
            cache_voices=root / "cache" / "voices",
            logs=root / "logs",
            docs=root / "docs",
            tests=root / "tests",
        )

    def default_layout_directories(self) -> list[Path]:
        return [
            self.config_dir,
            self.assets_reference_audio,
            self.inputs_text,
            self.inputs_batch,
            self.outputs_audio,
            self.outputs_metadata,
            self.cache_models,
            self.cache_voices,
            self.logs,
            self.docs,
            self.tests,
        ]

    def init_structure(self) -> list[Path]:
        created: list[Path] = []
        for directory in self.default_layout_directories():
            if not directory.exists():
                directory.mkdir(parents=True, exist_ok=True)
                created.append(directory)
        return created


def create_gitkeep_files(paths: Iterable[Path]) -> list[Path]:
    created: list[Path] = []
    for directory in paths:
        directory.mkdir(parents=True, exist_ok=True)
        marker = directory / ".gitkeep"
        if not marker.exists():
            marker.write_text("", encoding="utf-8")
            created.append(marker)
    return created
