"""Configuration models and TOML helpers."""

from __future__ import annotations

import tomllib
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .errors import ConfigError
from .paths import ProjectPaths, resolve_path

DEFAULT_MODEL_ID = "Qwen/Qwen3-TTS-12Hz-0.6B-Base"
ALTERNATE_MODEL_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-Base"


@dataclass(slots=True)
class ASRSettings:
    enabled: bool = False
    model_size: str = "small"
    device: str = "cpu"
    compute_type: str = "int8"


@dataclass(slots=True)
class LoggingSettings:
    level: str = "INFO"
    log_to_file: bool = True
    file_name: str = "qwen_local_tts.log"


@dataclass(slots=True)
class AppConfig:
    default_model: str = DEFAULT_MODEL_ID
    preferred_backend: str = "auto"
    preferred_dtype: str = "auto"
    default_output_format: str = "mp3"
    model_cache_dir: str = "cache/models"
    voice_cache_dir: str = "cache/voices"
    reference_audio_dir: str = "assets/reference_audio"
    text_input_dir: str = "inputs/text"
    batch_input_dir: str = "inputs/batch"
    audio_output_dir: str = "outputs/audio"
    metadata_output_dir: str = "outputs/metadata"
    logs_dir: str = "logs"
    asr: ASRSettings = field(default_factory=ASRSettings)
    logging: LoggingSettings = field(default_factory=LoggingSettings)

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "AppConfig":
        asr_raw = raw.get("asr", {})
        logging_raw = raw.get("logging", {})
        return cls(
            default_model=str(raw.get("default_model", DEFAULT_MODEL_ID)),
            preferred_backend=str(raw.get("preferred_backend", "auto")),
            preferred_dtype=str(raw.get("preferred_dtype", "auto")),
            default_output_format=str(raw.get("default_output_format", "mp3")).lower(),
            model_cache_dir=str(raw.get("model_cache_dir", "cache/models")),
            voice_cache_dir=str(raw.get("voice_cache_dir", "cache/voices")),
            reference_audio_dir=str(raw.get("reference_audio_dir", "assets/reference_audio")),
            text_input_dir=str(raw.get("text_input_dir", "inputs/text")),
            batch_input_dir=str(raw.get("batch_input_dir", "inputs/batch")),
            audio_output_dir=str(raw.get("audio_output_dir", "outputs/audio")),
            metadata_output_dir=str(raw.get("metadata_output_dir", "outputs/metadata")),
            logs_dir=str(raw.get("logs_dir", "logs")),
            asr=ASRSettings(
                enabled=bool(asr_raw.get("enabled", False)),
                model_size=str(asr_raw.get("model_size", "small")),
                device=str(asr_raw.get("device", "cpu")),
                compute_type=str(asr_raw.get("compute_type", "int8")),
            ),
            logging=LoggingSettings(
                level=str(logging_raw.get("level", "INFO")),
                log_to_file=bool(logging_raw.get("log_to_file", True)),
                file_name=str(logging_raw.get("file_name", "qwen_local_tts.log")),
            ),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def model_cache_path(self, root: Path) -> Path:
        return resolve_path(self.model_cache_dir, root)

    def voice_cache_path(self, root: Path) -> Path:
        return resolve_path(self.voice_cache_dir, root)

    def reference_audio_path(self, root: Path) -> Path:
        return resolve_path(self.reference_audio_dir, root)

    def text_input_path(self, root: Path) -> Path:
        return resolve_path(self.text_input_dir, root)

    def batch_input_path(self, root: Path) -> Path:
        return resolve_path(self.batch_input_dir, root)

    def audio_output_path(self, root: Path) -> Path:
        return resolve_path(self.audio_output_dir, root)

    def metadata_output_path(self, root: Path) -> Path:
        return resolve_path(self.metadata_output_dir, root)

    def logs_path(self, root: Path) -> Path:
        return resolve_path(self.logs_dir, root)

    def managed_directories(self, root: Path) -> list[Path]:
        return [
            self.model_cache_path(root),
            self.voice_cache_path(root),
            self.reference_audio_path(root),
            self.text_input_path(root),
            self.batch_input_path(root),
            self.audio_output_path(root),
            self.metadata_output_path(root),
            self.logs_path(root),
        ]


def load_config(project_paths: ProjectPaths) -> AppConfig:
    if not project_paths.config_file.exists():
        return AppConfig()
    try:
        data = tomllib.loads(project_paths.config_file.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"Could not parse {project_paths.config_file}: {exc}") from exc
    return AppConfig.from_dict(data)


def ensure_default_config(project_paths: ProjectPaths, force: bool = False) -> tuple[AppConfig, bool]:
    config = AppConfig()
    if project_paths.config_file.exists() and not force:
        return load_config(project_paths), False
    project_paths.config_dir.mkdir(parents=True, exist_ok=True)
    project_paths.config_file.write_text(render_toml(config), encoding="utf-8")
    return config, True


def save_config(project_paths: ProjectPaths, config: AppConfig) -> None:
    try:
        project_paths.config_dir.mkdir(parents=True, exist_ok=True)
        project_paths.config_file.write_text(render_toml(config), encoding="utf-8")
    except OSError as exc:
        raise ConfigError(f"Could not write configuration to {project_paths.config_file}: {exc}") from exc


def render_toml(config: AppConfig) -> str:
    data = config.to_dict()
    lines = [
        '# qwen-local-tts configuration',
        '# Paths may be relative to the project root or absolute.',
        "",
        f'default_model = "{_escape(data["default_model"])}"',
        f'preferred_backend = "{_escape(data["preferred_backend"])}"',
        f'preferred_dtype = "{_escape(data["preferred_dtype"])}"',
        f'default_output_format = "{_escape(data["default_output_format"])}"',
        f'model_cache_dir = "{_escape(data["model_cache_dir"])}"',
        f'voice_cache_dir = "{_escape(data["voice_cache_dir"])}"',
        f'reference_audio_dir = "{_escape(data["reference_audio_dir"])}"',
        f'text_input_dir = "{_escape(data["text_input_dir"])}"',
        f'batch_input_dir = "{_escape(data["batch_input_dir"])}"',
        f'audio_output_dir = "{_escape(data["audio_output_dir"])}"',
        f'metadata_output_dir = "{_escape(data["metadata_output_dir"])}"',
        f'logs_dir = "{_escape(data["logs_dir"])}"',
        "",
        "[asr]",
        f'enabled = {_bool_literal(data["asr"]["enabled"])}',
        f'model_size = "{_escape(data["asr"]["model_size"])}"',
        f'device = "{_escape(data["asr"]["device"])}"',
        f'compute_type = "{_escape(data["asr"]["compute_type"])}"',
        "",
        "[logging]",
        f'level = "{_escape(data["logging"]["level"])}"',
        f'log_to_file = {_bool_literal(data["logging"]["log_to_file"])}',
        f'file_name = "{_escape(data["logging"]["file_name"])}"',
        "",
    ]
    return "\n".join(lines)


def _escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _bool_literal(value: bool) -> str:
    return "true" if value else "false"
