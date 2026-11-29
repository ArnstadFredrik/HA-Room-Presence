# Room Presence

Custom integration for Home Assistant som avleder om et **rom er i bruk**,
basert på entitetene som allerede finnes i rommet: lys som er på,
mediaspillere/TV-er som spiller, høyttalere med musikk, osv.

Entiteter i rommet viser ofte tilstedeværelse bedre enn motion-sensorer —
og noen ganger trengs det flere faktorer samlet: stuen ER i bruk også når
lyset er av, hvis det spilles film på TV-en. Men et kort lys-blink («hente
noe») skal ikke telle.

## Status

**Planfase** — arkitektur og logikk er spesifisert i [PLAN.md](PLAN.md),
idéen i [IDEA.md](IDEA.md). Ikke noe kode ennå.

## Planlagtfunksjoner

- **Én entry per rom** — velg område (og etasje) fra HAs area-registry
- **Indikator-utvalg pr rom** — velg vilkårlige entiteter (lys, mediaspillere,
  brytere, sensorer ...) som skal telle; endres i options flow
- **Avledet sensor pr rom** — `binary_sensor.<rom>_i_bruk`
  (device_class `occupancy`) med attributter som viser hvilke indikatorer
  som er aktive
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

Kommer når v0.1.0 er released (HACS, custom repository).

## Se også

- [Room Climate](https://github.com/ArnstadFredrik/HA-Room-Climate) —
  profilbasert styring av temperaturer per rom, som bruker sensoren her
- [PLAN.md](PLAN.md) — arkitektur, logikk og milepæler

## Lisens

MIT — se [LICENSE](LICENSE).
