"""Serve the current captcha image to ai_task via media source."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.media_source.models import (
    BrowseMediaSource,
    MediaSource,
    MediaSourceItem,
    PlayMedia,
)
from homeassistant.core import HomeAssistant

from .const import CAPTCHA_MIME_TYPE, DATA_IMAGES, DOMAIN, MEDIA_URI_PREFIX


async def async_get_media_source(hass: HomeAssistant) -> MediaSource:
    """Set up the Trautz & Salmen media source."""
    return TrautzSalmenMediaSource(DOMAIN)


class TrautzSalmenMediaSource(MediaSource):
    """Resolves captcha temp files by id; nothing browsable."""

    async def async_resolve_media(self, item: MediaSourceItem) -> PlayMedia:
        """Return the captcha temp file stored under item.identifier."""
        path: Path | None = item.hass.data[DOMAIN][DATA_IMAGES].get(
            item.identifier
        )
        if path is None:
            raise ValueError(f"Unbekanntes Captcha-Bild: {item.identifier}")
        return PlayMedia(
            url=f"{MEDIA_URI_PREFIX}{item.identifier}",
            mime_type=CAPTCHA_MIME_TYPE,
            path=path,
        )

    async def async_browse_media(self, item: MediaSourceItem) -> BrowseMediaSource:
        """Empty folder so the media browser root keeps working."""
        return BrowseMediaSource(
            title="Trautz & Salmen Adventskalender",
            domain=DOMAIN,
            identifier=None,
            media_class="directory",
            media_content_type="",
            can_play=False,
            can_expand=False,
            children=[],
        )
