"""Serve the current captcha image to ai_task via media source."""

from __future__ import annotations

from homeassistant.components.media_source.models import (
    BrowseMediaSource,
    MediaImage,
    MediaSource,
    MediaSourceItem,
)
from homeassistant.core import HomeAssistant

from .const import DATA_IMAGES, DOMAIN


async def async_get_media_source(hass: HomeAssistant) -> MediaSource:
    """Set up the Trautz & Salmen media source."""
    return TrautzSalmenMediaSource(hass)


class TrautzSalmenMediaSource(MediaSource):
    """Serves in-memory captcha images; nothing browsable."""

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(DOMAIN)
        self.hass = hass

    async def async_get_media_image(self, item: MediaSourceItem) -> MediaImage | None:
        """Return the captcha image stored under item.identifier."""
        content = (
            self.hass.data.get(DOMAIN, {}).get(DATA_IMAGES, {}).get(item.identifier)
        )
        if content is None:
            return None
        return MediaImage(content=content, mime_type="image/png")

    async def async_resolve_media(self, item: MediaSourceItem):
        """Not needed: the image is served via async_get_media_image."""
        raise NotImplementedError

    async def async_browse_media(self, item: MediaSourceItem) -> BrowseMediaSource:
        """Empty folder so the media browser root keeps working."""
        return BrowseMediaSource(
            title="Trautz & Salmen Adventskalender",
            domain=DOMAIN,
            identifier=None,
            can_play=False,
            can_expand=False,
            children=[],
        )
