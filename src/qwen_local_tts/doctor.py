"""Environment diagnostics."""

from __future__ import annotations

import os
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

from rich.markup import escape
from rich.table import Table

from .config import AppConfig
from .paths import ProjectPaths, display_path
from .runtime import detect_runtime, is_apple_silicon


@dataclass(slots=True)
class DoctorCheck:
    name: str
    status: str
    detail: str
    fix: str


@dataclass(slots=True)
class DoctorReport:
    checks: list[DoctorCheck]

    def counts(self) -> dict[str, int]:
        summary = {"ok": 0, "warn": 0, "error": 0}
        for check in self.checks:
            summary[check.status] = summary.get(check.status, 0) + 1
        return summary


def run_doctor(project_paths: ProjectPaths, config: AppConfig) -> DoctorReport:
    checks: list[DoctorCheck] = []
    checks.append(_check_python_version())
    checks.append(_check_virtualenv())
    checks.extend(_check_imports())
    checks.extend(_check_runtime(config))
    checks.extend(_check_optional_tools(config))
    checks.extend(_check_directories(project_paths, config))
    checks.append(_check_disk_space(project_paths.root))
    return DoctorReport(checks=checks)


def render_doctor_report(report: DoctorReport) -> Table:
    table = Table(title="Doctor Report", header_style="bold cyan")
    table.add_column("Check", style="bold")
    table.add_column("Status")
    table.add_column("Details")
    table.add_column("Suggested fix")
    for check in report.checks:
        table.add_row(
            escape(check.name),
            _status_label(check.status),
            escape(check.detail),
            escape(check.fix),
        )
    return table


def _check_python_version() -> DoctorCheck:
    version = sys.version_info
    detail = f"Python {version.major}.{version.minor}.{version.micro}"
    if version.major == 3 and version.minor == 12:
        return DoctorCheck("Python version", "ok", detail, "No action needed.")
    if version.major == 3 and version.minor > 12:
        return DoctorCheck(
            "Python version",
            "warn",
            f"{detail}. README and primary test target are Python 3.12.",
            "Prefer Python 3.12 for the most predictable setup on macOS Apple Silicon.",
        )
    return DoctorCheck(
        "Python version",
        "error",
        detail,
        "Install Python 3.12 and recreate the virtual environment with `python3.12 -m venv .venv`.",
    )


def _check_virtualenv() -> DoctorCheck:
    in_venv = sys.prefix != getattr(sys, "base_prefix", sys.prefix) or bool(os.environ.get("VIRTUAL_ENV"))
    if in_venv:
        return DoctorCheck("Virtual environment", "ok", f"Active environment: {sys.prefix}", "No action needed.")
    return DoctorCheck(
        "Virtual environment",
        "warn",
        "No active virtual environment detected.",
        "Activate `.venv` with `source .venv/bin/activate` before installing or running the CLI.",
    )


def _check_imports() -> list[DoctorCheck]:
    checks: list[DoctorCheck] = []
    for package_name, label, fix in [
        ("torch", "PyTorch", "Run `pip install -e .` inside the activated virtual environment."),
        ("qwen_tts", "qwen-tts", "Run `pip install -e .` inside the activated virtual environment."),
        ("faster_whisper", "Optional ASR", "Install optional ASR support with `pip install -e '.[asr]'`."),
    ]:
        try:
            __import__(package_name)
            detail = "Available." if package_name != "faster_whisper" else "Available. Optional feature is ready."
            checks.append(DoctorCheck(label, "ok", detail, "No action needed."))
        except ImportError:
            status = "error" if package_name in {"torch", "qwen_tts"} else "warn"
            detail = "Not installed."
            checks.append(DoctorCheck(label, status, detail, fix))
    return checks


def _check_runtime(config: AppConfig) -> list[DoctorCheck]:
    checks: list[DoctorCheck] = []
    try:
        runtime = detect_runtime(config.preferred_backend, config.preferred_dtype)
    except Exception as exc:
        checks.append(
            DoctorCheck(
                "Backend selection",
                "error",
                str(exc),
                "Install PyTorch correctly for macOS, then rerun `qwen-local-tts doctor`.",
            )
        )
        return checks

    checks.append(
        DoctorCheck(
            "Backend selection",
            "ok" if runtime.backend == "mps" else "warn",
            f"Resolved backend: {runtime.backend} with dtype {runtime.dtype_name}. {runtime.reason}",
            "If MPS is expected but CPU was selected, check your PyTorch build and rerun doctor.",
        )
    )
    if is_apple_silicon():
        checks.append(
            DoctorCheck(
                "Apple Silicon",
                "ok",
                "Apple Silicon host detected.",
                "No action needed.",
            )
        )
    else:
        checks.append(
            DoctorCheck(
                "Apple Silicon",
                "warn",
                "This project is optimized for macOS Apple Silicon, but the current host differs.",
                "Use a macOS Apple Silicon machine for the primary supported path.",
            )
        )
    return checks


def _check_optional_tools(config: AppConfig) -> list[DoctorCheck]:
    checks: list[DoctorCheck] = []
    for command, label in [("ffmpeg", "ffmpeg"), ("sox", "sox")]:
        path = shutil.which(command)
        if path:
            checks.append(DoctorCheck(label, "ok", f"Found at {path}", "No action needed."))
        else:
            if command == "ffmpeg" and config.default_output_format == "mp3":
                fix = "Install `ffmpeg` because MP3 export is the default output format in this project."
                checks.append(DoctorCheck(label, "error", "Not found on PATH.", fix))
            else:
                fix = f"Install `{command}` if you need extra audio conversion support."
                checks.append(DoctorCheck(label, "warn", "Not found on PATH.", fix))
    return checks


def _check_directories(project_paths: ProjectPaths, config: AppConfig) -> list[DoctorCheck]:
    checks: list[DoctorCheck] = []
    for directory in config.managed_directories(project_paths.root):
        try:
            directory.mkdir(parents=True, exist_ok=True)
            probe = directory / ".doctor-write-test"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink(missing_ok=True)
            checks.append(
                DoctorCheck(
                    f"Writable: {display_path(directory, project_paths.root)}",
                    "ok",
                    "Directory exists and is writable.",
                    "No action needed.",
                )
            )
        except OSError as exc:
            checks.append(
                DoctorCheck(
                    f"Writable: {display_path(directory, project_paths.root)}",
                    "error",
                    str(exc),
                    "Fix filesystem permissions or update the configured path.",
                )
            )
    return checks


def _check_disk_space(root: Path) -> DoctorCheck:
    usage = shutil.disk_usage(root)
    free_gb = usage.free / (1024**3)
    if free_gb >= 20:
        return DoctorCheck("Disk space", "ok", f"{free_gb:.1f} GB free.", "No action needed.")
    if free_gb >= 10:
        return DoctorCheck(
            "Disk space",
            "warn",
            f"{free_gb:.1f} GB free. Large model downloads may be tight.",
            "Free up extra disk space before pulling bigger models.",
        )
    return DoctorCheck(
        "Disk space",
        "error",
        f"{free_gb:.1f} GB free.",
        "Free disk space before downloading models or generating many outputs.",
    )


def _status_label(status: str) -> str:
    if status == "ok":
        return "[green]OK[/]"
    if status == "warn":
        return "[yellow]WARN[/]"
    return "[red]ERROR[/]"
