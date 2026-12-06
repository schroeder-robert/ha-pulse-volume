"""Tests for the client helpers."""

import builtins

import pytest

from custom_components.pulse_volume import client
from custom_components.pulse_volume.client import (
    AudioState,
    LibPulseMissing,
    PulsectlBackend,
    Sink,
    _state_name,
)

SPEAKERS = Sink("alsa_output.speakers", "Lautsprecher", 0.4, False, "running")
HEADPHONES = Sink("bluez_output.hp", "Kopfhörer", 0.7, True, "suspended")


def test_audio_state() -> None:
    state = AudioState("alsa_output.speakers", (SPEAKERS, HEADPHONES))
    assert state.default is SPEAKERS
    assert state.by_description("Kopfhörer") is HEADPHONES
    assert state.by_description("x") is None
    assert AudioState("missing", (SPEAKERS,)).default is None


def test_state_name() -> None:
    class EnumValue:
        _value = "running"

        def __str__(self) -> str:
            return "<EnumValue sink/source-state=running>"

    assert _state_name(EnumValue()) == "running"
    assert _state_name("idle") == "idle"


def test_find_servers(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("PULSE_SERVER", "unix:/run/user/1000/pulse/native")
    monkeypatch.setattr(
        client.glob,
        "glob",
        lambda pattern: ["/run/user/1000/pulse/native", "/run/user/1001/pulse/native"],
    )
    monkeypatch.setattr(client.os.path, "exists", lambda path: False)
    assert client.find_servers() == [
        "unix:/run/user/1000/pulse/native",
        "unix:/run/user/1001/pulse/native",
    ]


async def test_missing_library(monkeypatch) -> None:
    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name.startswith("pulsectl"):
            raise OSError("libpulse.so.0: cannot open shared object file")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    with pytest.raises(LibPulseMissing):
        await PulsectlBackend("unix:/x").connect()
