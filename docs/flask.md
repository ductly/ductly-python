# Flask

`flask run` and `app.run()` serve your app on a public HTTPS URL.

## Setup

```bash
pip install "ductly[flask]"
```

Register the extension:

```python
from flask import Flask
from ductly.flask import Ductly

app = Flask(__name__)
Ductly(app)
```

or, with an application factory:

```python
from flask import Flask
from ductly.flask import Ductly

ductly = Ductly()


def create_app() -> Flask:
    app = Flask(__name__)
    ductly.init_app(app)
    return app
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

## What it does

- The URL is your account's **permanent URL**, the same on every run.
- The tunnel goes to the address the server binds (`--host`, `--port`). When
  it binds every interface (`0.0.0.0`), it goes to the loopback address.
- The tunnel is opened by the reloader's outer process, so it **survives code
  reloads**.
- If you set `TRUSTED_HOSTS` (Flask 3.1+), the public hostname is added to it
  in the development server's processes only. Nothing is written to your
  config. Flask accepts any host when `TRUSTED_HOSTS` is unset.
- Only the development server opens a tunnel. Under gunicorn, uWSGI,
  waitress or any other production server the extension does nothing.
- If the tunnel can't be opened, the server says why and keeps serving
  locally.
- The first time, at a terminal, you are signed in through the browser.
  Elsewhere, sign in once (see {doc}`signing-in`).

## Reading the URL

Your app can read the URL with {func}`ductly.flask.public_url` (or
{func}`~ductly.flask.public_host`), for example to register webhooks. Both
return `None` when no tunnel is open, and both work in the reloader's child
process too.

```python
from ductly.flask import public_url


@app.get("/")
def index() -> str:
    return f"Served at {public_url() or 'localhost only'}"
```

## Config

All optional. Each falls back to the environment variable of the same name,
so `DUCTLY_ENABLED=0 flask run` skips the tunnel for one run.

| Key | Default | |
|---|---|---|
| `DUCTLY_ENABLED` | `True` | Open the tunnel whenever the development server starts. |
| `DUCTLY_HOSTNAME` | | A reserved hostname to serve instead of your permanent URL. |
| `DUCTLY_TEMPORARY` | `False` | Serve a fresh temporary URL on every run. |
| `DUCTLY_API_KEY` | | Portal API key. Default: `DUCTLY_API_KEY` in the environment, then the saved sign-in. |
| `DUCTLY_PORTAL_URL`, `DUCTLY_CONDUIT`, `DUCTLY_CACERT`, `DUCTLY_SERVER_NAME` | | Self-hosted Ductly only (see {doc}`configuration`). |

```python
app.config["DUCTLY_TEMPORARY"] = True
```

## API

```{eval-rst}
.. autoclass:: ductly.flask.Ductly
   :members: init_app

.. autofunction:: ductly.flask.public_url

.. autofunction:: ductly.flask.public_host
```
