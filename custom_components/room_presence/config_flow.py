"""Config flow for Room Presence: legg til rom."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import area_registry as ar, device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
)
from homeassistant.util import slugify

from .const import (
    BLIP_MIN_VALUE,
    CONF_AREA_ID,
    CONF_BLIP_MINUTES,
    CONF_HOLD_MINUTES,
    CONF_INDICATORS,
    CONF_NAME_OVERRIDE,
    DEFAULT_BLIP_MINUTES,
    DEFAULT_HOLD_MINUTES,
    DOMAIN,
    HOLD_MIN_VALUE,
    NUMBER_STEP,
)

LOGGER = logging.getLogger(__package__)


def area_entities(hass, area_id: str) -> list[str]:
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


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Håndterer config flow for et rom."""

    VERSION = 1

    def __init__(self) -> None:
        self._area_id: str | None = None
        self._name: str | None = None

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ):
        """Steg 1: velg område (eller skriv eget navn) + navneoverstyring."""
        errors: dict[str, str] = {}
        areas = ar.async_get(self.hass)
        area_options = [
            {"value": area.id, "label": area.name}
            for area in areas.async_list_areas()
        ]
        area_options.sort(key=lambda opt: opt["label"])

        if user_input is not None:
            LOGGER.debug("user-steg input: %s", user_input)
            raw = user_input.get(CONF_AREA_ID)
            # custom_value: verdien er area_id hvis den matcher et
            # alternativ, ellers fritekst-navn for et rom uten område.
            area_id: str | None = None
            name: str = ""
            if raw:
                match = next(
                    (o for o in area_options if o["value"] == raw), None
                )
                if match is not None:
                    area_id = raw
                    name = match["label"]
                else:
                    name = str(raw)
            name = (
                user_input.get(CONF_NAME_OVERRIDE) or name or "Rom"
            ).strip()
            if not name:
                errors[CONF_NAME_OVERRIDE] = "empty_name"
            else:
                # retry-safe: samme område + samme navn er duplikat
                unique = slugify(f"{area_id or 'rom'} {name}")
                await self.async_set_unique_id(unique)
                self._abort_if_unique_id_configured()
                LOGGER.debug("unique_id satt: %s", unique)
                self._area_id = area_id
                self._name = name
                return await self.async_step_indicators()

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_AREA_ID,
                    description={"suggested_value": ""},
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=area_options,
                        mode=SelectSelectorMode.DROPDOWN,
                        custom_value=True,
                    )
                ),
                vol.Optional(CONF_NAME_OVERRIDE): TextSelector(
                    TextSelectorConfig(type="text")
                ),
            }
        )
        return self.async_show_form(
            step_id="user", data_schema=schema, errors=errors
        )

    async def async_step_indicators(
        self, user_input: dict[str, Any] | None = None
    ):
        """Steg 2: velg indikator-entiteter (område-filtrert)."""
        LOGGER.debug(
            "indikator-steg: input=%s omraade=%s navn=%s",
            user_input, self._area_id, self._name,
        )
        if user_input is None:
            # NB: EntitySelectorConfig mangler area_ids i 2026.11 —
            # områdefilteret bygges eksplisitt med include_entities.
            config: dict[str, Any] = {"multiple": True}
            if self._area_id:
                entities = area_entities(self.hass, self._area_id)
                if entities:
                    config["include_entities"] = entities
            schema = vol.Schema(
                {
                    vol.Required(
                        CONF_INDICATORS, default=[]
                    ): EntitySelector(EntitySelectorConfig(**config)),
                }
            )
            return self.async_show_form(
                step_id="indicators", data_schema=schema
            )

        data: dict[str, Any] = {CONF_AREA_ID: self._area_id}
        if self._name:
            data[CONF_NAME_OVERRIDE] = self._name
        data[CONF_INDICATORS] = user_input[CONF_INDICATORS]
        return self.async_create_entry(title=self._name, data=data)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        """Options flow: indikatorvalg + terskler."""
        return OptionsFlow()


class OptionsFlow(config_entries.OptionsFlow):
    """Endre indikatorer og terskler for et eksisterende rom."""

    async def async_step_init(self, user_input=None):
        errors: dict[str, str] = {}
        merged = {**self.config_entry.data, **self.config_entry.options}
        if user_input is not None:
            # submit erstatter HELE options-dicten — alltid full merged
            return self.async_create_entry(title="", data=dict(user_input))

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_INDICATORS,
                    default=merged.get(CONF_INDICATORS, []),
                ): EntitySelector(EntitySelectorConfig(multiple=True)),
                vol.Required(
                    CONF_BLIP_MINUTES,
                    default=merged.get(
                        CONF_BLIP_MINUTES, DEFAULT_BLIP_MINUTES
                    ),
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=BLIP_MIN_VALUE, max=60, step=NUMBER_STEP
                    )
                ),
                vol.Required(
                    CONF_HOLD_MINUTES,
                    default=merged.get(
                        CONF_HOLD_MINUTES, DEFAULT_HOLD_MINUTES
                    ),
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=HOLD_MIN_VALUE, max=240, step=NUMBER_STEP
                    )
                ),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
