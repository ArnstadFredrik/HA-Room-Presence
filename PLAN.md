# Room Presence — plan

Custom integration for Home Assistant. Én config entry per rom; genererer en
binær sensor per rom + tuning-numbers. Repo:
`github.com/ArnstadFredrik/HA-Room-Presence`. Søsterintegrasjon til Room
Climate, som velger sensoren som rom-presence.

## Arkitektur

- **Én config entry per rom.** Config flow viser områder (area/floor-registry)
  med `SelectSelector(custom_value=True)`; man kan også skrive inn navn for rom
  uten område. Ingen YAML.
- **Entry-identitet:** `unique_id = area_id` (eller slug av eget navn for rom
  uten område). Samme område med samme navn → abort som duplikat; ulike navn
  på samme område tillates (use case: samme rom evaluert med ulikt
  indikatorsett). Entry unique_id gjør config flow retry-safe og muliggjør
  migrering senere.
- **Indikatorvalg (auto fra rommet):** velger man et rom, blir entitetene der
  automatisk indikatorer — man trenger ikke plukke hver entitet selv.
  Oppsettet styrer tre ting: domenetyper som teller (standard `light`,
  `media_player`, `switch`, `fan`), **ekskluderinger** (f.eks. lys som alltid
  står på, eller entiteter som ikke skal styre presence) og **ekstra
  entiteter** utenfor rommet som likevel skal telle. Utvalget er LIVE:
  rescannes ved endringer i entity- og device-registry (ny entitet i rommet
  = med umiddelbart, flyttet ut = ut, fjernet = ut). Gammel statisk
  `indicators`-nøkkel migreres til ekstra-entiteter.
- **Avledet sensor:** `binary_sensor.<rom>_i_bruk` (device_class `occupancy`)
  med attributter `indicators` (alle vurderte), `active` (de som er på nå)
  og `changed_at` (tidspunkt for siste endring).
- **Navngiving:** `has_entity_name = True` + `translation_key` («I bruk»),
  entity_id auto-genereres av HA. Entity unique_id er `f"{entry_id}_{rolle}"`
  (sensor, blip-number, hold-number). Hårdkodet entity_id fra romnavn fryses
  ved første opprettelse og bryter ved omdøping — ikke bruk det.
- **Tuning-entiteter per rom** (RestoreNumber, mønster fra Room Climate):
  - `number.<rom>_i_bruk_etter` — minutter minst én indikator må ha vært på
    sammenhengende før det teller som bruk (blip-filter, standard 2 min);
    min 0.5, steg 0.5 (0.5 = 30 s — brukes av E2E-testene for fart)
  - `number.<rom>_hold_etter` — minutter presence holdes oppe etter at
    siste tellende indikator slukker (standard 15 min); 0 = av umiddelbart;
    min 0, steg 0.5

## Logikk (hysterese)

Tilstandsmaskin per rom i koordinatoren (minutt-tick + state-endrings-event,
samme mønster som Room Climate):

1. **Av** → indikator slås på → registrer tidspunkt. Så snart minst én
   indikator har vært sammenhengende på i ≥ `i_bruk_etter` → **i bruk**.
   En indikator som slukker igjen før terskelen, forkastes og teller aldri.
2. **I bruk** → fortsatt minst én tellende indikator på → bli værende.
3. **I bruk** → siste tellende indikator går av → start hold-timer
   (`hold_etter`). En indikator som slås på igjen i hold-perioden avbryter
   timeren og starter et NYTT blip-vindu for den indikatoren; hvis den
   slukker igjen før terskelen, starter hold-timeren bare på nytt. Rommet
   forblir i bruk gjennom hele forløpet (det gamle holdet gjelder til
   utløp), men en indikator som aldri når terskelen kan altså ikke holde
   rommet i bruk for alltid.
4. Hold-timeren utløper → **av**.

**Restart-semantikk:** ved HA-start er blip-register og hold-timer borte.
Warm start: hvis minst én indikator er på ved første evaluering etter
oppstart, settes rommet til «i bruk» umiddelbart uten blip-filter — det
simulerer at indikatoren har vært på «lenge nok». `changed_at` bevares via
RestoreEntity på binary_sensor. Oppstartsfasen der alle entiteter er
`unavailable` (før integrasjonene er lastet) teller aldri som av-bevis;
rommet regnes som «av» til minst én indikator er available.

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

**Registry-endringer på indikatorer:** lytt på
`EVENT_ENTITY_REGISTRY_UPDATED` — action `remove` (også omdøping til ny
entity_id / disable) fjerner entiteten fra entryens indikatorvalg, trackerne
bygges om og tilstanden beregnes på nytt. Å flytte en indikator til et annet
område endrer IKKE valget automatisk — valget er eksplisitt.

Senere (v1.1+, ikke i første utgave): per-entitet overstyring av
on-tilstander, indikatorkategorier med ulik vekt, konfigurerbare
domene-regler i UI.

## Lærdom fra Room Climate som gjelder her også

- Options flow erstatter HELE options-dicten — submit alltid full merged
  dict med prefill.
- Tilstands-trackete må re-registreres når indikatorvalget endres
  (`async_reconfigure`-mønsteret): unsub de gamle
  `async_track_state_change_event`-abonnementene og bygg opp på nytt; behold
  time-tick-unsuben i eget slot.
- Oversettelser: `nb.json` (ikke `no.json`), `translation_key`-baserte navn.
- `RestoreNumber` fra `homeassistant.components.number.entity`.
- Én device per entry; `async_remove_config_entry_device` må være async.
- Aldri importér registry/event-konstanter fra minnet — grep den installerte
  HA-kildelen i containeren (`/usr/src/homeassistant`) før import; feil
  modulbane får HELE komponenten til å feile ved oppsett.

## Dev- og testmiljø

- **Delt dev-container:** `room-climate-dev-ha` (port 8124, image
  `ghcr.io/home-assistant/home-assistant:stable`), samme som «ha climate
  dashboard»-sessionen bruker. Komponeres fra
  `05 projects/ha climate dashboard/dev/docker-compose.yml`. Ikke lag en
  egen 8130-instans; ikke rør de andre integrasjonens filer.
- Vår integration kan ikke bind-mountes inn i en allerede kjørende container
  — koden kopieres med rsync til
  `ha climate dashboard/dev/dev-config/custom_components/room_presence/`
  (mappen er git-ignorert i det repoet). Python-endringer: rsync →
  `docker compose restart room-climate-dev-ha`.
- Token: `HA_TOKEN` i prosjektets `.env` (git-ignorert, kopiert fra
  climate-prosjektet). Brukes mot `http://localhost:8124/api`.
- Dummies i dev-config: input_booleans som lys-dummies + en mediaspiller
  (demo-platform eller template) — styres fra testskriptene over REST.

## Test (E2E mot dev-instansen)

1. lys på i 30 s → aldri i bruk (blip under terskel; `i_bruk_etter` satt
   til 0.5 min via number-API så testene går fort)
2. lys på i 45 s (over 0.5-min terskelen) → i bruk
3. lys av → presence holdes i `hold_etter` minutter
4. lys av + mediespiller på → i bruk (OR-logikk)
5. alt av → hold-timer utløper → av
6. indikator lagt til via options flow → trigges umiddelbart (tracker-
   rekonfigurasjon fungerer)
7. restart av dev-containeren mens lyset er på → «i bruk» umiddelbart
   (warm start), `changed_at` overlever restarten

## Milepæler

Status: M1–M3 **levert og verifisert**, M4 fullfores ved deploy (se
commits og dev/e2e_*.py for gatene).

- **M1 — scaffold:** manifest, const, config flow (rom-steg: område, navn,
  indikatorer), oversettelser, dev-kopi i delt dev-config. Kriterium:
  `docker exec ... import custom_components.room_presence` OK, og entry kan
  legges til via flow-API-et uten tracebacks.
- **M2 — logikk:** koordinator + tilstandsmaskin, binary_sensor med
  attributter, tuning-numbers, reconfigure ved options-endring,
  registry-remove-håndtering. Kriterium: scenarioene 1–7 verifisert via
  E2E-skript mot dev-instansen.
- **M3 — Room Climate-koblingen:** dokumentert og testet at sensoren kan
  velges som rom-presence i Room Climate, og at Aktiv/Dag følger sensoren
  som forventet.
- **M4 — release:** README, brand-ikoner som `brand/`-katalog INNENFOR
  `custom_components/room_presence/` (icon.png, icon@2x.png, logo.png,
  logo@2x.png — brands-PR til home-assistant/brands avslås nå og er ikke en
  rute lenger), generert med MDI-offline-pipelinen
  `dev/gen_brand_mdi.py` i «ha climate dashboard»-repoet; hacs.json,
  CHANGELOG.md, manifest-version bump per release, repo-topics, tag v0.1.0
  + GitHub release.

## Åpne spørsmål (ikke-blokkerende)

- Skal bevegelsessensorer som indikatorer ha kortere terskel (de er ofte
  allerede debounce-behandlet i maskinvaren)?
- Skal `paused` mediaspillere telle i v2?
- Kategori-separasjon av indikatorer (lys vs. andre entiteter) i UI?
- Per-entitet on-tilstands-overstyringer: hvilke presets skal
  preset-biblioteket ha (f.eks. media_player «standby» = av)?
