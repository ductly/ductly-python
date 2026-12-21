# ASGI apps and asyncio

{func}`ductly.aconnect` is the native asyncio twin of {func}`ductly.connect`:
opening, waiting and closing are awaitables on the running loop (asyncio or
uvloop), so nothing blocks the event loop. It takes the same options.

For FastAPI and Starlette, [`Ductly(app)`](fastapi.md) does this for you. To
manage the tunnel yourself, or for another ASGI framework, open it from the
app's lifespan:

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

## Awaiting instead of `async with`

`await ductly.aconnect(port)` returns an {class}`ductly.AsyncTunnel`, which
you close yourself:

```python
tunnel = await ductly.aconnect(8000)
try:
    print(tunnel.url, tunnel.state)
    await tunnel.wait()
finally:
    await tunnel.close()
```

`AsyncTunnel` has the same properties as {class}`ductly.Tunnel` (`url`,
`hostname`, `local_addr`, `temporary`, `state`, `error`). Its `wait()` takes
no timeout: use `asyncio.wait_for()` or `asyncio.timeout()`.

## Events

`on_event` may be a plain function or a coroutine function. Either way it
runs on the event loop that opened the tunnel:

```python
async def on_event(kind: str, message: str) -> None:
    await notify_slack(f"tunnel {kind}: {message}")


async with ductly.aconnect(8000, on_event=on_event) as tunnel:
    ...
```

See {ref}`the list of event kinds <tunnels:events>`.

## Cancellation

Cancelling an `await` cancels that operation, except `close()`, which always
completes: the tunnel still closes if the task awaiting it is cancelled.

## Notes for uvicorn

- uvicorn runs the lifespan before it binds its port, so a request in the
  first few milliseconds can get Ductly's "nothing answered" page.
- Under `uvicorn --reload` the lifespan runs again after each reload, so the
  tunnel reconnects (on the same URL) each time.

## Signing in

`await ductly.alogin()` signs in through the browser without blocking the
loop. See {doc}`signing-in`.
