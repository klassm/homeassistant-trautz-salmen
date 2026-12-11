"""The Trautz & Salmen Adventskalender integration."""

from __future__ import annotations

import asyncio
from functools import partial
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.util import dt as dt_util

from . import ai, solver
from .const import (
    CONF_AI_TASK_ENTITY,
    CONF_EMAIL,
    CONF_NAME,
    DATA_IMAGES,
    DATA_LOCK,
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


async def async_setup(hass: HomeAssistant, config: Any) -> bool:
    """Register the solve service once for the whole integration."""
    hass.data.setdefault(DOMAIN, {})[DATA_IMAGES] = {}
    hass.data[DOMAIN][DATA_LOCK] = asyncio.Lock()
    hass.services.async_register(
        DOMAIN,
        SERVICE_SOLVE,
        _async_solve,
        schema=SOLVE_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    return True


async def async_setup_entry(
    hass: HomeAssistant, entry: TrautzSalmenConfigEntry
) -> bool:
    """Set up one account from a config entry."""
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: TrautzSalmenConfigEntry
) -> bool:
    """Unload one account; the service stays for the remaining ones."""
    return True


async def _async_solve(call: ServiceCall) -> ServiceResponse:
    """Solve one day for every configured account."""
    hass = call.hass
    lock: asyncio.Lock = hass.data[DOMAIN][DATA_LOCK]
    if lock.locked():
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="solve_already_running"
        )
    day = call.data.get("day")
    if day is None:
        now = dt_util.now()
        if now.month != 12 or not 1 <= now.day <= 24:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="not_december",
                translation_placeholders={"date": f"{now.day}.{now.month}."},
            )
        day = now.day
    submit = call.data["submit"]

    results = []
    async with lock:
        for entry in list(hass.config_entries.async_loaded_entries(DOMAIN)):
            # An entry removed while an earlier account was solving is skipped.
            if entry.state is not ConfigEntryState.LOADED:
                continue
            account = Account(entry.data[CONF_NAME], entry.data[CONF_EMAIL])
            results.append(
                await solver.solve_for_account(
                    account,
                    day,
                    partial(ai.async_solve, hass, entry.data[CONF_AI_TASK_ENTITY]),
                    submit,
                )
            )
    return {"results": results}
