Room Presence v0.2.0 — rom-utvalg automatisk.

Legg inn et rom og integrasjonen bruker automatisk rommets egne
entiteter (lys, TV, mediaspillere, brytere, vifter) som
tilstedeværelsesindikatorer — i samme arbeidsmåte som Room Climate.
Du styrer domenetyper per rom, ekskluderer entiteter som alltid står
på, og kan legge til ekstra entiteter utenfor rommet. Utvalget er
live: nye entiteter i rommet tas med automatisk, og entiteter som
flyttes ut eller fjernes, droppes med en gang.

E2E-verifisert mot HA 2026.11: automatisk utvalg, live rescan ved
område-endring, ekskludering, flytting ut, warm start etter restart,
og migrering fra v1-data. UTC-fix i hold-timeren er også med.
