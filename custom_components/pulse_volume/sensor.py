"""Volume of the default output in percent (for labels and history)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.const import PERCENTAGE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import PulseConfigEntry
from .const import DOMAIN
from .coordinator import PulseCoordinator

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PulseConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the volume sensor."""
    async_add_entities([PulseVolumeSensor(entry.runtime_data)])


class PulseVolumeSensor(CoordinatorEntity[PulseCoordinator], SensorEntity):
    """Volume of the default output, 0-100 %."""

    _attr_has_entity_name = True
    _attr_translation_key = "volume"
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0

    def __init__(self, coordinator: PulseCoordinator) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}_volume"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})

    @property
    def native_value(self) -> int | None:
        """Volume in percent."""
        data = self.coordinator.data
        sink = data.default if data else None
        if sink is None or sink.volume is None:
            return None
        return round(sink.volume * 100)

    @property
    def icon(self) -> str:
        """Speaker icon by level, crossed out when muted."""
        data = self.coordinator.data
        sink = data.default if data else None
        if sink is None or sink.muted or not sink.volume:
            return "mdi:volume-off"
        if sink.volume < 0.34:
            return "mdi:volume-low"
        if sink.volume < 0.67:
            return "mdi:volume-medium"
        return "mdi:volume-high"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Mute state and output name."""
        data = self.coordinator.data
        sink = data.default if data else None
        return {
            "muted": sink.muted if sink else None,
            "output": sink.description if sink else None,
        }
