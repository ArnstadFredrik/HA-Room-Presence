"""Koordinator + tilstandsmaskin for Room Presence.

Tilstandsmaskinen per rom (se PLAN.md):
- Av -> indikator on i >= blip_minutes -> I bruk.
- I bruk -> siste tellende indikator av -> hold-timer (hold_minutes).
- Indikator on i hold-perioden -> nytt blip-vindu (og holdet annulleres);
  slukker den forut for terskelen -> hold-timer starter pa nytt.
- Hold-timer utloper -> Av.
- Warm start: indikator(er) pa forste evaluering etter oppstart -> I bruk
  umiddelbart (blip-filteret anser dem "lenge nok pa").
- unavailable/unknown/None ignoreres (verken pa- eller av-bevis). Hvis ALLE
  indikatorer er unavailable og rommet er I bruk, fryses hold-timeren.

Attributter på sensoren (oversikt):
- triggers: hva som forårsaker tilstedeværelse akkurat nå (tellende
  indikatorer).
- pending_on (dict entity -> sekunder igjen): mulig tilstedeværelse
  oppdaget, men ikke utløst (blip-terskelen er ikke nådd ennå).
- hold_remaining_s (sekunder eller null): mulig tomt rom, men ikke
  utløst — hold-timeren går.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_ON
from homeassistant.core import HomeAssistant, State, callback
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.util import dt as dt_util

from .area_entities import area_entities
from .const import (
    CONF_AREA_ID,
    CONF_BLIP_MINUTES,
    CONF_EXCLUDED_ENTITIES,
    CONF_EXTRA_ENTITIES,
    CONF_HOLD_MINUTES,
    CONF_INDICATOR_DOMAINS,
    DEFAULT_BLIP_MINUTES,
    DEFAULT_HOLD_MINUTES,
    DEFAULT_INDICATOR_DOMAINS,
    DOMAIN,
    TICK_SECONDS,
)

LOGGER = logging.getLogger(__package__)

# On-tolkning per domene (v1-heuristikk)
ON_EXACT = {"light", "switch", "fan", "input_boolean", "binary_sensor", "water_heater"}
MEDIA_PLAYER_ON = "playing"
NOT_PROOF = {"unavailable", "unknown", "none"}


def is_indicator_on(state: State | None) -> bool | None:
    """On-tolkning. True=on, False=off, None=ikke noe bevis (unavailable osv.)."""
    if state is None:
        return None
    value = state.state
    if value in NOT_PROOF:
        return None
    domain = state.entity_id.split(".", 1)[0]
    if domain == "media_player":
        return value == MEDIA_PLAYER_ON
    if domain in ON_EXACT:
        return value == STATE_ON
    return value not in {"off", "unavailable", "unknown", "none"}


class RoomPresenceCoordinator:
    """Tilstandsmaskin for ett rom."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self._unsub_state = None
        self._unsub_tick = None
        self._callbacks: list[Any] = []
        self._first_evaluation = True

        # dynamisk tilstand
        self.indicators: list[str] = []
        self.blip_minutes = DEFAULT_BLIP_MINUTES
        self.hold_minutes = DEFAULT_HOLD_MINUTES
        self.in_use = False
        self.changed_at: datetime | None = None
        self.active: list[str] = []
        self.triggers: list[str] = []  # actuell årsak til tilstedeværelse
        self.pending_on: dict[str, float] = {}  # pa, blip ikke naadd (sek. igjen)
        self.hold_remaining: float | None = None  # sek. til mulig drop
        self._on_since: dict[str, datetime] = {}
        self._hold_deadline: datetime | None = None
        self.options: dict[str, Any] = {}

    # ---------- livssyklus ----------

    def start(self) -> None:
        """Starter tracker + tick og gjør første evaluering (warm start)."""
        self._unsub_tick = async_track_time_interval(
            self.hass, self._tick, timedelta(seconds=TICK_SECONDS)
        )
        self.update_config(warm_start=True)

    @callback
    def _tick(self, now: datetime) -> None:
        """Tidstyrt evaluering i event-loopen."""
        self.evaluate(now, _tick=True)

    def _start_tracking(self) -> None:
        """Bygger state-trackeren på nytt (tick berøres ikke)."""
        if self._unsub_state is not None:
            self._unsub_state()
            self._unsub_state = None
        if self.indicators:
            self._unsub_state = async_track_state_change_event(
                self.hass, self.indicators, self._state_changed
            )

    def stop(self) -> None:
        if self._unsub_state is not None:
            self._unsub_state()
            self._unsub_state = None
        if self._unsub_tick is not None:
            self._unsub_tick()
            self._unsub_tick = None

    def register_callback(self, cb) -> None:
        """Entiteter som skal reagere pa endringer (f.eks. sensor-attributter)."""
        self._callbacks.append(cb)

    def unregister_callback(self, cb) -> None:
        if cb in self._callbacks:
            self._callbacks.remove(cb)

    @property
    def tunables(self) -> dict[str, float]:
        """Gjeldende terskler for rommet."""
        return {
            CONF_BLIP_MINUTES: self.blip_minutes,
            CONF_HOLD_MINUTES: self.hold_minutes,
        }

    def set_tunable(self, key: str, value: float) -> None:
        """Persister ny terskel i options og fa inn den umiddelbart."""
        if key not in (CONF_BLIP_MINUTES, CONF_HOLD_MINUTES):
            return
        if key == CONF_BLIP_MINUTES:
            self.blip_minutes = value
        else:
            self.hold_minutes = value
        options = {**self.options, key: value}
        self.hass.config_entries.async_update_entry(
            self.entry, options=options
        )
        self._notify()

    def update_config(self, warm_start: bool = False) -> None:
        """Bygg tracker på nytt fra entry.data + entry.options."""
        self.options = opts = {**self.entry.data, **self.entry.options}
        self.indicators = self.resolve_indicators(opts)
        self.blip_minutes = float(opts.get(CONF_BLIP_MINUTES, DEFAULT_BLIP_MINUTES))
        self.hold_minutes = float(opts.get(CONF_HOLD_MINUTES, DEFAULT_HOLD_MINUTES))

        # bygg tracker på nytt (tick-unsuben berøres ikke)
        self._start_tracking()
        if warm_start:
            self._first_evaluation = True
        # nye indikatorer får fersk on_siden-tid
        self._on_since = {
            e: t for e, t in self._on_since.items() if e in self.indicators
        }
        self.evaluate(dt_util.utcnow())
        # sørg for at attributter (inkl. indicators) skrives ut etter et
        # utvalgsskifte, selv om evalueringen gikk inn i "not ready"
        self._notify()

    def resolve_indicators(self, opts: dict[str, Any]) -> list[str]:
        """Utvalg = område-entiteter i valgte domener − ekskluderinger + ekstra.

        indicator_domains eksplisitt tom ([]) slår AV den automatiske
        utvelgelsen — da teller kun ekstra-entitetene. Ikke satt (gammel
        installasjon) gir standard-domene.
        """
        area_id = opts.get(CONF_AREA_ID)
        domains_opt = opts.get(CONF_INDICATOR_DOMAINS, None)
        domains = (
            set(DEFAULT_INDICATOR_DOMAINS)
            if domains_opt is None
            else set(domains_opt or [])
        )
        excluded = set(opts.get(CONF_EXCLUDED_ENTITIES) or [])
        extra = opts.get(CONF_EXTRA_ENTITIES) or []
        selected: set[str] = set(extra)
        if area_id and domains:
            selected.update(
                e
                for e in area_entities(self.hass, area_id)
                if e.split(".", 1)[0] in domains and e not in excluded
            )
        selected.difference_update(excluded)
        return sorted(selected)

    @callback
    def rescan(self) -> None:
        """Registry endret (enten område) → bygg utvalget på nytt."""
        self.update_config()

    # ---------- events ----------

    @callback
    def _state_changed(self, event) -> None:
        self.evaluate(dt_util.now())

    # ---------- tilstandsmaskin ----------

    @property
    def _blip(self) -> timedelta:
        return timedelta(minutes=self.blip_minutes)

    @property
    def _hold(self) -> timedelta:
        return timedelta(minutes=self.hold_minutes)

    def evaluate(self, _now: datetime | None = None, _tick: bool = False) -> None:
        """Kjører tilstandsmaskinen for rommet.

        NB: bruk alltid dt_util.utcnow() som intern tid — tick-callbacken
        fra HA gir UTC, og å blande med lokal tid flytter hold-timeren en
        hel tidssone frem.
        """
        now = dt_util.utcnow()
        active: list[str] = []
        ready = False  # minst en indikator evaluerbar?
        for entity_id in self.indicators:
            on = is_indicator_on(self.hass.states.get(entity_id))
            if on is None:
                self._on_since.pop(entity_id, None)
                continue
            ready = True
            if on:
                if entity_id not in self._on_since:
                    self._on_since[entity_id] = now
                active.append(entity_id)
            else:
                self._on_since.pop(entity_id, None)

        telling = [
            e for e in active if now - self._on_since[e] >= self._blip
        ]
        pending_on = {
            e: round((self._blip - (now - self._on_since[e])).total_seconds(), 1)
            for e in active
            if e not in telling
        }

        if not ready:
            # alle unavailable (eller tomt utvalg): ingen på- eller
            # av-bevis — tilstanden fryses, men attributtene skal likevel
            # speile faktisk «active»
            self.triggers = []
            self.pending_on = {}
            self.hold_remaining = None
            if self.active != active:
                self.active = active
                self._on_since = {}
                self._notify()
            return

        self.triggers = list(telling)
        self.pending_on = pending_on

        if self._first_evaluation:
            self._first_evaluation = False
            self.active = active
            self.hold_remaining = None
            if active:
                LOGGER.debug("warm start: %s pa ved oppstart", active)
                self._set_in_use(now, True)
            self._notify()
            return

        self.hold_remaining = None
        prev_active = set(self.active)
        self.active = active

        if telling:
            if self._hold_deadline is not None:
                LOGGER.debug("hold-timer avbrutt av %s", telling)
            self._hold_deadline = None
            if not self.in_use:
                self._set_in_use(now, True)
        elif self.in_use:
            if active:
                # indikator(er) på, men ingen er tilstrekkelig lenge:
                # aktivering i hold-perioden avbryter timeren
                if self._hold_deadline is not None:
                    LOGGER.debug("hold-timer avbrutt av aktivering")
                    self._hold_deadline = None
            else:
                # ingen aktive: (re)start hold-timer ved overgang/hold
                if self._hold_deadline is None or prev_active:
                    self._hold_deadline = now + self._hold
                    LOGGER.debug(
                        "hold til %s",
                        self._hold_deadline.strftime("%H:%M:%S"),
                    )
                if self._hold_deadline is not None and now >= self._hold_deadline:
                    LOGGER.debug("hold-timer utlopt — av")
                    self._hold_deadline = None
                    self._set_in_use(now, False)

        if self.in_use and not telling and self._hold_deadline is not None:
            # mulig tomt rom, men ikke utløst: hold-timeren går
            self.hold_remaining = max(
                0.0,
                round((self._hold_deadline - now).total_seconds(), 1),
            )
        else:
            self.hold_remaining = None

        self._notify()

    def _set_in_use(self, now: datetime, value: bool) -> None:
        self.in_use = value
        self.changed_at = now
        LOGGER.debug("%s -> i_bruk=%s", self.entry.title, value)

    def attributes(self) -> dict[str, Any]:
        """Attributter for binary_sensor-en.

        triggers: entitetene som forårsaker tilstedeværelse akkurat nå.
        pending_on: på, men blip-terskel ikke nådd -> sekunder igjen.
        hold_remaining: muligt tomt rom, hold-timer går -> sekunder igjen.
        """
        changed = self.changed_at
        return {
            "indicators": self.indicators,
            "active": self.active,
            "triggers": self.triggers,
            "pending_on": self.pending_on,
            "hold_remaining_s": self.hold_remaining,
            "changed_at": changed.isoformat() if changed else None,
        }

    def _notify(self) -> None:
        for cb in list(self._callbacks):
            cb()
