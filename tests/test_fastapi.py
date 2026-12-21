from __future__ import annotations

import importlib
import inspect
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import uvicorn

import ductly.fastapi
from ductly.fastapi import PUBLIC_URL_ENV
from ductly.fastapi._cli import main
from tests.fake_core import State

uvicorn_main = importlib.import_module("uvicorn.main")
APP_FILE = str(Path(__file__).parent / "fastapi_project" / "main.py")


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(PUBLIC_URL_ENV, raising=False)
    for name in ("DUCTLY_ENABLED", "DUCTLY_TEMPORARY", "DUCTLY_HOSTNAME", "DUCTLY_API_KEY"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def served(core: State, monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """Stub out uvicorn's server; record how it was started and what it saw."""
    calls: list[dict[str, Any]] = []
    real_run = uvicorn_main.run

    def fake_run(*args: Any, **kwargs: Any) -> None:
        bound = inspect.signature(real_run).bind(*args, **kwargs)
        calls.append(
            {
                **bound.arguments,
                "public_url": ductly.fastapi.public_url(),
                "tunnel_states": [t.state for t in core.tunnels],
            }
        )

    fake_run.__signature__ = inspect.signature(real_run)  # type: ignore[attr-defined]
    monkeypatch.setattr(uvicorn, "run", fake_run)
    monkeypatch.setattr(uvicorn_main, "run", fake_run)
    return calls


def run_cli(*args: str) -> None:
    try:
        main(list(args))
    except SystemExit as exc:
        assert exc.code in (0, None), f"exited with {exc.code}"


def test_fastapi_dev_opens_a_tunnel_for_the_server(
    core: State, served: list[dict[str, Any]], capsys: pytest.CaptureFixture[str]
) -> None:
    run_cli("dev", APP_FILE, "--port", "8123")
    assert len(served) == 1
    assert served[0]["port"] == 8123 and served[0]["reload"] is True
    assert core.opened[0]["local_addr"] == "127.0.0.1:8123"
    # The server ran while the tunnel was up, and knew its URL.
    assert served[0]["tunnel_states"] == ["online"]
    assert served[0]["public_url"] == "https://quiet-river.via.ductly.io"
    assert "Ductly: serving https://quiet-river.via.ductly.io" in capsys.readouterr().out
    # Closed when the server stopped.
    assert core.tunnels[0].state == "closed"
    assert PUBLIC_URL_ENV not in os.environ


def test_uvicorn_is_patched_only_while_running(served: list[dict[str, Any]]) -> None:
    before = (uvicorn.run, uvicorn_main.run)
    run_cli("dev", APP_FILE)
    assert (uvicorn.run, uvicorn_main.run) == before


def test_fastapi_run_binds_all_interfaces_and_dials_loopback(
    core: State, served: list[dict[str, Any]]
) -> None:
    run_cli("run", APP_FILE, "--port", "8124")
    assert served[0]["host"] == "0.0.0.0"
    assert core.opened[0]["local_addr"] == "127.0.0.1:8124"


def test_uvicorn_command(core: State, served: list[dict[str, Any]]) -> None:
    run_cli("uvicorn", "tests.fastapi_project.main:app", "--reload", "--port", "8125")
    assert served[0]["app"] == "tests.fastapi_project.main:app"
    assert served[0]["reload"] is True
    assert core.opened[0]["local_addr"] == "127.0.0.1:8125"


def test_uvicorn_default_port(core: State, served: list[dict[str, Any]]) -> None:
    run_cli("uvicorn", "tests.fastapi_project.main:app")
    assert core.opened[0]["local_addr"] == "127.0.0.1:8000"


def test_ipv6_any_dials_ipv6_loopback(core: State, served: list[dict[str, Any]]) -> None:
    run_cli("uvicorn", "tests.fastapi_project.main:app", "--host", "::", "--port", "8126")
    assert core.opened[0]["local_addr"] == "[::1]:8126"


def test_unix_socket_has_no_tunnel(
    core: State, served: list[dict[str, Any]], capsys: pytest.CaptureFixture[str]
) -> None:
    run_cli("uvicorn", "tests.fastapi_project.main:app", "--uds", "/tmp/app.sock")
    assert served and not core.opened
    assert "Unix socket" in capsys.readouterr().err


@pytest.mark.parametrize("position", ["first", "last"])
def test_no_ductly_flag(core: State, served: list[dict[str, Any]], position: str) -> None:
    args = ["dev", APP_FILE]
    args = ["--no-ductly", *args] if position == "first" else [*args, "--no-ductly"]
    run_cli(*args)
    assert served and not core.opened
    assert served[0]["public_url"] is None


def test_disabled_by_environment_unless_flag(
    core: State, served: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DUCTLY_ENABLED", "false")
    run_cli("dev", APP_FILE)
    assert not core.opened
    run_cli("--ductly", "dev", APP_FILE)
    assert len(core.opened) == 1


def test_both_flags_is_an_error(served: list[dict[str, Any]]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--ductly", "--no-ductly", "dev", APP_FILE])
    assert exc.value.code == 2
    assert not served


def test_environment_reaches_the_core(
    core: State, served: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DUCTLY_HOSTNAME", "api.example.com")
    monkeypatch.setenv("DUCTLY_API_KEY", "k")
    monkeypatch.setenv("DUCTLY_TEMPORARY", "1")
    monkeypatch.setenv("DUCTLY_CONDUIT", "out.example.net:443")
    run_cli("dev", APP_FILE)
    opened = core.opened[0]
    assert opened["hostname"] == "api.example.com"
    assert opened["api_key"] == "k"
    assert opened["temporary"] is True
    assert opened["conduit"] == "out.example.net:443"
    assert opened["portal_url"] is None
    assert served[0]["public_url"] == "https://api.example.com"


def test_tunnel_failure_still_serves_locally(
    core: State, served: list[dict[str, Any]], capsys: pytest.CaptureFixture[str]
) -> None:
    from ductly import _native

    core.open_error = _native.ConcurrentLimitError("connection limit reached")
    run_cli("dev", APP_FILE)
    assert served and served[0]["public_url"] is None
    assert "connection limit reached" in capsys.readouterr().err


def test_not_signed_in_without_a_terminal(
    core: State, served: list[dict[str, Any]], capsys: pytest.CaptureFixture[str]
) -> None:
    core.signed_in = False
    run_cli("dev", APP_FILE)
    assert served and not core.opened and not core.logins
    assert "ductly auth login" in capsys.readouterr().err


def test_not_signed_in_at_a_terminal_signs_in(
    core: State,
    served: list[dict[str, Any]],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    core.signed_in = False
    monkeypatch.setattr("ductly.auth.webbrowser.open", lambda url: True)
    monkeypatch.setattr("sys.stdin.isatty", lambda: True, raising=False)
    monkeypatch.setattr("sys.stdout.isatty", lambda: True, raising=False)
    run_cli("dev", APP_FILE)
    assert core.logins == [None]
    assert core.opened and "oauth/authorize" in capsys.readouterr().out


def test_help_runs_nothing(
    core: State, served: list[dict[str, Any]], capsys: pytest.CaptureFixture[str]
) -> None:
    main([])
    assert "python -m ductly.fastapi dev main.py" in capsys.readouterr().out
    assert not served and not core.opened


def test_other_fastapi_commands_pass_through(
    core: State, served: list[dict[str, Any]], capsys: pytest.CaptureFixture[str]
) -> None:
    run_cli("--help")
    run_cli("dev", "--help")
    assert "--reload" in capsys.readouterr().out
    assert not served and not core.opened


def test_missing_fastapi_cli(served: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "fastapi_cli.cli", None)
    with pytest.raises(SystemExit) as exc:
        main(["dev", APP_FILE])
    assert exc.value.code == 2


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


def test_python_dash_m_entry_point() -> None:
    # The real native core is absent in a checkout, so only --help can run.
    env = {**os.environ, "PYTHONPATH": str(Path(__file__).parent.parent / "src")}
    result = subprocess.run(
        [sys.executable, "-m", "ductly.fastapi", "--help"],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert "usage: python -m ductly.fastapi" in result.stdout or "native core" in result.stderr


def test_wrapped_run_passes_through_return_and_args(
    core: State, monkeypatch: pytest.MonkeyPatch
) -> None:
    from ductly.fastapi._cli import _wrap

    def run(app: Any, *, host: str = "127.0.0.1", port: int = 8000) -> str:
        return f"{app}@{host}:{port}"

    wrapped: Callable[..., Any] = _wrap(run)
    assert wrapped("a", port=9001) == "a@127.0.0.1:9001"
    assert core.opened[0]["local_addr"] == "127.0.0.1:9001"
