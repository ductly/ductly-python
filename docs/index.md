# Ductly Python SDK

The official Python SDK for [Ductly](https://ductly.io): serve your app on a
public HTTPS URL straight from your Python process. Webhooks, OAuth callbacks,
mobile testing and demos work against your laptop, with no separate CLI to run.

```python
import ductly

with ductly.connect(8000) as tunnel:
    print("Public URL:", tunnel.url)
    tunnel.wait()
```

Every framework integration is an extra of the `ductly` package, with its own
install target:

| Framework  | Install                         | Guide |
|------------|---------------------------------|-------|
| Django     | `pip install "ductly[django]"`  | {doc}`django` |
| Flask      | `pip install "ductly[flask]"`   | {doc}`flask` |
| FastAPI    | `pip install "ductly[fastapi]"` | {doc}`fastapi` (also any Starlette app) |
| Other ASGI | `pip install ductly`            | {doc}`asyncio` |
| Any other  | `pip install ductly`            | {doc}`tunnels` |

Every install also includes the full Ductly CLI as the `ductly` command (see
{doc}`cli`).

```{toctree}
:caption: Getting started
:hidden:
:maxdepth: 2

installation
signing-in
```

```{toctree}
:caption: Frameworks
:hidden:
:maxdepth: 2

django
flask
fastapi
```

```{toctree}
:caption: Python API
:hidden:
:maxdepth: 2

tunnels
asyncio
errors
```

```{toctree}
:caption: Reference
:hidden:
:maxdepth: 2

configuration
cli
api
how-it-works
changelog
```
