"""Finner entiteter i et område (egen area_id eller via device)."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar, device_registry as dr
from homeassistant.helpers import entity_registry as er


def area_entities(hass: HomeAssistant, area_id: str) -> list[str]:
    """Alle entiteter som bor i området (egen area_id eller via device)."""
    ent_reg = er.async_get(hass)
    dev_reg = dr.async_get(hass)
    result: list[str] = []
    for entry in ent_reg.entities.values():
        if entry.area_id == area_id:
            result.append(entry.entity_id)
        elif entry.device_id and not entry.area_id:
            device = dev_reg.async_get(entry.device_id)
            if device and device.area_id == area_id:
                result.append(entry.entity_id)
    return sorted(result)
