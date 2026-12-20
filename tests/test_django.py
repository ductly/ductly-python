from __future__ import annotations

import io
import os
from collections.abc import Iterator
from typing import Any

import django
import pytest
from django.conf import settings
from django.core.management import call_command, get_commands, load_command_class
from django.test import override_settings

from tests.fake_core import State

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "tests.django_project.settings")
django.setup()

from ductly.django._hosts import PUBLIC_HOST_ENV, trust_public_host  # noqa: E402


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.delenv(PUBLIC_HOST_ENV, raising=False)
    monkeypatch.delenv("RUN_MAIN", raising=False)
    with override_settings(ALLOWED_HOSTS=[], CSRF_TRUSTED_ORIGINS=[]):
        yield


@pytest.fixture
def served(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """Stub out the dev server itself; record what it was started with."""
    from django.contrib.staticfiles.management.commands import runserver as static_rs

    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(static_rs.Command, "run", lambda self, **o: calls.append(o))
    return calls


def runserver(*args: str) -> tuple[str, str]:
    out, err = io.StringIO(), io.StringIO()
    call_command("runserver", *args, stdout=out, stderr=err)
    return out.getvalue(), err.getvalue()


def test_our_runserver_wins_over_staticfiles() -> None:
    assert get_commands()["runserver"] == "ductly.django"
    cmd = load_command_class("ductly.django", "runserver")
    from django.contrib.staticfiles.management.commands.runserver import Command as Static

    assert isinstance(cmd, Static)


def test_runserver_opens_a_tunnel_and_trusts_its_host(
    core: State, served: list[dict[str, Any]]
) -> None:
    out, _ = runserver("8123")
    assert served, "the dev server did not start"
    assert core.opened[0]["local_addr"] == "127.0.0.1:8123"
    assert "Ductly: serving https://quiet-river.via.ductly.io" in out
    assert os.environ[PUBLIC_HOST_ENV] == "quiet-river.via.ductly.io"
    assert "quiet-river.via.ductly.io" in settings.ALLOWED_HOSTS
    assert "127.0.0.1" in settings.ALLOWED_HOSTS  # DEBUG defaults kept
    assert settings.CSRF_TRUSTED_ORIGINS == ["https://quiet-river.via.ductly.io"]


def test_all_interfaces_dials_loopback(core: State, served: list[dict[str, Any]]) -> None:
    runserver("0.0.0.0:8124")
    assert core.opened[0]["local_addr"] == "127.0.0.1:8124"


def test_ipv6_bind(core: State, served: list[dict[str, Any]]) -> None:
    runserver("-6", "8125")
    assert core.opened[0]["local_addr"] == "[::1]:8125"


def test_reloaded_child_does_not_open_another_tunnel(
    core: State, served: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("RUN_MAIN", "true")
    runserver("8126")
    assert served and not core.opened


def test_no_ductly_flag(core: State, served: list[dict[str, Any]]) -> None:
    runserver("--no-ductly", "8127")
    assert served and not core.opened


def test_disabled_by_setting_unless_flag(core: State, served: list[dict[str, Any]]) -> None:
    with override_settings(DUCTLY_ENABLED=False):
        runserver("8128")
        assert not core.opened
        runserver("--ductly", "8128")
        assert len(core.opened) == 1


def test_settings_reach_the_core(core: State, served: list[dict[str, Any]]) -> None:
    with override_settings(DUCTLY_HOSTNAME="api.example.com", DUCTLY_API_KEY="k"):
        runserver("8129")
    assert core.opened[0]["hostname"] == "api.example.com"
    assert core.opened[0]["api_key"] == "k"


def test_tunnel_failure_still_serves_locally(core: State, served: list[dict[str, Any]]) -> None:
    import ductly_core

    core.open_error = ductly_core.ConcurrentLimitError("connection limit reached")
    _, err = runserver("8130")
    assert served
    assert "connection limit reached" in err
    assert PUBLIC_HOST_ENV not in os.environ


def test_not_signed_in_without_a_terminal(core: State, served: list[dict[str, Any]]) -> None:
    core.signed_in = False
    _, err = runserver("8131")
    assert served and not core.opened and not core.logins
    assert "python -m ductly login" in err


def test_not_signed_in_at_a_terminal_signs_in(
    core: State, served: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    core.signed_in = False
    monkeypatch.setattr("ductly.auth.webbrowser.open", lambda url: True)
    monkeypatch.setattr("sys.stdin.isatty", lambda: True, raising=False)
    monkeypatch.setattr("sys.stdout.isatty", lambda: True, raising=False)
    out, _ = runserver("8132")
    assert core.logins == [None]
    assert core.opened and "oauth/authorize" in out


def test_app_ready_trusts_the_host_from_the_parent(monkeypatch: pytest.MonkeyPatch) -> None:
    from django.apps import apps

    monkeypatch.setenv(PUBLIC_HOST_ENV, "child.via.ductly.io")
    apps.get_app_config("ductly").ready()
    assert "child.via.ductly.io" in settings.ALLOWED_HOSTS
    assert "https://child.via.ductly.io" in settings.CSRF_TRUSTED_ORIGINS


@pytest.mark.parametrize(
    ("debug", "before", "after"),
    [
        (True, [], [".localhost", "127.0.0.1", "[::1]", "h.io"]),
        (False, [], ["h.io"]),
        (True, ["example.com"], ["example.com", "h.io"]),
        (True, ["*"], ["*"]),
        (True, ["h.io"], ["h.io"]),
    ],
)
def test_trust_public_host(debug: bool, before: list[str], after: list[str]) -> None:
    with override_settings(DEBUG=debug, ALLOWED_HOSTS=before, CSRF_TRUSTED_ORIGINS=["https://a"]):
        trust_public_host("h.io")
        trust_public_host("h.io")
        assert after == settings.ALLOWED_HOSTS
        assert settings.CSRF_TRUSTED_ORIGINS == ["https://a", "https://h.io"]


def test_requests_for_the_public_host_pass_host_and_csrf_checks() -> None:
    from django.middleware.csrf import CsrfViewMiddleware
    from django.test import RequestFactory

    trust_public_host("pub.via.ductly.io")
    request = RequestFactory().post(
        "/form/", HTTP_HOST="pub.via.ductly.io", HTTP_ORIGIN="https://pub.via.ductly.io"
    )
    assert request.get_host() == "pub.via.ductly.io"
    mw = CsrfViewMiddleware(lambda r: None)  # type: ignore[arg-type]
    assert mw._origin_verified(request)  # type: ignore[attr-defined]


def test_environment_fallback_and_self_hosted_settings(
    core: State, served: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DUCTLY_TEMPORARY", "1")
    monkeypatch.setenv("DUCTLY_CONDUIT", "out.example.net:443")
    with override_settings(DUCTLY_PORTAL_URL="https://app.example.net", DUCTLY_CACERT="/ca.pem"):
        runserver("8133")
    opened = core.opened[0]
    assert opened["temporary"] is True
    assert opened["conduit"] == "out.example.net:443"
    assert opened["portal_url"] == "https://app.example.net"
    assert opened["cacert"] == "/ca.pem"
    assert opened["server_name"] is None


def test_enabled_false_from_environment(
    core: State, served: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DUCTLY_ENABLED", "false")
    runserver("8134")
    assert served and not core.opened
