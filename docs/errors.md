# Errors

Every error the SDK raises when a tunnel can't be opened, or a sign-in fails,
is a subclass of {class}`ductly.DuctlyError`. Each carries a `kind`
attribute, a short stable code: match on it, or on the class, rather than on
the message.

```python
import ductly

try:
    tunnel = ductly.connect(8000, hostname="api.example.com")
except ductly.HostnameInUseError:
    tunnel = ductly.connect(8000, temporary=True)
except ductly.AuthRequiredError:
    ductly.login()
    tunnel = ductly.connect(8000, hostname="api.example.com")
except ductly.DuctlyError as exc:
    raise SystemExit(f"Ductly failed ({exc.kind}): {exc}")
```

| Exception | `kind` |
|---|---|
| {class}`~ductly.AuthRequiredError` | `auth_required` |
| {class}`~ductly.InvalidApiKeyError` | `invalid_api_key` |
| {class}`~ductly.HostnameInUseError` | `hostname_in_use` |
| {class}`~ductly.ConcurrentLimitError` | `concurrent_limit` |
| {class}`~ductly.BlockedError` | `blocked` |

Other failures raise {class}`~ductly.DuctlyError` itself, with one of these
kinds:

| `kind` | |
|---|---|
| `config` | The options given can't be used. |
| `register` | The conduit refused the registration. |
| `transport_refused` | Something between you and the conduit refused the tunnel connection (the SDK uses the HTTP-upgrade method only; the `ductly` CLI falls back to others). |
| `handshake` | The end-to-end encryption handshake failed. |
| `portal` | The portal answered with an error, or couldn't be reached. |
| `tls` | A TLS failure. |
| `login` | Signing in through the browser failed or timed out. |
| `closed` | The tunnel was closed by the caller. |
| `io` | Any other network or I/O failure. |

`connect()` and `aconnect()` also raise {class}`ValueError` for a port outside
1–65535.

The framework integrations catch these errors: the server says why the tunnel
couldn't be opened and keeps serving locally.

A tunnel that is already open doesn't raise: it reconnects by itself. When
it gives up (see {ref}`reconnects <tunnels:reconnects>`), it emits an `error`
event, its `state` becomes `closed` and {attr}`~ductly.Tunnel.error` says
why.
