# Copyright 2026 quasipapa
# SPDX-License-Identifier: Apache-2.0
"""Programme artwork: TVmaze (no account needed), and TMDB too when an API key is set.

The TV's EPG gives a programme title but no picture, so the title is looked
up. TVmaze knows TV series only; TMDB also knows films, but needs a key.
Episodes often come as "Series - Episode", so when the whole title has no
match, the series title in front of the dash is tried.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from typing import Any, Optional

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .cache import DiskCache, async_fetch_image, extension
from .tmdb import MAX_CACHE, TIMEOUT, SourceError, TmdbArtwork, _fold, clean_title

_LOGGER = logging.getLogger(__name__)

TVMAZE_SEARCH_URL = "https://api.tvmaze.com/search/shows"
# A title with no artwork anywhere is looked up again after this long
MISS_SECONDS = 7 * 86400

# TVmaze allows 20 requests in 10 seconds; a guide page can ask for many titles at once
TVMAZE_MIN_INTERVAL = 0.5

# "Wilsberg - Unser tägliches Brot": a dash with spaces around it ends the series title
_EPISODE_SEPARATOR = re.compile(r"\s+[-–—]\s+")


def series_title(title: str) -> Optional[str]:
    """The series part of an "Series - Episode" title, or None if there is none."""
    parts = _EPISODE_SEPARATOR.split(title, maxsplit=1)
    if len(parts) < 2:
        return None
    return parts[0].strip() or None


def _premiered_year(show: dict[str, Any]) -> Optional[int]:
    date = show.get("premiered") or ""
    return int(date[:4]) if date[:4].isdigit() else None


class TvmazeArtwork:
    """Looks up series artwork on TVmaze (no key), caching results (including misses) per title.

    TVmaze's data is CC BY-SA licensed: the README credits it.
    """

    def __init__(self, hass: HomeAssistant) -> None:
        self._session = async_get_clientsession(hass)
        self._cache: dict[str, Optional[str]] = {}
        # One request at a time, TVMAZE_MIN_INTERVAL apart
        self._lock = asyncio.Lock()
        self._next_request_at = 0.0

    def clear(self) -> None:
        """Forget the titles looked up so far."""
        self._cache.clear()

    async def async_lookup(self, title: Optional[str]) -> Optional[str]:
        """Return an image URL for a series title, or None if there is no exact match."""
        try:
            return await self.async_search(title)
        except SourceError:
            return None

    async def async_search(self, title: Optional[str]) -> Optional[str]:
        """Like async_lookup, but raises SourceError when TVmaze can't be reached."""
        if not title:
            return None
        if title in self._cache:
            return self._cache[title]
        async with self._lock:
            if title in self._cache:  # looked up while this one waited
                return self._cache[title]
            if (wait := self._next_request_at - time.monotonic()) > 0:
                await asyncio.sleep(wait)
            self._next_request_at = time.monotonic() + TVMAZE_MIN_INTERVAL
            return await self._async_search(title)

    async def _async_search(self, title: str) -> Optional[str]:
        query, year = clean_title(title)
        try:
            async with self._session.get(
                TVMAZE_SEARCH_URL, params={"q": query}, timeout=TIMEOUT
            ) as resp:
                resp.raise_for_status()
                results = await resp.json()
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            # Not cached: try again when the programme next comes up
            _LOGGER.debug("TVmaze lookup for %r failed: %s", query, err)
            raise SourceError from err

        wanted = _fold(query)
        matches = [
            r for r in results or []
            if (r.get("show") or {}).get("image")
            and _fold(r["show"].get("name") or "") == wanted
        ]
        url = None
        if matches:
            # A matching year first (titles may end in "(2018)"), then TVmaze's own ranking
            show = max(
                matches,
                key=lambda r: (year is not None and _premiered_year(r["show"]) == year, r.get("score") or 0),
            )["show"]
            url = show["image"].get("original") or show["image"].get("medium")
            _LOGGER.debug("TVmaze artwork for %r: %s", title, url)
        else:
            _LOGGER.debug("No TVmaze match for %r", title)

        if len(self._cache) >= MAX_CACHE:
            self._cache.pop(next(iter(self._cache)))
        self._cache[title] = url
        return url


class ProgrammeArtwork:
    """Artwork for a programme title: TMDB first if a key is set, then TVmaze.

    Which picture a title has (or that it has none, for MISS_SECONDS) and the
    pictures themselves are kept in the "artwork" disk cache, so a title is
    only looked up online, and a picture only downloaded, when it isn't there.
    """

    def __init__(self, hass: HomeAssistant) -> None:
        self._hass = hass
        self.cache = DiskCache(hass, "artwork")
        self.tvmaze = TvmazeArtwork(hass)
        self.tmdb: Optional[TmdbArtwork] = None
        self._tmdb_key: Optional[str] = None

    def set_tmdb_key(self, api_key: Optional[str]) -> bool:
        """Use TMDB as well (an API key) or not (None/empty); True if that changed."""
        api_key = (api_key or "").strip() or None
        if api_key == self._tmdb_key:
            return False
        self._tmdb_key = api_key
        self.tmdb = TmdbArtwork(self._hass, api_key) if api_key else None
        return True

    async def async_lookup(self, title: Optional[str]) -> Optional[str]:
        """Return an image URL for a programme title, or None if no source has a confident match."""
        if not title:
            return None
        key = f"title:{title}"
        if entry := await self.cache.async_get(key):
            if entry.get("url") or time.time() - entry.get("checked", 0) < MISS_SECONDS:
                return entry.get("url")

        failed = False
        sources = [source for source in (self.tmdb, self.tvmaze) if source]
        for candidate in (title, series_title(title)):
            if not candidate:
                continue
            for source in sources:
                try:
                    url = await source.async_search(candidate)
                except SourceError:
                    failed = True
                    continue
                if url:
                    await self.cache.async_put(key, {"url": url})
                    return url
        if not failed:  # a source that couldn't be asked might have had it
            await self.cache.async_put(key, {"url": None})
        return None

    async def async_image(self, title: Optional[str]) -> tuple[Optional[bytes], Optional[str]]:
        """The picture for a programme title: (content, content type), or (None, None)."""
        url = await self.async_lookup(title)
        if not url:
            return None, None
        # Keyed by URL: the episodes of a series share one file
        key = f"image:{url}"
        if (entry := await self.cache.async_get(key)) and (content := await self.cache.async_read(entry)):
            return content, entry.get("type")
        content, content_type = await async_fetch_image(self._hass, url)
        if content:
            await self.cache.async_put(key, {"type": content_type}, content, extension(content_type))
        return content, content_type

    async def async_clear(self) -> None:
        """Forget every title's picture, on disk and in memory, so they are looked up again."""
        await self.cache.async_clear()
        self.tvmaze.clear()
        if self.tmdb:
            self.tmdb.clear()
