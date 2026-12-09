# Copyright 2026 quasipapa
# SPDX-License-Identifier: Apache-2.0
"""The image cache on disk (/config/.cache/loewe) and its use for artwork and logos.

Verifies openspec/specs/image-cache.
"""

from __future__ import annotations

import io

import pytest
from PIL import Image
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.loewe.artwork import ProgrammeArtwork
from custom_components.loewe.cache import DiskCache
from custom_components.loewe.const import DOMAIN
from custom_components.loewe.logos import ChannelLogos

TVMAZE = "https://api.tvmaze.com/search/shows"
LISTING = "https://api.github.com/repos/tv-logo/tv-logos/contents/countries/{}"
CDN = "https://cdn.jsdelivr.net/gh/tv-logo/tv-logos@main/countries/{}/{}"
WILSBERG_IMG = "https://img/wilsberg.jpg"
ZDF_LOGO = CDN.format("germany", "zdf-de.png")
DAY = 86400


def _png(width: int = 512, height: int = 137) -> bytes:
    out = io.BytesIO()
    Image.new("RGBA", (width, height), (200, 0, 0, 255)).save(out, "PNG")
    return out.getvalue()


def _wilsberg(aioclient_mock) -> None:
    aioclient_mock.get(TVMAZE, params={"q": "Wilsberg"}, json=[
        {"score": 1, "show": {"name": "Wilsberg", "premiered": "1995-01-01", "image": {"original": WILSBERG_IMG}}},
    ])
    aioclient_mock.get(WILSBERG_IMG, content=b"wilsberg", headers={"Content-Type": "image/jpeg"})


def _logo_listings(aioclient_mock) -> None:
    aioclient_mock.get(LISTING.format("germany"), json=[{"name": "zdf-de.png", "type": "file"}])
    aioclient_mock.get(LISTING.format("international"), json=[])
    aioclient_mock.get(ZDF_LOGO, content=_png(), headers={"Content-Type": "image/png"})


def _calls_to(aioclient_mock, host: str) -> int:
    return sum(call[1].host == host for call in aioclient_mock.mock_calls)


# ---------- DiskCache ----------

async def test_entries_and_files_survive_a_restart(hass, config_dir):
    cache = DiskCache(hass, "artwork")
    await cache.async_put("image:x", {"type": "image/jpeg"}, b"picture", ".jpg")
    await cache.async_flush()

    again = DiskCache(hass, "artwork")
    entry = await again.async_get("image:x")

    assert entry["type"] == "image/jpeg"
    assert await again.async_read(entry) == b"picture"
    assert (config_dir / ".cache" / "loewe" / "artwork" / entry["file"]).is_file()


async def test_disabled_cache_neither_reads_nor_writes(hass, config_dir):
    cache = DiskCache(hass, "artwork")
    await cache.async_put("image:x", {}, b"picture", ".jpg")
    cache.enabled = False

    assert await cache.async_get("image:x") is None
    await cache.async_put("image:y", {}, b"other", ".jpg")
    cache.enabled = True
    assert await cache.async_get("image:y") is None
    assert await cache.async_get("image:x") is not None  # kept while disabled


async def test_clear_removes_entries_and_files(hass, config_dir):
    cache = DiskCache(hass, "logos")
    await cache.async_put("logo:x", {}, b"logo", ".png")

    await cache.async_clear()

    assert await cache.async_get("logo:x") is None
    assert not list((config_dir / ".cache" / "loewe" / "logos").glob("*.png"))
    assert await DiskCache(hass, "logos").async_get("logo:x") is None


async def test_entries_unused_for_90_days_are_removed_at_start(hass, config_dir, freezer):
    cache = DiskCache(hass, "artwork")
    await cache.async_put("image:old", {}, b"old", ".jpg")
    await cache.async_put("image:new", {}, b"new", ".jpg")
    freezer.tick(60 * DAY)
    await cache.async_get("image:new")  # used again
    await cache.async_flush()
    freezer.tick(31 * DAY)

    again = DiskCache(hass, "artwork")

    assert await again.async_get("image:old") is None
    assert await again.async_get("image:new") is not None
    assert len(list((config_dir / ".cache" / "loewe" / "artwork").glob("*.jpg"))) == 1


# ---------- Programme artwork ----------

async def test_artwork_comes_from_disk_after_a_restart(hass, aioclient_mock):
    _wilsberg(aioclient_mock)
    aioclient_mock.get(TVMAZE, params={"q": "Wilsberg - Folge"}, json=[])
    first = ProgrammeArtwork(hass)
    assert await first.async_image("Wilsberg - Folge") == (b"wilsberg", "image/jpeg")
    await first.cache.async_flush()
    calls = len(aioclient_mock.mock_calls)

    second = ProgrammeArtwork(hass)  # as after a restart: nothing in memory

    assert await second.async_image("Wilsberg - Folge") == (b"wilsberg", "image/jpeg")
    assert len(aioclient_mock.mock_calls) == calls  # nothing asked online


async def test_title_without_artwork_is_asked_again_after_7_days(hass, aioclient_mock, freezer):
    aioclient_mock.get(TVMAZE, params={"q": "Tagesschau"}, json=[])
    assert await ProgrammeArtwork(hass).async_image("Tagesschau") == (None, None)
    assert _calls_to(aioclient_mock, "api.tvmaze.com") == 1

    freezer.tick(6 * DAY)
    assert await ProgrammeArtwork(hass).async_lookup("Tagesschau") is None
    assert _calls_to(aioclient_mock, "api.tvmaze.com") == 1

    freezer.tick(2 * DAY)
    assert await ProgrammeArtwork(hass).async_lookup("Tagesschau") is None
    assert _calls_to(aioclient_mock, "api.tvmaze.com") == 2


async def test_failed_lookup_is_not_remembered(hass, aioclient_mock):
    aioclient_mock.get(TVMAZE, params={"q": "Tatort"}, status=500)
    assert await ProgrammeArtwork(hass).async_lookup("Tatort") is None

    aioclient_mock.clear_requests()
    aioclient_mock.get(TVMAZE, params={"q": "Tatort"}, json=[
        {"score": 1, "show": {"name": "Tatort", "image": {"original": "https://img/tatort.jpg"}}},
    ])

    assert await ProgrammeArtwork(hass).async_lookup("Tatort") == "https://img/tatort.jpg"


async def test_episodes_of_one_series_share_one_file(hass, aioclient_mock, config_dir):
    _wilsberg(aioclient_mock)
    for episode in ("Eins", "Zwei"):
        aioclient_mock.get(TVMAZE, params={"q": f"Wilsberg - {episode}"}, json=[])
    artwork = ProgrammeArtwork(hass)

    await artwork.async_image("Wilsberg - Eins")
    await artwork.async_image("Wilsberg - Zwei")

    assert sum(call[1].host == "img" for call in aioclient_mock.mock_calls) == 1
    assert len(list((config_dir / ".cache" / "loewe" / "artwork").glob("*.jpg"))) == 1


async def test_with_cache_disabled_images_are_fetched_online(hass, aioclient_mock, config_dir):
    _wilsberg(aioclient_mock)
    artwork = ProgrammeArtwork(hass)
    artwork.cache.enabled = False

    await artwork.async_image("Wilsberg")
    await artwork.async_image("Wilsberg")

    assert sum(call[1].host == "img" for call in aioclient_mock.mock_calls) == 2
    assert not (config_dir / ".cache" / "loewe" / "artwork").exists()


async def test_clearing_artwork_looks_titles_up_again(hass, aioclient_mock):
    _wilsberg(aioclient_mock)
    artwork = ProgrammeArtwork(hass)
    await artwork.async_image("Wilsberg")

    await artwork.async_clear()
    await artwork.async_image("Wilsberg")

    assert _calls_to(aioclient_mock, "api.tvmaze.com") == 2
    assert sum(call[1].host == "img" for call in aioclient_mock.mock_calls) == 2


# ---------- Channel logos ----------

async def test_logos_come_from_disk_after_a_restart(hass, aioclient_mock):
    hass.config.country = "DE"
    _logo_listings(aioclient_mock)
    first = ChannelLogos(hass)
    await first.async_load()
    url = first.url_for("ZDF HD")
    tile = await first.async_image(url, tile=True)
    raw = await first.async_image(url, tile=False)
    await first.cache.async_flush()
    calls = len(aioclient_mock.mock_calls)

    second = ChannelLogos(hass)
    await second.async_load()

    assert second.url_for("ZDF HD") == url
    assert await second.async_image(url, tile=True) == tile
    assert await second.async_image(url, tile=False) == raw == _png()
    assert len(aioclient_mock.mock_calls) == calls


async def test_logo_lists_are_read_again_after_30_days(hass, aioclient_mock, freezer):
    hass.config.country = "DE"
    _logo_listings(aioclient_mock)
    first = ChannelLogos(hass)
    await first.async_load()
    await first.cache.async_flush()
    freezer.tick(31 * DAY)

    await ChannelLogos(hass).async_load()

    assert _calls_to(aioclient_mock, "api.github.com") == 4


async def test_clearing_logos_reads_everything_again(hass, aioclient_mock):
    hass.config.country = "DE"
    _logo_listings(aioclient_mock)
    logos = ChannelLogos(hass)
    await logos.async_load()
    await logos.async_image(ZDF_LOGO, tile=True)

    await logos.async_clear()
    await logos.async_load()
    await logos.async_image(ZDF_LOGO, tile=True)

    assert _calls_to(aioclient_mock, "api.github.com") == 4
    assert _calls_to(aioclient_mock, "cdn.jsdelivr.net") == 2


# ---------- Settings ----------

async def _options_entry(hass, aioclient_mock):
    from custom_components.loewe.coordinator import LoeweTVCoordinator

    hass.config.country = "DE"
    _logo_listings(aioclient_mock)
    _wilsberg(aioclient_mock)
    entry = MockConfigEntry(domain=DOMAIN, data={"host": "192.0.2.1"}, options={"tmdb_api_key": ""})
    entry.add_to_hass(hass)
    coordinator = LoeweTVCoordinator(hass, "192.0.2.1", "/loewe_tablet_0001", entry)
    entry.runtime_data = coordinator
    return entry, coordinator


async def test_settings_menu_offers_settings_and_clearing(hass, aioclient_mock):
    entry, _ = await _options_entry(hass, aioclient_mock)

    result = await hass.config_entries.options.async_init(entry.entry_id)

    assert result["type"] == "menu"
    assert result["menu_options"] == ["settings", "clear_logos", "clear_artwork"]


async def test_clear_logos_from_the_settings(hass, aioclient_mock):
    entry, coordinator = await _options_entry(hass, aioclient_mock)
    await coordinator.logos.async_load()
    await coordinator.logos.async_image(ZDF_LOGO, tile=True)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "clear_logos"})

    assert result["type"] == "abort"
    assert result["reason"] == "logos_cleared"
    assert await coordinator.logos.cache.async_get(f"tile:{ZDF_LOGO}") is None


async def test_clear_artwork_from_the_settings(hass, aioclient_mock):
    entry, coordinator = await _options_entry(hass, aioclient_mock)
    await coordinator.async_programme_image("Wilsberg")

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "clear_artwork"})

    assert result["type"] == "abort"
    assert result["reason"] == "artwork_cleared"
    assert await coordinator.artwork_source.cache.async_get("title:Wilsberg") is None


async def test_cache_can_be_turned_off_in_the_settings(hass, aioclient_mock):
    entry, coordinator = await _options_entry(hass, aioclient_mock)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "settings"})
    assert result["type"] == "form"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"tmdb_api_key": "", "cache_disabled": True}
    )

    assert result["type"] == "create_entry"
    assert entry.options["cache_disabled"] is True

    coordinator.apply_options(entry.options)
    assert coordinator.artwork_source.cache.enabled is False
    assert coordinator.logos.cache.enabled is False
