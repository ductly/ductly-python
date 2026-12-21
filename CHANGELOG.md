# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

- Tunnels from Python: `ductly.connect(port)` serves a local port on your
  account's permanent URL (or a reserved or temporary one), with events,
  reconnects and zero-downtime conduit moves, on the native core
  (`ductly._native`), which ships inside the platform wheels.
- Django integration (`pip install "ductly[django]"`, app `ductly.django`):
  `runserver` serves the app on a public URL, survives autoreloads, trusts the
  public host in `ALLOWED_HOSTS` / `CSRF_TRUSTED_ORIGINS`, and signs in through
  the browser on first use. `--no-ductly` / `--ductly`, `DUCTLY_*` settings.
- FastAPI integration (`pip install "ductly[fastapi]"`): `python -m ductly.fastapi
  dev|run ...` and `python -m ductly.fastapi uvicorn ...` run the FastAPI CLI
  or uvicorn and serve the app on a public URL. The tunnel goes to the bound
  port, is opened by the reload/workers supervisor so it survives reloads,
  and its URL is available to the app as `ductly.fastapi.public_url()`.
  Signs in through the browser on first use; `--no-ductly` / `--ductly` and
  `DUCTLY_*` environment variables.
- The full Ductly CLI as the `ductly` command (and `python -m ductly`): the
  native binary bundled in the wheel. `DUCTLY_BINARY` overrides it.
- Native asyncio: `ductly.aconnect(port)` (awaitable or `async with`) returns
  an `AsyncTunnel` whose open, wait and close run on the running loop
  (asyncio or uvloop) without blocking it, for FastAPI, Starlette and other
  ASGI apps under uvicorn. Async `on_event` handlers, and `ductly.alogin()`.
- Releases are platform wheels (CPython 3.10+ on Linux, macOS and Windows)
  built by the Ductly monorepo; no sdist.
- Sign-in shared with the CLI: `ductly auth login [--with-key]`, or
  `ductly.login()` / `ductly.login_with_key()` from Python.

## [0.1.0]

- Initial package skeleton.
