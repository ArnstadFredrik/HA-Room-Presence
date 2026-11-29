# Changelog

## v0.3.1

- **«Entitetstyper som teller» kan tømmes helt** — da styres presence
  kun av entitetene du velger manuelt under «Ekstra entiteter»
  (nyttig ved gamle/rusk-entiteter i rommet, eller én-entitet-styring).
  Tidligere tvang skjemaet minst én type.

## v0.3.0 — innsyn i tilstandsmaskinen

Nye attributter på `binary_sensor.<rom>_i_bruk`:

- **`triggers`** — hvilke entiteter som forårsaker tilstedeværelse
  akkurat nå.
- **`pending_on`** — mulig tilstedeværelse oppdaget, men ikke utløst:
  entiteter som er på, men som ennå ikke har passert blip-terskelen
  (dict med sekunder igjen per entitet).
- **`hold_remaining_s`** — mulig tomt rom, men ikke utløst: sekunder
  igjen av hold-timeren (null når den ikke går).

## v0.2.1

- `integration_type` rettet fra `helper` til `hub` (slik Room Climate har
  det): integrasjonen vises nå som et vanlig kort under Innstillinger →
  Enheter og tjenester, med egen side og entiteter per rom — ikke under
  Hjelpere. `iot_class` satt til `calculated` (sensor er avledet).

## v0.2.0 — rom-utvalg automatisk

Større endring av oppsettet, i tråd med Room Climate-arbeidsmåten:

- **Legg inn et rom — ferdig.** Integrasjonen bruker automatisk rommets
  egne entiteter (lys, TV, mediespillere, brytere, vifter) som
  tilstedeværelsesindikatorer; ingen manuell plukking per entitet.
- **Domenetyper per rom** — velg hvilke typer entiteter som teller
  (standard: lys, mediaspillere, brytere, vifter).
- **Unntak per rom** — entiteter som ikke skal styre presence
  (f.eks. lys som alltid står på) ekskluderes i options flow.
- **Ekstra entiteter** — entiteter utenfor rommets område kan legges
  manuelt til som tellende indikatorer.
- **Live-utvalg** — nye entiteter i rommet tas med automatisk, og
  entiteter som flyttes ut av ROMmet eller fjernes, droppes med en gang.
- v1-installasjoner med manuelt indikatorvalg migreres automatisk
  (gamle valg blir «ekstra entiteter»).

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
