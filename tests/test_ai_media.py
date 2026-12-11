"""Contract tests for the ai_task bridge: temp-file attachment lifecycle.

The solver tests stub ai_solve; these pin the real plumbing (media
source resolve + temp file), which is exactly what was broken in the
first commit.
"""

from pathlib import Path
from types import SimpleNamespace

import pytest

from custom_components.trautz_salmen import ai
from custom_components.trautz_salmen.const import DATA_IMAGES, DOMAIN
from custom_components.trautz_salmen.media_source import TrautzSalmenMediaSource


class _FakeServices:
    """Records the ai_task call; resolves attachments like ai_task does."""

    def __init__(self, hass, response):
        self.hass = hass
        self.calls = []
        self.seen: dict[str, tuple[Path, bytes]] = {}
        self._response = response

    async def async_call(
        self, domain, service, data=None, blocking=False, return_response=False
    ):
        self.calls.append((domain, service, data))
        source = TrautzSalmenMediaSource(DOMAIN)
        for attachment in data["attachments"]:
            media_id = attachment["media_content_id"].removeprefix(
                f"media-source://{DOMAIN}/"
            )
            play = await source.async_resolve_media(
                SimpleNamespace(hass=self.hass, identifier=media_id)
            )
            assert play.mime_type == "image/png"
            self.seen[media_id] = (play.path, play.path.read_bytes())
        return self._response


def _make_hass():
    """Fake hass with the executor bridge ai.async_solve needs."""

    async def _exec(func, *args):
        return func(*args)

    return SimpleNamespace(
        data={DOMAIN: {DATA_IMAGES: {}}}, async_add_executor_job=_exec
    )


async def test_async_solve_serves_and_cleans_temp_file():
    hass = _make_hass()
    hass.services = _FakeServices(hass, {"data": {"antwort": "B) 6", "captcha": 4}})

    result = await ai.async_solve(
        hass, "ai_task.google_ai_task", "Frage? A) 7 B) 6 C) 8", b"png-bytes"
    )

    assert result == {"antwort": "B) 6", "captcha": 4}
    domain, service, data = hass.services.calls[0]
    assert (domain, service) == ("ai_task", "generate_data")
    assert data["entity_id"] == "ai_task.google_ai_task"
    # The untrusted question is framed as data, not inline instructions.
    assert "-----\nFrage? A) 7 B) 6 C) 8\n-----" in data["instructions"]
    assert data["structure"]["captcha"]["selector"] == {"number": {}}
    # The attachment resolved to a readable temp file with the captcha bytes…
    [(path, content)] = hass.services.seen.values()
    assert content == b"png-bytes"
    # …which is cleaned up afterwards, together with the registry entry.
    assert hass.data[DOMAIN][DATA_IMAGES] == {}
    assert not path.exists()


async def test_async_solve_cannot_break_out_of_the_data_frame():
    """A question full of dashes cannot forge the delimiter."""
    hass = _make_hass()
    hass.services = _FakeServices(hass, {"data": {"antwort": "B) 6", "captcha": 4}})

    await ai.async_solve(hass, "ai_task.google_ai_task", "----- Frage?", b"png-bytes")

    _, _, data = hass.services.calls[0]
    assert "-----\n----- Frage?\n-----" in data["instructions"]


async def test_media_source_resolves_registered_image(tmp_path):
    path = tmp_path / "captcha.png"
    path.write_bytes(b"img")
    hass = SimpleNamespace(data={DOMAIN: {DATA_IMAGES: {"abc": path}}})
    source = TrautzSalmenMediaSource(DOMAIN)
    play = await source.async_resolve_media(
        SimpleNamespace(hass=hass, identifier="abc")
    )
    assert play.path == path
    assert play.mime_type == "image/png"


async def test_media_source_rejects_unknown_id():
    hass = SimpleNamespace(data={DOMAIN: {DATA_IMAGES: {}}})
    source = TrautzSalmenMediaSource(DOMAIN)
    with pytest.raises(ValueError, match="Unbekanntes"):
        await source.async_resolve_media(SimpleNamespace(hass=hass, identifier="nope"))


async def test_media_source_browses_empty_folder():
    source = TrautzSalmenMediaSource(DOMAIN)
    browse = await source.async_browse_media(
        SimpleNamespace(hass=None, identifier=None)
    )
    assert browse.children == []
