Room Presence — release av v0.1.0.

Første versjon av integrasjonen: én config entry per rom, indikator-valg
per område (endre i options flow), avledet occupancy-sensor med blip-filter
(«besøk» teller ikke) og hold-tid, OR-logikk for medieavspilling og warm
start etter HA-restart.

E2E-verifisert mot 2026.11 i dev-containeren, inkludert koblingen til
Room Climate (rom-presence styrer Aktiv/Dag-profilen).
