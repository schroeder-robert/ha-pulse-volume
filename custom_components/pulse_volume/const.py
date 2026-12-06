"""Constants for the PulseAudio Volume integration."""

from typing import Final

DOMAIN: Final = "pulse_volume"
DEFAULT_NAME: Final = "Audio"

CONF_SERVER: Final = "server"
CONF_VOLUME_STEP: Final = "volume_step"
CONF_MAX_VOLUME: Final = "max_volume"

DEFAULT_VOLUME_STEP: Final = 5  # percent
DEFAULT_MAX_VOLUME: Final = 100  # percent

RECONNECT_DELAY: Final = 10.0
EVENT_DEBOUNCE: Final = 0.05
