# PulseAudio Volume for Home Assistant

Master volume of the host's audio server — **PipeWire** (via `pipewire-pulse`)
or **PulseAudio** — as a Home Assistant media player: volume, mute and the
choice of the output device. Changes made elsewhere (e.g. by a Spotify
Connect player) show up immediately, no polling.

> Status: early release, tested with PipeWire on Raspberry Pi OS and Home
> Assistant Container.

## Features

- Media player for the **default output**: volume, volume up/down, mute.
- **Source** lists all outputs; selecting one makes it the default output
  (PipeWire moves the running streams).
- State *playing* while audio runs through the output, otherwise *idle*.
- Options: volume step (e.g. for a rotary knob) and a **maximum volume**.
- Reconnects by itself when the audio server restarts.

## Installation

### Marketplace

1. Settings → Marketplace → Add from link → `https://github.com/schroeder-robert/ha-pulse-volume` → Add.
2. Install **PulseAudio Volume** and restart Home Assistant.

### Manual

Copy `custom_components/pulse_volume` into `config/custom_components` and restart.

## Home Assistant Container

Mount the Pulse socket of the user running PipeWire (usually UID 1000):

```yaml
services:
  homeassistant:
    volumes:
      - /run/user/1000/pulse:/run/user/1000/pulse
```

Mount the folder, not the socket file: PipeWire recreates the socket when it
restarts. The official Home Assistant image already contains `libpulse`, which
this integration uses through `pulsectl`.

## Setup

*Settings → Devices & services → Add integration → PulseAudio Volume*, select
`unix:/run/user/1000/pulse/native`.

## Development

```bash
pip install pytest pytest-asyncio
pytest
```
