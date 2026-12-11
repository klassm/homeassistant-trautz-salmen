"""Config flow: one entry per Adventskalender account."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers.selector import EntitySelector, EntitySelectorConfig

from .const import CONF_AI_TASK_ENTITY, CONF_EMAIL, CONF_NAME, DOMAIN

STEP_USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_NAME): str,
        vol.Required(CONF_EMAIL): str,
        vol.Required(CONF_AI_TASK_ENTITY): EntitySelector(
            EntitySelectorConfig(
                domain="ai_task",
                # Under `filter` since HA 2026.12; the dotted strings are
                # resolved by HA itself, so no ai_task import is needed here.
                filter={
                    "supported_features": [
                        "ai_task.AITaskEntityFeature.GENERATE_DATA",
                        "ai_task.AITaskEntityFeature.SUPPORT_ATTACHMENTS",
                    ]
                },
            )
        ),
    }
)


def _validate(user_input: dict[str, Any]) -> dict[str, str]:
    """Return per-field errors for the given input."""
    errors: dict[str, str] = {}
    if "@" not in user_input[CONF_EMAIL]:
        errors[CONF_EMAIL] = "invalid_email"
    return errors


class TrautzSalmenConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the Trautz & Salmen Adventskalender config flow."""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Add an account."""
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _validate(user_input)
            if not errors:
                await self.async_set_unique_id(user_input[CONF_EMAIL].lower())
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"{user_input[CONF_NAME]} <{user_input[CONF_EMAIL]}>",
                    data=user_input,
                )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                STEP_USER_SCHEMA, user_input or {}
            ),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: ConfigEntry,
    ) -> TrautzSalmenOptionsFlow:
        """Return the options flow."""
        return TrautzSalmenOptionsFlow()


class TrautzSalmenOptionsFlow(OptionsFlow):
    """Edit an existing account."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _validate(user_input)
            email = user_input[CONF_EMAIL].lower()
            for other in self.hass.config_entries.async_entries(DOMAIN):
                if other.entry_id != self.config_entry.entry_id:
                    if other.unique_id == email:
                        errors[CONF_EMAIL] = "duplicate_email"
                        break
            if not errors:
                self.hass.config_entries.async_update_entry(
                    self.config_entry,
                    data=user_input,
                    unique_id=email,
                    title=f"{user_input[CONF_NAME]} <{user_input[CONF_EMAIL]}>",
                )
                return self.async_create_entry(title="", data={})
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                STEP_USER_SCHEMA, user_input or self.config_entry.data
            ),
            errors=errors,
        )
