"""Diagnostics for PulseAudio Volume."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.core import HomeAssistant

from . import PulseConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: PulseConfigEntry
) -> dict[str, Any]:
    """Server, options and outputs."""
    coordinator = entry.runtime_data
    return {
        "data": dict(entry.data),
        "options": dict(entry.options),
        "connected": coordinator.last_update_success,
        "state": asdict(coordinator.data) if coordinator.data else None,
    }
