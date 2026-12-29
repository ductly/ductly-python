# ductly-python

Official Python SDK for [Ductly](https://ductly.io): serve your app on a public
HTTPS URL straight from your Python process. Webhooks, OAuth callbacks, mobile
testing and demos work against your laptop, with no separate CLI to run.

Every framework integration is an extra of the `ductly` package, with its own
install target:

| Framework  | Install                         | Status    |
|------------|---------------------------------|-----------|
| Django     | `pip install "ductly[django]"`  | available |
| Flask      | `pip install "ductly[flask]"`   | available |
| FastAPI    | `pip install "ductly[fastapi]"` | available (also any Starlette app) |
| Other ASGI | `pip install ductly`            | use `ductly.aconnect()` in the lifespan |
| Any other  | `pip install ductly`            | use `ductly.connect()` |

More frameworks will follow as their own extras.

Every install also includes the full [Ductly CLI](https://app.ductly.io/docs/cli)
as the `ductly` command, so `pip install ductly` is all you need on Windows too:

```bash
ductly http 3000              # share a local server
ductly files ./dist           # share a folder
ductly -- npm run dev         # start a dev server and share it
```

Requires Python 3.10 or newer and a free Ductly account.

Full documentation: <https://ductly-sdk-for-python.readthedocs.io>.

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

## Flask

```bash
pip install "ductly[flask]"
```

Register the extension:

```python
from flask import Flask
from ductly.flask import Ductly

app = Flask(__name__)
Ductly(app)  # or, in an app factory: ductly = Ductly(); ductly.init_app(app)
```

Then run the development server as usual, with `flask run` or `app.run()`:

```console
$ flask --app main run --debug
Opening a Ductly tunnel…
Ductly: serving https://quiet-river.via.ductly.io  (permanent URL → http://127.0.0.1:5000)
 * Serving Flask app 'main'
 * Debug mode: on
...
```

- The URL is your account's **permanent URL**, the same on every run.
- The tunnel goes to the address the server binds (`--host`, `--port`). When
  it binds every interface (`0.0.0.0`), it goes to the loopback address.
- The tunnel is opened by the reloader's outer process, so it **survives code
  reloads**.
- If you set `TRUSTED_HOSTS` (Flask 3.1+), the public hostname is added to it
  in the development server's processes only. Nothing is written to your
  config. Flask accepts any host when `TRUSTED_HOSTS` is unset.
- Your app can read the URL with `ductly.flask.public_url()` (or
  `public_host()`), for example to register webhooks.
- Only the development server opens a tunnel. Under gunicorn, uWSGI or any
  other production server the extension does nothing.
- If the tunnel can't be opened, the server says why and keeps serving
  locally.
- The first time, at a terminal, you are signed in through the browser.
  Elsewhere, sign in once (see [Signing in](#signing-in)).

### Config

All optional. Each falls back to the environment variable of the same name.

| Key | Default | |
|---|---|---|
| `DUCTLY_ENABLED` | `True` | Open the tunnel whenever the development server starts. `DUCTLY_ENABLED=0 flask run` skips it for one run. |
| `DUCTLY_HOSTNAME` | | A reserved hostname to serve instead of your permanent URL. |
| `DUCTLY_TEMPORARY` | `False` | Serve a fresh temporary URL on every run. |
| `DUCTLY_API_KEY` | | Portal API key. Default: `DUCTLY_API_KEY`, then the saved sign-in. |
| `DUCTLY_PORTAL_URL`, `DUCTLY_CONDUIT`, `DUCTLY_CACERT`, `DUCTLY_SERVER_NAME` | | Self-hosted Ductly only. `DUCTLY_DOMAIN` in the environment sets the first two from one apex domain. |

## FastAPI

```bash
pip install "ductly[fastapi]"
```

Add one line to your app:

```python
from fastapi import FastAPI
from ductly.fastapi import Ductly

app = FastAPI()
Ductly(app)
```

Then run it as usual, with the FastAPI CLI or uvicorn:

```console
$ fastapi dev main.py
...
Opening a Ductly tunnel…
Ductly: serving https://quiet-river.via.ductly.io  (permanent URL → http://127.0.0.1:8000)
...
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
```

- The URL is your account's **permanent URL**, the same on every run.
- The tunnel goes to the address the server binds (`--host`, `--port`). When
  it binds every interface (`0.0.0.0`), it goes to the loopback address.
- **Development only.** The tunnel opens on its own under `fastapi dev` and
  `uvicorn --reload`. Under `fastapi run`, plain `uvicorn`, gunicorn or any
  other server the same app opens none, unless you pass `enabled=True` or set
  `DUCTLY_ENABLED=1`.
- **Reloads.** Under `fastapi dev` the tunnel is opened once, by the process
  that watches for changes, so it survives code reloads. Under
  `uvicorn --reload` it is reopened on the same URL after each reload, which
  takes about a second.
- The tunnel is up before your app's own startup code runs. Read the URL with
  `ductly.fastapi.public_url()` (or `public_host()`), for example in your
  lifespan to register webhooks.
- If the app uses Starlette's `TrustedHostMiddleware`, the public hostname is
  added to its allowed hosts, in the development server only.
- If the tunnel can't be opened, the server says why and keeps serving
  locally.
- The first time, at a terminal, you are signed in through the browser.
  Elsewhere, sign in once (see [Signing in](#signing-in)).
- It works the same with any Starlette app.

### Options

Keyword arguments of `Ductly(app, ...)`, all optional. Each falls back to the
environment variable of the same name, upper case, with `DUCTLY_` in front.
For example, `DUCTLY_ENABLED=0 fastapi dev` skips the tunnel for one run.

| Option | Default | |
|---|---|---|
| `enabled` | development only | `True` to open the tunnel under any server, `False` for never. |
| `port` | the server's | The port to serve. Needed only for servers other than uvicorn. |
| `hostname` | | A reserved hostname to serve instead of your permanent URL. |
| `temporary` | `False` | Serve a fresh temporary URL on every run. |
| `api_key` | | Portal API key. Default: `DUCTLY_API_KEY`, then the saved sign-in. |

For a self-hosted Ductly, set `DUCTLY_PORTAL_URL`, `DUCTLY_CONDUIT`,
`DUCTLY_CACERT` and `DUCTLY_SERVER_NAME` (or `DUCTLY_DOMAIN`) in the
environment.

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
blocks the event loop. For FastAPI and Starlette, [`Ductly(app)`](#fastapi)
does this for you. To manage the tunnel yourself, or for another ASGI
framework, open it from the app's lifespan:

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

To build the documentation (Sphinx, in `docs/`) into `docs/_build/html`:

```bash
uv sync --group docs
uv run sphinx-build -W -b html docs docs/_build/html
```

`uv build` makes a pure-Python wheel without the native core: useful for
checking packaging, but it can't open tunnels and is never published.

## Releasing

Releases are built and published by the Ductly monorepo, which owns the
native parts. The version is set by the monorepo's release tag alone, so no
commit bumps it:

1. In the monorepo, tag `ductly-v<version>` (for example `ductly-v0.2.0`).
   Its SDK workflow builds the platform wheels from this repository's
   `v<version>` tag if there is one, else from `main`, stamps `<version>` into
   them (`ductly.__version__` included), runs the end-to-end tests and
   publishes to PyPI.
2. To ship a particular commit of this repository rather than `main`, tag it
   `v<version>` first.
3. Once the release is on PyPI, the monorepo's workflow tags the commit it
   was built from `v<version>` here, unless that tag already exists. That tag
   is what ReadTheDocs builds the release's documentation from; `latest`
   follows `main`.

`src/ductly/_version.py` stays at a development version: it is what a source
checkout reports, never what is released. Update `CHANGELOG.md` as changes
land.

## License

The Python source in this repository is released under the
[MIT License](LICENSE). The native components in the published wheels (the
`ductly._native` module and the bundled `ductly` CLI) are proprietary; the
wheels include their license as `LICENSE-NATIVE`.
