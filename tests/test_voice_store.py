from __future__ import annotations

from pathlib import Path

from qwen_local_tts.config import DEFAULT_MODEL_ID
from qwen_local_tts.voice_store import VoiceStore


def test_voice_store_lifecycle(project_paths, app_config) -> None:
    store = VoiceStore(project_paths, app_config)
    reference_audio = app_config.reference_audio_path(project_paths.root) / "alice.wav"
    reference_audio.write_bytes(b"placeholder")

    profile = store.create_profile(
        name="Alice",
        reference_audio_path=reference_audio,
        transcript_text="Hello there.",
        transcript_source="manual",
        language="English",
        x_vector_only_mode=False,
    )

    loaded = store.get("Alice")
    assert loaded.name == "Alice"
    assert store.load_transcript_text(loaded) == "Hello there."

    prompt_path = store.prompt_path(loaded, DEFAULT_MODEL_ID)
    prompt_path.parent.mkdir(parents=True, exist_ok=True)
    prompt_path.write_bytes(b"prompt")
    store.set_prompt_cache(loaded, DEFAULT_MODEL_ID, prompt_path)

    refreshed = store.get("Alice")
    assert DEFAULT_MODEL_ID in refreshed.prompt_cache
    assert refreshed.prompt_cache[DEFAULT_MODEL_ID] == prompt_path

    listed = store.list_profiles()
    assert [profile.name for profile in listed] == ["Alice"]

    removed = store.remove("Alice")
    assert removed.name == "Alice"
    assert not store.exists("Alice")
    assert not reference_audio.exists()
