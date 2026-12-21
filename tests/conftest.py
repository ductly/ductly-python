from __future__ import annotations

import sys
from collections.abc import Iterator

import pytest

from tests import fake_core

# Install the fake before anything imports ductly (which imports ductly._native).
sys.modules["ductly._native"] = fake_core


@pytest.fixture(autouse=True)
def core() -> Iterator[fake_core.State]:
    fake_core.reset()
    yield fake_core.state
    for t in fake_core.state.tunnels:
        t.close()
