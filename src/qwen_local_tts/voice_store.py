"""Filesystem-backed voice profile storage."""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .config import AppConfig
from .errors import VoiceProfileError
from .paths import ProjectPaths, resolve_path, safe_slug, store_path


@dataclass(slots=True)
class VoiceProfile:
    name: str
    slug: str
    created_at: str
    updated_at: str
    reference_audio_path: Path
    transcript_path: Path | None
    transcript_source: str
    language: str
    x_vector_only_mode: bool
    prompt_cache: dict[str, Path] = field(default_factory=dict)

    def to_dict(self, root: Path) -> dict[str, object]:
        return {
            "name": self.name,
            "slug": self.slug,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "reference_audio_path": store_path(self.reference_audio_path, root),
            "transcript_path": store_path(self.transcript_path, root) if self.transcript_path else None,
            "transcript_source": self.transcript_source,
            "language": self.language,
            "x_vector_only_mode": self.x_vector_only_mode,
            "prompt_cache": {key: store_path(value, root) for key, value in self.prompt_cache.items()},
        }

    @classmethod
    def from_dict(cls, raw: dict[str, object], root: Path) -> "VoiceProfile":
        prompt_cache_raw = raw.get("prompt_cache", {})
        prompt_cache = {
            str(key): resolve_path(str(value), root)
            for key, value in dict(prompt_cache_raw).items()
        }
        transcript_path = raw.get("transcript_path")
        return cls(
            name=str(raw["name"]),
            slug=str(raw["slug"]),
            created_at=str(raw["created_at"]),
            updated_at=str(raw["updated_at"]),
            reference_audio_path=resolve_path(str(raw["reference_audio_path"]), root),
            transcript_path=resolve_path(str(transcript_path), root) if transcript_path else None,
            transcript_source=str(raw.get("transcript_source", "unknown")),
            language=str(raw.get("language", "Auto")),
            x_vector_only_mode=bool(raw.get("x_vector_only_mode", False)),
            prompt_cache=prompt_cache,
        )


class VoiceStore:
    def __init__(self, project_paths: ProjectPaths, config: AppConfig) -> None:
        self.project_paths = project_paths
        self.config = config
        self.voice_cache_dir = config.voice_cache_path(project_paths.root)
        self.reference_audio_dir = config.reference_audio_path(project_paths.root)

    def exists(self, name: str) -> bool:
        return self.profile_path(name).exists()

    def create_profile(
        self,
        *,
        name: str,
        reference_audio_path: Path,
        transcript_text: str | None,
        transcript_source: str,
        language: str,
        x_vector_only_mode: bool,
    ) -> VoiceProfile:
        slug = safe_slug(name)
        voice_dir = self.voice_dir(name)
        voice_dir.mkdir(parents=True, exist_ok=True)
        transcript_path: Path | None = None
        if transcript_text:
            transcript_path = voice_dir / "transcript.txt"
            transcript_path.write_text(transcript_text.strip() + "\n", encoding="utf-8")
        now = _utc_now()
        profile = VoiceProfile(
            name=name,
            slug=slug,
            created_at=now,
            updated_at=now,
            reference_audio_path=reference_audio_path,
            transcript_path=transcript_path,
            transcript_source=transcript_source,
            language=language,
            x_vector_only_mode=x_vector_only_mode,
        )
        self.save(profile)
        return profile

    def save(self, profile: VoiceProfile) -> None:
        profile.updated_at = _utc_now()
        profile_path = self.profile_path(profile.name)
        profile_path.parent.mkdir(parents=True, exist_ok=True)
        profile_path.write_text(
            json.dumps(profile.to_dict(self.project_paths.root), indent=2, ensure_ascii=True),
            encoding="utf-8",
        )

    def get(self, name: str) -> VoiceProfile:
        profile_path = self.profile_path(name)
        if not profile_path.exists():
            raise VoiceProfileError(f"Voice profile `{name}` does not exist.")
        try:
            raw = json.loads(profile_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise VoiceProfileError(f"Voice profile metadata is invalid: {profile_path}") from exc
        return VoiceProfile.from_dict(raw, self.project_paths.root)

    def list_profiles(self) -> list[VoiceProfile]:
        profiles: list[VoiceProfile] = []
        if not self.voice_cache_dir.exists():
            return profiles
        for profile_path in sorted(self.voice_cache_dir.glob("*/profile.json")):
            raw = json.loads(profile_path.read_text(encoding="utf-8"))
            profiles.append(VoiceProfile.from_dict(raw, self.project_paths.root))
        return profiles

    def remove(self, name: str, keep_audio: bool = False) -> VoiceProfile:
        profile = self.get(name)
        if not keep_audio and profile.reference_audio_path.exists():
            try:
                if self.reference_audio_dir in profile.reference_audio_path.parents:
                    profile.reference_audio_path.unlink(missing_ok=True)
            except OSError as exc:
                raise VoiceProfileError(f"Could not remove managed reference audio: {exc}") from exc
        shutil.rmtree(self.voice_dir(name), ignore_errors=False)
        return profile

    def voice_dir(self, name: str) -> Path:
        return self.voice_cache_dir / safe_slug(name)

    def profile_path(self, name: str) -> Path:
        return self.voice_dir(name) / "profile.json"

    def prompt_path(self, profile: VoiceProfile, model_spec: str) -> Path:
        return self.voice_dir(profile.name) / "prompts" / f"{safe_slug(model_spec)}.pt"

    def set_prompt_cache(self, profile: VoiceProfile, model_spec: str, prompt_path: Path) -> VoiceProfile:
        profile.prompt_cache[model_spec] = prompt_path
        self.save(profile)
        return profile

    def load_transcript_text(self, profile: VoiceProfile) -> str | None:
        if not profile.transcript_path:
            return None
        return profile.transcript_path.read_text(encoding="utf-8").strip()


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()
