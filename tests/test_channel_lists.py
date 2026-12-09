# Copyright 2026 quasipapa
# SPDX-License-Identifier: Apache-2.0
"""TVs with several channel lists of one kind (e.g. DVB-T and satellite favourites).

Verifies openspec/specs/channel-lists.

The lists below follow a Loewe Connect 32 (SL320, SW 5.4.6.0): an empty first
full list, a DVB-T full list, and favourites for DVB-T and for satellite.
"""

from __future__ import annotations

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.loewe.const import DOMAIN
from custom_components.loewe.coordinator import LoeweTVCoordinator
from custom_components.loewe.media_player import LoeweTVMediaPlayer

AV = "avlistslf09ad194"
SCAN_EMPTY = "fastscansl161703c7"
SCAN_DVBT = "fastscansl9a5ad8a9"
FAV_DVBT = "favlistsl71b4c3ef"
FAV_SAT = "favlistsl9ec9ebb2"

CHANNEL_LISTS = [
    {"name": "#3051", "view": AV, "total": 2},
    {"name": "Analog", "view": SCAN_EMPTY, "total": 0},
    {"name": "DVB-T", "view": SCAN_DVBT, "total": 3},
    {"name": "Fernsehen DVB-T", "view": FAV_DVBT, "total": 2},
    {"name": "Fernsehen SAT", "view": FAV_SAT, "total": 2},
]


def _channel(name: str, number: str, channel_id: str, list_id: str, uuid: str) -> dict[str, str]:
    return {
        "name": name,
        "locator": f"channel://{number}:{channel_id}:{list_id}",
        "uuid": uuid,
        "number": number,
    }


DVBT_ERSTE = _channel("Das Erste", "1", "chdvbt1", "sl71b4c3ef", "chl0:00-22140000ffff04010101")
DVBT_ZDF = _channel("ZDF", "2", "chdvbt2", "sl71b4c3ef", "chl0:00-22140000ffff04010102")
SAT_ERSTE = _channel("Das Erste HD", "1", "chsat1", "sl9ec9ebb2", "chl0:00-00010000ffff044d6dca")
SAT_ARTE = _channel("arte HD", "11", "ch0379fc10", "sl9ec9ebb2", "chl0:00-00080001ffff03f32b7a")

CHANNELS = {
    AV: [
        {"name": "TV", "locator": "channel://1:tmp.TV.0@1:slf09ad194", "uuid": "", "number": "1"},
        {"name": "Apple TV", "locator": "channel://4:tmp.HDMI.0@4:slf09ad194", "uuid": "", "number": "4"},
    ],
    SCAN_EMPTY: [],
    SCAN_DVBT: [
        {**DVBT_ERSTE, "locator": "channel://1:chdvbt1:sl9a5ad8a9", "number": "1"},
        {**DVBT_ZDF, "locator": "channel://2:chdvbt2:sl9a5ad8a9", "number": "2"},
        _channel("3sat", "3", "chdvbt3", "sl9a5ad8a9", "chl0:00-22140000ffff04010103"),
    ],
    FAV_DVBT: [DVBT_ERSTE, DVBT_ZDF],
    FAV_SAT: [SAT_ERSTE, SAT_ARTE],
}


@pytest.fixture
def entry(hass) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, data={"host": "192.0.2.1"})
    entry.add_to_hass(hass)
    return entry


@pytest.fixture
async def coordinator(hass, entry, aioclient_mock) -> LoeweTVCoordinator:
    # No channel logos in these tests
    aioclient_mock.get("https://api.github.com/repos/tv-logo/tv-logos/contents/countries/united-states", json=[])
    aioclient_mock.get("https://api.github.com/repos/tv-logo/tv-logos/contents/countries/international", json=[])
    coordinator = LoeweTVCoordinator(hass, "192.0.2.1", "/loewe_tablet_0001", entry)

    async def channel_lists():
        return CHANNEL_LISTS

    async def channel_list(view_id: str):
        return CHANNELS[view_id]

    coordinator.async_get_channel_lists = channel_lists
    coordinator.async_get_channel_list = channel_list
    return coordinator


async def test_channel_in_second_favourite_list_is_found(coordinator):
    """The tuned channel comes from the second favourites list (satellite)."""
    await coordinator.async_refresh_sources()

    found = coordinator.lookup_channel(SAT_ARTE["locator"], SAT_ARTE["uuid"])

    assert found is not None
    assert found["name"] == "arte HD"


async def test_channel_in_second_full_list_is_found(coordinator):
    """A channel only in the second full list (the first one is empty) is found too."""
    await coordinator.async_refresh_sources()

    found = coordinator.lookup_channel("channel://3:chdvbt3:sl9a5ad8a9")

    assert found is not None
    assert found["name"] == "3sat"


async def test_lists_are_kept_per_list_without_empty_ones(coordinator):
    await coordinator.async_refresh_sources()

    assert [lst["name"] for lst in coordinator.favourite_lists] == ["Fernsehen DVB-T", "Fernsehen SAT"]
    assert [lst["name"] for lst in coordinator.channel_lists] == ["DVB-T"]
    assert [c["name"] for c in coordinator.favourite_channels] == [
        "Das Erste", "ZDF", "Das Erste HD", "arte HD",
    ]


async def test_favourites_folder_shows_one_folder_per_list(coordinator, entry):
    await coordinator.async_refresh_sources()
    player = LoeweTVMediaPlayer(coordinator, entry)

    folder = await player.async_browse_media(media_content_id="favourites")

    assert [child.title for child in folder.children] == ["Fernsehen DVB-T", "Fernsehen SAT"]
    assert all(child.can_expand and not child.can_play for child in folder.children)

    sat = await player.async_browse_media(media_content_id=folder.children[1].media_content_id)

    assert [child.title for child in sat.children] == ["1. Das Erste HD", "11. arte HD"]
    assert sat.children[1].media_content_id == SAT_ARTE["locator"]


async def test_single_list_folder_lists_channels_directly(coordinator, entry):
    """With only one full list, "All channels" stays a flat list as before."""
    await coordinator.async_refresh_sources()
    player = LoeweTVMediaPlayer(coordinator, entry)

    folder = await player.async_browse_media(media_content_id="all_channels")

    assert [child.title for child in folder.children] == ["1. Das Erste", "2. ZDF", "3. 3sat"]


async def test_guide_shows_one_folder_per_favourites_list(coordinator, entry):
    await coordinator.async_refresh_sources()
    player = LoeweTVMediaPlayer(coordinator, entry)

    guide = await player.async_browse_media(media_content_id="guide")

    assert [child.title for child in guide.children] == ["Fernsehen DVB-T", "Fernsehen SAT"]
    assert all(child.can_expand and not child.can_play for child in guide.children)

    sat = await player.async_browse_media(media_content_id=guide.children[1].media_content_id)

    assert [child.title for child in sat.children] == ["1. Das Erste HD", "11. arte HD"]
    assert sat.children[1].media_content_id == "guide/ch0379fc10"


async def test_guide_with_one_list_lists_channels_directly(coordinator, entry):
    """Without several lists the guide stays a flat list of channels as before."""
    coordinator.async_get_channel_lists = _lists_without(FAV_SAT)
    await coordinator.async_refresh_sources()
    player = LoeweTVMediaPlayer(coordinator, entry)

    guide = await player.async_browse_media(media_content_id="guide")

    assert [child.title for child in guide.children] == ["1. Das Erste", "2. ZDF"]
    assert guide.children[0].media_content_id == "guide/chdvbt1"


def _lists_without(view: str):
    async def channel_lists():
        return [lst for lst in CHANNEL_LISTS if lst["view"] != view]

    return channel_lists
