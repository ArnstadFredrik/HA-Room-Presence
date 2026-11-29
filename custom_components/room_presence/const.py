"""Konstanter for Room Presence."""

DOMAIN = "room_presence"

# Config-nøkler
CONF_AREA_ID = "area_id"
CONF_NAME_OVERRIDE = "name"
CONF_INDICATOR_DOMAINS = "indicator_domains"
CONF_EXCLUDED_ENTITIES = "excluded_entities"
CONF_EXTRA_ENTITIES = "extra_entities"
CONF_INDICATORS = "indicators"  # gammel nøkkel (v1) — migreres

# Domenetyper som teller automatisk i et rom (områdevalgt)
DEFAULT_INDICATOR_DOMAINS = ["light", "media_player", "switch", "fan"]

# Logikk-nøkler (options + defaults)
CONF_BLIP_MINUTES = "blip_minutes"
CONF_HOLD_MINUTES = "hold_minutes"

DEFAULT_BLIP_MINUTES = 2.0
DEFAULT_HOLD_MINUTES = 15.0

BLIP_MIN_VALUE = 0.5
NUMBER_STEP = 0.5
HOLD_MIN_VALUE = 0.0

# How often the state machine is evaluated for time-based changes
TICK_SECONDS = 5

