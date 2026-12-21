from __future__ import annotations

import os
from collections.abc import Iterator
from typing import Any

import flask.cli
import pytest
import werkzeug.serving
from click.testing import CliRunner, Result
from flask import Flask

import ductly.flask
from ductly.flask import PUBLIC_URL_ENV, Ductly
from ductly.flask import _ext as ext
from tests.fake_core import State


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(PUBLIC_URL_ENV, raising=False)
    monkeypatch.delenv("WERKZEUG_RUN_MAIN", raising=False)
    monkeypatch.delenv("FLASK_RUN_FROM_CLI", raising=False)
    for name in ("DUCTLY_ENABLED", "DUCTLY_TEMPORARY", "DUCTLY_HOSTNAME", "DUCTLY_API_KEY"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def served(core: State, monkeypatch: pytest.MonkeyPatch) -> Iterator[list[dict[str, Any]]]:
    """Stub out the development server; record how it was started and what it saw."""
    calls: list[dict[str, Any]] = []

    def fake_run_simple(hostname: str, port: int, application: Any, **kwargs: Any) -> None:
        calls.append(
            {
                "hostname": hostname,
                "port": port,
                "application": application,
                **kwargs,
                "public_url": ductly.flask.public_url(),
                "tunnel_states": [t.state for t in core.tunnels],
            }
        )

    monkeypatch.setattr(ext, "_real_run_simple", fake_run_simple)
    yield calls


def make_app(**config: Any) -> Flask:
    app = Flask(__name__)
    app.config.update(config)
    Ductly(app)

    @app.get("/")
    def index() -> str:
        return "hello"

    return app


def flask_cli(app: Flask, *args: str) -> Result:
    """Run the `flask` command, as `flask --app <app> ...` would."""
    group = flask.cli.FlaskGroup(create_app=lambda: app, load_dotenv=False)
    return CliRunner().invoke(group, list(args))


def flask_run(app: Flask, *args: str) -> tuple[str, str]:
    result = flask_cli(app, "run", *args)
    assert result.exit_code == 0, result.output
    return result.stdout, result.stderr


def test_flask_run_opens_a_tunnel_for_the_server(core: State, served: list[dict[str, Any]]) -> None:
    app = make_app()
    out, _ = flask_run(app, "--port", "8123")
    assert len(served) == 1 and served[0]["application"] is app
    assert core.opened[0]["local_addr"] == "127.0.0.1:8123"
    # The server ran while the tunnel was up, and knew its URL.
    assert served[0]["tunnel_states"] == ["online"]
    assert served[0]["public_url"] == "https://quiet-river.via.ductly.io"
    assert "Ductly: serving https://quiet-river.via.ductly.io" in out
    # Closed when the server stopped.
    assert core.tunnels[0].state == "closed"
    assert PUBLIC_URL_ENV not in os.environ


def test_run_simple_is_wrapped_where_flask_looks_it_up() -> None:
    make_app()
    assert werkzeug.serving.run_simple is ext._run_simple
    assert flask.cli.run_simple is ext._run_simple  # type: ignore[attr-defined]
    make_app()  # idempotent
    assert ext._real_run_simple is not ext._run_simple


def test_app_run(core: State, served: list[dict[str, Any]]) -> None:
    app = make_app()
    app.run(port=8124, use_reloader=True)
    assert served[0]["use_reloader"] is True
    assert core.opened[0]["local_addr"] == "127.0.0.1:8124"


def test_reload_and_debug_options_pass_through(core: State, served: list[dict[str, Any]]) -> None:
    app = make_app()
    result = flask_cli(app, "--debug", "run", "--port", "8125")
    assert result.exit_code == 0, result.output
    assert served[0]["use_reloader"] is True and served[0]["use_debugger"] is True
    assert len(core.opened) == 1


def test_all_interfaces_dials_loopback(core: State, served: list[dict[str, Any]]) -> None:
    flask_run(make_app(), "--host", "0.0.0.0", "--port", "8126")
    assert core.opened[0]["local_addr"] == "127.0.0.1:8126"


def test_ipv6_any_dials_ipv6_loopback(core: State, served: list[dict[str, Any]]) -> None:
    flask_run(make_app(), "--host", "::", "--port", "8127")
    assert core.opened[0]["local_addr"] == "[::1]:8127"


def test_unix_socket_has_no_tunnel(core: State, served: list[dict[str, Any]]) -> None:
    _, err = flask_run(make_app(), "--host", "unix:///tmp/app.sock")
    assert served and not core.opened
    assert "Unix socket" in err


def test_port_zero_has_no_tunnel(core: State, served: list[dict[str, Any]]) -> None:
    make_app().run(port=0)
    assert served and not core.opened


def test_reloaded_child_does_not_open_another_tunnel(
    core: State, served: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("WERKZEUG_RUN_MAIN", "true")
    flask_run(make_app())
    assert served and not core.opened


def test_apps_without_the_extension_get_no_tunnel(
    core: State, served: list[dict[str, Any]]
) -> None:
    make_app()  # installs the wrapper
    plain = Flask("plain")
    result = flask_cli(plain, "run")
    assert result.exit_code == 0, result.output
    assert served[0]["application"] is plain and not core.opened


def test_disabled_by_config(core: State, served: list[dict[str, Any]]) -> None:
    flask_run(make_app(DUCTLY_ENABLED=False))
    assert served and not core.opened


def test_disabled_by_environment(
    core: State, served: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DUCTLY_ENABLED", "0")
    flask_run(make_app())
    assert served and not core.opened


def test_config_and_environment_reach_the_core(
    core: State, served: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DUCTLY_TEMPORARY", "1")
    monkeypatch.setenv("DUCTLY_CONDUIT", "out.example.net:443")
    app = make_app(
        DUCTLY_HOSTNAME="api.example.com",
        DUCTLY_API_KEY="k",
        DUCTLY_PORTAL_URL="https://app.example.net",
    )
    flask_run(app)
    opened = core.opened[0]
    assert opened["hostname"] == "api.example.com"
    assert opened["api_key"] == "k"
    assert opened["temporary"] is True
    assert opened["conduit"] == "out.example.net:443"
    assert opened["portal_url"] == "https://app.example.net"
    assert opened["server_name"] is None


def test_tunnel_failure_still_serves_locally(core: State, served: list[dict[str, Any]]) -> None:
    from ductly import _native

    core.open_error = _native.ConcurrentLimitError("connection limit reached")
    _, err = flask_run(make_app())
    assert served and served[0]["public_url"] is None
    assert "connection limit reached" in err


def test_not_signed_in_without_a_terminal(core: State, served: list[dict[str, Any]]) -> None:
    core.signed_in = False
    _, err = flask_run(make_app())
    assert served and not core.opened and not core.logins
    assert "ductly auth login" in err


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
    make_app().run(port=8128)
    assert core.logins == [None]
    assert core.opened and "oauth/authorize" in capsys.readouterr().out


def test_trusted_hosts_gets_the_public_host(core: State, served: list[dict[str, Any]]) -> None:
    app = make_app(TRUSTED_HOSTS=["localhost"])
    app.run(port=8129, use_reloader=False)
    assert app.config["TRUSTED_HOSTS"] == ["localhost", "quiet-river.via.ductly.io"]
    response = app.test_client().get("/", headers={"Host": "quiet-river.via.ductly.io"})
    assert response.status_code == 200
    response = app.test_client().get("/", headers={"Host": "evil.example.com"})
    assert response.status_code == 400


def test_trusted_hosts_left_alone_when_unset(core: State, served: list[dict[str, Any]]) -> None:
    app = make_app()
    app.run(port=8130)
    assert app.config["TRUSTED_HOSTS"] is None


def test_reloaded_child_trusts_the_host_from_the_parent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(PUBLIC_URL_ENV, "https://child.via.ductly.io")
    app = Flask(__name__)
    app.config["TRUSTED_HOSTS"] = ["localhost", "child.via.ductly.io"]
    ductly_ext = Ductly()
    ductly_ext.init_app(app)
    assert app.extensions["ductly"] is ductly_ext
    assert app.config["TRUSTED_HOSTS"] == ["localhost", "child.via.ductly.io"]

    other = Flask("other")
    other.config["TRUSTED_HOSTS"] = []
    Ductly(other)
    assert other.config["TRUSTED_HOSTS"] == ["child.via.ductly.io"]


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
    assert ductly.flask.public_host() == host
    assert ductly.flask.public_url() == (url or None)
