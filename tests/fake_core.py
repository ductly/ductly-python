"""An in-memory stand-in for the native ``ductly._native`` module.

The real core is a closed-source binary wheel; these tests exercise the
Python layer against this fake, which records calls and replays scripted
events. Its surface must match ``src/ductly/_native.pyi``.
"""

from __future__ import annotations

import asyncio
import queue
import threading
from dataclasses import dataclass, field
from typing import Any

__version__ = "0.1.0-fake"


class DuctlyError(Exception):
    kind = "internal"

    def __init__(self, message: str, kind: str | None = None) -> None:
        super().__init__(message)
        if kind is not None:
            self.kind = kind


class AuthRequiredError(DuctlyError):
    kind = "auth_required"


class InvalidApiKeyError(DuctlyError):
    kind = "invalid_api_key"


class HostnameInUseError(DuctlyError):
    kind = "hostname_in_use"


class ConcurrentLimitError(DuctlyError):
    kind = "concurrent_limit"


class BlockedError(DuctlyError):
    kind = "blocked"


@dataclass
class State:
    """What the fake does and what it saw; reset for every test."""

    signed_in: bool = True
    open_error: Exception | None = None
    hostname: str = "quiet-river.via.ductly.io"
    temporary: bool = False
    opened: list[dict[str, Any]] = field(default_factory=list)
    tunnels: list[Tunnel] = field(default_factory=list)
    saved_keys: list[tuple[str, str | None]] = field(default_factory=list)
    logins: list[str | None] = field(default_factory=list)


state = State()


def reset() -> None:
    global state
    state = State()


class Tunnel:
    def __init__(self, local_addr: str, kwargs: dict[str, Any]) -> None:
        self.local_addr = local_addr
        self.kwargs = kwargs
        self.hostname = kwargs.get("hostname") or state.hostname
        self.url = f"https://{self.hostname}"
        self.temporary = bool(kwargs.get("temporary")) or state.temporary
        self.state = "online"
        self.error: str | None = None
        self.close_calls = 0
        self._events: queue.Queue[tuple[str, str]] = queue.Queue()
        self._done = threading.Event()
        self.push("online", f"{self.url} → http://{local_addr}")

    @staticmethod
    def open(local_addr: str, **kwargs: Any) -> Tunnel:
        state.opened.append({"local_addr": local_addr, **kwargs})
        if state.open_error is not None:
            raise state.open_error
        t = Tunnel(local_addr, kwargs)
        state.tunnels.append(t)
        return t

    @staticmethod
    async def open_async(local_addr: str, **kwargs: Any) -> Tunnel:
        await asyncio.sleep(0)
        return Tunnel.open(local_addr, **kwargs)

    def push(self, kind: str, message: str) -> None:
        self._events.put((kind, message))

    def next_event(self, timeout: float = 1.0) -> tuple[str, str] | None:
        try:
            return self._events.get(timeout=min(timeout, 0.05))
        except queue.Empty:
            return None

    def wait(self, timeout: float | None = None) -> bool:
        return self._done.wait(timeout)

    async def next_event_async(self) -> tuple[str, str] | None:
        while True:
            try:
                return self._events.get_nowait()
            except queue.Empty:
                if self._done.is_set():
                    return None
            await asyncio.sleep(0.01)

    async def wait_async(self) -> None:
        while not self._done.is_set():
            await asyncio.sleep(0.01)

    async def close_async(self) -> None:
        await asyncio.sleep(0)
        self.close()

    def close(self) -> None:
        self.close_calls += 1
        if self.state != "closed":
            self.state = "closed"
            self.push("closed", "tunnel closed")
            self._done.set()


class LoginFlow:
    def __init__(self, portal_url: str | None) -> None:
        self.authorize_url = f"{portal_url or 'https://app.ductly.io'}/oauth/authorize?fake=1"

    def finish(self, timeout: float = 900.0) -> str:
        state.signed_in = True
        return "/home/test/.ductly/config.json"

    async def finish_async(self, timeout: float = 900.0) -> str:
        await asyncio.sleep(0)
        return self.finish(timeout)


async def start_login_async(portal_url: str | None = None) -> LoginFlow:
    await asyncio.sleep(0)
    return start_login(portal_url)


def start_login(portal_url: str | None = None) -> LoginFlow:
    state.logins.append(portal_url)
    return LoginFlow(portal_url)


def save_api_key(api_key: str, portal_url: str | None = None) -> str:
    key = api_key.strip()
    if not key:
        raise DuctlyError("no API key given", "config")
    state.saved_keys.append((key, portal_url))
    return "/home/test/.ductly/config.json"


def signed_in(api_key: str | None = None) -> bool:
    return bool(api_key) or state.signed_in
