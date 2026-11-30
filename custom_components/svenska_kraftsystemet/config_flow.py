"""Configuration and optional Fingrid settings for Svenska kraftsystemet."""
from __future__ import annotations

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType

from .api import EntsoeClient, EntsoeAPIError
from .const import DOMAIN, CONF_API_KEY

CONF_FINGRID_API_KEY = "fingrid_api_key"


class SwedishGridConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Set up ENTSO-E and expose optional Fingrid credentials."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            await self.async_set_unique_id("se_entsoe")
            self._abort_if_unique_id_configured()
            client = EntsoeClient(async_get_clientsession(self.hass), user_input[CONF_API_KEY])
            try:
                await client.verify_key()
            except EntsoeAPIError:
                errors["base"] = "cannot_connect"
            else:
                return self.async_create_entry(title="Svenska kraftsystemet", data=user_input)
        schema = vol.Schema({vol.Required(CONF_API_KEY): str})
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: config_entries.ConfigEntry):
        """Expose settings for the existing config entry."""
        return SwedishGridOptionsFlow()


class SwedishGridOptionsFlow(config_entries.OptionsFlow):
    """Manage the optional Fingrid key without changing ENTSO-E credentials."""

    async def async_step_init(self, user_input=None):
        if user_input is not None:
            # A blank field means unchanged, never delete an existing secret.
            options = dict(self.config_entry.options)
            provided_key = (user_input.get(CONF_FINGRID_API_KEY) or "").strip()
            if provided_key:
                options[CONF_FINGRID_API_KEY] = provided_key
            return self.async_create_entry(data=options)

        # Do not pre-fill API secrets into the form.
        schema = vol.Schema({
            vol.Optional(CONF_FINGRID_API_KEY): TextSelector(
                TextSelectorConfig(type=TextSelectorType.PASSWORD)
            ),
        })
        return self.async_show_form(step_id="init", data_schema=schema)
