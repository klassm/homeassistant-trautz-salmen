"""Config flow: one entry per Adventskalender account."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import CONF_AI_TASK_ENTITY, CONF_EMAIL, CONF_NAME, DOMAIN

STEP_USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_NAME): str,
        vol.Required(CONF_EMAIL): str,
        vol.Required(CONF_AI_TASK_ENTITY): selector.EntitySelector(
            selector.EntitySelectorConfig(domain="ai_task")
        ),
    }
)


class TrautzSalmenConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the Trautz & Salmen Adventskalender config flow."""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Add an account."""
        errors: dict[str, str] = {}
        if user_input is not None:
            if "@" not in user_input[CONF_EMAIL]:
                errors[CONF_EMAIL] = "invalid_email"
            else:
                await self.async_set_unique_id(user_input[CONF_EMAIL].lower())
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"{user_input[CONF_NAME]} <{user_input[CONF_EMAIL]}>",
                    data=user_input,
                )
        return self.async_show_form(
            step_id="user", data_schema=STEP_USER_SCHEMA, errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: Any,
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
            if "@" not in user_input[CONF_EMAIL]:
                errors[CONF_EMAIL] = "invalid_email"
            else:
                return self.async_create_entry(title="", data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                STEP_USER_SCHEMA, self.config_entry.data
            ),
            errors=errors,
        )
