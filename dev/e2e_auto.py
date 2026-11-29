"""E2E for auto-rom-utvalg (v0.2.0-logikk).

Verifiserer:
  A. Auto: lys + input_boolean i omradet; input_boolean er IKKE med naa
     (domene-filteret har bare light/media_player/switch/fan som standard)
  B. Lys i rommet teller automatisk (pa 45 s -> i bruk)
  C. Rescan live: ny input_boolean legges til omradet + domene lagt til ->
     teller med en gang (uten options-flow)
  D. Ekskludering: et lys som er "alltid pa" fjernes fra utvalget og
     tilstedevaerelse folger ikke det lenger
  E. Flytting: entitet flyttet UT av omradet dropes automatisk

Kjores i containeren: python3 /config/e2e_room_presence/e2e_auto.py
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import aiohttp  # noqa: E402

from wslib import Ha, BASE, hdr  # noqa: E402

LYS = "input_boolean.rp_lampe"
SKjerm = "input_boolean.rp_skjerm"


async def main():
    ha = Ha()
    try:
        await ha._ensure_session()
        for f in await ha.ws("config_entries/flow/progress") or []:
            if f.get("handler") in ("room_presence",):
                await ha.delete(f"/config/config_entries/flow/{f['flow_id']}")
        for e in await ha.ws("config_entries/get"):
            if e.get("domain") == "room_presence":
                d = await ha.delete(f"/config/config_entries/entry/{e['entry_id']}")
                print("rydder:", d.status)
        await asyncio.sleep(2)

        async with aiohttp.ClientSession(headers=hdr()) as s:
            async def call(domain, service, **svc):
                r = await s.post(f"{BASE}/services/{domain}/{service}", json=svc)
                assert r.status == 200, (domain, service, await r.text())

            async def state(eid):
                r = await s.get(f"{BASE}/states/{eid}")
                return None if r.status != 200 else (await r.json())["state"]

            async def sensor_state():
                return await state(sensor)

            await call("input_boolean", "turn_off", entity_id=LYS)
            await call("input_boolean", "turn_off", entity_id=SKjerm)
            await asyncio.sleep(2)

            # opprett e2e-omradiet og legg LYS der
            areas = await ha.ws("config/area_registry/list")
            omrade = next((a for a in areas if a["name"] == "E2E Auto"), None)
            if omrade is None:
                omrade = await ha.ws("config/area_registry/create", name="E2E Auto")
            area_id = omrade["area_id"]
            await ha.ws("config/entity_registry/update", entity_id=LYS, area_id=area_id)
            await ha.ws("config/entity_registry/update", entity_id=SKjerm, area_id=None)
            await asyncio.sleep(1)

            # opprett rom-entry: område + domene input_boolean (begge
            # dummieene er input_booleans); SKjerm er forelopig IKKE i omradet
            r = await s.post(f"{BASE}/config/config_entries/flow", json={"handler": "room_presence"})
            flow = await r.json()
            r = await s.post(
                f"{BASE}/config/config_entries/flow/{flow['flow_id']}",
                json={"area_id": area_id},
            )
            step2 = await r.json()
            assert step2.get("step_id") == "types", step2
            r = await s.post(
                f"{BASE}/config/config_entries/flow/{step2['flow_id']}",
                json={
                    "indicator_domains": ["input_boolean"],
                    "excluded_entities": [],
                    "extra_entities": [],
                },
            )
            done = await r.json()
            assert done.get("type") == "create_entry", done
            rp_entry_id = done["result"]["entry_id"]
            await asyncio.sleep(3)

            sensor = blip_n = hold_n = None
            for ent in await ha.ws("config/entity_registry/list"):
                if ent.get("config_entry_id") != rp_entry_id:
                    continue
                if ent["entity_id"].startswith("binary_sensor"):
                    sensor = ent["entity_id"]
                elif "blip" in (ent.get("translation_key") or ""):
                    blip_n = ent["entity_id"]
                elif "hold" in (ent.get("translation_key") or ""):
                    hold_n = ent["entity_id"]
            assert sensor, "ingen sensor"
            for eid, val in ((blip_n, 0.5), (hold_n, 0.5)):
                await call("number", "set_value", entity_id=eid, value=val)
            await asyncio.sleep(2)

            st = await s.get(f"{BASE}/states/{sensor}")
            attrs = (await st.json())["attributes"]
            print("indikatorer etter oppsett:", attrs["indicators"])
            assert LYS in attrs["indicators"], "lys i omradet vaere automatisk med"
            assert SKjerm not in attrs["indicators"], "entitet utenfor omradet skal ikke vaere med"
            print("A: auto-utvalg OK")

            # B: lys pa 45 s -> i bruk; underveis: pending_on, saa triggers
            print("--- B: lys pa 45 s -> i bruk (med pending_on/triggers)")
            await call("input_boolean", "turn_on", entity_id=LYS)
            await asyncio.sleep(6)
            st = await s.get(f"{BASE}/states/{sensor}")
            attrs = (await st.json())["attributes"]
            assert LYS in attrs["pending_on"], f"B: pending_on mangler {attrs}"
            assert attrs["pending_on"][LYS] > 0, "B: sekunder igjen ma vaere > 0"
            assert LYS not in attrs["triggers"], "B: ikke triggers for terskelen"
            print("B-1: OK (mulig tilstedevarelse, ikke utlost)")
            on = False
            for _ in range(60):
                if await sensor_state() == "on":
                    on = True
                    break
                await asyncio.sleep(2)
            assert on, "B feilet: sensor ble on"
            st = await s.get(f"{BASE}/states/{sensor}")
            attrs = (await st.json())["attributes"]
            assert LYS in attrs["triggers"], f"B: triggers mangler: {attrs}"
            assert not attrs["pending_on"], "B: pending_on skal vaere tom"
            print("B: OK (triggers viser aarsaken)")

            # C: SKjerm legges til omradet -> tas med AUTOMATISK (rescan,
            # ingen options-endring noedvendig)
            print("--- C: ny entitet i omradet -> med automatisk")
            await ha.ws("config/entity_registry/update", entity_id=SKjerm, area_id=area_id)
            await asyncio.sleep(3)
            st = await s.get(f"{BASE}/states/{sensor}")
            attrs = (await st.json())["attributes"]
            assert SKjerm in attrs["indicators"], f"SKjerm skal vaere med: {attrs['indicators']}"
            # SKjerm er pa? Nei — slukk lys for a teste OR: lys av + SKjerm pa
            await call("input_boolean", "turn_off", entity_id=LYS)
            await call("input_boolean", "turn_on", entity_id=SKjerm)
            ok = True
            await asyncio.sleep(40)  # over blip-terskelen
            assert await sensor_state() == "on", "C: SKjerm (pa, i omradet) skal telle"
            print("C: OK (live rescan ved område-endring)")

            # D: ekskluder SKjerm (som "alltid pa") -> hold gaar -> av
            print("--- D: ekskludering av SKjerm -> hold_remaining -> off")
            r = await s.post(
                f"{BASE}/config/config_entries/options/flow",
                json={"handler": rp_entry_id},
            )
            of = await r.json()
            r = await s.post(
                f"{BASE}/config/config_entries/options/flow/{of['flow_id']}",
                json={
                    "indicator_domains": ["input_boolean"],
                    "excluded_entities": [SKjerm],
                    "extra_entities": [],
                    "blip_minutes": 0.5,
                    "hold_minutes": 0.5,
                },
            )
            done = await r.json()
            assert done.get("type") == "create_entry", done
            await asyncio.sleep(4)
            st = await s.get(f"{BASE}/states/{sensor}")
            attrs = (await st.json())["attributes"]
            assert attrs["hold_remaining_s"], f"D: hold_remaining mangler: {attrs}"
            print("D-1: OK (mulig tomt rom, ikke utlost,", attrs["hold_remaining_s"], "s igjen)")
            assert LYS not in attrs["triggers"] and not attrs["triggers"], "D: triggers skal vaere tomme under hold"
            off = False
            for _ in range(90):
                if await sensor_state() == "off":
                    off = True
                    break
                await asyncio.sleep(2)
            assert off, "D feilet: sensor ble aldri off"
            st = await s.get(f"{BASE}/states/{sensor}")
            assert (await st.json())["attributes"]["hold_remaining_s"] is None, "D: hold_remaining skal vaere null etter utlop"
            print("D: OK (unntak['SKjerm'] ut av utvalget, folges ikke)")

            # E: LYS flyttes ut av omradet -> dropes automatisk (ingen sensor-pa)
            print("--- E: LYS flyttet ut av omradet -> dropes automatisk")
            await ha.ws("config/entity_registry/update", entity_id=LYS, area_id=None)
            await asyncio.sleep(3)
            st = await s.get(f"{BASE}/states/{sensor}")
            attrs = (await st.json())["attributes"]
            assert LYS not in attrs["indicators"], f"LYS vaere stokket ut: {attrs['indicators']}"
            await call("input_boolean", "turn_on", entity_id=LYS)
            await asyncio.sleep(40)
            assert await sensor_state() == "off", "E: LYS (flyttet ut) paa skal ikke telle"
            await call("input_boolean", "turn_off", entity_id=LYS)
            print("E: OK")

            # F: tomt domene-valg -> kun manuelt valgte entiteter teller
            print("--- F: tom domene-liste -> kun ekstra-entiteter")
            r = await s.post(
                f"{BASE}/config/config_entries/options/flow",
                json={"handler": rp_entry_id},
            )
            of = await r.json()
            r = await s.post(
                f"{BASE}/config/config_entries/options/flow/{of['flow_id']}",
                json={
                    "indicator_domains": [],
                    "excluded_entities": [],
                    "extra_entities": [LYS],
                    "blip_minutes": 0.5,
                    "hold_minutes": 0.5,
                },
            )
            done = await r.json()
            assert done.get("type") == "create_entry", done
            await asyncio.sleep(3)
            st = await s.get(f"{BASE}/states/{sensor}")
            attrs = (await st.json())["attributes"]
            assert attrs["indicators"] == [LYS], f"F: kun LYS skal vaere med: {attrs['indicators']}"
            await call("input_boolean", "turn_on", entity_id=LYS)
            on = False
            for _ in range(60):
                if await sensor_state() == "on":
                    on = True
                    break
                await asyncio.sleep(2)
            assert on, "F: LYS (manuelt valgt) skal styre presence"
            await call("input_boolean", "turn_off", entity_id=LYS)
            await asyncio.sleep(35)
            print("F: OK (tom domene-liste = kun manuell styring)")

            # rydd opp
            d = await s.delete(f"{BASE}/config/config_entries/entry/{rp_entry_id}")
            print("rydder entry:", d.status)
            await asyncio.sleep(2)
            await call("input_boolean", "turn_off", entity_id=SKjerm)
            for a in await ha.ws("config/area_registry/list"):
                if a["name"] == "E2E Auto":
                    await ha.ws("config/area_registry/delete", area_id=a["area_id"])
            print("AUTO-UTVALG E2E OK")
    finally:
        await ha.close()


asyncio.run(main())
