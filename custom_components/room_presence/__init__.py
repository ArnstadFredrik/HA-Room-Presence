"""Room Presence — avledet presence-sensor per rom."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN

PLATFORMS: list[str] = []  # fylles i M2 (binary_sensor, number)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Sett opp en rom-entry."""
    hass.data.setdefault(DOMAIN, {})
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Frigi entry-data."""
    hass.data.setdefault(DOMAIN, {}).pop(entry.entry_id, None)
    return True


async def async_remove_config_entry_device(
    hass: HomeAssistant, entry: ConfigEntry, device
) -> bool:
    """Tillat device-fjerning via UI/websocket (helper-preget)."""
    return True
