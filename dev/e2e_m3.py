"""M3-gate: Room Presence-sensoren som rom-presence i Room Climate.

Kobler binary_sensor til climate-entry-en for Stue etter rom-presence,
og verifiserer at profilen folger sensoren: on -> home (Aktiv),
off -> day (Dag). Restaurerer klima-options og rydder opp til slutt.

Kjores i containeren: python3 /config/e2e_room_presence/e2e_m3.py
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
            if f.get("handler") == "room_presence":
                await ha.delete(f"/config/config_entries/flow/{f['flow_id']}")
        for e in await ha.ws("config_entries/get"):
            if e.get("domain") == "room_presence":
                d = await ha.delete(f"/config/config_entries/entry/{e['entry_id']}")
                print("rydder gammel rp-entry:", d.status)
        await asyncio.sleep(2)

        async with aiohttp.ClientSession(headers=hdr()) as s:
            async def call(domain, service, **svc):
                r = await s.post(f"{BASE}/services/{domain}/{service}", json=svc)
                assert r.status == 200, (domain, service, await r.text())

            async def state(eid):
                r = await s.get(f"{BASE}/states/{eid}")
                return None if r.status != 200 else (await r.json())["state"]

            await call("input_boolean", "turn_off", entity_id=LYS)
            await call("input_boolean", "turn_off", entity_id=SKjerm)
            await asyncio.sleep(2)

            # 1) presence-entry paa eget e2e-omradiet (rp_lampe flyttes dit)
            areas = await ha.ws("config/area_registry/list")
            omrade = next((a for a in areas if a["name"] == "E2E M3"), None)
            if omrade is None:
                omrade = await ha.ws("config/area_registry/create", name="E2E M3")
            await ha.ws("config/entity_registry/update", entity_id=LYS, area_id=omrade["area_id"])
            await asyncio.sleep(1)
            stue = omrade
            r = await s.post(f"{BASE}/config/config_entries/flow", json={"handler": "room_presence"})
            flow = await r.json()
            r = await s.post(
                f"{BASE}/config/config_entries/flow/{flow['flow_id']}",
                json={"area_id": stue["area_id"], "name": "E2E Stue"},
            )
            step2 = await r.json()
            r = await s.post(
                f"{BASE}/config/config_entries/flow/{step2['flow_id']}",
                json={"indicators": [LYS]},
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
            assert sensor, "ingen binary_sensor"
            for eid, val in ((blip_n, 0.5), (hold_n, 0.5)):
                r = await s.post(f"{BASE}/services/number/set_value", json={"entity_id": eid, "value": val})
                assert r.status == 200, await r.text()
            print("rp-sensor:", sensor)

            # 2) koble til som rom-presence i room climate (Stue)
            climate_entries = await ha.ws("config_entries/get")
            stue_climate = next(
                e for e in climate_entries
                if e.get("domain") == "room_climate" and e.get("title") == "Stue"
            )
            original_options = stue_climate.get("options", {})

            async def set_climate_options(presence):
                """Presence i climate-options via options flow (REST)."""
                r = await s.post(
                    f"{BASE}/config/config_entries/options/flow",
                    json={"handler": stue_climate["entry_id"]},
                )
                of = await r.json()
                assert of.get("step_id"), of
                payload = dict(original_options)
                if presence:
                    payload["presence_entity"] = presence
                r = await s.post(
                    f"{BASE}/config/config_entries/options/flow/{of['flow_id']}",
                    json=payload,
                )
                res = await r.json()
                assert res.get("type") == "create_entry", res

            await set_climate_options(sensor)
            print("presence satt paa climate-Stue:", sensor)
            await asyncio.sleep(6)

            # profil-sjekkes uafhaengig via docker-logg (Stue: aktiv profil er naa home/day)

            print("--- sensor av -> klima Dag (day)")
            r = await s.get(f"{BASE}/states/{sensor}")
            assert (await r.json())["state"] == "off", "sensor ma vaere av naa"
            await asyncio.sleep(5)

            # 3) lys pa 35 s -> sensor on -> klima Aktiv (home)
            print("--- lys pa -> sensor on -> klima Aktiv (home)")
            await call("input_boolean", "turn_on", entity_id=LYS)
            deadline = 60
            on = False
            for _ in range(60):
                if await state(sensor) == "on":
                    on = True
                    break
                await asyncio.sleep(2)
            assert on, "sensor ble aldri on"
            await asyncio.sleep(6)

            # 4) lys av -> hold ~30s -> sensor off -> klima Dag (day)
            print("--- lys av -> hold -> sensor off -> klima Dag (day)")
            await call("input_boolean", "turn_off", entity_id=LYS)
            off = False
            for _ in range(90):
                if await state(sensor) == "off":
                    off = True
                    break
                await asyncio.sleep(2)
            assert off, "sensor ble aldri off igjen"
            await asyncio.sleep(6)
            print("M3 SENSOR-SYKLUS OK (homefolg / dagfolg verifiseres i logg-check)")

            # 5) restaurer klima-options og rydd opp
            await set_climate_options(None)
            print("klima-options gjenopprettet")
            d = await s.delete(f"{BASE}/config/config_entries/entry/{rp_entry_id}")
            print("rydder rp-entry:", d.status)
            await asyncio.sleep(2)
            for a in await ha.ws("config/area_registry/list"):
                if a["name"] == "E2E M3":
                    await ha.ws("config/area_registry/delete", area_id=a["area_id"])
            print("M3-GATE FERDIG")
    finally:
        await ha.close()


asyncio.run(main())
