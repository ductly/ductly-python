# Tunnels from any Python server

Whatever serves your app, {func}`ductly.connect` exposes a local port on a
public HTTPS URL:

```python
import ductly

with ductly.connect(8000) as tunnel:
    print("Public URL:", tunnel.url)
    tunnel.wait()  # until Ctrl-C, or the tunnel gives up
```

`connect()` returns once the tunnel is online, typically after about a
second. The tunnel then runs in background native threads, without holding
the GIL: your code carries on while traffic flows. It reconnects by itself
when the connection drops, and moves to a new conduit without downtime when
its conduit restarts.

From a shell, the bundled CLI does the same: `ductly http 8000`.

## Which URL

By default the tunnel serves your account's **permanent URL**, the same on
every run, for example `https://quiet-river.via.ductly.io`.

```python
ductly.connect(8000, hostname="api.example.com")  # a reserved hostname
ductly.connect(8000, temporary=True)  # a fresh temporary URL
```

If the permanent URL is already served by another tunnel, a temporary URL is
used instead, and a `notice` event says so. {attr}`Tunnel.temporary
<ductly.Tunnel.temporary>` tells you which you got.

## The local address

The tunnel forwards to `127.0.0.1:<port>` unless you pass `host`:

```python
ductly.connect(8000, host="::1")  # IPv6 loopback
ductly.connect(8080, host="192.168.1.5")  # another machine on your network
```

## The tunnel

{class}`ductly.Tunnel` has:

`url`, `hostname`
: The public URL and its hostname.

`local_addr`
: The `host:port` the tunnel forwards to.

`state`
: `online`, `reconnecting` or `closed`.

`error`
: Why the tunnel closed, if it gave up; otherwise `None`.

`wait(timeout=None)`
: Block until the tunnel ends. Returns `False` if *timeout* seconds passed
  first.

`close()`
: Close the tunnel and free its hostname. Safe to call more than once.
  Leaving the `with` block calls it.

Without a `with` block, close the tunnel yourself, for example with
`atexit.register(tunnel.close)`.

(tunnels:events)=
## Events

Pass `on_event` to see what the tunnel is doing. It is called from a
background thread with `(kind, message)`:

```python
def on_event(kind: str, message: str) -> None:
    print(f"[{kind}] {message}")


tunnel = ductly.connect(8000, on_event=on_event)
```

| Kind | |
|---|---|
| `online` | The tunnel is up. |
| `reconnecting` | The connection dropped; reconnecting. |
| `reconnected` | Back online after a drop. |
| `moved` | Moved to a new conduit, without downtime. |
| `notice` | Something worth knowing, such as a temporary URL in place of the permanent one, or a conduit restart the tunnel is moving away from. |
| `warning` | Something went wrong, such as a failed reconnect attempt, but the tunnel hasn't given up. |
| `error` | The tunnel gave up. See {attr}`Tunnel.error <ductly.Tunnel.error>`. |
| `closed` | The tunnel closed. |

Without `on_event`, events go to the `ductly` logger: `warning`,
`reconnecting` and `error` at their own levels, the rest at `INFO`. An
exception raised by your handler is logged and doesn't stop the tunnel.

(tunnels:reconnects)=
## Reconnects

A dropped connection is retried, with backoff, forever by default; each
failed attempt emits a `warning` event. The tunnel gives up at once, whatever
`reconnect_attempts` says, when retrying can't help: the account or hostname
is blocked, the API key is rejected or missing, or the options are unusable.

To give up after a number of attempts, pass `reconnect_attempts`:

```python
tunnel = ductly.connect(8000, reconnect_attempts=5)
if not tunnel.wait():
    ...
print("Tunnel ended:", tunnel.error)
```

## Errors

Failing to open a tunnel raises a subclass of {class}`ductly.DuctlyError`;
see {doc}`errors`.

## Self-hosted Ductly

`portal_url`, `conduit`, `cacert` and `server_name` point the tunnel at a
self-hosted Ductly deployment. See {doc}`configuration`.
