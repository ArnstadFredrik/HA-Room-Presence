# Room Presence

Custom integration for Home Assistant som avleder om et **rom er i bruk**,
basert på entitetene som allerede finnes i rommet: lys som er på,
mediaspillere/TV-er som spiller, høyttalere med musikk, osv.

Entiteter i rommet viser ofte tilstedeværelse bedre enn motion-sensorer —
og noen ganger trengs det flere faktorer samlet: stuen ER i bruk også når
lyset er av, hvis det spilles film på TV-en. Men et kort lys-blink («hente
noe») skal ikke telle.

## Status

**v0.1.0 released** — arkitektur og logikk i [PLAN.md](PLAN.md),
idéen i [IDEA.md](IDEA.md).

## Funksjoner

- **Én entry per rom** — velg område (og etasje) fra HAs area-registry
- **Automatisk indikatorvalg** — rommets egne lys, TV-er, mediaspillere og
  brytere teller med en gang; velg hvilke *typer* entiteter som teller
- **Unntak** — lys som alltid står på o.l. ekskluderes per rom
- **Live-utvalg** — nye entiteter i rommet tas med automatisk; entiteter
  som flyttes ut eller fjernes, droppes med en gang
- **Avledet sensor pr rom** — `binary_sensor.<rom>_i_bruk`
  (device_class `occupancy`) med attributter: `indicators` (alle vurderte),
  `active` (på nå), `triggers` (hva som forårsaker tilstedeværelse),
  `pending_on` (mulig tilstedeværelse, ikke utløst — sekunder igjen),
  `hold_remaining_s` (mulig tomt rom, hold-timer går — sekunder igjen)
  og `changed_at`
- **Besøk vs bruk** — en indikator må være på sammenhengende i en
  konfigurerbar tid (standard 2 min) før det teller; korte blink filtreres
  ut helt
- **Hold-tid** — presence slås ikke av øyeblikkelig når lyset går;
  standard 15 min, konfigurerbar per rom (0 = umiddelbart av)
- **OR-logikk** — én tellende indikator holder rommet i bruk
  (film på TV med lyset av = i bruk)
- **Kobling til Room Climate** — sensoren velges som rom-presence i
  [Room Climate](https://github.com/ArnstadFredrik/HA-Room-Climate) og
  styrer Aktiv- vs Dag-temperatur per rom

## Installasjon

**HACS (anbefalt):** Legg til
`https://github.com/ArnstadFredrik/HA-Room-Presence` som eget repo i HACS
(⋮ → Custom repositories → kategori *Integration*), deretter «Room Presence»
→ Last ned og start Home Assistant på nytt.

**Manuelt:** Kopier `custom_components/room_presence/` til `<config>/custom_components/`
og restart Home Assistant.

Deretter: Innstillinger → Enheter og tjenester → **Legg til** →
**Room Presence** — velg område og indikator-entiteter for rommet.

## Se også

- [Room Climate](https://github.com/ArnstadFredrik/HA-Room-Climate) —
  profilbasert styring av temperaturer per rom, som bruker sensoren her
- [PLAN.md](PLAN.md) — arkitektur, logikk og milepæler

## Lisens

MIT — se [LICENSE](LICENSE).
