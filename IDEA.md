# Room Presence — idé

Custom integration for Home Assistant som finner ut om et **rom er i bruk**,
basert på de entitetene som allerede ligger i rommet. Søsterintegrasjonen
[Room Climate](https://github.com/ArnstadFredrik/HA-Room-Climate) kan velge
denne sensoren som rom-presence for «Aktiv»-profilen.

## Problemet

Home Assistant vet ikke egentlig om noen oppholder seg i et rom. Motion-sensorer
dekker bare deler av rommet, reagerer på dyr og gjennomgang, og en person-sensor
per rom finnes sjelden. Motsatt kan rommet være i bruk uten at noen bevegelses-
sensor fyrer: film på TV-en i kjellerstuen med lyset av, musikk på høyttalerne,
skjermen som står på.

Men sporene finnes: taklys som er på, TV-er og mediaspillere som spiller,
høyttalere med musikk, utstyr som står på. Målet er en **avledet
presence-sensor per rom** som vurderer disse sammen.

## Kjernekrav (fra brukerens opprinnelige beskrivelse)

1. Rom legges til i integrasjonen på samme måte som Room Climate — velg
   område/etasje fra HA.
2. Integrasjonen genererer én sensor per rom som sier «i bruk» / «ikke i bruk».
3. Vurderingen bygger på entiteter i rommet: lampene i taket, høyttalere som
   spiller musikk, TV-en som er på, og andre entiteter som er på.
4. Logikken må skille «besøk» fra «bruk»: noen går inn, skrur på lyset for å
   hente noe og går igjen — det er ikke bruk. Lys som slukker må heller ikke
   umiddelbart dra presence ned. Og omvendt: stue med lyset av, men film på
   TV-en, ER i bruk. Flere indikatorer og tidsfaktorer summeres altså til
   én konklusjon.
5. Det skal være mulig å velge hvilke sensorer, brytere og andre entiteter
   som skal teller per rom — legge til og fjerne underveis.

## Samarbeid med Room Climate

Sensoren `binary_sensor.<rom>_i_bruk` er laget for å velges som **rom-presence**
i Room Climate-rominnstillingene:

- rom i bruk → Room Climate holder **Aktiv**-temperaturen i rommet
- rom ikke i bruk → **Dag**-temperatur («ikke kaldt, men ikke varmet
  for opphold»)

Slik får rom som stort sett ikke er i bruk (kontor, hobbyrom) eksakt den
semantikken Room Climate-profilene ble modellert rundt, uten å skru noe av.
