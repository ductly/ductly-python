from __future__ import annotations

import asyncio
import os
import sys
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import pytest
import uvicorn
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.middleware.trustedhost import TrustedHostMiddleware
from uvicorn.lifespan.on import LifespanOn

import ductly.fastapi
from ductly.fastapi import PUBLIC_URL_ENV, Ductly
from ductly.fastapi._integration import _CLI_DECIDED_ENV
from tests.fake_core import State

APP_FILE = str(Path(__file__).parent / "fastapi_project" / "main.py")
ENV = (
    PUBLIC_URL_ENV,
    _CLI_DECIDED_ENV,
    "DUCTLY_ENABLED",
    "DUCTLY_TEMPORARY",
    "DUCTLY_HOSTNAME",
    "DUCTLY_API_KEY",
    "DUCTLY_CONDUIT",
)


@pytest.fixture(autouse=True)
def clean_env() -> Iterator[None]:
    saved = {name: os.environ.pop(name, None) for name in ENV}
    yield
    for name, value in saved.items():
        os.environ.pop(name, None)
        if value is not None:
            os.environ[name] = value


def make_app(**options: Any) -> FastAPI:
    seen: dict[str, Any] = {}

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[dict[str, Any]]:
        seen["startup_url"] = ductly.fastapi.public_url()
        yield {"from_app": True}
        seen["shutdown"] = True

    app = FastAPI(lifespan=lifespan)
    app.state.seen = seen
    Ductly(app, **options)

    @app.get("/")
    def root() -> dict[str, str | None]:
        return {"public_url": ductly.fastapi.public_url()}

    return app


def run_under_uvicorn(app: FastAPI, **config: Any) -> dict[str, Any]:
    """Run the app's lifespan the way a uvicorn server does, and report."""
    cfg = uvicorn.Config(app, log_level="warning", **config)
    cfg.load()
    lifespan = LifespanOn(cfg)
    report: dict[str, Any] = {}

    async def main() -> None:
        await lifespan.startup()
        assert not lifespan.startup_failed
        report["url_while_running"] = ductly.fastapi.public_url()
        report["state"] = dict(lifespan.state)
        await lifespan.shutdown()

    asyncio.run(main())
    report["url_after"] = ductly.fastapi.public_url()
    return report


# -- Under uvicorn (the lifespan path) ------------------------------------------


def test_uvicorn_reload_opens_a_tunnel_for_the_server(core: State) -> None:
    app = make_app()
    report = run_under_uvicorn(app, host="127.0.0.1", port=8123, reload=True)
    assert core.opened[0]["local_addr"] == "127.0.0.1:8123"
    assert report["url_while_running"] == "https://quiet-river.via.ductly.io"
    # Opened before the app's own startup, so it can use the URL.
    assert app.state.seen["startup_url"] == "https://quiet-river.via.ductly.io"
    # The app's lifespan state passes through.
    assert report["state"] == {"from_app": True}
    # Closed at shutdown, after the app's own shutdown.
    assert app.state.seen["shutdown"] is True
    assert core.tunnels[0].state == "closed"
    assert report["url_after"] is None


def test_uvicorn_without_reload_is_production(core: State) -> None:
    report = run_under_uvicorn(make_app(), port=8124)
    assert not core.opened and report["url_while_running"] is None


def test_enabled_true_opens_without_reload(core: State) -> None:
    run_under_uvicorn(make_app(enabled=True), port=8125)
    assert core.opened[0]["local_addr"] == "127.0.0.1:8125"


def test_enabled_from_environment(core: State, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DUCTLY_ENABLED", "1")
    run_under_uvicorn(make_app(), port=8126)
    assert len(core.opened) == 1


def test_disabled_from_environment(core: State, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DUCTLY_ENABLED", "false")
    run_under_uvicorn(make_app(), port=8127, reload=True)
    assert not core.opened


def test_enabled_false_wins_over_reload(core: State) -> None:
    run_under_uvicorn(make_app(enabled=False), port=8128, reload=True)
    assert not core.opened


@pytest.mark.parametrize(
    ("host", "dialled"),
    [("0.0.0.0", "127.0.0.1:8129"), ("::", "[::1]:8129"), ("localhost", "localhost:8129")],
)
def test_bind_address_to_dial(core: State, host: str, dialled: str) -> None:
    run_under_uvicorn(make_app(), host=host, port=8129, reload=True)
    assert core.opened[0]["local_addr"] == dialled


def test_port_option_overrides_the_server(core: State) -> None:
    run_under_uvicorn(make_app(port=9999), port=8130, reload=True)
    assert core.opened[0]["local_addr"] == "127.0.0.1:9999"


def test_unix_socket_and_port_zero_have_no_tunnel(
    core: State, capsys: pytest.CaptureFixture[str]
) -> None:
    run_under_uvicorn(make_app(), uds="/tmp/app.sock", reload=True)
    run_under_uvicorn(make_app(), port=0, reload=True)
    assert not core.opened
    err = capsys.readouterr().err
    assert "Unix socket" in err and "port 0" in err


def test_options_and_environment_reach_the_core(
    core: State, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DUCTLY_TEMPORARY", "1")
    monkeypatch.setenv("DUCTLY_CONDUIT", "out.example.net:443")
    monkeypatch.setenv("DUCTLY_HOSTNAME", "ignored.example.com")
    run_under_uvicorn(make_app(hostname="api.example.com", api_key="k"), port=8131, reload=True)
    opened = core.opened[0]
    assert opened["hostname"] == "api.example.com"
    assert opened["api_key"] == "k"
    assert opened["temporary"] is True
    assert opened["conduit"] == "out.example.net:443"
    assert opened["portal_url"] is None


def test_tunnel_failure_still_serves_locally(
    core: State, capsys: pytest.CaptureFixture[str]
) -> None:
    from ductly import _native

    core.open_error = _native.ConcurrentLimitError("connection limit reached")
    report = run_under_uvicorn(make_app(), port=8132, reload=True)
    assert report["url_while_running"] is None
    assert "connection limit reached" in capsys.readouterr().err


def test_not_signed_in_without_a_terminal(
    core: State, capsys: pytest.CaptureFixture[str]
) -> None:
    core.signed_in = False
    run_under_uvicorn(make_app(), port=8133, reload=True)
    assert not core.opened and not core.logins
    assert "ductly auth login" in capsys.readouterr().err


def test_not_signed_in_at_a_terminal_signs_in(
    core: State, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    core.signed_in = False
    monkeypatch.setattr("ductly.auth.webbrowser.open", lambda url: True)
    monkeypatch.setattr("sys.stdin.isatty", lambda: True, raising=False)
    monkeypatch.setattr("sys.stdout.isatty", lambda: True, raising=False)
    run_under_uvicorn(make_app(), port=8134, reload=True)
    assert core.logins == [None]
    assert core.opened and "oauth/authorize" in capsys.readouterr().out


def test_server_process_uses_the_tunnel_of_the_cli_process(core: State) -> None:
    # What a reloaded server process inherits from `fastapi dev`.
    os.environ[_CLI_DECIDED_ENV] = "1"
    os.environ[PUBLIC_URL_ENV] = "https://from-cli.via.ductly.io"
    app = make_app()
    report = run_under_uvicorn(app, port=8135, reload=True)
    assert not core.opened
    assert app.state.seen["startup_url"] == "https://from-cli.via.ductly.io"
    assert report["url_after"] == "https://from-cli.via.ductly.io"  # not ours to clear


def test_server_process_does_not_retry_what_the_cli_process_decided(core: State) -> None:
    os.environ[_CLI_DECIDED_ENV] = "1"  # e.g. the tunnel failed, or DUCTLY_ENABLED=0
    run_under_uvicorn(make_app(), port=8136, reload=True)
    assert not core.opened


# -- Trusted hosts ---------------------------------------------------------------


def test_public_host_joins_trusted_host_middleware(core: State) -> None:
    app = make_app(enabled=True)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost"])
    run_under_uvicorn(app, port=8137)
    with TestClient(app) as client:  # a fresh lifespan: same process, same stack
        pass
    del client
    client = TestClient(app)
    assert client.get("/", headers={"Host": "quiet-river.via.ductly.io"}).status_code == 200
    assert client.get("/", headers={"Host": "evil.example.com"}).status_code == 400


def test_trusted_host_wildcard_left_alone(core: State) -> None:
    app = make_app(enabled=True)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["*"])
    run_under_uvicorn(app, port=8138)
    layer: Any = app.middleware_stack
    while not isinstance(layer, TrustedHostMiddleware):
        layer = layer.app
    assert layer.allowed_hosts == ["*"]


# -- Other servers -----------------------------------------------------------------


def test_other_servers_are_production_by_default(core: State) -> None:
    with TestClient(make_app()) as client:
        assert client.get("/").json() == {"public_url": None}
    assert not core.opened


def test_other_servers_need_a_port(core: State, capsys: pytest.CaptureFixture[str]) -> None:
    with TestClient(make_app(enabled=True)):
        pass
    assert not core.opened
    assert "Ductly(app, port=...)" in capsys.readouterr().err

    with TestClient(make_app(enabled=True, port=8139)) as client:
        assert client.get("/").json() == {"public_url": "https://quiet-river.via.ductly.io"}
    assert core.opened[0]["local_addr"] == "127.0.0.1:8139"


def test_works_with_plain_starlette(core: State) -> None:
    from starlette.applications import Starlette

    app = Starlette()
    Ductly(app, enabled=True, port=8140)
    with TestClient(app):
        assert ductly.fastapi.public_url() == "https://quiet-river.via.ductly.io"
    assert ductly.fastapi.public_url() is None


# -- Under `fastapi dev` / `fastapi run` (the CLI process) ----------------------------


@pytest.fixture
def fastapi_cli(core: State, monkeypatch: pytest.MonkeyPatch) -> Iterator[list[dict[str, Any]]]:
    """Run the real FastAPI CLI on tests/fastapi_project, with uvicorn stubbed out."""
    calls: list[dict[str, Any]] = []

    def fake_run(app: Any, **kwargs: Any) -> None:
        calls.append(
            {
                "app": app,
                **kwargs,
                "public_url": ductly.fastapi.public_url(),
                "tunnel_states": [t.state for t in core.tunnels],
            }
        )

    monkeypatch.setattr(uvicorn, "run", fake_run)
    # The CLI imports the app's module; make every test import it afresh.
    for name in [n for n in sys.modules if n.endswith("fastapi_project.main")]:
        monkeypatch.delitem(sys.modules, name)
    yield calls
    for name in [n for n in sys.modules if n.endswith("fastapi_project.main")]:
        del sys.modules[name]


def run_fastapi(*args: str) -> None:
    from fastapi_cli.cli import app as cli

    try:
        cli(args=list(args), prog_name="fastapi")
    except SystemExit as exc:
        assert exc.code in (0, None), f"exited with {exc.code}"


def test_fastapi_dev_opens_the_tunnel_in_the_cli_process(
    core: State, fastapi_cli: list[dict[str, Any]], capsys: pytest.CaptureFixture[str]
) -> None:
    run_fastapi("dev", APP_FILE, "--port", "8141")
    assert core.opened[0]["local_addr"] == "127.0.0.1:8141"
    # Before uvicorn started: reload and worker processes inherit the URL.
    [call] = fastapi_cli
    assert call["reload"] is True
    assert call["tunnel_states"] == ["online"]
    assert call["public_url"] == "https://quiet-river.via.ductly.io"
    assert os.environ[_CLI_DECIDED_ENV] == "1"
    assert "Ductly: serving https://quiet-river.via.ductly.io" in capsys.readouterr().out


def test_fastapi_dev_host(core: State, fastapi_cli: list[dict[str, Any]]) -> None:
    run_fastapi("dev", APP_FILE, "--host", "0.0.0.0", "--port", "8142")
    assert core.opened[0]["local_addr"] == "127.0.0.1:8142"


def test_fastapi_dev_disabled(
    core: State, fastapi_cli: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DUCTLY_ENABLED", "0")
    run_fastapi("dev", APP_FILE)
    assert fastapi_cli and not core.opened
    # ...and the server processes won't open one either.
    assert os.environ[_CLI_DECIDED_ENV] == "1"


def test_fastapi_run_is_production(core: State, fastapi_cli: list[dict[str, Any]]) -> None:
    run_fastapi("run", APP_FILE, "--port", "8143")
    assert fastapi_cli and not core.opened


def test_fastapi_run_enabled(
    core: State, fastapi_cli: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DUCTLY_ENABLED", "1")
    run_fastapi("run", APP_FILE, "--port", "8144")
    assert core.opened[0]["local_addr"] == "127.0.0.1:8144"


def test_cli_process_sign_in_at_a_terminal(
    core: State, fastapi_cli: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    core.signed_in = False
    monkeypatch.setattr("ductly.auth.webbrowser.open", lambda url: True)
    monkeypatch.setattr("sys.stdin.isatty", lambda: True, raising=False)
    monkeypatch.setattr("sys.stdout.isatty", lambda: True, raising=False)
    run_fastapi("dev", APP_FILE)
    assert core.logins == [None] and core.opened


def test_cli_process_tunnel_failure(
    core: State, fastapi_cli: list[dict[str, Any]], capsys: pytest.CaptureFixture[str]
) -> None:
    from ductly import _native

    core.open_error = _native.ConcurrentLimitError("connection limit reached")
    run_fastapi("dev", APP_FILE)
    assert fastapi_cli[0]["public_url"] is None
    assert "connection limit reached" in capsys.readouterr().err


def test_importing_the_app_elsewhere_opens_nothing(core: State) -> None:
    app = make_app()  # e.g. under tests, gunicorn or a script
    assert not core.opened and app.router.lifespan_context is not None
    assert _CLI_DECIDED_ENV not in os.environ


@pytest.mark.parametrize(
    ("url", "host"),
    [
        (None, None),
        ("", None),
        ("https://quiet-river.via.ductly.io", "quiet-river.via.ductly.io"),
        ("https://api.example.com/", "api.example.com"),
    ],
)
def test_public_url_helpers(
    monkeypatch: pytest.MonkeyPatch, url: str | None, host: str | None
) -> None:
    if url is not None:
        monkeypatch.setenv(PUBLIC_URL_ENV, url)
    assert ductly.fastapi.public_host() == host
    assert ductly.fastapi.public_url() == (url or None)
