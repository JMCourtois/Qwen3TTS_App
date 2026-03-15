# Architecture Decisions

## Goal

Build a production-style, local-first Python CLI for macOS Apple Silicon that wraps the official `qwen-tts` package for Qwen3-TTS voice cloning.

## Key decisions

1. **CLI-first instead of web-first**
   - V1 is a Typer + Rich CLI.
   - This keeps installation, debugging, and local file handling straightforward for non-expert users.

2. **Filesystem-backed state instead of a database**
   - Voice profiles, generated metadata, and prompt caches are stored in predictable project folders.
   - This keeps the tool transparent and easy to inspect, back up, and remove.

3. **Qwen Base models only for cloning**
   - The app targets the Qwen3-TTS Base model family because that is the official voice-cloning path.
   - Default model: `Qwen/Qwen3-TTS-12Hz-0.6B-Base`
   - Supported alternative: `Qwen/Qwen3-TTS-12Hz-1.7B-Base`

4. **Prompt caching per voice and per model**
   - The app precomputes reusable clone prompts with `create_voice_clone_prompt(...)` when possible.
   - Prompt cache files are stored under `cache/voices/<voice>/prompts/`.
   - Cache load failures trigger an automatic rebuild instead of leaving the user stuck.

5. **Apple Silicon runtime strategy**
   - Prefer `mps` when available and a smoke test succeeds.
   - Fall back to `cpu` if `mps` is unavailable or unstable.
   - Use `float16` on `mps` and `float32` on `cpu` by default.
   - Avoid CUDA- or FlashAttention-specific assumptions in the default path.

6. **Optional ASR**
   - Transcript-free onboarding is supported through optional local ASR via `faster-whisper`.
   - ASR remains optional so the base install stays smaller and simpler.

7. **Test strategy**
   - Unit tests mock model downloads and inference integration.
   - No internet, GPU, or large model downloads are required for the normal test suite.
