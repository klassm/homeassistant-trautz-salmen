"""The Trautz & Salmen Adventskalender integration."""

from __future__ import annotations

from functools import partial
from pathlib import Path
from tempfile import gettempdir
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

from .const import (
    CAPTCHA_FILE_PREFIX,
    CONF_AI_TASK_ENTITY,
    CONF_EMAIL,
    CONF_NAME,
    DATA_IMAGES,
    DATA_RUNNING,
    DOMAIN,
    SERVICE_SOLVE,
)

SOLVE_SCHEMA = vol.Schema(
    {
        vol.Optional("submit", default=True): bool,
    }
)


async def async_setup(hass: HomeAssistant, config: Any) -> bool:
    """Register the adventskalender_solve action once for the whole integration."""
    hass.data.setdefault(DOMAIN, {})[DATA_IMAGES] = {}
    # setdefault: a reload must not clobber the flag while a run is in flight.
    hass.data[DOMAIN].setdefault(DATA_RUNNING, False)
    for stale in Path(gettempdir()).glob(f"{CAPTCHA_FILE_PREFIX}*"):
        # Orphaned captchas from a hard kill mid-solve.
        await hass.async_add_executor_job(stale.unlink, True)
    hass.services.async_register(
        DOMAIN,
        SERVICE_SOLVE,
        _async_adventskalender_solve,
        schema=SOLVE_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up one account from a config entry."""
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload one account; the service stays for the remaining ones."""
    return True


async def _async_adventskalender_solve(call: ServiceCall) -> ServiceResponse:
    """Solve today's door for every configured account."""
    # Imported here so loading the config flow does not need the
    # beautifulsoup4 requirement, which HA installs only at setup time.
    from . import ai, solver
    from .solver import Account

    hass = call.hass
    now = dt_util.now()
    if now.month != 12 or not 1 <= now.day <= 24:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="not_december",
            translation_placeholders={"date": f"{now.day}.{now.month}."},
        )
    entries = [
        entry
        for entry in hass.config_entries.async_loaded_entries(DOMAIN)
        if entry.state is ConfigEntryState.LOADED
    ]
    if not entries:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="no_accounts"
        )
    if hass.data[DOMAIN][DATA_RUNNING]:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="adventskalender_solve_already_running",
        )
    # No await between check and set, so the flag cannot be raced.
    hass.data[DOMAIN][DATA_RUNNING] = True

    results = []
    try:
        for entry in entries:
            account = Account(entry.data[CONF_NAME], entry.data[CONF_EMAIL])
            results.append(
                await solver.adventskalender_solve_for_account(
                    account,
                    now.day,
                    partial(ai.async_solve, hass, entry.data[CONF_AI_TASK_ENTITY]),
                    call.data["submit"],
                )
            )
    finally:
        hass.data[DOMAIN][DATA_RUNNING] = False
    return {"results": results}
