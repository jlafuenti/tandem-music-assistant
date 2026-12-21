"""
The provider in a real Music Assistant server, against a fake Tandem.

These run the paths a user takes: add Tandem through its setup form, sync the library, play a
book and report progress. They catch a change in the server's own classes that the lighter tests
in ``test_provider_unit.py`` cannot see.
"""

from typing import Any

import aiohttp
import pytest
from music_assistant_models.enums import FlowStepType, MediaType, ProviderTier

from music_assistant.mass import MusicAssistant
from music_assistant.models.music_provider import MusicProvider
from tandem.constants import CONF_API_KEY, CONF_URL
from tests import DOMAIN
from tests.fake_tandem import API_KEY, AUDIO_BYTES, FakeTandem, book, position


async def _add(mass: MusicAssistant, url: str, key: str = API_KEY) -> Any:
    """Add a Tandem instance through its setup form and return the step the form ends on."""
    step = await mass.config.setup_provider(DOMAIN)
    assert step.type == FlowStepType.FORM
    return await mass.config.submit_setup_flow(step.flow_id, {CONF_URL: url, CONF_API_KEY: key})


@pytest.fixture
async def provider(mass: MusicAssistant, base_url: str, tandem: FakeTandem) -> Any:
    """Return a Tandem instance added the way a user adds one, with two books."""
    tandem.books = [book(1), book(2, format="mp3", filename="two.mp3", cover_path=None)]
    tandem.pair_ids = {1: 10}
    tandem.chapters = {1: [{"id": 0, "start_time": 0.0, "end_time": 60.0, "title": "One"}]}
    step = await _add(mass, base_url)
    assert step.result is not None, step
    prov = mass.get_provider(step.result["instance_id"])
    # the server imports the provider as music_assistant.providers.tandem, a module apart
    # from the tandem package these tests import, so the class is checked by name
    assert isinstance(prov, MusicProvider)
    assert type(prov).__name__ == "TandemProvider"
    return prov


async def test_provider_loads(mass: MusicAssistant) -> None:
    """The server loads the provider from this repository as a community provider."""
    manifest = mass.get_provider_manifest(DOMAIN)
    assert manifest.tier == ProviderTier.COMMUNITY
    assert manifest.has_setup_flow


async def test_setup_form_adds_the_provider(provider: Any) -> None:
    """A good URL and key create a working instance."""
    assert provider.available


async def test_setup_form_refuses_a_wrong_key(mass: MusicAssistant, base_url: str) -> None:
    """A refused key keeps the form open with an error instead of adding a broken instance."""
    step = await _add(mass, base_url, key="tandem_" + "y" * 24)
    assert step.type == FlowStepType.FORM
    assert step.errors
    assert not [p for p in mass.get_providers() if p.domain == DOMAIN]


async def test_library_sync_imports_books_and_positions(
    mass: MusicAssistant, provider: Any, tandem: FakeTandem
) -> None:
    """A sync puts the books in the library and Tandem's positions in the playlog."""
    # the playlog is kept per user, and a server without users keeps none
    await mass.webserver.auth.create_user("reader")
    tandem.positions["pair", 10] = position(
        "pair", 10, audiobook_id=1, ebook_id=5, audio_position_ms=125400
    )
    await provider.sync_library(MediaType.AUDIOBOOK)
    item = await mass.music.get_library_item_by_prov_id(
        MediaType.AUDIOBOOK, "1", provider.instance_id
    )
    assert item is not None
    assert item.name == "Axis Test 1"
    played = await mass.music.get_playlog_provider_item_ids(provider.instance_id)
    assert (MediaType.AUDIOBOOK, "1") in played


async def test_a_book_streams_through_the_stream_server(provider: Any, tandem: FakeTandem) -> None:
    """The stream address is the server's own route, which proxies Tandem with the key."""
    details = await provider.get_stream_details("1", MediaType.AUDIOBOOK)
    assert isinstance(details.path, str)
    assert API_KEY not in details.path
    async with (
        aiohttp.ClientSession() as session,
        session.get(details.path, headers={"Range": "bytes=0-99"}) as resp,
    ):
        assert resp.status == 206
        assert await resp.read() == AUDIO_BYTES[:100]
    upstream = [r for r in tandem.requests if r.path == "/api/files/audiobook/1"][-1]
    assert upstream.headers["Authorization"] == f"Bearer {API_KEY}"


async def test_progress_is_written_back_to_tandem(provider: Any, tandem: FakeTandem) -> None:
    """A play reported by the server is saved in Tandem as this instance's device."""
    audiobook = await provider.get_audiobook("1")
    await provider.get_stream_details("1", MediaType.AUDIOBOOK)
    await provider.on_played(MediaType.AUDIOBOOK, "1", False, 30, audiobook, is_playing=True)
    (put,) = [r for r in tandem.requests if r.method == "PUT"]
    assert put.path == "/api/sync/position/audiobook/1"
    assert put.body["audio_position_ms"] == 30000
    assert put.body["device_id"] == f"music-assistant:{provider.instance_id}"


async def test_removing_the_instance_drops_the_stream_route(
    mass: MusicAssistant, provider: Any
) -> None:
    """Removing the instance leaves no route behind on the stream server."""
    await mass.config.remove_provider_config(provider.instance_id)
    assert provider._unregister_route is None
