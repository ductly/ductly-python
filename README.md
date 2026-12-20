# ductly-python

Official Python SDK for [Ductly](https://ductly.io): serve your app on a public
HTTPS URL straight from your Python process. Webhooks, OAuth callbacks, mobile
testing and demos work against your laptop, with no separate CLI to run.

Every framework integration is an extra of the `ductly` package, with its own
install target:

| Framework | Install                       | Status    |
|-----------|-------------------------------|-----------|
| Django    | `pip install "ductly[django]"` | available |
| Any other | `pip install ductly`          | use `ductly.connect()` |

More frameworks (Flask, FastAPI/Uvicorn, ...) will follow as their own extras.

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

From a shell: `python -m ductly http 8000`.

## Signing in

The SDK, the `ductly` CLI and the Mac app share one sign-in, the API key in
`~/.ductly/config.json`. Signing in with any of them signs in all of them.

```bash
python -m ductly login              # through the browser (or create a free account)
python -m ductly login --with-key   # paste an API key from the portal, for servers
```

`DUCTLY_API_KEY` in the environment takes precedence over the saved key.

## Supported platforms

The tunnel client is native code from the `ductly-core` package, installed
automatically as a binary wheel for CPython 3.10+ on:

- Linux x86_64 and aarch64 (glibc, manylinux2014)
- macOS x86_64 and arm64
- Windows x86_64

The SDK connects with the HTTP-upgrade method only. On a network that blocks
it, use the [`ductly` CLI](https://app.ductly.io/docs/cli), which falls back to
HTTP/2, SSE and long polling.

## How it fits together

This repository is the public part of the SDK: the Python API and the framework
integrations. The tunnel client itself (portal provisioning, the post-quantum
TLS and end-to-end encryption, multiplexing and reconnects) is the
closed-source `ductly-core` package, written in Rust and imported here as
`ductly_core`. Tests in this repository run against an in-memory fake of it
(`tests/fake_core.py`), which must match its surface.

## Development

This project uses [uv](https://docs.astral.sh/uv/) for environment management.

```bash
uv sync                      # create .venv with dev dependencies
uv run pytest                # run tests
uv run ruff check .          # lint
uv run ruff format .         # format
uv run mypy                  # type-check
uv build                     # build sdist and wheel into dist/
```

## Releasing

1. Bump `__version__` in `src/ductly/_version.py` and update `CHANGELOG.md`.
2. Commit, then tag the commit with `v<version>` (for example `v0.1.0`) and push the tag.
3. The `Release` workflow builds the distributions, checks that the tag matches the
   package version, and publishes to PyPI using trusted publishing.

A release must not depend on a `ductly-core` version that isn't on PyPI yet.

## License

Released under the [MIT License](LICENSE). The `ductly-core` dependency is
distributed under its own proprietary license.
