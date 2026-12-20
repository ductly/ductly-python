from __future__ import annotations

import threading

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
    import ductly_core

    core.open_error = ductly_core.AuthRequiredError("sign in first")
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


def test_cli_login_with_key(core: State, monkeypatch: pytest.MonkeyPatch) -> None:
    import io

    from ductly.__main__ import main

    monkeypatch.setattr("sys.stdin", io.StringIO("dk_live_123\n"))
    assert main(["login", "--with-key"]) == 0
    assert core.saved_keys == [("dk_live_123", None)]


def test_cli_http_reports_auth_required(core: State, capsys: pytest.CaptureFixture[str]) -> None:
    import ductly_core

    from ductly.__main__ import main

    core.open_error = ductly_core.AuthRequiredError("A Ductly account is required")
    assert main(["http", "8000"]) == 1
    assert "python -m ductly login" in capsys.readouterr().err
