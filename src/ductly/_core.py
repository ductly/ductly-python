"""Import of the native core, with a helpful error when it's missing."""

from __future__ import annotations

try:
    from ductly import _native as core
except ImportError as exc:  # pragma: no cover - exercised only on broken installs
    raise ImportError(
        "The Ductly SDK's native core (ductly._native) is missing. It ships only in "
        "the binary wheels on PyPI, for CPython 3.10+ on Linux (x86_64, aarch64), "
        "macOS (x86_64, arm64) and Windows (x86_64): `pip install --force-reinstall "
        "ductly`. A source checkout of github.com/ductly/ductly-python has no native "
        "core; its tests use a fake. See "
        "https://github.com/ductly/ductly-python#supported-platforms."
    ) from exc

__all__ = ["core"]
