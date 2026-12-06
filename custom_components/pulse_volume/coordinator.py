"""Keeps the audio state in sync via PulseAudio events (push, no polling)."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from typing import TYPE_CHECKING

from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryNotReady, HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .client import AudioState, PulseBackend, PulseError
from .const import (
    CONF_MAX_VOLUME,
    CONF_SERVER,
    DEFAULT_MAX_VOLUME,
    DOMAIN,
    EVENT_DEBOUNCE,
    RECONNECT_DELAY,
)

if TYPE_CHECKING:
    from . import PulseConfigEntry

_LOGGER = logging.getLogger(__name__)


class PulseCoordinator(DataUpdateCoordinator[AudioState]):
    """Connection, event loop and commands."""

    config_entry: PulseConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: PulseConfigEntry, backend: PulseBackend
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN)
        self.backend = backend
        self._task: asyncio.Task | None = None
        self._refresh_pending = False

    @property
    def max_volume(self) -> float:
        """Upper volume limit (0..1)."""
        return (
            int(self.config_entry.options.get(CONF_MAX_VOLUME, DEFAULT_MAX_VOLUME))
            / 100
        )

    async def async_start(self) -> None:
        """Connect, read the state and start listening for events."""
        try:
            await self.backend.connect()
            self.async_set_updated_data(await self.backend.state())
        except PulseError as err:
            self.backend.close()
            raise ConfigEntryNotReady(
                translation_domain=DOMAIN,
                translation_key="cannot_connect",
                translation_placeholders={
                    "server": self.config_entry.data[CONF_SERVER],
                    "error": str(err),
                },
            ) from err
        self._task = self.config_entry.async_create_background_task(
            self.hass, self._async_run(), f"{DOMAIN} events"
        )

    async def async_stop(self) -> None:
        """Stop listening and disconnect."""
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None
        self.backend.close()

    async def _async_run(self) -> None:
        connected = True
        while True:
            try:
                if not connected:
                    await self.backend.connect()
                    self.async_set_updated_data(await self.backend.state())
                    _LOGGER.info("Reconnected to the audio server")
                connected = True
                async for _event in self.backend.events():
                    self._schedule_refresh()
                raise PulseError("event stream ended")
            except PulseError as err:
                if connected:
                    _LOGGER.warning("Audio server connection lost: %s", err)
                connected = False
                self.backend.close()
                self.async_set_update_error(err)
                await asyncio.sleep(RECONNECT_DELAY)

    @callback
    def _schedule_refresh(self) -> None:
        # Volume changes come in bursts (one event per step); read once.
        if self._refresh_pending:
            return
        self._refresh_pending = True
        self.config_entry.async_create_background_task(
            self.hass, self._async_refresh_state(), f"{DOMAIN} refresh"
        )

    async def _async_refresh_state(self) -> None:
        await asyncio.sleep(EVENT_DEBOUNCE)
        self._refresh_pending = False
        try:
            self.async_set_updated_data(await self.backend.state())
        except PulseError as err:
            _LOGGER.debug("Reading the state failed: %s", err)

    # -- commands -------------------------------------------------------

    def _default_sink(self) -> str:
        sink = self.data.default if self.data else None
        if sink is None:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="no_output"
            )
        return sink.name

    async def _async_command(self, coro) -> None:
        try:
            await coro
        except PulseError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="command_failed",
                translation_placeholders={"error": str(err)},
            ) from err
        self._schedule_refresh()

    async def async_set_volume(self, volume: float) -> None:
        """Set the volume of the default output (capped at the maximum)."""
        volume = max(0.0, min(self.max_volume, volume))
        await self._async_command(self.backend.set_volume(self._default_sink(), volume))

    async def async_set_mute(self, mute: bool) -> None:
        """Mute or unmute the default output."""
        await self._async_command(self.backend.set_mute(self._default_sink(), mute))

    async def async_select_output(self, description: str) -> None:
        """Make another output the default."""
        sink = self.data.by_description(description) if self.data else None
        if sink is None:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="unknown_output",
                translation_placeholders={"output": description},
            )
        await self._async_command(self.backend.set_default(sink.name))
