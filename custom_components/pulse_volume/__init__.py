"""PulseAudio Volume: master volume of PipeWire / PulseAudio on the host."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .client import PulsectlBackend
from .const import CONF_SERVER
from .coordinator import PulseCoordinator

PLATFORMS: list[Platform] = [Platform.MEDIA_PLAYER, Platform.SENSOR]

type PulseConfigEntry = ConfigEntry[PulseCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: PulseConfigEntry) -> bool:
    """Connect to the audio server."""
    coordinator = PulseCoordinator(
        hass, entry, PulsectlBackend(entry.data[CONF_SERVER])
    )
    await coordinator.async_start()
    entry.runtime_data = coordinator
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: PulseConfigEntry) -> bool:
    """Disconnect."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.async_stop()
    return unloaded


async def _async_update_listener(hass: HomeAssistant, entry: PulseConfigEntry) -> None:
    """Apply changed options."""
    await hass.config_entries.async_reload(entry.entry_id)
