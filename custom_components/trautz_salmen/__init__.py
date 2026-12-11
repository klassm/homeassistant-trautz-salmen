"""The Trautz & Salmen Adventskalender integration."""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import ServiceValidationError

from . import ai, solver
from .const import (
    CONF_AI_TASK_ENTITY,
    CONF_EMAIL,
    CONF_NAME,
    DATA_ENTRIES,
    DOMAIN,
    SERVICE_SOLVE,
)
from .solver import Account

SOLVE_SCHEMA = vol.Schema(
    {
        vol.Optional("day"): vol.All(vol.Coerce(int), vol.Range(min=1, max=24)),
        vol.Optional("submit", default=True): bool,
    }
)

type TrautzSalmenConfigEntry = ConfigEntry


async def async_setup_entry(
    hass: HomeAssistant, entry: TrautzSalmenConfigEntry
) -> bool:
    """Set up one account from a config entry."""
    hass.data.setdefault(DOMAIN, {}).setdefault(DATA_ENTRIES, {})[entry.entry_id] = (
        entry
    )
    if not hass.services.has_service(DOMAIN, SERVICE_SOLVE):
        hass.services.async_register(
            DOMAIN,
            SERVICE_SOLVE,
            _async_solve_handler(hass),
            schema=SOLVE_SCHEMA,
            supports_response=SupportsResponse.OPTIONAL,
        )
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: TrautzSalmenConfigEntry
) -> bool:
    """Remove one account; drop the service with the last one."""
    entries = hass.data[DOMAIN][DATA_ENTRIES]
    entries.pop(entry.entry_id)
    if not entries:
        hass.services.async_remove(DOMAIN, SERVICE_SOLVE)
    return True


def _async_solve_handler(
    hass: HomeAssistant,
) -> Callable[[ServiceCall], Any]:
    async def _async_solve(call: ServiceCall) -> ServiceResponse:
        day = call.data.get("day")
        if day is None:
            now = dt.datetime.now()
            if now.month != 12 or not 1 <= now.day <= 24:
                raise ServiceValidationError(
                    f"Heute ist kein Adventskalender-Tag ({now:%d. %B})"
                )
            day = now.day
        submit = call.data.get("submit", True)

        results = []
        for entry in list(hass.data[DOMAIN][DATA_ENTRIES].values()):
            account = Account(entry.data[CONF_NAME], entry.data[CONF_EMAIL])
            entity_id = entry.data[CONF_AI_TASK_ENTITY]

            async def _ai_solve(
                question: str, captcha_bytes: bytes, _entity_id: str = entity_id
            ) -> dict[str, Any]:
                return await ai.async_solve(hass, _entity_id, question, captcha_bytes)

            results.append(
                await solver.solve_for_account(account, day, _ai_solve, submit)
            )
        return {"results": results}

    return _async_solve
