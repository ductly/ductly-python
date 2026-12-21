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

Other failures raise {class}`~ductly.DuctlyError` itself, with their own
`kind`.

`connect()` and `aconnect()` also raise {class}`ValueError` for a port outside
1–65535.

The framework integrations catch these errors: the server says why the tunnel
couldn't be opened and keeps serving locally.

A tunnel that is already open doesn't raise: it reconnects by itself, and if
it gives up (see `reconnect_attempts`), it emits an `error` event, its
`state` becomes `closed` and {attr}`~ductly.Tunnel.error` says why.
