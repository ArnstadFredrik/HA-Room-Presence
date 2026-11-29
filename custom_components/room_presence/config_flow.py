"""Config flow for Room Presence: legg til rom."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import area_registry as ar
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
    CONF_EXCLUDED_ENTITIES,
    CONF_EXTRA_ENTITIES,
    CONF_HOLD_MINUTES,
    CONF_INDICATOR_DOMAINS,
    CONF_NAME_OVERRIDE,
    DEFAULT_BLIP_MINUTES,
    DEFAULT_HOLD_MINUTES,
    DEFAULT_INDICATOR_DOMAINS,
    DOMAIN,
    HOLD_MIN_VALUE,
    NUMBER_STEP,
)

LOGGER = logging.getLogger(__package__)

DOMAIN_OPTIONS = [
    {"value": d, "label": d}
    for d in (
        "light",
        "media_player",
        "switch",
        "fan",
        "input_boolean",
        "binary_sensor",
        "water_heater",
        "vacuum",
        "humidifier",
    )
]


def indicator_schema(
    merged: dict[str, Any], with_thresholds: bool = False
) -> vol.Schema:
    """Skjema for domenetyper + ekskluderinger + ekstra (+ terskler).

    Domenetyper kan tømmes: da styres tilstedeværelsen kun av
    ekstra-entitetene.
    """
    domains_default = (
        merged[CONF_INDICATOR_DOMAINS]
        if CONF_INDICATOR_DOMAINS in merged
        else list(DEFAULT_INDICATOR_DOMAINS)
    )
    fields: dict = {
        vol.Optional(
            CONF_INDICATOR_DOMAINS,
            default=domains_default,
            description="Tomt = kun manuelt valgte entiteter",
        ): SelectSelector(
            SelectSelectorConfig(
                options=DOMAIN_OPTIONS,
                mode=SelectSelectorMode.LIST,
                multiple=True,
            )
        ),
        vol.Optional(
            CONF_EXCLUDED_ENTITIES,
            default=merged.get(CONF_EXCLUDED_ENTITIES, []),
            description="Hopper over",
        ): EntitySelector(EntitySelectorConfig(multiple=True)),
        vol.Optional(
            CONF_EXTRA_ENTITIES,
            default=merged.get(CONF_EXTRA_ENTITIES, []),
        ): EntitySelector(EntitySelectorConfig(multiple=True)),
    }
    if with_thresholds:
        fields[
            vol.Required(
                CONF_BLIP_MINUTES,
                default=merged.get(CONF_BLIP_MINUTES, DEFAULT_BLIP_MINUTES),
            )
        ] = NumberSelector(
            NumberSelectorConfig(min=BLIP_MIN_VALUE, max=60, step=NUMBER_STEP)
        )
        fields[
            vol.Required(
                CONF_HOLD_MINUTES,
                default=merged.get(CONF_HOLD_MINUTES, DEFAULT_HOLD_MINUTES),
            )
        ] = NumberSelector(
            NumberSelectorConfig(min=HOLD_MIN_VALUE, max=240, step=NUMBER_STEP)
        )
    return vol.Schema(fields)


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Håndterer config flow for et rom."""

    VERSION = 2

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
                self._area_id = area_id
                self._name = name
                return await self.async_step_types()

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

    async def async_step_types(
        self, user_input: dict[str, Any] | None = None
    ):
        """Steg 2: domenetyper + ekskluderinger + ekstra entiteter."""
        if user_input is None:
            return self.async_show_form(
                step_id="types", data_schema=indicator_schema({})
            )

        data: dict[str, Any] = {CONF_AREA_ID: self._area_id}
        if self._name:
            data[CONF_NAME_OVERRIDE] = self._name
        data.update(user_input)
        LOGGER.debug("oppretter rom %s: %s", self._name, data)
        return self.async_create_entry(title=self._name, data=data)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        """Options flow: valg av indikatorer + terskler."""
        return OptionsFlow()


class OptionsFlow(config_entries.OptionsFlow):
    """Endre indikatortyper, unntak og terskler for et eksisterende rom."""

    async def async_step_init(self, user_input=None):
        merged = {**self.config_entry.data, **self.config_entry.options}
        if user_input is not None:
            # submit erstatter HELE options-dicten — alltid full merged
            return self.async_create_entry(title="", data=dict(user_input))
        return self.async_show_form(
            step_id="init", data_schema=indicator_schema(merged, True)
        )
