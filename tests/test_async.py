from __future__ import annotations

import asyncio
import io
import logging

import pytest

import ductly
from tests.fake_core import State


def test_aconnect_awaited(core: State) -> None:
    events: list[tuple[str, str]] = []

    async def main() -> None:
        tunnel = await ductly.aconnect(
            8000, hostname="api.example.com", on_event=lambda k, m: events.append((k, m))
        )
        assert isinstance(tunnel, ductly.AsyncTunnel)
        assert tunnel.url == "https://api.example.com"
        assert tunnel.local_addr == "127.0.0.1:8000"
        assert tunnel.state == "online"
        await tunnel.close()
        await tunnel.close()  # idempotent
        assert tunnel.state == "closed"
        await asyncio.wait_for(tunnel.wait(), 1)

    asyncio.run(main())
    assert core.opened[0]["local_addr"] == "127.0.0.1:8000"
    assert core.opened[0]["hostname"] == "api.example.com"
    assert core.tunnels[0].close_calls == 1
    # close() returns only once the last events were handled.
    assert [k for k, _ in events] == ["online", "closed"]


def test_aconnect_context_manager_with_async_handler(core: State) -> None:
    seen: list[str] = []

    async def on_event(kind: str, message: str) -> None:
        await asyncio.sleep(0)
        seen.append(kind)

    async def main() -> None:
        async with ductly.aconnect(9000, host="::1", on_event=on_event) as tunnel:
            assert tunnel.local_addr == "[::1]:9000"
            core.tunnels[0].push("moved", "moved to a new conduit")
            for _ in range(100):
                if "moved" in seen:
                    break
                await asyncio.sleep(0.01)
        assert tunnel.state == "closed"

    asyncio.run(main())
    assert seen == ["online", "moved", "closed"]


def test_aconnect_raises_open_errors(core: State) -> None:
    from ductly import _native

    core.open_error = _native.AuthRequiredError("sign in first")

    async def main() -> None:
        with pytest.raises(ductly.AuthRequiredError):
            async with ductly.aconnect(8000):
                pass

    asyncio.run(main())
    assert core.tunnels == []


def test_aconnect_rejects_bad_ports(core: State) -> None:
    with pytest.raises(ValueError):
        ductly.aconnect(0)


def test_failing_event_handler_is_logged(core: State, caplog: pytest.LogCaptureFixture) -> None:
    def on_event(kind: str, message: str) -> None:
        raise RuntimeError("boom")

    async def main() -> None:
        async with ductly.aconnect(8000, on_event=on_event):
            await asyncio.sleep(0.05)

    with caplog.at_level(logging.ERROR, logger="ductly"):
        asyncio.run(main())
    assert "ductly event handler failed" in caplog.text


def test_close_survives_cancellation(core: State) -> None:
    async def main() -> None:
        tunnel = await ductly.aconnect(8000)
        closer = asyncio.create_task(tunnel.close())
        await asyncio.sleep(0)
        closer.cancel()
        with pytest.raises(asyncio.CancelledError):
            await closer
        await asyncio.wait_for(tunnel.wait(), 1)
        assert tunnel.state == "closed"

    asyncio.run(main())


def test_alogin(core: State) -> None:
    core.signed_in = False
    out = io.StringIO()
    path = asyncio.run(ductly.alogin(open_browser=False, out=out))
    assert "https://app.ductly.io/oauth/authorize?fake=1" in out.getvalue()
    assert path.endswith("config.json")
    assert ductly.is_signed_in()
