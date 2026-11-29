"""Tuning-numbers for Room Presence (RestoreNumber, Room Climate-monster)."""

from __future__ import annotations

import logging

from homeassistant.components.number import NumberMode, RestoreNumber
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo

from .const import (
    BLIP_MIN_VALUE,
    CONF_BLIP_MINUTES,
    CONF_HOLD_MINUTES,
    DEFAULT_BLIP_MINUTES,
    DEFAULT_HOLD_MINUTES,
    DOMAIN,
    HOLD_MIN_VALUE,
    NUMBER_STEP,
)
from .coordinator import RoomPresenceCoordinator

LOGGER = logging.getLogger(__package__)

NUMBER_DEFS = {
    CONF_BLIP_MINUTES: {
        "translation_key": "blip_minutes",
        "default": DEFAULT_BLIP_MINUTES,
        "min": BLIP_MIN_VALUE,
        "max": 60.0,
        "icon": "mdi:timer-outline",
    },
    CONF_HOLD_MINUTES: {
        "translation_key": "hold_minutes",
        "default": DEFAULT_HOLD_MINUTES,
        "min": HOLD_MIN_VALUE,
        "max": 240.0,
        "icon": "mdi:av-timer",
    },
}


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities
) -> None:
    """Legg til blip- og hold-nummerne for rommet."""
    coordinator: RoomPresenceCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            RoomPresenceNumber(coordinator, entry, key)
            for key in NUMBER_DEFS
        ]
    )


class RoomPresenceNumber(RestoreNumber):
    """Minutter for blip-filter / hold-tid, tolket av tilstandsmaskinen."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.BOX
    _attr_should_poll = False

    def __init__(
        self,
        coordinator: RoomPresenceCoordinator,
        entry: ConfigEntry,
        key: str,
    ) -> None:
        self._coordinator = coordinator
        self._entry = entry
        self._key = key
        self._def = NUMBER_DEFS[key]
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_translation_key = self._def["translation_key"]
        self._attr_native_min_value = self._def["min"]
        self._attr_native_max_value = self._def["max"]
        self._attr_native_step = NUMBER_STEP
        self._attr_native_unit_of_measurement = "min"
        self._attr_native_value = self._coordinator.tunables[key]
        self._attr_icon = self._def["icon"]
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Room Presence",
            model="Rom",
        )

    async def async_set_native_value(self, value: float) -> None:
        """Nytt tall -> gjeld direkte og vises i UI."""
        self._coordinator.set_tunable(self._key, value)

    async def async_added_to_hass(self) -> None:
        """Gjenopprett verdi og reflekter options-endringer."""
        await super().async_added_to_hass()
        if self._key not in self._coordinator.options:
            last = await self.async_get_last_number_data()
            if last is not None and last.native_value is not None:
                self._attr_native_value = last.native_value

        @callback
        def _changed() -> None:
            current = self._coordinator.tunables[self._key]
            if current != self._attr_native_value:
                self._attr_native_value = current
            self.async_write_ha_state()

        self._coordinator.register_callback(_changed)
        self.async_on_remove(
            lambda: self._coordinator.unregister_callback(_changed)
        )
        self.async_write_ha_state()
