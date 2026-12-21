"""
Shared fixtures.

`mass` (from the server's test fixture) gives a started server in dev mode with this repository
as its local provider folder. The rest is a fake Tandem server and an aiohttp session pointed at
it; tests that need no server use a lighter stand-in for `mass` of their own.
"""

from collections.abc import AsyncIterator

import aiohttp
import pytest
from aiohttp.test_utils import TestServer

from tests.fake_tandem import API_KEY, FakeTandem

pytest_plugins = ["music_assistant.testing"]


@pytest.fixture
def tandem() -> FakeTandem:
    """Return an empty fake Tandem."""
    return FakeTandem()


@pytest.fixture
async def tandem_server(tandem: FakeTandem) -> AsyncIterator[TestServer]:
    """Serve the fake Tandem on a local port."""
    server = TestServer(tandem.app())
    await server.start_server()
    try:
        yield server
    finally:
        await server.close()


@pytest.fixture
def base_url(tandem_server: TestServer) -> str:
    """Return the address of the fake Tandem."""
    return str(tandem_server.make_url("")).rstrip("/")


@pytest.fixture
async def http_session() -> AsyncIterator[aiohttp.ClientSession]:
    """Return a plain aiohttp session."""
    async with aiohttp.ClientSession() as session:
        yield session


@pytest.fixture
def api_key() -> str:
    """Return the key the fake Tandem accepts."""
    return API_KEY
