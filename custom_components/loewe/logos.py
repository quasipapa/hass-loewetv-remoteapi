# Copyright 2026 quasipapa
# SPDX-License-Identifier: Apache-2.0
"""Channel logos from the tv-logo/tv-logos collection on GitHub (no account needed).

The TV reports logo URLs for its channels but doesn't serve them, so logos are
matched by channel name against the collection's folder for the country set in
Home Assistant, then its "international" folder. The folder listings are read
once from GitHub's API; the pictures themselves come from the jsDelivr CDN.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from typing import Optional

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .cache import DiskCache, async_fetch_image
from .tmdb import _fold  # the same comparison form as programme titles

_LOGGER = logging.getLogger(__name__)

LISTING_URL = "https://api.github.com/repos/tv-logo/tv-logos/contents/countries/{folder}"
LOGO_URL = "https://cdn.jsdelivr.net/gh/tv-logo/tv-logos@main/countries/{folder}/{file}"
TIMEOUT = aiohttp.ClientTimeout(total=15)
# GitHub allows 60 unauthenticated API calls an hour: a failed listing waits this long
RETRY_SECONDS = 1800
# Folder listings kept in the disk cache are read again (for new logos) after this long
LISTING_MAX_AGE = 30 * 86400

INTERNATIONAL = "international"
COUNTRY_FOLDERS = {
    "AL": "albania", "AR": "argentina", "AT": "austria", "AU": "australia", "AZ": "azerbaijan",
    "BE": "belgium", "BG": "bulgaria", "BR": "brazil", "CA": "canada", "CH": "switzerland",
    "CL": "chile", "CR": "costa-rica", "CZ": "czech-republic", "DE": "germany", "DK": "nordic",
    "ES": "spain", "FI": "nordic", "FR": "france", "GB": "united-kingdom", "GR": "greece",
    "HK": "hong-kong", "HR": "croatia", "HU": "hungary", "ID": "indonesia", "IE": "ireland",
    "IL": "israel", "IN": "india", "IS": "nordic", "IT": "italy", "LB": "lebanon",
    "LT": "lithuania", "LU": "luxembourg", "MT": "malta", "MX": "mexico", "MY": "malaysia",
    "NL": "netherlands", "NO": "nordic", "NZ": "new-zealand", "PH": "philippines", "PL": "poland",
    "PT": "portugal", "RO": "romania", "RS": "serbia", "RU": "russia", "AE": "united-arab-emirates",
    "SE": "nordic", "SG": "singapore", "SI": "slovenia", "SK": "slovakia", "TR": "turkey",
    "UA": "ukraine", "US": "united-states", "ZA": "south-africa",
}

# Channels the collection names differently (comparison forms, see _fold)
ALIASES = {
    "hrfernsehen": "hr",
    "superrtl": "rtlsuper",
}

# A logo file name ends in the folder's country code: "zdf-neo-de.png", "arte-int.png"
_FILE_SUFFIX = re.compile(r"-[a-z]{2,3}\.png$")
_RESOLUTION = re.compile(r"\b(?:u?hd|sd)\b", re.IGNORECASE)
_GLUED_HD = re.compile(r"(?<=[a-z])HD\b")  # "AnixeHD Serie"
_BRACKETS = re.compile(r"\(.*?\)")


def name_variants(name: str) -> list[str]:
    """Comparison forms of a channel name, from the whole name down to its first word.

    "BR Fernsehen Süd HD" -> ["brfernsehensüd", "brfernsehen", "br"]: regional
    variants fall back to the main channel's logo.
    """
    name = _BRACKETS.sub(" ", name)
    name = _GLUED_HD.sub(" ", name)
    name = _RESOLUTION.sub(" ", name).replace("_", " ")
    words = name.split()
    variants = []
    for count in range(len(words), 0, -1):
        folded = _fold(" ".join(words[:count]))
        for variant in (folded, ALIASES.get(folded)):
            if variant and variant not in variants:
                variants.append(variant)
    return variants


class ChannelLogos:
    """Logo URLs for channel names, from the tv-logos folders of the home's country.

    The folder listings (for LISTING_MAX_AGE), the logos and the logos fitted to
    tiles are kept in the "logos" disk cache, so they are only fetched once.
    """

    def __init__(self, hass: HomeAssistant) -> None:
        self._hass = hass
        self.cache = DiskCache(hass, "logos")
        self._session = async_get_clientsession(hass)
        self._lock = asyncio.Lock()
        # Per folder: comparison form -> logo URL; folders still to load map to None
        self._folders: dict[str, Optional[dict[str, str]]] = {}
        self._retry_at = 0.0

    def _wanted_folders(self) -> list[str]:
        folders = [COUNTRY_FOLDERS.get((self._hass.config.country or "").upper())]
        return [folder for folder in (*folders, INTERNATIONAL) if folder]

    async def async_load(self) -> None:
        """Read the folder listings not read yet; after a failure, not before RETRY_SECONDS."""
        async with self._lock:
            missing = [f for f in self._wanted_folders() if self._folders.get(f) is None]
            if not missing or time.monotonic() < self._retry_at:
                return
            failed = False
            for folder in missing:
                cached = await self.cache.async_get(f"listing:{folder}")
                if cached and time.time() - cached.get("checked", 0) < LISTING_MAX_AGE:
                    self._folders[folder] = cached["logos"]
                elif (logos := await self._async_read_folder(folder)) is not None:
                    self._folders[folder] = logos
                    await self.cache.async_put(f"listing:{folder}", {"logos": logos})
                elif cached:  # GitHub unreachable: an old listing beats none
                    self._folders[folder] = cached["logos"]
                else:
                    failed = True
            if failed:
                self._retry_at = time.monotonic() + RETRY_SECONDS

    async def async_image(self, url: str, tile: bool) -> Optional[bytes]:
        """A logo (PNG) as published, or fitted to a 2:3 browser tile; None if unavailable."""
        key = f"{'tile' if tile else 'logo'}:{url}"
        if (entry := await self.cache.async_get(key)) and (content := await self.cache.async_read(entry)):
            return content
        if tile:
            if not (logo := await self.async_image(url, tile=False)):
                return None
            try:
                content = await self._hass.async_add_executor_job(fit_logo, logo)
            except (OSError, ValueError) as err:  # not a picture Pillow can read
                _LOGGER.debug("Could not fit the logo %s: %s", url, err)
                return None
        else:
            content, _ = await async_fetch_image(self._hass, url)
            if not content:
                return None
        await self.cache.async_put(key, {}, content, ".png")
        return content

    async def async_clear(self) -> None:
        """Forget the listings and logos, on disk and in memory, so they are fetched again."""
        async with self._lock:
            await self.cache.async_clear()
            self._folders = {}
            self._retry_at = 0.0

    async def _async_read_folder(self, folder: str) -> Optional[dict[str, str]]:
        try:
            async with self._session.get(
                LISTING_URL.format(folder=folder),
                headers={"Accept": "application/vnd.github+json"},
                timeout=TIMEOUT,
            ) as resp:
                resp.raise_for_status()
                entries = await resp.json()
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            _LOGGER.debug("Could not read the channel logo list %s: %s", folder, err)
            return None
        logos: dict[str, str] = {}
        for entry in entries or []:
            file = entry.get("name") or ""
            if entry.get("type") == "file" and _FILE_SUFFIX.search(file):
                key = _fold(_FILE_SUFFIX.sub("", file))
                logos.setdefault(key, LOGO_URL.format(folder=folder, file=file))
        _LOGGER.debug("Loaded %d channel logos from %s", len(logos), folder)
        return logos

    def url_for(self, name: Optional[str]) -> Optional[str]:
        """The logo URL for a channel name, or None (also before the lists are loaded)."""
        if not name:
            return None
        variants = name_variants(name)
        # The whole name in any folder beats a shorter one: "ZDF HD" -> germany's ZDF
        for variant in variants:
            for folder in self._wanted_folders():
                if (logos := self._folders.get(folder)) and variant in logos:
                    return logos[variant]
        return None


# The media browser shows channels and programmes as 2:3 tiles and fills them
# (CSS "cover"): a wide logo would be blown up and cut off at the sides
TILE_SIZE = (400, 600)
TILE_LOGO_WIDTH = 0.8  # share of the tile's width the logo may take


def fit_logo(content: bytes) -> bytes:
    """A logo centred on a transparent 2:3 tile, so the media browser shows it whole (PNG).

    Blocking (image decoding): run it in the executor.
    """
    from io import BytesIO

    from PIL import Image

    logo = Image.open(BytesIO(content)).convert("RGBA")
    tile_width, tile_height = TILE_SIZE
    scale = min(tile_width * TILE_LOGO_WIDTH / logo.width, tile_height * TILE_LOGO_WIDTH / logo.height)
    size = (max(1, round(logo.width * scale)), max(1, round(logo.height * scale)))
    logo = logo.resize(size, Image.Resampling.LANCZOS)
    tile = Image.new("RGBA", TILE_SIZE, (0, 0, 0, 0))
    tile.paste(logo, ((tile_width - size[0]) // 2, (tile_height - size[1]) // 2), logo)
    out = BytesIO()
    tile.save(out, "PNG")
    return out.getvalue()
