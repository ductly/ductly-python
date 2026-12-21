"""The ``ductly`` command: runs the Ductly CLI bundled in the wheel.

``pip install ductly`` gives both this SDK and the full Ductly CLI (``ductly
http 3000``, ``ductly files ./dist``, ``ductly -- npm run dev``, ``ductly auth
login``...). The CLI is a native binary that release wheels carry at
``ductly/bin/ductly`` (``ductly.exe`` on Windows); this module only finds it
and hands over.
"""

from __future__ import annotations

import os
import stat
import subprocess
import sys
from pathlib import Path

__all__ = ["binary_path", "main"]

BIN_DIR = Path(__file__).parent / "bin"
_EXE = "ductly.exe" if sys.platform == "win32" else "ductly"


def _bundled() -> str | None:
    path = BIN_DIR / _EXE
    if not path.is_file():
        return None
    if sys.platform != "win32":
        mode = path.stat().st_mode
        if not mode & stat.S_IXUSR:
            # Some installers drop the executable bits of package data.
            try:
                path.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
            except OSError:
                return None
    return str(path)


def binary_path() -> str:
    """Path of the Ductly CLI binary this package runs.

    ``DUCTLY_BINARY`` overrides it; otherwise it is the binary bundled in the
    installed wheel.

    Raises:
        FileNotFoundError: if neither is available.
    """
    if override := os.environ.get("DUCTLY_BINARY"):
        return override
    if bundled := _bundled():
        return bundled
    raise FileNotFoundError(
        "this ductly install has no bundled Ductly CLI (source checkouts don't). "
        "Install a release wheel (pip install --force-reinstall ductly), "
        "set DUCTLY_BINARY to a ductly binary, or install the CLI with "
        "`curl -fsSL https://ductly.io/install | sh`."
    )


def main(argv: list[str] | None = None) -> int:
    """Run the CLI with ``argv``.

    As the ``ductly`` command (``argv`` None) it takes this process's
    arguments and, except on Windows, execs the CLI in its place. Called with
    an explicit ``argv``, it runs the CLI as a child and returns its exit code.
    """
    args = sys.argv[1:] if argv is None else argv
    try:
        binary = binary_path()
    except FileNotFoundError as exc:
        print(f"ductly: {exc}", file=sys.stderr)
        return 127
    if sys.platform == "win32" or argv is not None:
        # Windows has no real exec (os.execv spawns a child and returns, which
        # breaks the console and Ctrl-C), so wait for the CLI instead.
        try:
            return subprocess.call([binary, *args])
        except KeyboardInterrupt:
            return 130
    os.execv(binary, [binary, *args])  # replaces this process; no return
    return 0  # pragma: no cover


if __name__ == "__main__":
    sys.exit(main())
