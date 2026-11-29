"""Konstanter for Room Presence."""

DOMAIN = "room_presence"

# Config-nøkler
CONF_AREA_ID = "area_id"
CONF_NAME_OVERRIDE = "name"
CONF_INDICATORS = "indicators"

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

