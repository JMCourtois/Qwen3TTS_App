"""Qwen3-TTS synthesis integration."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

from .audio_utils import resolve_output_audio_path, write_json, write_output_audio
from .config import AppConfig
from .errors import DependencyError, ModelError, SynthesisError, VoiceProfileError
from .model_manager import ModelManager
from .paths import ProjectPaths, ensure_parent, resolve_path, safe_slug, suggested_output_stem, timestamp_slug
from .runtime import RuntimeInfo, detect_runtime
from .voice_store import VoiceProfile, VoiceStore


@dataclass(slots=True)
class SynthesisResult:
    audio_path: Path
    metadata_path: Path
    model_source: str
    backend: str
    sample_rate: int
    run_id: str


@dataclass(slots=True)
class BatchInputRow:
    row_number: int
    text: str
    filename: str | None = None
    language: str | None = None


@dataclass(slots=True)
class LoadedModel:
    model: Any
    runtime: RuntimeInfo
    model_source: str


class Synthesizer:
    def __init__(self, project_paths: ProjectPaths, config: AppConfig) -> None:
        self.project_paths = project_paths
        self.config = config
        self.voice_store = VoiceStore(project_paths, config)
        self.model_manager = ModelManager(project_paths, config)
        self._model_cache: dict[tuple[str, str], LoadedModel] = {}

    def warm_voice_prompt(
        self,
        voice_name: str,
        *,
        model_spec: str | None = None,
        force_rebuild: bool = False,
    ) -> Path:
        profile = self.voice_store.get(voice_name)
        _, prompt_path = self._get_or_create_prompt(profile, model_spec=model_spec, force_rebuild=force_rebuild)
        return prompt_path

    def synthesize_to_file(
        self,
        *,
        voice_name: str,
        text: str,
        output_path: Path | None = None,
        text_source: str | None = None,
        model_spec: str | None = None,
        language: str | None = None,
        force_prompt_rebuild: bool = False,
    ) -> SynthesisResult:
        profile = self.voice_store.get(voice_name)
        loaded_model, prompt_path = self._get_or_create_prompt(
            profile,
            model_spec=model_spec,
            force_rebuild=force_prompt_rebuild,
        )
        final_output = resolve_output_audio_path(
            output_path,
            default_directory=self.config.audio_output_path(self.project_paths.root),
            default_stem=suggested_output_stem(voice_name),
            default_extension=self.config.default_output_format,
            root=self.project_paths.root,
        )
        ensure_parent(final_output)

        language_value = normalize_language(language or profile.language)
        try:
            wavs, sample_rate = loaded_model.model.generate_voice_clone(
                text=text,
                language=language_value,
                voice_clone_prompt=self._load_prompt_file(prompt_path),
            )
        except Exception as exc:
            raise SynthesisError(f"Speech generation failed for voice `{voice_name}`: {exc}") from exc

        audio_items = _normalize_audio_outputs(wavs)
        if not audio_items:
            raise SynthesisError("The model returned no audio data.")

        write_output_audio(final_output, _to_numpy_like(audio_items[0]), sample_rate)
        run_id = timestamp_slug()
        metadata_path = self._metadata_path(final_output, run_id)
        write_json(
            metadata_path,
            {
                "timestamp": run_id,
                "run_id": run_id,
                "voice_name": profile.name,
                "model_used": loaded_model.model_source,
                "backend_used": loaded_model.runtime.backend,
                "input_text": text,
                "input_text_source": text_source,
                "output_audio_path": str(final_output),
                "metadata_path": str(metadata_path),
                "transcript_source": profile.transcript_source,
                "reference_audio_path": str(profile.reference_audio_path),
                "prompt_cache_path": str(prompt_path),
                "language": language_value,
                "sample_rate": sample_rate,
            },
        )
        return SynthesisResult(
            audio_path=final_output,
            metadata_path=metadata_path,
            model_source=loaded_model.model_source,
            backend=loaded_model.runtime.backend,
            sample_rate=sample_rate,
            run_id=run_id,
        )

    def synthesize_batch(
        self,
        *,
        voice_name: str,
        rows: Sequence[BatchInputRow],
        output_dir: Path,
        model_spec: str | None = None,
        default_language: str | None = None,
        force_prompt_rebuild: bool = False,
        batch_source: str | None = None,
    ) -> list[SynthesisResult]:
        if not rows:
            return []

        profile = self.voice_store.get(voice_name)
        loaded_model, prompt_path = self._get_or_create_prompt(
            profile,
            model_spec=model_spec,
            force_rebuild=force_prompt_rebuild,
        )
        output_dir = resolve_path(output_dir, self.project_paths.root)
        output_dir.mkdir(parents=True, exist_ok=True)
        prompt = self._load_prompt_file(prompt_path)
        texts = [row.text for row in rows]
        languages = [normalize_language(row.language or default_language or profile.language) for row in rows]

        try:
            wavs, sample_rate = loaded_model.model.generate_voice_clone(
                text=texts,
                language=languages,
                voice_clone_prompt=prompt,
            )
        except Exception as exc:
            raise SynthesisError(f"Batch speech generation failed for voice `{voice_name}`: {exc}") from exc

        audio_items = _normalize_audio_outputs(wavs)
        if len(audio_items) != len(rows):
            raise SynthesisError(
                f"Expected {len(rows)} generated items from batch inference, but received {len(audio_items)}."
            )

        results: list[SynthesisResult] = []
        for row, audio_data, language_value in zip(rows, audio_items, languages, strict=False):
            stem = row.filename or f"{row.row_number:03d}-{safe_slug(profile.name)}"
            output_path = resolve_output_audio_path(
                output_dir / stem,
                default_directory=output_dir,
                default_stem=safe_slug(stem),
                default_extension=self.config.default_output_format,
                root=self.project_paths.root,
            )
            write_output_audio(output_path, _to_numpy_like(audio_data), sample_rate)
            run_id = f"{timestamp_slug()}-{row.row_number:03d}"
            metadata_path = self._metadata_path(output_path, run_id)
            write_json(
                metadata_path,
                {
                    "timestamp": run_id,
                    "run_id": run_id,
                    "voice_name": profile.name,
                    "model_used": loaded_model.model_source,
                    "backend_used": loaded_model.runtime.backend,
                    "input_text": row.text,
                    "input_text_source": batch_source,
                    "batch_row_number": row.row_number,
                    "output_audio_path": str(output_path),
                    "metadata_path": str(metadata_path),
                    "transcript_source": profile.transcript_source,
                    "reference_audio_path": str(profile.reference_audio_path),
                    "prompt_cache_path": str(prompt_path),
                    "language": language_value,
                    "sample_rate": sample_rate,
                },
            )
            results.append(
                SynthesisResult(
                    audio_path=output_path,
                    metadata_path=metadata_path,
                    model_source=loaded_model.model_source,
                    backend=loaded_model.runtime.backend,
                    sample_rate=sample_rate,
                    run_id=run_id,
                )
            )
        return results

    def load_batch_csv(self, csv_path: Path) -> list[BatchInputRow]:
        resolved = resolve_path(csv_path, self.project_paths.root)
        if not resolved.exists():
            raise SynthesisError(f"Batch CSV does not exist: {resolved}")
        rows: list[BatchInputRow] = []
        with resolved.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames or "text" not in reader.fieldnames:
                raise SynthesisError("Batch CSV must contain a `text` column.")
            for index, raw in enumerate(reader, start=1):
                text = (raw.get("text") or "").strip()
                if not text:
                    raise SynthesisError(f"Batch CSV row {index} is missing text.")
                rows.append(
                    BatchInputRow(
                        row_number=index,
                        text=text,
                        filename=(raw.get("filename") or "").strip() or None,
                        language=(raw.get("language") or "").strip() or None,
                    )
                )
        return rows

    def _get_or_create_prompt(
        self,
        profile: VoiceProfile,
        *,
        model_spec: str | None,
        force_rebuild: bool,
    ) -> tuple[LoadedModel, Path]:
        loaded_model = self._load_model(model_spec)
        prompt_path = self.voice_store.prompt_path(profile, loaded_model.model_source)
        if prompt_path.exists() and not force_rebuild:
            try:
                _ = self._load_prompt_file(prompt_path)
                return loaded_model, prompt_path
            except Exception:
                prompt_path.unlink(missing_ok=True)

        transcript_text = self.voice_store.load_transcript_text(profile)
        if not transcript_text and not profile.x_vector_only_mode:
            raise VoiceProfileError(
                f"Voice `{profile.name}` does not have a transcript. Re-add it with `--transcript`, "
                "`--transcript-file`, `--auto-transcribe`, or allow degraded mode."
            )

        try:
            prompt_items = loaded_model.model.create_voice_clone_prompt(
                ref_audio=str(profile.reference_audio_path),
                ref_text=transcript_text or "",
                x_vector_only_mode=profile.x_vector_only_mode,
            )
        except Exception as exc:
            raise SynthesisError(f"Could not build reusable clone prompt for `{profile.name}`: {exc}") from exc

        ensure_parent(prompt_path)
        try:
            import torch

            torch.save(prompt_items, prompt_path)
        except Exception as exc:
            raise SynthesisError(f"Could not cache clone prompt at {prompt_path}: {exc}") from exc

        self.voice_store.set_prompt_cache(profile, loaded_model.model_source, prompt_path)
        return loaded_model, prompt_path

    def _load_model(self, model_spec: str | None) -> LoadedModel:
        model_source = self.model_manager.resolve_model_source(model_spec)
        runtime = detect_runtime(self.config.preferred_backend, self.config.preferred_dtype)
        cache_key = (model_source, runtime.backend)
        if cache_key in self._model_cache:
            return self._model_cache[cache_key]

        try:
            loaded = self._load_model_for_runtime(model_source, runtime)
        except Exception as exc:
            if runtime.backend == "mps":
                cpu_runtime = detect_runtime("cpu", self.config.preferred_dtype)
                loaded = self._load_model_for_runtime(model_source, cpu_runtime)
            else:
                raise exc

        self._model_cache[(loaded.model_source, loaded.runtime.backend)] = loaded
        return loaded

    def _load_model_for_runtime(self, model_source: str, runtime: RuntimeInfo) -> LoadedModel:
        try:
            from qwen_tts import Qwen3TTSModel
        except ImportError as exc:
            raise DependencyError(
                "The `qwen-tts` package is not installed. Install dependencies with `pip install -e .`."
            ) from exc

        try:
            model = self._construct_model(Qwen3TTSModel, model_source, runtime)
        except Exception as exc:
            raise ModelError(
                f"Could not load Qwen3-TTS model `{model_source}` on backend `{runtime.backend}`: {exc}"
            ) from exc

        return LoadedModel(model=model, runtime=runtime, model_source=model_source)

    def _construct_model(self, model_class: Any, model_source: str, runtime: RuntimeInfo) -> Any:
        attempts = []
        if runtime.torch_dtype is not None:
            attempts.extend(
                [
                    {"dtype": runtime.torch_dtype},
                    {"torch_dtype": runtime.torch_dtype},
                ]
            )
        attempts.append({})

        last_error: Exception | None = None
        for kwargs in attempts:
            try:
                model = model_class.from_pretrained(model_source, **kwargs)
                self._move_model(model, runtime)
                return model
            except Exception as exc:
                last_error = exc
        if last_error is not None:
            raise last_error
        raise ModelError(f"Could not initialize model `{model_source}`.")

    def _move_model(self, model: Any, runtime: RuntimeInfo) -> None:
        if runtime.backend == "cpu":
            return
        move_targets = [model, getattr(model, "model", None)]
        for target in move_targets:
            if target is None or not hasattr(target, "to"):
                continue
            try:
                if runtime.torch_dtype is not None:
                    target.to(device=runtime.device, dtype=runtime.torch_dtype)
                else:
                    target.to(runtime.device)
                return
            except Exception:
                continue
        raise ModelError("Loaded model could not be moved onto the requested MPS backend.")

    def _load_prompt_file(self, prompt_path: Path) -> Any:
        try:
            import torch
        except ImportError as exc:
            raise DependencyError("PyTorch is required to read cached prompt files.") from exc

        try:
            return torch.load(prompt_path, map_location="cpu", weights_only=False)
        except TypeError:
            return torch.load(prompt_path, map_location="cpu")
        except Exception as exc:
            raise SynthesisError(f"Could not load cached prompt file {prompt_path}: {exc}") from exc

    def _metadata_path(self, audio_path: Path, run_id: str) -> Path:
        metadata_dir = self.config.metadata_output_path(self.project_paths.root)
        metadata_dir.mkdir(parents=True, exist_ok=True)
        return metadata_dir / f"{audio_path.stem}-{safe_slug(run_id)}.json"


def normalize_language(value: str | None) -> str:
    if not value:
        return "Auto"
    if value.lower() == "auto":
        return "Auto"
    return value[0].upper() + value[1:]


def _normalize_audio_outputs(wavs: Any) -> list[Any]:
    if isinstance(wavs, (list, tuple)):
        return list(wavs)
    ndim = getattr(wavs, "ndim", None)
    if isinstance(ndim, int) and ndim > 1:
        return [wavs[index] for index in range(len(wavs))]
    return [wavs]


def _to_numpy_like(audio_data: Any) -> Any:
    if hasattr(audio_data, "detach"):
        return audio_data.detach().cpu().numpy()
    if hasattr(audio_data, "cpu") and hasattr(audio_data, "numpy"):
        return audio_data.cpu().numpy()
    return audio_data
