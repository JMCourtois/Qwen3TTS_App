# Qwen Local TTS

`qwen-local-tts` is a local-first Python CLI for macOS Apple Silicon that helps you turn a reference voice recording into a reusable local voice profile, then generate audio files with Qwen3-TTS in that cloned voice.

It is designed for people who want a clean terminal workflow, predictable folders, and no paid API dependency. You point the tool at local audio and local text, and it stores everything in readable project folders so you can inspect, back up, or delete it yourself.

For a simpler terminal-first walkthrough in Spanish, see [User_Guide.md](/Users/jean/Documents/Halfway/Coding/Github Projects/Qwen3TTS_App/User_Guide.md).

Default output format:

- MP3 by default
- WAV supported when you explicitly use a `.wav` output path

Reference audio input:

- `.wav` and `.mp3` are both supported and recommended

## What it does not do

- It does not use paid APIs.
- It does not require a hosted inference service.
- It does not ship a web app in V1.
- It does not bundle a commercial voice library.
- It does not try to hide local files behind a database or backend service.

## Why This Project Uses a Python CLI

V1 is a Python CLI because it is the simplest, most maintainable way to ship a local-first tool around a Python inference stack.

- Python is the natural home for `qwen-tts`, PyTorch, optional ASR, and audio preprocessing.
- A CLI is easier to debug on a local machine than a web stack when model setup, dependencies, or device selection go wrong.
- Filesystem-based inputs and outputs are explicit, which matters for non-expert users who want to know where their audio, prompts, metadata, and caches live.
- The CLI structure keeps the project easy to extend later into a desktop app or API if that ever becomes useful.

## Why Qwen3-TTS Base Is Used

This project uses the Qwen3-TTS Base model family because the official Qwen voice-cloning workflow is built around the Base models and the official methods:

- `create_voice_clone_prompt(...)`
- `generate_voice_clone(...)`

Default model:

- `Qwen/Qwen3-TTS-12Hz-0.6B-Base`

Why `0.6B` is the default:

- It is more practical on Apple Silicon laptops.
- It is faster to iterate with.
- It places less pressure on memory and local disk.

When to switch to `1.7B`:

- You want to explore a higher quality ceiling.
- You can tolerate heavier downloads, more memory use, and slower generation.

Supported alternative:

- `Qwen/Qwen3-TTS-12Hz-1.7B-Base`

## Why Transcripts Matter

The best voice-cloning quality comes from giving the model both:

- a reference audio clip
- the exact transcript spoken in that clip

That lets the tool build a better reusable clone prompt for later generation runs.

The project supports three practical paths:

1. Recommended path:
   Provide the reference audio and the exact transcript.
2. Convenience path:
   Provide the reference audio only and use optional local ASR with `faster-whisper`.
3. Fallback path:
   If no transcript is available, you can allow degraded `x_vector_only_mode`. This is still local, but quality may be lower.

If ASR is used, review the saved transcript before relying on it heavily. Better transcript quality usually improves cloned-voice quality.

## macOS Apple Silicon Setup

Primary target:

- macOS on Apple Silicon
- especially M3-class machines

Recommended Python version:

- Python 3.12

Exact setup flow:

```bash
python3.12 --version
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e .
```

Recommended system dependency for the default MP3 workflow:

```bash
brew install ffmpeg
```

Why:

- reference audio conversion fallback uses `ffmpeg`
- MP3 is the default output format in this project

Optional local ASR support:

```bash
pip install -e '.[asr]'
```

Optional developer test tools:

```bash
pip install -e '.[dev]'
```

After installation, verify the environment:

```bash
qwen-local-tts doctor
```

## Installation

From the project root:

```bash
python3.12 --version
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e .
qwen-local-tts init
qwen-local-tts doctor
```

If `ffmpeg` is missing and you want the default MP3 export path to work reliably:

```bash
brew install ffmpeg
qwen-local-tts doctor
```

If you want local ASR for transcript inference:

```bash
pip install -e '.[asr]'
qwen-local-tts doctor
```

## Folder Layout

The tool uses a predictable local folder layout:

```text
project_root/
├── .venv/
├── assets/
│   └── reference_audio/
├── cache/
│   ├── models/
│   └── voices/
├── config/
│   ├── config.example.toml
│   └── config.toml
├── inputs/
│   ├── batch/
│   └── text/
├── logs/
├── outputs/
│   ├── audio/
│   └── metadata/
├── src/
├── tests/
└── README.md
```

Where files go:

- Reference voice audio: `assets/reference_audio/`
- Input text files: `inputs/text/`
- Batch CSV files: `inputs/batch/`
- Generated audio files (`.mp3` by default): `outputs/audio/`
- Generation metadata JSON files: `outputs/metadata/`
- Reusable voice prompt caches and voice profile metadata: `cache/voices/`
- Pulled local models: `cache/models/`
- Logs: `logs/`

## Quickstart

### Minimal path from zero to first output

```bash
qwen-local-tts init
qwen-local-tts voices add \
  --name "demo-voice" \
  --audio assets/reference_audio/demo.mp3 \
  --transcript "Hello, this is the reference audio for my voice profile."
qwen-local-tts speak \
  --voice "demo-voice" \
  --text "This is my first generated sentence."
```

### Recommended high-quality voice cloning example

```bash
qwen-local-tts voices add \
  --name "narrator" \
  --audio assets/reference_audio/narrator.wav \
  --transcript-file inputs/text/narrator_reference.txt \
  --language English
qwen-local-tts speak \
  --voice "narrator" \
  --text "This output uses the cached voice clone prompt for the narrator profile." \
  --out outputs/audio/narrator-sample.mp3
```

### Text-file generation example

```bash
qwen-local-tts speak \
  --voice "narrator" \
  --text-file inputs/text/article.txt \
  --out outputs/audio/article.mp3
```

### Batch example

Create `inputs/batch/demo.csv`:

```csv
text,filename,language
"Hello from batch item one","hello-one","English"
"This is batch item two","hello-two","English"
```

Run the batch:

```bash
qwen-local-tts batch \
  --voice "narrator" \
  --input inputs/batch/demo.csv \
  --output-dir outputs/audio/demo-batch
```

## Commands Reference

### `init`

Creates the recommended folder layout and writes `config/config.toml` if it does not exist.

```bash
qwen-local-tts init
```

### `doctor`

Checks Python version, active virtual environment, installed dependencies, MPS availability, CPU fallback, ASR availability, common audio tools, writable folders, and basic disk space.

```bash
qwen-local-tts doctor
```

### `models show`

Shows the supported Qwen3-TTS Base models and whether they appear to be cached locally.

```bash
qwen-local-tts models show
```

### `models current`

Shows the configured default model and the resolved model source that inference will use.

```bash
qwen-local-tts models current
```

### `models pull`

Downloads a model into the configured model cache directory.

```bash
qwen-local-tts models pull --model Qwen/Qwen3-TTS-12Hz-0.6B-Base
qwen-local-tts models pull --model Qwen/Qwen3-TTS-12Hz-1.7B-Base --set-default
```

### `models set-default`

Sets the default model to a Hugging Face model id or a local model directory.

```bash
qwen-local-tts models set-default --model Qwen/Qwen3-TTS-12Hz-0.6B-Base
qwen-local-tts models set-default --model cache/models/Qwen-Qwen3-TTS-12Hz-0.6B-Base
```

### `voices add`

Registers a local voice profile from a reference audio file. `.wav` and `.mp3` are both supported.

Recommended:

```bash
qwen-local-tts voices add \
  --name "my-voice" \
  --audio assets/reference_audio/my_voice.mp3 \
  --transcript "Exact transcript of the reference recording."
```

Transcript file:

```bash
qwen-local-tts voices add \
  --name "my-voice" \
  --audio assets/reference_audio/my_voice.wav \
  --transcript-file inputs/text/my_voice_reference.txt
```

Optional local ASR:

```bash
qwen-local-tts voices add \
  --name "my-voice" \
  --audio assets/reference_audio/my_voice.mp3 \
  --auto-transcribe
```

Degraded fallback:

```bash
qwen-local-tts voices add \
  --name "my-voice" \
  --audio assets/reference_audio/my_voice.mp3 \
  --allow-degraded
```

### `voices list`

Lists registered voice profiles in a table.

```bash
qwen-local-tts voices list
```

### `voices inspect`

Shows details for a single voice profile, including transcript source and cached prompt files.

```bash
qwen-local-tts voices inspect --name "my-voice"
```

### `voices remove`

Removes a voice profile. By default it also removes the managed reference audio copy stored under `assets/reference_audio/`.

```bash
qwen-local-tts voices remove --name "my-voice"
qwen-local-tts voices remove --name "my-voice" --keep-audio
```

### `speak`

Generates one audio file from direct text or a text file. Default output is `.mp3`. If you pass `--out something.wav`, the CLI writes WAV instead.

Direct text:

```bash
qwen-local-tts speak \
  --voice "my-voice" \
  --text "Please generate this sentence in the cloned voice."
```

Text file:

```bash
qwen-local-tts speak \
  --voice "my-voice" \
  --text-file inputs/text/my_text.txt \
  --out outputs/audio/my_text.mp3
```

Override the model for one run:

```bash
qwen-local-tts speak \
  --voice "my-voice" \
  --text "Run this with the larger model." \
  --model Qwen/Qwen3-TTS-12Hz-1.7B-Base
```

### `preview`

Quick single-file generation into `outputs/audio/preview/`. Preview files are MP3 by default.

```bash
qwen-local-tts preview \
  --voice "my-voice" \
  --text "This is a quick preview."
```

### `batch`

Generates multiple audio files from a CSV. The CSV must contain a `text` column. Optional columns: `filename`, `language`. Batch filenames default to `.mp3`, but you can include a `.wav` filename explicitly in the CSV when needed.

```bash
qwen-local-tts batch \
  --voice "my-voice" \
  --input inputs/batch/demo.csv \
  --output-dir outputs/audio/demo-run
```

### `config show`

Shows the active configuration file contents.

```bash
qwen-local-tts config show
```

### `config path`

Shows the active config file path.

```bash
qwen-local-tts config path
```

## Troubleshooting

### `.venv` not activated

Symptoms:

- `doctor` warns that no virtual environment is active
- `qwen-local-tts` or package imports fail unpredictably

Fix:

```bash
source .venv/bin/activate
```

### Wrong Python version

Symptoms:

- `doctor` shows an error or warning for Python version

Fix:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e .
```

### `torch` or `qwen-tts` import errors

Symptoms:

- `doctor` shows dependency errors
- `speak` fails before loading a model

Fix:

```bash
pip install -e .
```

### `mps` unavailable

Symptoms:

- `doctor` reports CPU fallback
- generation is slower than expected

Fix:

- Confirm you are on macOS Apple Silicon.
- Confirm the installed PyTorch build supports MPS.
- Re-run `qwen-local-tts doctor`.

### CPU fallback

This project falls back to CPU automatically if MPS is unavailable or fails a smoke test. That is intentional. It is better to be slow and stable than fast and broken.

### Missing ASR dependency

Symptoms:

- `voices add --auto-transcribe` fails

Fix:

```bash
pip install -e '.[asr]'
```

### Invalid audio path

Symptoms:

- `voices add` says the audio file does not exist or the format is unsupported

Fix:

- Double-check the file path.
- Put reference audio in `assets/reference_audio/` if you want the simplest path convention.
- Use `.wav` or `.mp3` for the smoothest reference-audio workflow.
- Install `ffmpeg` if your source format needs fallback conversion.

### MP3 output does not work

Symptoms:

- `speak` or `batch` fails while writing an `.mp3`

Fix:

- Install `ffmpeg`, because MP3 is the default export format for this project.
- Re-run `qwen-local-tts doctor`.
- If you need a temporary workaround, write to a `.wav` file explicitly with `--out outputs/audio/example.wav`.

### Transcript issues

Symptoms:

- Voice quality is poor
- The voice does not resemble the source well

Fix:

- Use the exact transcript for the reference clip when possible.
- Review and correct auto-transcribed text before relying on it.
- Rebuild the prompt with `--rebuild-prompt` on `speak` if needed.

### Missing output file

Symptoms:

- Generation finishes but you are unsure where the file went

Fix:

- The CLI prints the output audio path and metadata JSON path at the end of each run.
- Default audio output folder: `outputs/audio/`
- Default metadata folder: `outputs/metadata/`

### Permissions issues

Symptoms:

- `doctor` reports unwritable directories

Fix:

- Adjust filesystem permissions.
- Or change the configured directory paths in `config/config.toml`.

## Performance Notes for Apple Silicon

- The runtime prefers `mps` on Apple Silicon if a smoke test passes.
- If MPS looks unavailable or unstable, the tool falls back to `cpu`.
- Default dtype behavior:
  - `mps` -> `float16`
  - `cpu` -> `float32`
- `0.6B` is the best default for practical local iteration.
- `1.7B` may sound better in some cases, but it needs more memory, more disk, and more patience.

Realistic expectation:

- This is still local inference.
- Larger models and longer texts will take noticeable time.
- Stable local operation matters more here than chasing fragile optimizations.

## Project Structure

Key modules:

- `src/qwen_local_tts/cli.py`: Typer commands and Rich terminal UX
- `src/qwen_local_tts/config.py`: TOML config loading and saving
- `src/qwen_local_tts/paths.py`: project root and managed path helpers
- `src/qwen_local_tts/runtime.py`: backend and dtype selection for Apple Silicon
- `src/qwen_local_tts/doctor.py`: environment diagnostics
- `src/qwen_local_tts/model_manager.py`: recommended model catalog and pull logic
- `src/qwen_local_tts/voice_store.py`: filesystem-backed voice profile storage
- `src/qwen_local_tts/audio_utils.py`: audio validation, internal WAV normalization, and final MP3/WAV writing
- `src/qwen_local_tts/asr.py`: optional local ASR wrapper
- `src/qwen_local_tts/synth.py`: Qwen3-TTS model loading, prompt caching, and generation

## Development Notes

Install dev dependencies:

```bash
pip install -e '.[dev]'
```

Run tests:

```bash
pytest
```

Optional real inference smoke test:

```bash
QWEN_LOCAL_TTS_RUN_SMOKE=1 pytest -m smoke
```

Suggested local sanity pass:

```bash
qwen-local-tts init
qwen-local-tts doctor
qwen-local-tts models current
```

If you add linting later, keep it secondary to usability. The important part for this repository is that the CLI remains readable, local-first, and easy to operate.

## Safety and Ethics Note

- Only clone voices you own or have permission to use.
- Do not use this project for impersonation, fraud, or deception.
- Treat generated speech responsibly and disclose synthetic audio when appropriate.
