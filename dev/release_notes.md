Room Presence v0.3.0 — innsyn i tilstandsmaskinen.

Nye attributter på binary_sensor.<rom>_i_bruk:

- triggers — hvilke entiteter som forårsaker tilstedeværelse akkurat nå.
- pending_on — mulig tilstedeværelse oppdaget, men ikke utløst:
  entiteter på, men blip-terskelen er ikke nådd (dict med sekunder
  igjen per entitet).
- hold_remaining_s — mulig tomt rom, men ikke utløst: sekunder igjen
  av hold-timeren (null når den ikke går).

Alt E2E-verifisert mot HA 2026.11.
