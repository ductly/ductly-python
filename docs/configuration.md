# Configuration

## Environment variables

Every option has an environment variable, read when an argument, setting or
config key doesn't set it.

| Variable | |
|---|---|
| `DUCTLY_API_KEY` | Portal API key. Takes precedence over the saved sign-in. |
| `DUCTLY_ENABLED` | Framework integrations: open the tunnel (`1`, `true`, `yes`, `on`) or not (`0`, `false`, `no`, `off`). |
| `DUCTLY_HOSTNAME` | Framework integrations: a reserved hostname to serve. |
| `DUCTLY_TEMPORARY` | Framework integrations: serve a fresh temporary URL. |
| `DUCTLY_BINARY` | The `ductly` command: run this CLI binary instead of the bundled one. |

How each integration reads them: {doc}`django`, {doc}`flask`,
{doc}`fastapi`. {func}`ductly.connect` and {func}`ductly.aconnect` read only
`DUCTLY_API_KEY` and `DUCTLY_DOMAIN`; pass everything else as arguments.

## Self-hosted Ductly

To use a self-hosted Ductly deployment instead of ductly.io:

| Variable | `connect()` argument | |
|---|---|---|
| `DUCTLY_PORTAL_URL` | `portal_url` | The portal's URL. |
| `DUCTLY_CONDUIT` | `conduit` | The conduit, as `host:port`. |
| `DUCTLY_CACERT` | `cacert` | Path of an extra CA certificate (PEM) to trust. |
| `DUCTLY_SERVER_NAME` | `server_name` | The conduit's TLS server name. |
| `DUCTLY_DOMAIN` | | Sets the portal and the conduit from one apex domain. |

The Django, Flask and FastAPI integrations read all of these from the
environment (Django and Flask also from settings or config keys).
{func}`ductly.connect` and {func}`ductly.aconnect` read only `DUCTLY_DOMAIN`:
pass the others as arguments.

For {func}`ductly.login` and {func}`ductly.login_with_key`, pass
`portal_url`.

## Files

`~/.ductly/config.json`
: The saved sign-in, shared by the SDK, the `ductly` CLI and the Mac app.
