# Installation

Install the SDK from PyPI, with the extra for your framework, if any:

```bash
pip install ductly              # the core API and the ductly CLI
pip install "ductly[django]"    # + the Django integration
pip install "ductly[flask]"     # + the Flask extension
pip install "ductly[fastapi]"   # + the FastAPI / Starlette integration
```

With [uv](https://docs.astral.sh/uv/): `uv add "ductly[django]"`, and so on.

Ductly needs a free account. The framework integrations sign you in through
the browser the first time they run at a terminal; elsewhere, see
{doc}`signing-in`.

## Requirements

Python 3.10 or newer.

## Supported platforms

The tunnel client is native code, so `ductly` ships as binary wheels for
CPython 3.10+ on:

- Linux x86_64 and aarch64 (glibc, manylinux2014)
- macOS x86_64 and arm64
- Windows x86_64

There is no source distribution: on any other platform, `pip` can't install a
working `ductly`. If `import ductly` says that the native core
(`ductly._native`) is missing, the installed copy isn't a release wheel; run
`pip install --force-reinstall ductly`.

The SDK connects with the HTTP-upgrade method only. On a network that blocks
it, use the bundled {doc}`ductly CLI <cli>`, which falls back to HTTP/2, SSE and
long polling.

## Upgrading

```bash
pip install -U ductly
```

This upgrades the SDK and the bundled CLI together.
