# FastAPI and Starlette

One line serves your app on a public HTTPS URL while you develop.

## Setup

```bash
pip install "ductly[fastapi]"
```

Add `Ductly(app)` to your app:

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

It works the same with any Starlette app.

## What it does

- The URL is your account's **permanent URL**, the same on every run.
- The tunnel goes to the address the server binds (`--host`, `--port`). When
  it binds every interface (`0.0.0.0`), it goes to the loopback address.
- If the app uses Starlette's `TrustedHostMiddleware`, the public hostname is
  added to its allowed hosts, in the development server only.
- If the tunnel can't be opened, the server says why and keeps serving
  locally.
- The first time, at a terminal, you are signed in through the browser.
  Elsewhere, sign in once (see {doc}`signing-in`).

## Development only

The tunnel opens on its own under `fastapi dev` and `uvicorn --reload`. Under
`fastapi run`, plain `uvicorn`, gunicorn or any other server the same app opens
none, unless you pass `enabled=True` or set `DUCTLY_ENABLED=1`.

Under a server other than uvicorn, also pass the port it listens on:
`Ductly(app, enabled=True, port=8000)`.

## Reloads

- Under `fastapi dev` the tunnel is opened once, by the process that watches
  for changes, so it survives code reloads.
- Under `uvicorn --reload` it is reopened on the same URL after each reload,
  which takes about a second.

## Reading the URL

The tunnel is up before your app's own startup code runs. Read the URL with
{func}`ductly.fastapi.public_url` (or {func}`~ductly.fastapi.public_host`),
for example in your lifespan to register webhooks:

```python
from contextlib import asynccontextmanager

from fastapi import FastAPI
from ductly.fastapi import Ductly, public_url


@asynccontextmanager
async def lifespan(app: FastAPI):
    if url := public_url():
        await register_webhook(f"{url}/webhooks/github")
    yield


app = FastAPI(lifespan=lifespan)
Ductly(app)
```

Both return `None` when no tunnel is open: in production, when the tunnel is
disabled or failed, and, under plain `uvicorn`, before the lifespan starts.

## Options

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
environment; see {doc}`configuration`.

## Without the integration

To open and close the tunnel yourself, use {func}`ductly.aconnect` in the
lifespan; see {doc}`asyncio`.

## API

```{eval-rst}
.. autoclass:: ductly.fastapi.Ductly

.. autofunction:: ductly.fastapi.public_url

.. autofunction:: ductly.fastapi.public_host
```
