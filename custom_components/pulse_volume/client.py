"""PulseAudio / PipeWire-Pulse access via pulsectl-asyncio (libpulse)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass
import glob
import logging
import os
from typing import Any, Protocol

_LOGGER = logging.getLogger(__name__)

CLIENT_NAME = "home-assistant"


class PulseError(Exception):
    """Connection or command failed."""


class LibPulseMissing(PulseError):
    """pulsectl or libpulse cannot be loaded."""


@dataclass(frozen=True, slots=True)
class Sink:
    """An audio output."""

    name: str
    description: str
    volume: float  # 0..1 (average of all channels, capped at 1)
    muted: bool
    state: str  # running, idle, suspended, ...


@dataclass(frozen=True, slots=True)
class AudioState:
    """Snapshot of the outputs."""

    default_sink: str | None
    sinks: tuple[Sink, ...]

    @property
    def default(self) -> Sink | None:
        """The default output."""
        return next((s for s in self.sinks if s.name == self.default_sink), None)

    def by_description(self, description: str) -> Sink | None:
        """Output by its (displayed) description."""
        return next((s for s in self.sinks if s.description == description), None)


class PulseBackend(Protocol):
    """What the coordinator needs (lets tests use a fake)."""

    async def connect(self) -> None: ...
    async def state(self) -> AudioState: ...
    def events(self) -> AsyncIterator[Any]: ...
    async def set_volume(self, sink: str, volume: float) -> None: ...
    async def set_mute(self, sink: str, mute: bool) -> None: ...
    async def set_default(self, sink: str) -> None: ...
    def close(self) -> None: ...


def find_servers() -> list[str]:
    """Pulse sockets reachable from here (e.g. mounted from the host)."""
    candidates = []
    if env := os.environ.get("PULSE_SERVER"):
        candidates.append(env)
    candidates += [f"unix:{p}" for p in sorted(glob.glob("/run/user/*/pulse/native"))]
    if os.path.exists("/run/pulse/native"):
        candidates.append("unix:/run/pulse/native")
    return list(dict.fromkeys(candidates))


def _state_name(state: Any) -> str:
    # pulsectl EnumValue: str() looks like "<EnumValue sink/source-state=running>"
    value = getattr(state, "_value", None)
    return str(value if value is not None else state)


class PulsectlBackend:
    """PulseBackend on top of pulsectl-asyncio."""

    def __init__(self, server: str | None) -> None:
        self._server = server
        self._pulse = None

    async def connect(self) -> None:
        """Connect to the server."""
        try:
            import pulsectl  # noqa: PLC0415
            import pulsectl_asyncio  # noqa: PLC0415
        except (ImportError, OSError) as err:  # OSError: libpulse missing
            raise LibPulseMissing(str(err)) from err

        self.close()
        try:
            self._pulse = pulsectl_asyncio.PulseAsync(CLIENT_NAME, server=self._server)
            await self._pulse.connect()
        except (pulsectl.PulseError, OSError) as err:
            self.close()
            raise PulseError(
                f"cannot connect to {self._server or 'default server'}: {err}"
            ) from err

    def _require(self):
        if self._pulse is None:
            raise PulseError("not connected")
        return self._pulse

    async def state(self) -> AudioState:
        """Read the default sink and all sinks."""
        import pulsectl  # noqa: PLC0415

        pulse = self._require()
        try:
            info = await pulse.server_info()
            sinks = await pulse.sink_list()
        except (pulsectl.PulseError, OSError) as err:
            raise PulseError(str(err)) from err
        return AudioState(
            default_sink=info.default_sink_name,
            sinks=tuple(
                Sink(
                    name=s.name,
                    description=s.description or s.name,
                    volume=min(1.0, round(s.volume.value_flat, 4)),
                    muted=bool(s.mute),
                    state=_state_name(s.state),
                )
                for s in sinks
            ),
        )

    async def events(self) -> AsyncIterator[Any]:
        """Yield sink and server change events until the connection ends."""
        import pulsectl  # noqa: PLC0415

        pulse = self._require()
        try:
            async for event in pulse.subscribe_events("sink", "server"):
                yield event
        except (pulsectl.PulseError, OSError) as err:
            raise PulseError(str(err)) from err

    async def _sink(self, name: str):
        pulse = self._require()
        return await pulse.get_sink_by_name(name)

    async def set_volume(self, sink: str, volume: float) -> None:
        """Set all channels of ``sink`` to ``volume`` (0..1)."""
        import pulsectl  # noqa: PLC0415

        try:
            await self._require().volume_set_all_chans(await self._sink(sink), volume)
        except (pulsectl.PulseError, OSError) as err:
            raise PulseError(str(err)) from err

    async def set_mute(self, sink: str, mute: bool) -> None:
        """Mute or unmute ``sink``."""
        import pulsectl  # noqa: PLC0415

        try:
            await self._require().mute(await self._sink(sink), mute)
        except (pulsectl.PulseError, OSError) as err:
            raise PulseError(str(err)) from err

    async def set_default(self, sink: str) -> None:
        """Make ``sink`` the default output (PipeWire moves the streams)."""
        import pulsectl  # noqa: PLC0415

        try:
            await self._require().sink_default_set(sink)
        except (pulsectl.PulseError, OSError) as err:
            raise PulseError(str(err)) from err

    def close(self) -> None:
        """Disconnect."""
        if self._pulse is not None:
            try:
                self._pulse.close()
            except Exception:
                _LOGGER.debug("Closing the connection failed", exc_info=True)
            self._pulse = None
