from __future__ import annotations

import sys
import threading
from pathlib import Path

import pytest

import ductly
from tests.fake_core import State


def test_connect_opens_the_local_port_with_defaults(core: State) -> None:
    with ductly.connect(8000) as tunnel:
        assert tunnel.url == "https://quiet-river.via.ductly.io"
        assert tunnel.hostname == "quiet-river.via.ductly.io"
        assert tunnel.local_addr == "127.0.0.1:8000"
        assert tunnel.state == "online"
        assert not tunnel.temporary
    opened = core.opened[0]
    assert opened["local_addr"] == "127.0.0.1:8000"
    assert opened["hostname"] is None and opened["temporary"] is False
    assert opened["reconnect_attempts"] == 0
    assert core.tunnels[0].close_calls == 1


def test_ipv6_host_is_bracketed(core: State) -> None:
    ductly.connect(9000, host="::1").close()
    assert core.opened[0]["local_addr"] == "[::1]:9000"


@pytest.mark.parametrize("port", [0, 65536, -1])
def test_bad_port(port: int) -> None:
    with pytest.raises(ValueError):
        ductly.connect(port)


def test_options_pass_through(core: State) -> None:
    ductly.connect(
        5000, hostname="api.example.com", api_key="k", portal_url="https://app.x", cacert="/ca.pem"
    ).close()
    opened = core.opened[0]
    assert opened["hostname"] == "api.example.com"
    assert opened["api_key"] == "k"
    assert opened["portal_url"] == "https://app.x"
    assert opened["cacert"] == "/ca.pem"


def test_events_reach_the_handler_until_closed(core: State) -> None:
    seen: list[tuple[str, str]] = []
    done = threading.Event()

    def on_event(kind: str, message: str) -> None:
        seen.append((kind, message))
        if kind == "closed":
            done.set()

    tunnel = ductly.connect(8000, on_event=on_event)
    core.tunnels[0].push("reconnecting", "connection lost; reconnecting…")
    tunnel.close()
    tunnel.close()  # idempotent
    assert done.wait(2)
    assert [k for k, _ in seen] == ["online", "reconnecting", "closed"]
    assert core.tunnels[0].close_calls == 1


def test_a_failing_handler_does_not_stop_events(core: State) -> None:
    seen: list[str] = []
    done = threading.Event()

    def on_event(kind: str, message: str) -> None:
        seen.append(kind)
        if kind == "online":
            raise RuntimeError("boom")
        if kind == "closed":
            done.set()

    tunnel = ductly.connect(8000, on_event=on_event)
    tunnel.close()
    assert done.wait(2)
    assert seen == ["online", "closed"]


def test_core_errors_propagate(core: State) -> None:
    from ductly import _native

    core.open_error = _native.AuthRequiredError("sign in first")
    with pytest.raises(ductly.AuthRequiredError) as info:
        ductly.connect(8000)
    assert info.value.kind == "auth_required"


def test_login_prints_url_and_saves(core: State, capsys: pytest.CaptureFixture[str]) -> None:
    core.signed_in = False
    assert not ductly.is_signed_in()
    path = ductly.login(open_browser=False)
    out = capsys.readouterr().out
    assert "https://app.ductly.io/oauth/authorize?fake=1" in out
    assert path.endswith("config.json")
    assert ductly.is_signed_in()


@pytest.mark.skipif(sys.platform == "win32", reason="uses a shell script as the binary")
def test_cli_runs_the_bundled_binary(
    core: State, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from ductly import cli

    monkeypatch.delenv("DUCTLY_BINARY", raising=False)
    monkeypatch.setattr(cli, "BIN_DIR", tmp_path)
    script = tmp_path / "ductly"
    script.write_text('#!/bin/sh\necho "$@" > "$(dirname "$0")/args"\nexit 3\n')
    script.chmod(0o644)  # the exec bit is restored on use
    assert cli.main(["http", "8000", "--hostname", "x.example"]) == 3
    assert (tmp_path / "args").read_text() == "http 8000 --hostname x.example\n"


def test_cli_binary_override(core: State, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from ductly import cli
    from ductly.cli import binary_path

    monkeypatch.delenv("DUCTLY_BINARY", raising=False)
    monkeypatch.setattr(cli, "BIN_DIR", tmp_path)
    (tmp_path / cli._EXE).write_text("")
    assert binary_path() == str(tmp_path / cli._EXE)
    monkeypatch.setenv("DUCTLY_BINARY", str(tmp_path / "mine"))
    assert binary_path() == str(tmp_path / "mine")


def test_cli_without_a_bundled_binary(
    core: State,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    from ductly import cli
    from ductly.cli import main

    monkeypatch.delenv("DUCTLY_BINARY", raising=False)
    monkeypatch.setattr(cli, "BIN_DIR", tmp_path)
    assert main(["--version"]) == 127
    assert "no bundled Ductly CLI" in capsys.readouterr().err


def test_console_script_execs(core: State, monkeypatch: pytest.MonkeyPatch) -> None:
    import os

    from ductly import cli

    monkeypatch.setenv("DUCTLY_BINARY", "/bundled/ductly")
    calls: list[tuple[str, list[str]]] = []
    monkeypatch.setattr(os, "execv", lambda path, args: calls.append((path, args)))
    monkeypatch.setattr("sys.argv", ["ductly", "auth", "login"])
    monkeypatch.setattr("sys.platform", "linux")
    cli.main()
    assert calls == [("/bundled/ductly", ["/bundled/ductly", "auth", "login"])]
