from __future__ import annotations

from pathlib import Path

import pytest

from qwen_local_tts.config import ensure_default_config, load_config
from qwen_local_tts.paths import ProjectPaths


@pytest.fixture()
def project_root(tmp_path: Path) -> Path:
    return tmp_path


@pytest.fixture()
def project_paths(project_root: Path) -> ProjectPaths:
    paths = ProjectPaths.from_root(project_root)
    paths.init_structure()
    ensure_default_config(paths)
    return paths


@pytest.fixture()
def app_config(project_paths: ProjectPaths):
    return load_config(project_paths)
