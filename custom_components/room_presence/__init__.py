"""Room Presence — avledet presence-sensor per rom."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.entity_registry import (
    EVENT_ENTITY_REGISTRY_UPDATED,
)

from .const import CONF_INDICATORS, DOMAIN
from .coordinator import RoomPresenceCoordinator

LOGGER = logging.getLogger(__package__)

PLATFORMS = ["binary_sensor", "number"]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Sett opp en rom-entry: koordinator + plattformer."""
    hass.data.setdefault(DOMAIN, {})
    coordinator = hass.data[DOMAIN][entry.entry_id] = RoomPresenceCoordinator(
        hass, entry
    )
    coordinator.start()

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    async def update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Options/endret data -> oppdater koordinatoren (tracker bygges om)."""
        hass.data[DOMAIN][entry.entry_id].update_config()

    entry.async_on_unload(entry.add_update_listener(update_listener))

    @callback
    def entity_removed(event: Event) -> None:
        """En indikator fjernet fra registry -> fjern fra valget."""
        if event.data.get("action") != "remove":
            return
        entity_id = event.data.get("entity_id")
        coordinator = hass.data[DOMAIN].get(entry.entry_id)
        if coordinator is None or entity_id not in coordinator.indicators:
            return
        LOGGER.debug(
            "indikator %s fjernet fra registry - fjernes fra valget", entity_id
        )
        remaining = [e for e in coordinator.indicators if e != entity_id]
        changes: dict = {}
        if entity_id in coordinator.options.get(CONF_INDICATORS, []):
            changes["options"] = {
                **coordinator.options, CONF_INDICATORS: remaining}
        if entity_id in entry.data.get(CONF_INDICATORS, []):
            changes["data"] = {
                **entry.data, CONF_INDICATORS: remaining}
        if "options" in changes or "data" in changes:
            hass.config_entries.async_update_entry(entry, **changes)

    entry.async_on_unload(
        hass.bus.async_listen(EVENT_ENTITY_REGISTRY_UPDATED, entity_removed)
    )

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Frigi entry: stopp koordinator, unload plattformer."""
    hass.data.pop(DOMAIN, {}).pop(entry.entry_id, None)
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_config_entry_device(
    hass: HomeAssistant, entry: ConfigEntry, device
) -> bool:
    """Tillat device-fjerning via UI/websocket (helper-preget)."""
    return True
