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
- Flask integration (`pip install "ductly[flask]"`, extension
  `ductly.flask.Ductly`): `flask run` and `app.run()` serve the app on a
  public URL. The tunnel goes to the bound address, is opened by the
  reloader's outer process so it survives reloads, and its host is added to
  `TRUSTED_HOSTS` when set. `ductly.flask.public_url()`, browser sign-in on
  first use, `DUCTLY_*` config keys with environment fallback.
- FastAPI integration (`pip install "ductly[fastapi]"`): `Ductly(app)` serves
  the app on a public URL under the usual `fastapi dev` or
  `uvicorn --reload`, opening on its own in development only. Under
  `fastapi dev` the tunnel is opened once and survives reloads. The tunnel
  is up before the app's startup code (`ductly.fastapi.public_url()`), its
  host joins `TrustedHostMiddleware`, and you are signed in through the
  browser on first use. Options as keyword arguments, falling back to
  `DUCTLY_*` environment variables. Works with any Starlette app.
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
