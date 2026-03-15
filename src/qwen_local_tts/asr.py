"""Optional local ASR integration."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .config import ASRSettings
from .errors import ASRError, DependencyError


@dataclass(slots=True)
class ASRResult:
    text: str
    detected_language: str | None
    model_size: str


def asr_available() -> bool:
    try:
        import faster_whisper  # noqa: F401
    except ImportError:
        return False
    return True


def transcribe_audio(audio_path: Path, settings: ASRSettings) -> ASRResult:
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise DependencyError(
            "Optional ASR dependency is missing. Install it with `pip install -e '.[asr]'`."
        ) from exc

    try:
        model = WhisperModel(
            settings.model_size,
            device=settings.device,
            compute_type=settings.compute_type,
        )
        segments, info = model.transcribe(str(audio_path))
        text = " ".join(segment.text.strip() for segment in segments).strip()
    except Exception as exc:
        raise ASRError(f"Local ASR failed for {audio_path}: {exc}") from exc

    if not text:
        raise ASRError("ASR ran successfully but did not return any transcript text.")

    detected_language = getattr(info, "language", None)
    return ASRResult(
        text=text,
        detected_language=detected_language,
        model_size=settings.model_size,
    )
