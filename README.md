# ductly-python

Official Python SDK for [Ductly](https://ductly.io): serve your app on a public
HTTPS URL straight from your Python process. Webhooks, OAuth callbacks, mobile
testing and demos work against your laptop, with no separate CLI to run.

Every framework integration is an extra of the `ductly` package, with its own
install target:

| Framework | Install                         | Status    |
|-----------|---------------------------------|-----------|
| Django    | `pip install "ductly[django]"`  | available |
| FastAPI   | `pip install "ductly[fastapi]"` | available |
| Other ASGI | `pip install ductly`           | use `ductly.aconnect()` in the lifespan |
| Any other | `pip install ductly`            | use `ductly.connect()` |

More frameworks (Flask, ...) will follow as their own extras.

Every install also includes the full [Ductly CLI](https://app.ductly.io/docs/cli)
as the `ductly` command, so `pip install ductly` is all you need on Windows too:

```bash
ductly http 3000              # share a local server
ductly files ./dist           # share a folder
ductly -- npm run dev         # start a dev server and share it
```

Requires Python 3.10 or newer and a free Ductly account.

## Django

```bash
pip install "ductly[django]"
```

Add `ductly.django` to `INSTALLED_APPS`, **before** `django.contrib.staticfiles`.
When two apps provide the same management command, Django uses the one listed
first:

```python
INSTALLED_APPS = [
    "ductly.django",
    "django.contrib.staticfiles",
    # ...
]
```

Then run the development server as usual:

```console
$ python manage.py runserver
Opening a Ductly tunnel…
Ductly: serving https://quiet-river.via.ductly.io  (permanent URL → http://127.0.0.1:8000)
Watching for file changes with StatReloader
...
```

- The URL is your account's **permanent URL**, the same on every run.
- The tunnel is opened by the autoreloader's parent process, so it **survives
  code reloads**.
- The public hostname is added to `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`
  for the development server process only, so forms and the admin work over the
  public URL. Nothing is written to your settings.
- If the tunnel can't be opened, `runserver` says why and keeps serving locally.
- The first time, at a terminal, `runserver` signs you in through the browser.
  Elsewhere, sign in once (see [Signing in](#signing-in)).

### Settings

All optional. Each falls back to the environment variable of the same name.

| Setting | Default | |
|---|---|---|
| `DUCTLY_ENABLED` | `True` | Open the tunnel on every `runserver`. With `False`, pass `runserver --ductly` to open it for one run. `--no-ductly` skips it for one run either way. |
| `DUCTLY_HOSTNAME` | | A reserved hostname to serve instead of your permanent URL. |
| `DUCTLY_TEMPORARY` | `False` | Serve a fresh temporary URL on every run. |
| `DUCTLY_API_KEY` | | Portal API key. Default: `DUCTLY_API_KEY`, then the saved sign-in. |
| `DUCTLY_PORTAL_URL`, `DUCTLY_CONDUIT`, `DUCTLY_CACERT`, `DUCTLY_SERVER_NAME` | | Self-hosted Ductly only. `DUCTLY_DOMAIN` in the environment sets the first two from one apex domain. |

## FastAPI

```bash
pip install "ductly[fastapi]"
```

Put `python -m ductly.fastapi` in front of the command you already use. Every
argument after it goes to the FastAPI CLI (or uvicorn) unchanged:

```console
$ python -m ductly.fastapi dev main.py
   FastAPI   Starting development server 🚀
...
Opening a Ductly tunnel…
Ductly: serving https://quiet-river.via.ductly.io  (permanent URL → http://127.0.0.1:8000)
INFO:     Will watch for changes in these directories: [...]
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
...
```

| Instead of | Run |
|---|---|
| `fastapi dev main.py` | `python -m ductly.fastapi dev main.py` |
| `fastapi run main.py` | `python -m ductly.fastapi run main.py` |
| `uvicorn main:app --reload` | `python -m ductly.fastapi uvicorn main:app --reload` |

- The URL is your account's **permanent URL**, the same on every run.
- The tunnel goes to the port the server actually binds (`--host`, `--port`).
  When it binds every interface (`0.0.0.0`, as `fastapi run` does), it goes
  to the loopback address.
- The tunnel is opened by the process that supervises `--reload` and
  `--workers`, so it **survives code reloads** and serves every worker.
- Your app can read the URL with `ductly.fastapi.public_url()` (or
  `public_host()`), in every server process, for example to register
  webhooks. If you use Starlette's `TrustedHostMiddleware`, add
  `ductly.fastapi.public_host()` to its `allowed_hosts`.
- If the tunnel can't be opened, it says why and the server keeps serving
  locally.
- The first time, at a terminal, you are signed in through the browser.
  Elsewhere, sign in once (see [Signing in](#signing-in)).

### Configuration

All optional, from the environment:

| Variable | Default | |
|---|---|---|
| `DUCTLY_ENABLED` | `true` | Open the tunnel on every run. With `false`, pass `--ductly` to open it for one run. `--no-ductly` skips it for one run either way. |
| `DUCTLY_HOSTNAME` | | A reserved hostname to serve instead of your permanent URL. |
| `DUCTLY_TEMPORARY` | `false` | Serve a fresh temporary URL on every run. |
| `DUCTLY_API_KEY` | | Portal API key. Default: the saved sign-in. |
| `DUCTLY_PORTAL_URL`, `DUCTLY_CONDUIT`, `DUCTLY_CACERT`, `DUCTLY_SERVER_NAME` | | Self-hosted Ductly only. `DUCTLY_DOMAIN` sets the first two from one apex domain. |

## Any Python server

```python
import ductly

with ductly.connect(8000) as tunnel:
    print("Public URL:", tunnel.url)
    tunnel.wait()  # until Ctrl-C, or the tunnel gives up
```

`connect()` returns once the tunnel is online (typically about a second). The
tunnel runs in background native threads, reconnects by itself, and moves to a
new conduit without downtime when its conduit restarts. Pass
`on_event=lambda kind, message: ...` to see what it's doing; by default events go
to the `ductly` logger. Options: `host`, `hostname`, `temporary`, `api_key`,
`reconnect_attempts`. Failures raise `ductly.DuctlyError` subclasses, such as
`AuthRequiredError`, `InvalidApiKeyError`, `HostnameInUseError`,
`ConcurrentLimitError` and `BlockedError`, each with a stable `kind` code.

From a shell, use the bundled CLI: `ductly http 8000`.

## ASGI apps and asyncio

`ductly.aconnect()` is the native asyncio twin of `connect()`: opening, waiting
and closing are awaitables on the running loop (asyncio or uvloop), so nothing
blocks the event loop. To open the tunnel from inside your app instead of
with [`python -m ductly.fastapi`](#fastapi), or for another ASGI framework, open
it from the app's lifespan:

```python
from contextlib import asynccontextmanager

import ductly
from fastapi import FastAPI


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with ductly.aconnect(8000) as tunnel:  # uvicorn's port
        print("Public URL:", tunnel.url)
        yield


app = FastAPI(lifespan=lifespan)
```

`await ductly.aconnect(port)` also works and returns an `AsyncTunnel` (`url`,
`state`, `await tunnel.wait()`, `await tunnel.close()`). `on_event` may be a
coroutine function. Cancelling an `await` cancels that operation, except
`close()`, which always completes. uvicorn runs the lifespan before it binds
its port, so a request in the first few milliseconds can get Ductly's "nothing
answered" page. Under `uvicorn --reload` the tunnel reconnects after each
reload. `await ductly.alogin()` signs in without blocking the loop.

## Signing in

The SDK, the `ductly` CLI and the Mac app share one sign-in, the API key in
`~/.ductly/config.json`. Signing in with any of them signs in all of them.

```bash
ductly auth login              # through the browser (or create a free account)
ductly auth login --with-key   # paste an API key from the portal, for servers
```

From Python: `ductly.login()` and `ductly.login_with_key(key)`.

`DUCTLY_API_KEY` in the environment takes precedence over the saved key.

## Supported platforms

The tunnel client is native code, so `ductly` ships as binary wheels for
CPython 3.10+ on:

- Linux x86_64 and aarch64 (glibc, manylinux2014)
- macOS x86_64 and arm64
- Windows x86_64

The SDK connects with the HTTP-upgrade method only. On a network that blocks
it, use the bundled `ductly` CLI, which falls back to HTTP/2, SSE and long
polling.

## The `ductly` command

The CLI is a native binary inside the wheel; the `ductly` command (and
`python -m ductly`) runs it with your arguments. Set `DUCTLY_BINARY` to run a
different `ductly` binary instead. `pip install -U ductly` upgrades the SDK
and the CLI together. If you also installed the CLI another way (the install
script, Homebrew), whichever `ductly` comes first on your `PATH` wins.

## How it fits together

This repository is the public part of the SDK: the Python API, the framework
integrations and the package metadata. The tunnel client itself (portal
provisioning, the post-quantum TLS and end-to-end encryption, multiplexing and
reconnects) is the closed-source native module `ductly._native`, written in
Rust, whose interface is declared in `src/ductly/_native.pyi`. The PyPI wheels
are built from this repository's source together with that module and the
CLI binary, by the private Ductly monorepo.

A checkout of this repository therefore has no native core: the tests run
against an in-memory fake of it (`tests/fake_core.py`), which must match
`_native.pyi`.

## Development

This project uses [uv](https://docs.astral.sh/uv/) for environment management.

```bash
uv sync                      # create .venv with dev dependencies
uv run pytest                # run tests
uv run ruff check .          # lint
uv run ruff format .         # format
uv run mypy                  # type-check
```

`uv build` makes a pure-Python wheel without the native core: useful for
checking packaging, but it can't open tunnels and is never published.

## Releasing

Releases are built and published by the Ductly monorepo, which owns the
native parts:

1. Bump `__version__` in `src/ductly/_version.py` and update `CHANGELOG.md`.
2. Commit, then tag the commit with `v<version>` (for example `v0.2.0`) and
   push the tag.
3. In the monorepo, tag `ductly-v<version>`. Its SDK workflow builds the
   platform wheels from this repository's `v<version>` tag, checks the
   version, runs the end-to-end tests and publishes to PyPI.

## License

The Python source in this repository is released under the
[MIT License](LICENSE). The native components in the published wheels (the
`ductly._native` module and the bundled `ductly` CLI) are proprietary; the
wheels include their license as `LICENSE-NATIVE`.
