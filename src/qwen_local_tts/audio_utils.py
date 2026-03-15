"""Audio and text I/O helpers."""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import soundfile as sf

from .errors import ValidationError
from .paths import ensure_parent, resolve_path

SUPPORTED_AUDIO_EXTENSIONS = {
    ".wav",
    ".flac",
    ".ogg",
    ".mp3",
    ".m4a",
    ".aac",
    ".aiff",
    ".aif",
    ".caf",
}

SUPPORTED_OUTPUT_AUDIO_EXTENSIONS = {
    ".mp3",
    ".wav",
}


def validate_audio_path(audio_path: Path, root: Path) -> Path:
    path = resolve_path(audio_path, root)
    if not path.exists():
        raise ValidationError(f"Reference audio file does not exist: {path}")
    if path.suffix.lower() not in SUPPORTED_AUDIO_EXTENSIONS:
        raise ValidationError(
            f"Unsupported audio format `{path.suffix}`. Supported formats: {', '.join(sorted(SUPPORTED_AUDIO_EXTENSIONS))}."
        )
    return path


def prepare_reference_audio(source: Path, destination_wav: Path, root: Path) -> Path:
    source_path = validate_audio_path(source, root)
    ensure_parent(destination_wav)
    try:
        data, sample_rate = sf.read(str(source_path), dtype="float32")
        sf.write(str(destination_wav), data, sample_rate, subtype="PCM_16")
        return destination_wav
    except Exception:
        if shutil.which("ffmpeg"):
            _convert_with_ffmpeg(source_path, destination_wav)
            return destination_wav
        raise ValidationError(
            "Could not read the reference audio with `soundfile`, and `ffmpeg` is not available for fallback conversion."
        )


def read_text_file(path: Path, root: Path) -> str:
    file_path = resolve_path(path, root)
    if not file_path.exists():
        raise ValidationError(f"Text file does not exist: {file_path}")
    return file_path.read_text(encoding="utf-8").strip()


def write_json(path: Path, payload: dict[str, Any]) -> None:
    ensure_parent(path)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=True), encoding="utf-8")


def resolve_output_audio_path(
    output_path: Path | None,
    *,
    default_directory: Path,
    default_stem: str,
    default_extension: str,
    root: Path,
) -> Path:
    extension = _normalized_output_extension(default_extension)
    if output_path is None:
        return (default_directory / f"{default_stem}{extension}").resolve()

    resolved = resolve_path(output_path, root)
    if not resolved.suffix:
        resolved = resolved.with_suffix(extension)
    if resolved.suffix.lower() not in SUPPORTED_OUTPUT_AUDIO_EXTENSIONS:
        raise ValidationError(
            f"Unsupported output format `{resolved.suffix}`. Supported output formats: "
            f"{', '.join(sorted(SUPPORTED_OUTPUT_AUDIO_EXTENSIONS))}."
        )
    return resolved


def write_output_audio(path: Path, audio_data: Any, sample_rate: int) -> None:
    ensure_parent(path)
    suffix = path.suffix.lower()
    if suffix == ".wav":
        sf.write(str(path), audio_data, sample_rate, subtype="PCM_16")
        return
    if suffix == ".mp3":
        _write_mp3_file(path, audio_data, sample_rate)
        return
    raise ValidationError(
        f"Unsupported output format `{path.suffix}`. Supported output formats: "
        f"{', '.join(sorted(SUPPORTED_OUTPUT_AUDIO_EXTENSIONS))}."
    )


def _convert_with_ffmpeg(source_path: Path, destination_wav: Path) -> None:
    command = [
        "ffmpeg",
        "-y",
        "-i",
        str(source_path),
        "-acodec",
        "pcm_s16le",
        str(destination_wav),
    ]
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise ValidationError(
            f"ffmpeg failed while converting {source_path} to WAV: {result.stderr.strip() or result.stdout.strip()}"
        )


def _write_mp3_file(path: Path, audio_data: Any, sample_rate: int) -> None:
    ffmpeg_path = shutil.which("ffmpeg")
    if not ffmpeg_path:
        raise ValidationError(
            "MP3 output requires `ffmpeg`, but it was not found on PATH. Install ffmpeg or write to a `.wav` path instead."
        )

    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False, dir=path.parent) as handle:
            temp_path = Path(handle.name)
        sf.write(str(temp_path), audio_data, sample_rate, subtype="PCM_16")
        command = [
            ffmpeg_path,
            "-y",
            "-loglevel",
            "error",
            "-i",
            str(temp_path),
            "-q:a",
            "2",
            str(path),
        ]
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        if result.returncode != 0:
            raise ValidationError(
                f"ffmpeg failed while encoding MP3 to {path}: {result.stderr.strip() or result.stdout.strip()}"
            )
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def _normalized_output_extension(value: str) -> str:
    extension = value.strip().lower()
    if not extension.startswith("."):
        extension = f".{extension}"
    if extension not in SUPPORTED_OUTPUT_AUDIO_EXTENSIONS:
        raise ValidationError(
            f"Unsupported default output format `{value}`. Supported output formats: "
            f"{', '.join(sorted(SUPPORTED_OUTPUT_AUDIO_EXTENSIONS))}."
        )
    return extension
