"""Model catalog and model path management."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .config import ALTERNATE_MODEL_ID, DEFAULT_MODEL_ID, AppConfig, load_config, save_config
from .errors import DependencyError, ModelError
from .paths import ProjectPaths, resolve_path, safe_slug, store_path


@dataclass(frozen=True, slots=True)
class ModelOption:
    model_id: str
    label: str
    notes: str
    default: bool = False


RECOMMENDED_MODELS = [
    ModelOption(
        model_id=DEFAULT_MODEL_ID,
        label="Qwen3-TTS 12Hz 0.6B Base",
        notes="Best default for local Apple Silicon workflows. Lower RAM pressure and faster iteration.",
        default=True,
    ),
    ModelOption(
        model_id=ALTERNATE_MODEL_ID,
        label="Qwen3-TTS 12Hz 1.7B Base",
        notes="Higher quality ceiling, but heavier and slower. Better when you can afford the extra memory and time.",
        default=False,
    ),
]


class ModelManager:
    def __init__(self, project_paths: ProjectPaths, config: AppConfig) -> None:
        self.project_paths = project_paths
        self.config = config

    def recommended_models(self) -> list[ModelOption]:
        return RECOMMENDED_MODELS

    def current_model_spec(self) -> str:
        return self.config.default_model

    def resolve_model_source(self, model_spec: str | None = None) -> str:
        spec = model_spec or self.config.default_model
        local_path = resolve_path(spec, self.project_paths.root)
        if local_path.exists():
            return str(local_path)
        cached = self.default_download_dir(spec)
        if cached.exists():
            return str(cached)
        return spec

    def default_download_dir(self, model_spec: str) -> Path:
        spec_path = Path(model_spec).expanduser()
        if spec_path.is_absolute():
            return spec_path
        return self.config.model_cache_path(self.project_paths.root) / safe_slug(model_spec)

    def pull_model(self, model_spec: str, destination: Path | None = None) -> Path:
        candidate = resolve_path(model_spec, self.project_paths.root)
        if candidate.exists():
            return candidate

        target_dir = (destination or self.default_download_dir(model_spec)).resolve()
        target_dir.mkdir(parents=True, exist_ok=True)

        try:
            from huggingface_hub import snapshot_download
        except ImportError as exc:
            raise DependencyError(
                "huggingface-hub is required for `models pull`. Install dependencies with `pip install -e .`."
            ) from exc

        try:
            snapshot_download(repo_id=model_spec, local_dir=str(target_dir))
        except Exception as exc:
            raise ModelError(f"Could not download model `{model_spec}` into {target_dir}: {exc}") from exc

        return target_dir

    def set_default(self, model_spec: str) -> AppConfig:
        config = load_config(self.project_paths)
        stored_spec = self._storable_model_spec(model_spec)
        config.default_model = stored_spec
        save_config(self.project_paths, config)
        self.config = config
        return config

    def _storable_model_spec(self, model_spec: str) -> str:
        local_path = resolve_path(model_spec, self.project_paths.root)
        if local_path.exists():
            return store_path(local_path, self.project_paths.root)
        return model_spec
