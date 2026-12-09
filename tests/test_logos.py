# Copyright 2026 quasipapa
# SPDX-License-Identifier: Apache-2.0
"""Channel logos from tv-logo/tv-logos, matched by channel name.

Verifies openspec/specs/channel-logos.
"""

from __future__ import annotations

import pytest

from custom_components.loewe.logos import ChannelLogos

LISTING = "https://api.github.com/repos/tv-logo/tv-logos/contents/countries/{}"
CDN = "https://cdn.jsdelivr.net/gh/tv-logo/tv-logos@main/countries/{}/{}"

GERMANY = [
    "3sat-de.png", "anixe-de.png", "br-fernsehen-de.png", "das-erste-de.png", "hr-de.png",
    "mdr-de.png", "rtl-de.png", "rtl-super-de.png", "rtl-zwei-de.png", "sat-1-bayern-de.png",
    "muenchen-tv-de.png", "wdr-de.png", "zdf-de.png", "zdf-neo-de.png", "zdf-info-de.png", "readme.md",
]
INTERNATIONAL = ["arte-int.png", "zdf-int.png"]


def _listing(names: list[str]) -> list[dict]:
    return [{"name": name, "type": "file"} for name in names]


@pytest.fixture
async def logos(hass, aioclient_mock) -> ChannelLogos:
    hass.config.country = "DE"
    aioclient_mock.get(LISTING.format("germany"), json=_listing(GERMANY))
    aioclient_mock.get(LISTING.format("international"), json=_listing(INTERNATIONAL))
    logos = ChannelLogos(hass)
    await logos.async_load()
    return logos


@pytest.mark.parametrize(
    ("name", "file"),
    [
        ("Das Erste HD", "das-erste-de.png"),
        ("zdf_neo HD", "zdf-neo-de.png"),
        ("ZDFinfo HD", "zdf-info-de.png"),
        ("BR Fernsehen Süd HD", "br-fernsehen-de.png"),  # regional suffix dropped
        ("MDR Sachsen HD", "mdr-de.png"),
        ("WDR HD Köln HD (Internet)", "wdr-de.png"),
        ("AnixeHD Serie", "anixe-de.png"),  # "HD" glued to the name
        ("SAT.1 Bayern", "sat-1-bayern-de.png"),  # the regional logo when there is one
        ("RTLZWEI", "rtl-zwei-de.png"),
        ("hr-fernsehen HD", "hr-de.png"),  # alias
        ("SUPER RTL", "rtl-super-de.png"),  # alias
        ("München TV", "muenchen-tv-de.png"),  # umlaut spelled out in the file name
    ],
)
async def test_german_channel_names(logos, name, file):
    assert logos.url_for(name) == CDN.format("germany", file)


async def test_country_logo_wins_over_international(logos):
    assert logos.url_for("ZDF HD") == CDN.format("germany", "zdf-de.png")


async def test_international_logo_as_fallback(logos):
    assert logos.url_for("arte HD") == CDN.format("international", "arte-int.png")


async def test_unknown_channel_has_no_logo(logos):
    assert logos.url_for("Bibel TV") is None
    assert logos.url_for("") is None


async def test_country_without_folder_uses_international_only(hass, aioclient_mock):
    hass.config.country = "JP"
    aioclient_mock.get(LISTING.format("international"), json=_listing(INTERNATIONAL))
    logos = ChannelLogos(hass)
    await logos.async_load()

    assert logos.url_for("arte") == CDN.format("international", "arte-int.png")
    assert all("international" in str(call[1]) for call in aioclient_mock.mock_calls)


async def test_failed_listing_is_retried_later_not_at_once(hass, aioclient_mock, freezer):
    hass.config.country = "DE"
    aioclient_mock.get(LISTING.format("germany"), status=403)
    aioclient_mock.get(LISTING.format("international"), json=_listing(INTERNATIONAL))
    logos = ChannelLogos(hass)

    await logos.async_load()
    await logos.async_load()
    assert logos.url_for("Das Erste HD") is None
    assert len(aioclient_mock.mock_calls) == 2  # one try per folder

    aioclient_mock.clear_requests()
    aioclient_mock.get(LISTING.format("germany"), json=_listing(GERMANY))
    aioclient_mock.get(LISTING.format("international"), json=_listing(INTERNATIONAL))
    freezer.tick(3600)
    await logos.async_load()

    assert logos.url_for("Das Erste HD") == CDN.format("germany", "das-erste-de.png")
