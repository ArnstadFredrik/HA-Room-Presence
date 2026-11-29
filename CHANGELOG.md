# Changelog

## v0.1.1

- HACS-metadatafila (`hacs.json`) lå på feil sted — flyttet til repo-roten
  der HACS validerer den.

## v0.1.0 — første utgave

Første release av Room Presence: avledet presence-sensor per rom for Home
Assistant.

- Én config entry per rom — velg område fra area-registry (eller eget navn)
- Indikator-utvalg per rom (lys, mediaspillere, brytere, sensorer ...),
  endres i options flow
- `binary_sensor.<rom>_i_bruk` (device_class `occupancy`) med attributter
  `indicators`, `active` og `changed_at`
- Blip-filter (standard 2 min) skiller «besøk» fra «bruk» — korte lys-blink
  teller ikke
- Hold-tid (standard 15 min) holder presence oppe etter siste indikator
- OR-logikk: én tellende indikator holder rommet i bruk (film på TV med
  lyset av = i bruk)
- Warm start: rom med indikator(er) på ved oppstart regnes umiddelbart som
  i bruk; `changed_at` overlever restart
- Tuning-numbers per rom (RestoreNumber): «I bruk etter» og «Hold etter»
- Registry-håndtering: indikatorer som fjernes fra HA strykes automatisk
  fra valget
- Norsk bokmål + engelsk
- Testet sammen med Room Climate: sensoren velges som rom-presence og
  styrer Aktiv-/Dag-profilen
