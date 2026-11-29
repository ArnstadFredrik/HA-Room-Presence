# Room Presence — plan

Custom integration for Home Assistant. Én config entry per rom; genererer en
binær sensor per rom + tuning-numbers. Repo:
`github.com/ArnstadFredrik/HA-Room-Presence`. Søsterintegrasjon til Room
Climate, som velger sensoren som rom-presence.

## Arkitektur

- **Én config entry per rom.** Config flow viser områder (area/floor-registry)
  med `SelectSelector(custom_value=True)`; man kan også skrive inn navn for rom
  uten område. Ingen YAML.
- **Indikator-entiteter:** multi-select av vilkårlige entiteter i rommet
  (EntitySelector med områdefilter + fri utvidelse). Valget lagres i
  entry-data og endres via options flow.
- **Avledet sensor:** `binary_sensor.<rom>_i_bruk` (device_class `occupancy`)
  med attributter `indicators` (alle vurderte), `active` (de som er på nå)
  og `changed_at` (tidspunkt for siste endring).
- **Tuning-entiteter per rom** (RestoreNumber, mønster fra Room Climate):
  - `number.<rom>_i_bruk_etter` — minutter minst én indikator må ha vært på
    sammenhengende før det teller som bruk (blip-filter, standard 2 min)
  - `number.<rom>_hold_etter` — minutter presence holdes oppe etter at
    siste tellende indikator slukker (standard 15 min); 0 = av umiddelbart

## Logikk (hysterese)

Tilstandsmaskin per rom i koordinatoren (minutt-tick + state-endrings-event,
samme mønster som Room Climate):

1. **Av** → indikator slås på → registrer tidspunkt. Så snart minst én
   indikator har vært sammenhengende på i ≥ `i_bruk_etter` → **i bruk**.
   En indikator som slukker igjen før terskelen, forkastes og teller aldri.
2. **I bruk** → fortsatt minst én tellende indikator på → bli værende.
3. **I bruk** → siste tellende indikator går av → start hold-timer
   (`hold_etter`). En indikator som slås på igjen i hold-perioden
   annullerer timeren; rommet forblir i bruk.
4. Hold-timeren utløper → **av**.

**OR-logikk dekker de ekte tilfellene:**
- film på TV med lyset av → media_player «playing» teller → i bruk
- lys som slukker midlertidig → hold-timer holder presence oppe
- «skru på lyset for å hente noe» → aldri over blip-terskelen → aldri i bruk

**On-tolkning per domene (v1-heuristikk):**

- `light`, `switch`, `fan`, `input_boolean`, `binary_sensor`,
  `water_heater`: tilstand `on`
- `media_player`: tilstand `playing` (paused teller ikke i v1)
- øvrige domener: alt annet enn `off`/`unavailable`/`unknown`/`none`

`unavailable`/`unknown`-indikatorer ignoreres (teller verken som på eller
av-bevis), logges på debug.

Senere (v1.1+, ikke i første utgave): per-entitet overstyring av
on-tilstander, indikatorkategorier med ulik vekt, konfigurerbare
domene-regler i UI.

## Lærdom fra Room Climate som gjelder her også

- Options flow erstatter HELE options-dicten — submit alltid full merged
  dict med prefill.
- Tilstands-trackete må re-registreres når indikatorvalget endres
  (`async_reconfigure`-mønsteret).
- Oversettelser: `nb.json` (ikke `no.json`), `translation_key`-baserte navn.
- `RestoreNumber` fra `homeassistant.components.number.entity`.
- Én device per entry; `async_remove_config_entry_device` må være async.
- Dev mot isolert Docker-instans (port 8130 — 8123 = prod, 8124 =
  room-climate-dev). Live-mount + `docker compose restart` etter
  Python-endringer.

## Test (E2E mot dev-instans)

Dummy-rom i dev-config med et lys og en mediaspiller som kan styres fra
testskriptene:

1. lys på i 30 s → aldri i bruk (blip under terskel)
2. lys på i 3 min → i bruk
3. lys av → presence holdes i `hold_etter` minutter
4. lys av + mediespiller på → i bruk (OR-logikk)
5. alt av → hold-timer utløper → av
6. indikator lagt til via options flow → trigges umiddelbart (tracker-
   rekonfigurasjon fungerer)

## Milepæler

- **M1 — scaffold:** manifest, const, config flow (rom-steg: område, navn,
  indikatorer), oversettelser, dev-Docker klar. Kriterium: entry kan legges
  til i dev-UI uten tracebacks.
- **M2 — logikk:** koordinator + tilstandsmaskin, binary_sensor med
  attributter, tuning-numbers, reconfigure ved options-endring. Kriterium:
  scenarioene 1–6 verifisert via E2E-skript mot dev-instansen.
- **M3 — Room Climate-koblingen:** dokumentert og testet at sensoren kan
  velges som rom-presence i Room Climate, og at Aktiv/Dag følger sensoren
  som forventet.
- **M4 — release:** README, brand-ikoner (MDI-offline-pipelinen fra
  room-climate-repoet `dev/gen_brand_mdi.py`), hacs.json, tag v0.1.0 +
  GitHub release.

## Åpne spørsmål (ikke-blokkerende)

- Standardverdier (blip 2 min, hold 15 min) — gode nok ut fra boksen?
- Skal bevegelsessensorer som indikatorer ha kortere terskel (de er ofte
  allerede debounce-behandlet i maskinvaren)?
- Skal `paused` mediaspillere telle i v2?
- Kategori-separasjon av indikatorer (lys vs. andre entiteter) i UI?
