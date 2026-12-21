# Django

`runserver` serves your app on a public HTTPS URL, with nothing else to run.

## Setup

```bash
pip install "ductly[django]"
```

Add `ductly.django` to `INSTALLED_APPS`, **before**
`django.contrib.staticfiles`. When two apps provide the same management
command, Django uses the one listed first:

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

## What it does

- The URL is your account's **permanent URL**, the same on every run.
- The tunnel is opened by the autoreloader's parent process, so it **survives
  code reloads**.
- The public hostname is added to `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`
  for the development server process only, so forms and the admin work over
  the public URL. Nothing is written to your settings. When `DEBUG` is on and
  `ALLOWED_HOSTS` is empty, Django's defaults for that case (`.localhost`,
  `127.0.0.1`, `[::1]`) are kept.
- Ductly's `runserver` extends whichever `runserver` it replaces
  (`django.contrib.staticfiles`'s when installed), so static files,
  autoreload, threading and every other option behave as before.
- If the tunnel can't be opened, `runserver` says why and keeps serving
  locally.
- The first time, at a terminal, `runserver` signs you in through the
  browser. Elsewhere, sign in once (see {doc}`signing-in`).

## Turning it on and off

```bash
python manage.py runserver --no-ductly   # no tunnel for this run
python manage.py runserver --ductly      # a tunnel for this run, even with DUCTLY_ENABLED = False
```

To open a tunnel only when you ask for one, set `DUCTLY_ENABLED = False` in
your settings and pass `--ductly` when you want it.

## Settings

All optional. Each falls back to the environment variable of the same name,
so a deployment can configure it without touching `settings.py`.

| Setting | Default | |
|---|---|---|
| `DUCTLY_ENABLED` | `True` | Open the tunnel on every `runserver`. With `False`, pass `runserver --ductly` to open it for one run. `--no-ductly` skips it for one run either way. |
| `DUCTLY_HOSTNAME` | | A reserved hostname to serve instead of your permanent URL. |
| `DUCTLY_TEMPORARY` | `False` | Serve a fresh temporary URL on every run. |
| `DUCTLY_API_KEY` | | Portal API key. Default: `DUCTLY_API_KEY` in the environment, then the saved sign-in. |
| `DUCTLY_PORTAL_URL`, `DUCTLY_CONDUIT`, `DUCTLY_CACERT`, `DUCTLY_SERVER_NAME` | | Self-hosted Ductly only (see {doc}`configuration`). |

For example, to serve a reserved hostname:

```python
# settings.py
DUCTLY_HOSTNAME = "myapp.example.com"
```
