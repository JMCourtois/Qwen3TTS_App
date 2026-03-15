"""Typer CLI entrypoint."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import typer
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.syntax import Syntax
from rich.table import Table

from .asr import transcribe_audio
from .audio_utils import prepare_reference_audio, read_text_file
from .config import AppConfig, ensure_default_config, load_config, render_toml
from .console import configure_logging, console, print_error, print_success, print_warning
from .doctor import render_doctor_report, run_doctor
from .errors import QwenLocalTTSError, ValidationError
from .model_manager import ModelManager
from .paths import ProjectPaths, create_gitkeep_files, display_path, resolve_path, resolve_project_root, safe_slug, suggested_output_stem, timestamp_slug
from .synth import Synthesizer
from .voice_store import VoiceStore

app = typer.Typer(
    help="Local-first Qwen3-TTS voice cloning and speech generation for macOS Apple Silicon.",
    no_args_is_help=True,
    rich_markup_mode="rich",
)
models_app = typer.Typer(help="Manage recommended Qwen3-TTS models.")
voices_app = typer.Typer(help="Manage reusable voice profiles.")
config_app = typer.Typer(help="Inspect local configuration.")
app.add_typer(models_app, name="models")
app.add_typer(voices_app, name="voices")
app.add_typer(config_app, name="config")


@dataclass(slots=True)
class CLIContext:
    project_paths: ProjectPaths
    config: AppConfig


@app.callback()
def main(
    ctx: typer.Context,
    root: Path | None = typer.Option(
        None,
        "--root",
        help="Project root. Defaults to the current repository root.",
        dir_okay=True,
        file_okay=False,
        exists=False,
        resolve_path=False,
    ),
) -> None:
    project_root = resolve_project_root(root)
    project_paths = ProjectPaths.from_root(project_root)
    config = load_config(project_paths)
    configure_logging(project_root, config)
    ctx.obj = CLIContext(project_paths=project_paths, config=config)


@app.command("init")
def init_command(ctx: typer.Context) -> None:
    _run(lambda: _init_command(_require_context(ctx)))


def _init_command(context: CLIContext) -> None:
    created_directories = context.project_paths.init_structure()
    runtime_directories = _ensure_runtime_directories(context)
    config, created_config = ensure_default_config(context.project_paths)
    created_markers = create_gitkeep_files(runtime_directories)
    context.config = config

    table = Table(title="Initialization Summary", header_style="bold cyan")
    table.add_column("Item")
    table.add_column("Status")
    table.add_column("Path")
    for directory in created_directories:
        table.add_row("Directory", "Created", display_path(directory, context.project_paths.root))
    for marker in created_markers:
        table.add_row(".gitkeep", "Created", display_path(marker, context.project_paths.root))
    table.add_row(
        "Config file",
        "Created" if created_config else "Already present",
        display_path(context.project_paths.config_file, context.project_paths.root),
    )
    console.print(table)
    print_success("Project folders are ready.")
    console.print(
        Panel.fit(
            "\n".join(
                [
                    f"Reference audio: {display_path(context.config.reference_audio_path(context.project_paths.root), context.project_paths.root)}",
                    f"Text inputs: {display_path(context.config.text_input_path(context.project_paths.root), context.project_paths.root)}",
                    f"Batch CSV files: {display_path(context.config.batch_input_path(context.project_paths.root), context.project_paths.root)}",
                    f"Generated audio: {display_path(context.config.audio_output_path(context.project_paths.root), context.project_paths.root)}",
                    f"Metadata JSON: {display_path(context.config.metadata_output_path(context.project_paths.root), context.project_paths.root)}",
                    f"Default output format: {context.config.default_output_format}",
                ]
            ),
            title="Recommended Working Paths",
            border_style="green",
        )
    )


@app.command("doctor")
def doctor_command(ctx: typer.Context) -> None:
    _run(lambda: _doctor_command(_require_context(ctx)))


def _doctor_command(context: CLIContext) -> None:
    report = run_doctor(context.project_paths, context.config)
    console.print(render_doctor_report(report))
    counts = report.counts()
    console.print(
        Panel.fit(
            f"OK: {counts['ok']}    WARN: {counts['warn']}    ERROR: {counts['error']}",
            title="Summary",
            border_style="cyan" if counts["error"] == 0 else "yellow",
        )
    )


@models_app.command("show")
def models_show(ctx: typer.Context) -> None:
    _run(lambda: _models_show(_require_context(ctx)))


def _models_show(context: CLIContext) -> None:
    manager = ModelManager(context.project_paths, context.config)
    table = Table(title="Recommended Models", header_style="bold cyan")
    table.add_column("Label", style="bold")
    table.add_column("Model ID")
    table.add_column("Cached locally")
    table.add_column("Notes")
    for option in manager.recommended_models():
        cached_path = manager.default_download_dir(option.model_id)
        cached = "Yes" if cached_path.exists() else "No"
        table.add_row(
            option.label + (" (Default)" if option.default else ""),
            option.model_id,
            cached,
            option.notes,
        )
    console.print(table)
    print_success(f"Current default model: {manager.current_model_spec()}")


@models_app.command("current")
def models_current(ctx: typer.Context) -> None:
    _run(lambda: _models_current(_require_context(ctx)))


def _models_current(context: CLIContext) -> None:
    manager = ModelManager(context.project_paths, context.config)
    current = manager.current_model_spec()
    resolved = manager.resolve_model_source()
    console.print(
        Panel.fit(
            "\n".join(
                [
                    f"Configured default: {current}",
                    f"Resolved source: {resolved}",
                    f"Model cache dir: {display_path(context.config.model_cache_path(context.project_paths.root), context.project_paths.root)}",
                ]
            ),
            title="Current Model",
            border_style="green",
        )
    )


@models_app.command("set-default")
def models_set_default(
    ctx: typer.Context,
    model: str = typer.Option(..., "--model", help="Hugging Face model id or local model directory."),
) -> None:
    _run(lambda: _models_set_default(_require_context(ctx), model))


def _models_set_default(context: CLIContext, model: str) -> None:
    manager = ModelManager(context.project_paths, context.config)
    updated = manager.set_default(model)
    context.config = updated
    print_success(f"Default model updated to `{updated.default_model}`.")


@models_app.command("pull")
def models_pull(
    ctx: typer.Context,
    model: str = typer.Option(..., "--model", help="Hugging Face model id to download."),
    destination: Path | None = typer.Option(
        None,
        "--destination",
        help="Optional local directory for the downloaded model.",
        dir_okay=True,
        file_okay=False,
    ),
    set_default: bool = typer.Option(
        False,
        "--set-default",
        help="After pulling, set the downloaded local path as the default model source.",
    ),
) -> None:
    _run(lambda: _models_pull(_require_context(ctx), model, destination, set_default))


def _models_pull(context: CLIContext, model: str, destination: Path | None, set_default: bool) -> None:
    manager = ModelManager(context.project_paths, context.config)
    with console.status(f"Downloading model [bold]{model}[/] ..."):
        target = manager.pull_model(model, resolve_path(destination, context.project_paths.root) if destination else None)
    print_success(f"Model downloaded to {display_path(target, context.project_paths.root)}.")
    if set_default:
        updated = manager.set_default(str(target))
        context.config = updated
        print_success("Downloaded model path is now the default model.")


@voices_app.command("add")
def voices_add(
    ctx: typer.Context,
    name: str = typer.Option(..., "--name", help="Human-friendly name for the reusable voice profile."),
    audio: Path = typer.Option(
        ...,
        "--audio",
        help="Reference audio file to register for cloning. `.wav` and `.mp3` are the recommended formats.",
    ),
    transcript: str | None = typer.Option(None, "--transcript", help="Exact transcript for the reference audio."),
    transcript_file: Path | None = typer.Option(
        None,
        "--transcript-file",
        help="Path to a text file containing the transcript for the reference audio.",
        dir_okay=False,
        file_okay=True,
    ),
    auto_transcribe: bool = typer.Option(
        False,
        "--auto-transcribe",
        help="Use optional local ASR when you do not have a transcript yet.",
    ),
    allow_degraded: bool = typer.Option(
        False,
        "--allow-degraded",
        help="Allow x-vector-only prompt building when no transcript is available. Quality may be lower.",
    ),
    language: str = typer.Option(
        "auto",
        "--language",
        help="Reference or default generation language. Use `auto` unless you want to pin a language.",
    ),
    force: bool = typer.Option(False, "--force", help="Overwrite an existing voice profile with the same name."),
) -> None:
    _run(
        lambda: _voices_add(
            _require_context(ctx),
            name=name,
            audio=audio,
            transcript=transcript,
            transcript_file=transcript_file,
            auto_transcribe=auto_transcribe,
            allow_degraded=allow_degraded,
            language=language,
            force=force,
        )
    )


def _voices_add(
    context: CLIContext,
    *,
    name: str,
    audio: Path,
    transcript: str | None,
    transcript_file: Path | None,
    auto_transcribe: bool,
    allow_degraded: bool,
    language: str,
    force: bool,
) -> None:
    if transcript and transcript_file:
        raise ValidationError("Use either `--transcript` or `--transcript-file`, not both.")

    store = VoiceStore(context.project_paths, context.config)
    if store.exists(name):
        if not force:
            raise ValidationError(
                f"Voice `{name}` already exists. Use `voices inspect --name {name}` or rerun with `--force`."
            )
        store.remove(name, keep_audio=False)

    reference_audio_destination = context.config.reference_audio_path(context.project_paths.root) / f"{safe_slug(name)}.wav"
    with console.status("Preparing reference audio..."):
        prepared_audio = prepare_reference_audio(audio, reference_audio_destination, context.project_paths.root)

    transcript_text: str | None = None
    transcript_source = "none"
    detected_language: str | None = None
    x_vector_only_mode = False

    if transcript:
        transcript_text = transcript.strip()
        transcript_source = "manual"
    elif transcript_file:
        transcript_text = read_text_file(transcript_file, context.project_paths.root)
        transcript_source = "file"
    elif auto_transcribe:
        with console.status("Running local ASR..."):
            asr_result = transcribe_audio(prepared_audio, context.config.asr)
        transcript_text = asr_result.text
        detected_language = asr_result.detected_language
        transcript_source = "local_asr"
    elif allow_degraded:
        x_vector_only_mode = True
        transcript_source = "x_vector_only"
    else:
        raise ValidationError(
            "No transcript is available. Provide `--transcript`, `--transcript-file`, use `--auto-transcribe`, "
            "or rerun with `--allow-degraded` if you accept lower cloning quality."
        )

    resolved_language = language
    if language.lower() == "auto" and detected_language:
        resolved_language = detected_language.title()

    profile = store.create_profile(
        name=name,
        reference_audio_path=prepared_audio,
        transcript_text=transcript_text,
        transcript_source=transcript_source,
        language=resolved_language,
        x_vector_only_mode=x_vector_only_mode,
    )

    print_success(f"Voice `{profile.name}` has been registered.")
    synth = Synthesizer(context.project_paths, context.config)
    try:
        with console.status("Precomputing reusable clone prompt..."):
            prompt_path = synth.warm_voice_prompt(profile.name)
        print_success(f"Prompt cache saved to {display_path(prompt_path, context.project_paths.root)}.")
    except QwenLocalTTSError as exc:
        print_warning(
            "The voice profile was saved, but prompt precomputation did not finish. "
            f"It will be retried on first `speak`. Details: {exc}"
        )

    console.print(
        Panel.fit(
            "\n".join(
                [
                    f"Reference audio: {display_path(profile.reference_audio_path, context.project_paths.root)}",
                    f"Transcript source: {profile.transcript_source}",
                    f"Language: {profile.language}",
                    f"Degraded mode: {'Yes' if profile.x_vector_only_mode else 'No'}",
                ]
            ),
            title="Voice Profile Summary",
            border_style="green",
        )
    )


@voices_app.command("list")
def voices_list(ctx: typer.Context) -> None:
    _run(lambda: _voices_list(_require_context(ctx)))


def _voices_list(context: CLIContext) -> None:
    profiles = VoiceStore(context.project_paths, context.config).list_profiles()
    table = Table(title="Voice Profiles", header_style="bold cyan")
    table.add_column("Name", style="bold")
    table.add_column("Language")
    table.add_column("Transcript source")
    table.add_column("Prompt caches")
    table.add_column("Reference audio")
    if not profiles:
        console.print(table)
        print_warning("No voice profiles have been added yet.")
        return
    for profile in profiles:
        table.add_row(
            profile.name,
            profile.language,
            profile.transcript_source,
            str(len(profile.prompt_cache)),
            display_path(profile.reference_audio_path, context.project_paths.root),
        )
    console.print(table)


@voices_app.command("inspect")
def voices_inspect(
    ctx: typer.Context,
    name: str = typer.Option(..., "--name", help="Voice profile name."),
) -> None:
    _run(lambda: _voices_inspect(_require_context(ctx), name))


def _voices_inspect(context: CLIContext, name: str) -> None:
    store = VoiceStore(context.project_paths, context.config)
    profile = store.get(name)
    transcript_preview = store.load_transcript_text(profile)
    if transcript_preview and len(transcript_preview) > 160:
        transcript_preview = transcript_preview[:157] + "..."
    prompt_cache_lines = [display_path(path, context.project_paths.root) for path in profile.prompt_cache.values()]
    body_lines = [
        f"Name: {profile.name}",
        f"Reference audio: {display_path(profile.reference_audio_path, context.project_paths.root)}",
        f"Transcript source: {profile.transcript_source}",
        f"Language: {profile.language}",
        f"Degraded mode: {'Yes' if profile.x_vector_only_mode else 'No'}",
        f"Created: {profile.created_at}",
        f"Updated: {profile.updated_at}",
        f"Transcript preview: {transcript_preview or 'None'}",
    ]
    if prompt_cache_lines:
        body_lines.append("Prompt cache files:")
        body_lines.extend(prompt_cache_lines)
    console.print(Panel.fit("\n".join(body_lines), title="Voice Profile", border_style="green"))


@voices_app.command("remove")
def voices_remove(
    ctx: typer.Context,
    name: str = typer.Option(..., "--name", help="Voice profile name."),
    keep_audio: bool = typer.Option(
        False,
        "--keep-audio",
        help="Keep the managed reference audio copy when removing the profile.",
    ),
) -> None:
    _run(lambda: _voices_remove(_require_context(ctx), name, keep_audio))


def _voices_remove(context: CLIContext, name: str, keep_audio: bool) -> None:
    removed = VoiceStore(context.project_paths, context.config).remove(name, keep_audio=keep_audio)
    print_success(f"Removed voice `{removed.name}`.")


@app.command("speak")
def speak_command(
    ctx: typer.Context,
    voice: str = typer.Option(..., "--voice", help="Voice profile name."),
    text: str | None = typer.Option(None, "--text", help="Text to synthesize."),
    text_file: Path | None = typer.Option(
        None,
        "--text-file",
        help="Path to a text file to synthesize.",
        dir_okay=False,
        file_okay=True,
    ),
    out: Path | None = typer.Option(
        None,
        "--out",
        help="Output audio path. Defaults to outputs/audio/<generated-name>.mp3. Use `.wav` or `.mp3`.",
        dir_okay=False,
        file_okay=True,
    ),
    model: str | None = typer.Option(None, "--model", help="Override the configured model for this run."),
    language: str | None = typer.Option(None, "--language", help="Override the generation language for this run."),
    rebuild_prompt: bool = typer.Option(False, "--rebuild-prompt", help="Ignore cached prompt files and rebuild them."),
) -> None:
    _run(lambda: _speak_command(_require_context(ctx), voice, text, text_file, out, model, language, rebuild_prompt))


def _speak_command(
    context: CLIContext,
    voice: str,
    text: str | None,
    text_file: Path | None,
    out: Path | None,
    model: str | None,
    language: str | None,
    rebuild_prompt: bool,
) -> None:
    input_text, text_source = _resolve_text_input(text, text_file, context.project_paths.root)
    output_path = resolve_path(out, context.project_paths.root) if out else None
    synth = Synthesizer(context.project_paths, context.config)
    with console.status("Generating speech..."):
        result = synth.synthesize_to_file(
            voice_name=voice,
            text=input_text,
            output_path=output_path,
            text_source=text_source,
            model_spec=model,
            language=language,
            force_prompt_rebuild=rebuild_prompt,
        )
    _print_synthesis_result(context, result)


@app.command("preview")
def preview_command(
    ctx: typer.Context,
    voice: str = typer.Option(..., "--voice", help="Voice profile name."),
    text: str = typer.Option(..., "--text", help="Short text for a quick preview generation."),
    language: str | None = typer.Option(None, "--language", help="Override the generation language for this preview."),
) -> None:
    _run(lambda: _preview_command(_require_context(ctx), voice, text, language))


def _preview_command(context: CLIContext, voice: str, text: str, language: str | None) -> None:
    preview_dir = context.config.audio_output_path(context.project_paths.root) / "preview"
    output_path = preview_dir / f"{suggested_output_stem(voice, prefix='preview')}.{context.config.default_output_format}"
    synth = Synthesizer(context.project_paths, context.config)
    with console.status("Generating preview audio..."):
        result = synth.synthesize_to_file(
            voice_name=voice,
            text=text,
            output_path=output_path,
            text_source="preview",
            language=language,
        )
    _print_synthesis_result(context, result)


@app.command("batch")
def batch_command(
    ctx: typer.Context,
    voice: str = typer.Option(..., "--voice", help="Voice profile name."),
    input: Path = typer.Option(..., "--input", help="Batch CSV path with at least a `text` column."),
    output_dir: Path | None = typer.Option(
        None,
        "--output-dir",
        help="Directory for generated audio files. Default filenames use `.mp3` unless you include `.wav` in the CSV filename column.",
        dir_okay=True,
        file_okay=False,
    ),
    model: str | None = typer.Option(None, "--model", help="Override the configured model for this batch run."),
    language: str | None = typer.Option(None, "--language", help="Default language when the CSV row does not specify one."),
    rebuild_prompt: bool = typer.Option(False, "--rebuild-prompt", help="Ignore cached prompt files and rebuild them."),
) -> None:
    _run(lambda: _batch_command(_require_context(ctx), voice, input, output_dir, model, language, rebuild_prompt))


def _batch_command(
    context: CLIContext,
    voice: str,
    input: Path,
    output_dir: Path | None,
    model: str | None,
    language: str | None,
    rebuild_prompt: bool,
) -> None:
    synth = Synthesizer(context.project_paths, context.config)
    rows = synth.load_batch_csv(input)
    batch_output_dir = output_dir or (
        context.config.audio_output_path(context.project_paths.root) / f"batch-{timestamp_slug()}"
    )

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
        transient=True,
    ) as progress:
        task_id = progress.add_task("Generating batch audio...", total=None)
        results = synth.synthesize_batch(
            voice_name=voice,
            rows=rows,
            output_dir=batch_output_dir,
            model_spec=model,
            default_language=language,
            force_prompt_rebuild=rebuild_prompt,
            batch_source=str(resolve_path(input, context.project_paths.root)),
        )
        progress.update(task_id, completed=1)

    table = Table(title="Batch Complete", header_style="bold cyan")
    table.add_column("Output Audio")
    table.add_column("Metadata JSON")
    for result in results:
        table.add_row(
            display_path(result.audio_path, context.project_paths.root),
            display_path(result.metadata_path, context.project_paths.root),
        )
    console.print(table)
    print_success(f"Generated {len(results)} files in {display_path(resolve_path(batch_output_dir, context.project_paths.root), context.project_paths.root)}.")


@config_app.command("show")
def config_show(ctx: typer.Context) -> None:
    _run(lambda: _config_show(_require_context(ctx)))


def _config_show(context: CLIContext) -> None:
    console.print(
        Panel(
            Syntax(render_toml(context.config), "toml", theme="monokai", word_wrap=True),
            title="Active Configuration",
            border_style="cyan",
        )
    )


@config_app.command("path")
def config_path_command(ctx: typer.Context) -> None:
    _run(lambda: _config_path(_require_context(ctx)))


def _config_path(context: CLIContext) -> None:
    print_success(display_path(context.project_paths.config_file, context.project_paths.root))


def _print_synthesis_result(context: CLIContext, result) -> None:
    console.print(
        Panel.fit(
            "\n".join(
                [
                    f"Backend: {result.backend}",
                    f"Model: {result.model_source}",
                    f"Audio output: {display_path(result.audio_path, context.project_paths.root)}",
                    f"Metadata: {display_path(result.metadata_path, context.project_paths.root)}",
                    f"Sample rate: {result.sample_rate}",
                ]
            ),
            title="Generation Complete",
            border_style="green",
        )
    )
    print_success("Speech generation finished. You can play the generated audio file directly from the output path above.")


def _resolve_text_input(text: str | None, text_file: Path | None, root: Path) -> tuple[str, str]:
    if bool(text) == bool(text_file):
        raise ValidationError("Use either `--text` or `--text-file`.")
    if text:
        return text.strip(), "cli"
    if text_file is None:
        raise ValidationError("A text source is required.")
    return read_text_file(text_file, root), str(resolve_path(text_file, root))


def _ensure_runtime_directories(context: CLIContext) -> list[Path]:
    created: list[Path] = []
    for directory in context.config.managed_directories(context.project_paths.root):
        if not directory.exists():
            directory.mkdir(parents=True, exist_ok=True)
            created.append(directory)
    return created


def _require_context(ctx: typer.Context) -> CLIContext:
    context = ctx.obj
    if context is None:
        project_paths = ProjectPaths.from_root(resolve_project_root())
        config = load_config(project_paths)
        configure_logging(project_paths.root, config)
        return CLIContext(project_paths=project_paths, config=config)
    return context


def _run(action: Callable[[], None]) -> None:
    try:
        action()
    except QwenLocalTTSError as exc:
        print_error(str(exc))
        raise typer.Exit(code=1) from exc


if __name__ == "__main__":
    app()
