"""Rich console and logging helpers."""

from __future__ import annotations

import logging
from pathlib import Path

from rich.console import Console
from rich.logging import RichHandler
from rich.panel import Panel
from rich.table import Table

from .config import AppConfig

console = Console()


def print_success(message: str) -> None:
    console.print(f"[bold green]Success:[/] {message}")


def print_warning(message: str) -> None:
    console.print(f"[bold yellow]Warning:[/] {message}")


def print_error(message: str) -> None:
    console.print(f"[bold red]Error:[/] {message}")


def status_table(title: str, columns: list[str], rows: list[list[str]]) -> Table:
    table = Table(title=title, header_style="bold cyan")
    for column in columns:
        table.add_column(column)
    for row in rows:
        table.add_row(*row)
    return table


def summary_panel(title: str, body: str, style: str = "cyan") -> Panel:
    return Panel.fit(body, title=title, border_style=style)


def configure_logging(project_root: Path, config: AppConfig) -> None:
    handlers: list[logging.Handler] = [
        RichHandler(console=console, rich_tracebacks=True, markup=True),
    ]
    if config.logging.log_to_file:
        log_dir = config.logs_path(project_root)
        log_dir.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_dir / config.logging.file_name, encoding="utf-8")
        file_handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s")
        )
        handlers.append(file_handler)

    logging.basicConfig(
        level=getattr(logging, config.logging.level.upper(), logging.INFO),
        format="%(message)s",
        handlers=handlers,
        force=True,
    )
