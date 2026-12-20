# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

- Tunnels from Python: `ductly.connect(port)` serves a local port on your
  account's permanent URL (or a reserved or temporary one), with events,
  reconnects and zero-downtime conduit moves, on the native `ductly-core`.
- Django integration (`pip install "ductly[django]"`, app `ductly.django`):
  `runserver` serves the app on a public URL, survives autoreloads, trusts the
  public host in `ALLOWED_HOSTS` / `CSRF_TRUSTED_ORIGINS`, and signs in through
  the browser on first use. `--no-ductly` / `--ductly`, `DUCTLY_*` settings.
- Sign-in shared with the Ductly CLI: `ductly.login()`, `ductly.login_with_key()`,
  `python -m ductly login [--with-key]`; and `python -m ductly http PORT`.

## [0.1.0]

- Initial package skeleton.
