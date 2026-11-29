"""Binary sensor for Room Presence."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .coordinator import RoomPresenceCoordinator

LOGGER = logging.getLogger(__package__)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities
) -> None:
    """Legg til presence-sensoren for rommet."""
    coordinator: RoomPresenceCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([RoomPresenceSensor(coordinator, entry)])


class RoomPresenceSensor(RestoreEntity, BinarySensorEntity):
    """binary_sensor.<rom>_i_bruk — avledet presence."""

    _attr_device_class = BinarySensorDeviceClass.OCCUPANCY
    _attr_has_entity_name = True
    _attr_translation_key = "in_use"
    _attr_unique_id_suffix = "in_use"
    _attr_should_poll = False

    def __init__(
        self, coordinator: RoomPresenceCoordinator, entry: ConfigEntry
    ) -> None:
        self._coordinator = coordinator
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_{self._attr_unique_id_suffix}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Room Presence",
            model="Rom",
        )

    async def async_added_to_hass(self) -> None:
        """Gjenopprett changed_at og registrer callback."""
        last_state = await self.async_get_last_state()
        if last_state is not None:
            changed_raw = last_state.attributes.get("changed_at")
            if changed_raw:
                parsed = dt_util.parse_datetime(changed_raw)
                if parsed is not None and self._coordinator.changed_at is None:
                    self._coordinator.changed_at = parsed
            if last_state.state == "on":
                # Rommet var i bruk ved siste avslutning: warm start på ny
                # evaluering
                self._coordinator._first_evaluation = True

        @callback
        def _changed() -> None:
            self.async_write_ha_state()

        self._coordinator.register_callback(_changed)
        self.async_on_remove(
            lambda: self._coordinator.unregister_callback(_changed)
        )
        self.async_write_ha_state()

    @property
    def is_on(self) -> bool | None:
        return self._coordinator.in_use

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return self._coordinator.attributes()
