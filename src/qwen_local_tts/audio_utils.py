"""Audio and text I/O helpers."""

from __future__ import annotations

import json
import shutil
import subprocess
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
