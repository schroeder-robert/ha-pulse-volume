"""Config flow for PulseAudio Volume."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .client import LibPulseMissing, PulsectlBackend, PulseError, find_servers
from .const import (
    CONF_MAX_VOLUME,
    CONF_SERVER,
    CONF_VOLUME_STEP,
    DEFAULT_MAX_VOLUME,
    DEFAULT_NAME,
    DEFAULT_VOLUME_STEP,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)


class PulseVolumeConfigFlow(ConfigFlow, domain=DOMAIN):
    """Select the audio server socket."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick the socket and check the connection."""
        errors: dict[str, str] = {}
        if user_input is not None:
            server = user_input[CONF_SERVER].strip()
            if not server.startswith(("unix:", "tcp:", "/")):
                server = f"unix:{server}"
            if server.startswith("/"):
                server = f"unix:{server}"
            self._async_abort_entries_match({CONF_SERVER: server})
            backend = PulsectlBackend(server)
            try:
                await backend.connect()
                state = await backend.state()
            except LibPulseMissing as err:
                _LOGGER.error("pulsectl / libpulse could not be loaded: %s", err)
                errors["base"] = "no_libpulse"
            except PulseError as err:
                _LOGGER.debug("Connecting to %s failed: %s", server, err)
                errors["base"] = "cannot_connect"
            else:
                _LOGGER.debug("Found %s outputs", len(state.sinks))
                return self.async_create_entry(
                    title=user_input.get(CONF_NAME) or DEFAULT_NAME,
                    data={CONF_SERVER: server},
                )
            finally:
                backend.close()

        servers = await self.hass.async_add_executor_job(find_servers)
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_SERVER,
                    default=servers[0]
                    if servers
                    else "unix:/run/user/1000/pulse/native",
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=servers,
                        custom_value=True,
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Optional(CONF_NAME, default=DEFAULT_NAME): str,
            }
        )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(schema, user_input),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return PulseVolumeOptionsFlow()


class PulseVolumeOptionsFlow(OptionsFlow):
    """Volume step and limit."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the options."""
        if user_input is not None:
            return self.async_create_entry(
                data={k: int(v) for k, v in user_input.items()}
            )
        options = self.config_entry.options

        def percent(minimum: int) -> NumberSelector:
            return NumberSelector(
                NumberSelectorConfig(
                    min=minimum,
                    max=100,
                    step=1,
                    unit_of_measurement="%",
                    mode=NumberSelectorMode.SLIDER,
                )
            )

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_VOLUME_STEP,
                        default=options.get(CONF_VOLUME_STEP, DEFAULT_VOLUME_STEP),
                    ): percent(1),
                    vol.Required(
                        CONF_MAX_VOLUME,
                        default=options.get(CONF_MAX_VOLUME, DEFAULT_MAX_VOLUME),
                    ): percent(10),
                }
            ),
        )
