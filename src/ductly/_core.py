"""Import of the native core, with a helpful error when it's missing."""

from __future__ import annotations

try:
    import ductly_core as core
except ImportError as exc:  # pragma: no cover - exercised only on broken installs
    raise ImportError(
        "The Ductly SDK needs its native core, the 'ductly-core' package, which ships as "
        "binary wheels for Linux (x86_64, aarch64), macOS (x86_64, arm64) and Windows "
        "(x86_64). Reinstall with `pip install --force-reinstall ductly`, or see "
        "https://github.com/ductly/ductly-python#supported-platforms."
    ) from exc

__all__ = ["core"]
