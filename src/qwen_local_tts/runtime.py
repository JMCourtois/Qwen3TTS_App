"""Runtime backend detection for Apple Silicon."""

from __future__ import annotations

import platform
from dataclasses import dataclass
from typing import Any

from .errors import DependencyError


@dataclass(slots=True)
class RuntimeInfo:
    backend: str
    device: str
    dtype_name: str
    torch_dtype: Any | None
    reason: str
    platform_summary: str
    torch_version: str | None = None
    mps_built: bool = False
    mps_available: bool = False
    mps_smoke_test_ok: bool = False


def is_apple_silicon() -> bool:
    return platform.system() == "Darwin" and platform.machine() in {"arm64", "arm64e"}


def detect_runtime(preferred_backend: str = "auto", preferred_dtype: str = "auto") -> RuntimeInfo:
    try:
        import torch
    except ImportError as exc:
        raise DependencyError(
            "PyTorch is not installed. Install project dependencies with `pip install -e .`."
        ) from exc

    platform_summary = f"{platform.system()} {platform.release()} on {platform.machine()}"
    mps_built = bool(getattr(torch.backends, "mps", None) and torch.backends.mps.is_built())
    mps_available = bool(getattr(torch.backends, "mps", None) and torch.backends.mps.is_available())

    if preferred_backend not in {"auto", "mps", "cpu"}:
        preferred_backend = "auto"

    # Force CPU by default on Apple Silicon when backend selection is automatic.
    # The MPS smoke test can pass while real inference still fails later with:
    # "Placeholder storage has not been allocated on MPS device!"
    if is_apple_silicon() and preferred_backend == "auto":
        return _cpu_fallback(
            torch=torch,
            platform_summary=platform_summary,
            reason="Apple Silicon detected: forcing CPU by default because MPS inference is unstable for this project on this machine.",
            mps_built=mps_built,
            mps_available=mps_available,
            preferred_dtype=preferred_dtype,
        )

    if preferred_backend == "mps":
        if is_apple_silicon() and mps_built and mps_available:
            smoke_ok, smoke_reason = _mps_smoke_test(torch)
            if smoke_ok:
                return RuntimeInfo(
                    backend="mps",
                    device="mps",
                    dtype_name=_choose_dtype_name("mps", preferred_dtype),
                    torch_dtype=_resolve_torch_dtype(torch, _choose_dtype_name("mps", preferred_dtype)),
                    reason="Using Apple Silicon MPS backend after a successful smoke test.",
                    platform_summary=platform_summary,
                    torch_version=getattr(torch, "__version__", None),
                    mps_built=mps_built,
                    mps_available=mps_available,
                    mps_smoke_test_ok=True,
                )
            return _cpu_fallback(
                torch=torch,
                platform_summary=platform_summary,
                reason=f"MPS was explicitly requested but failed the smoke test: {smoke_reason}",
                mps_built=mps_built,
                mps_available=mps_available,
                preferred_dtype=preferred_dtype,
            )

        return _cpu_fallback(
            torch=torch,
            platform_summary=platform_summary,
            reason="MPS was explicitly requested but is unavailable, so CPU will be used.",
            mps_built=mps_built,
            mps_available=mps_available,
            preferred_dtype=preferred_dtype,
        )

    fallback_reason = "MPS was not requested or is unavailable, so CPU will be used."
    return _cpu_fallback(
        torch=torch,
        platform_summary=platform_summary,
        reason=fallback_reason,
        mps_built=mps_built,
        mps_available=mps_available,
        preferred_dtype=preferred_dtype,
    )


def _cpu_fallback(
    *,
    torch: Any,
    platform_summary: str,
    reason: str,
    mps_built: bool,
    mps_available: bool,
    preferred_dtype: str,
) -> RuntimeInfo:
    dtype_name = _choose_dtype_name("cpu", preferred_dtype)
    return RuntimeInfo(
        backend="cpu",
        device="cpu",
        dtype_name=dtype_name,
        torch_dtype=_resolve_torch_dtype(torch, dtype_name),
        reason=reason,
        platform_summary=platform_summary,
        torch_version=getattr(torch, "__version__", None),
        mps_built=mps_built,
        mps_available=mps_available,
        mps_smoke_test_ok=False,
    )


def _choose_dtype_name(backend: str, preferred_dtype: str) -> str:
    if preferred_dtype in {"float16", "float32"}:
        return preferred_dtype
    return "float16" if backend == "mps" else "float32"


def _resolve_torch_dtype(torch: Any, dtype_name: str) -> Any:
    return getattr(torch, dtype_name, None)


def _mps_smoke_test(torch: Any) -> tuple[bool, str]:
    try:
        sample = torch.ones((2, 2), device="mps")
        result = sample + 1
        _ = result.to("cpu")
        return True, "MPS smoke test passed."
    except Exception as exc:  # pragma: no cover - depends on local torch runtime
        return False, str(exc)