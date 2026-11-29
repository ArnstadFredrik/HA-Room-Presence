"""Room Presence — avledet presence-sensor per rom."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.device_registry import (
    EVENT_DEVICE_REGISTRY_UPDATED,
)
from homeassistant.helpers.entity_registry import (
    EVENT_ENTITY_REGISTRY_UPDATED,
)

from .const import (
    CONF_EXTRA_ENTITIES,
    CONF_EXCLUDED_ENTITIES,
    CONF_INDICATOR_DOMAINS,
    CONF_INDICATORS,
    DOMAIN,
)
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
    def entity_registry_changed(event: Event) -> None:
        """Registry-endringer (ny/område/fjerning) -> rescan av utvalget."""
        coordinator = hass.data[DOMAIN].get(entry.entry_id)
        if coordinator is None:
            return
        entity_id = event.data.get("entity_id")
        action = event.data.get("action")
        if action == "remove" and entity_id in coordinator.options.get(
            CONF_EXTRA_ENTITIES, []
        ):
            # eksplisitt valgt ekstra-entitet fjernet -> rydd ut av options
            options = {
                **coordinator.options,
                CONF_EXTRA_ENTITIES: [
                    e
                    for e in coordinator.options[CONF_EXTRA_ENTITIES]
                    if e != entity_id
                ],
            }
            hass.config_entries.async_update_entry(entry, options=options)
            return
        if entity_id in coordinator.indicators or action in {
            "create",
            "update",
            "remove",
        }:
            LOGGER.debug(
                "registry %s %s -> rescan for %s",
                action, entity_id, entry.title,
            )
            coordinator.rescan()

    @callback
    def device_registry_changed(event: Event) -> None:
        """Device flyttet til/fra område -> rescan (entiteter følger device)."""
        coordinator = hass.data[DOMAIN].get(entry.entry_id)
        if coordinator is not None:
            LOGGER.debug(
                "device-registry endret -> rescan for %s", entry.title
            )
            coordinator.rescan()

    entry.async_on_unload(
        hass.bus.async_listen(
            EVENT_ENTITY_REGISTRY_UPDATED, entity_registry_changed
        )
    )
    entry.async_on_unload(
        hass.bus.async_listen(
            EVENT_DEVICE_REGISTRY_UPDATED, device_registry_changed
        )
    )

    return True


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Migrer v1 (statisk indicators) -> v2 (domener + unntak + ekstra)."""
    if entry.version > 2:
        return False
    if entry.version < 2:
        old = list(entry.data.get(CONF_INDICATORS, []))
        data = {k: v for k, v in entry.data.items() if k != CONF_INDICATORS}
        options = {
            **entry.options,
            **{
                k: v
                for k, v in entry.data.items()
                if k in (CONF_INDICATOR_DOMAINS, CONF_EXCLUDED_ENTITIES)
            },
        }
        options.setdefault(CONF_EXTRA_ENTITIES, old)
        hass.config_entries.async_update_entry(
            entry, data=data, options=options, version=2
        )
        LOGGER.info("%s: migrert til v2 (auto-utvalg)", entry.title)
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
