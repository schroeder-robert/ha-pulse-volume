"""Media player for the default audio output."""

from __future__ import annotations

from homeassistant.components.media_player import (
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import PulseConfigEntry
from .client import Sink
from .const import CONF_VOLUME_STEP, DEFAULT_VOLUME_STEP, DOMAIN
from .coordinator import PulseCoordinator

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PulseConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the media player."""
    async_add_entities([PulseOutputPlayer(entry.runtime_data)])


class PulseOutputPlayer(CoordinatorEntity[PulseCoordinator], MediaPlayerEntity):
    """Volume, mute and output selection of the default output."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_device_class = MediaPlayerDeviceClass.SPEAKER
    _attr_supported_features = (
        MediaPlayerEntityFeature.VOLUME_SET
        | MediaPlayerEntityFeature.VOLUME_STEP
        | MediaPlayerEntityFeature.VOLUME_MUTE
        | MediaPlayerEntityFeature.SELECT_SOURCE
    )

    def __init__(self, coordinator: PulseCoordinator) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}_output"
        self._attr_volume_step = (
            int(entry.options.get(CONF_VOLUME_STEP, DEFAULT_VOLUME_STEP)) / 100
        )
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="PipeWire / PulseAudio",
            model="Audio output",
        )

    @property
    def _sink(self) -> Sink | None:
        return self.coordinator.data.default if self.coordinator.data else None

    @property
    def state(self) -> MediaPlayerState:
        """Playing while audio runs through the output."""
        sink = self._sink
        if sink is None:
            return MediaPlayerState.OFF
        return (
            MediaPlayerState.PLAYING
            if sink.state == "running"
            else MediaPlayerState.IDLE
        )

    @property
    def volume_level(self) -> float | None:
        """Volume of the default output."""
        sink = self._sink
        return sink.volume if sink else None

    @property
    def is_volume_muted(self) -> bool | None:
        """Mute state."""
        sink = self._sink
        return sink.muted if sink else None

    @property
    def source(self) -> str | None:
        """Current output."""
        sink = self._sink
        return sink.description if sink else None

    @property
    def source_list(self) -> list[str]:
        """Available outputs."""
        data = self.coordinator.data
        return [s.description for s in data.sinks] if data else []

    async def async_set_volume_level(self, volume: float) -> None:
        """Set the volume."""
        await self.coordinator.async_set_volume(volume)

    async def async_mute_volume(self, mute: bool) -> None:
        """Mute or unmute."""
        await self.coordinator.async_set_mute(mute)

    async def async_select_source(self, source: str) -> None:
        """Switch the output."""
        await self.coordinator.async_select_output(source)
