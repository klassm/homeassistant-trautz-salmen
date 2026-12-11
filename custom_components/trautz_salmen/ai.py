"""Solve quiz question and captcha via an ai_task entity."""

from __future__ import annotations

import uuid
from typing import Any

from homeassistant.core import HomeAssistant

from .const import DATA_IMAGES, DOMAIN


async def async_solve(
    hass: HomeAssistant,
    ai_task_entity: str,
    question: str,
    captcha_bytes: bytes,
) -> dict[str, Any]:
    """Answer the quiz question and the captcha image via ai_task.

    The captcha bytes are exposed through our media source under a fresh
    id, ai_task picks them up through its media attachment resolution.
    """
    image_id = uuid.uuid4().hex
    hass.data.setdefault(DOMAIN, {}).setdefault(DATA_IMAGES, {})[image_id] = (
        captcha_bytes
    )
    try:
        response = await hass.services.async_call(
            "ai_task",
            "generate_data",
            {
                "task_name": "Adventskalender",
                "entity_id": ai_task_entity,
                "instructions": (
                    "Du nimmst an einem Adventskalender-Quiz teil.\n"
                    f"Quizfrage mit Antwortoptionen: {question}\n"
                    "Gib die korrekte Antwortoption unverändert zurück, "
                    "z. B. 'B) 6'.\n"
                    "Im angehängten Bild siehst du ein Captcha mit einer "
                    "Rechenaufgabe. Berechne das Ergebnis und gib es als "
                    "Zahl an."
                ),
                "structure": {
                    "antwort": {
                        "description": ("Die korrekte Antwortoption, z. B. 'B) 6'"),
                        "selector": {"text": {}},
                        "required": True,
                    },
                    "captcha": {
                        "description": "Ergebnis der Captcha-Rechenaufgabe",
                        "selector": {"number": {}},
                        "required": True,
                    },
                },
                "attachments": [
                    {
                        "media_content_id": f"media-source://{DOMAIN}/{image_id}",
                        "media_content_type": "image/png",
                    }
                ],
            },
            blocking=True,
            return_response=True,
        )
    finally:
        hass.data[DOMAIN][DATA_IMAGES].pop(image_id, None)

    data = response["data"]
    return {"antwort": data["antwort"], "captcha": data["captcha"]}
