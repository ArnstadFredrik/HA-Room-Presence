"""M2-gate: E2E for logikk — scenariene 1-6 fra PLAN.md mot dev-instansen.

Kjores i containeren:
  python3 /config/e2e_room_presence/e2e_m2.py

Scenarier (blip=0.5 min=30 s, hold=0.5 min=30 s satt via number-API):
  1. lys pa 20 s -> aldri i bruk (blip under terskel)
  2. lys pa 45 s -> i bruk
  3. lys av -> presence holdes ~30 s, saa av
  4. lys av + skjerm pa -> i bruk (OR-logikk)
  5. alt av -> hold utloper -> av
  6. options-endring: skjerm fjernes/legges til -> tracker ombygges
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import aiohttp  # noqa: E402

from wslib import Ha, BASE, hdr  # noqa: E402

S = 1  # tidsenhet: sekunder


async def main():
    ha = Ha()
    try:
        # --- oppsett: rydd gammelt, lag dummies + omrade + entry ---
        await ha._ensure_session()
        for f in await ha.ws("config_entries/flow/progress") or []:
            if f.get("handler") in ("room_presence", "input_boolean"):
                await ha.delete(f"/config/config_entries/flow/{f['flow_id']}")

        entries = await ha.ws("config_entries/get")
        for e in entries:
            if e.get("domain") == "room_presence":
                d = await ha.delete(f"/config/config_entries/entry/{e['entry_id']}")
                print("rydder:", e["title"], d.status)
        await asyncio.sleep(2)

        lys_eid = "input_boolean.rp_lampe"
        skjerm_eid = "input_boolean.rp_skjerm"

        async with aiohttp.ClientSession(headers=hdr()) as s:
            async def call(domain, service, **svc_data):
                r = await s.post(f"{BASE}/services/{domain}/{service}", json=svc_data)
                assert r.status == 200, (domain, service, await r.text())

            async def state(eid):
                r = await s.get(f"{BASE}/states/{eid}")
                if r.status != 200:
                    return None
                return (await r.json())["state"]

            # dummies (rp_lampe/rp_skjerm ligger i dev-configen)
            print("dummies:", lys_eid, skjerm_eid)
            # hygiene: av før entry-oppretting (warm start teller ellers med)
            await call("input_boolean", "turn_off", entity_id=lys_eid)
            await call("input_boolean", "turn_off", entity_id=skjerm_eid)
            await asyncio.sleep(3)

            areas = await ha.ws("config/area_registry/list")
            omrade = next((a for a in areas if a["name"] == "E2E Rom"), None)
            if omrade is None:
                omrade = await ha.ws("config/area_registry/create", name="E2E Rom")
            await ha.ws("config/entity_registry/update", entity_id=lys_eid, area_id=omrade["area_id"])
            await ha.ws("config/entity_registry/update", entity_id=skjerm_eid, area_id=omrade["area_id"])
            await asyncio.sleep(1)

            # rom-entry via ekte flow
            r = await s.post(f"{BASE}/config/config_entries/flow", json={"handler": "room_presence"})
            flow = await r.json()
            r = await s.post(
                f"{BASE}/config/config_entries/flow/{flow['flow_id']}",
                json={"area_id": omrade["area_id"]},
            )
            step2 = await r.json()
            r = await s.post(
                f"{BASE}/config/config_entries/flow/{step2['flow_id']}",
                json={"indicators": [lys_eid]},
            )
            done = await r.json()
            print("entry:", done.get("type"), done.get("title"))
            assert done.get("type") == "create_entry", done
            await asyncio.sleep(3)

            # finn entiteter for entry-en
            sensor = blip_number = hold_number = None
            for ent in await ha.ws("config/entity_registry/list"):
                if ent.get("config_entry_id") != done["result"]["entry_id"]:
                    continue
                if ent["entity_id"].startswith("binary_sensor"):
                    sensor = ent["entity_id"]
                elif "blip" in (ent.get("translation_key") or "") or "blip" in (ent.get("original_name") or ""):
                    blip_number = ent["entity_id"]
                elif "hold" in (ent.get("translation_key") or "") or "hold" in (ent.get("original_name") or ""):
                    hold_number = ent["entity_id"]
            print("sensor:", sensor, "| blip:", blip_number, "| hold:", hold_number)
            assert sensor, "fant ikke binary_sensor"

            # settk terskler lavt (0.5 min) for hastige tester
            await call("number", "set_value", entity_id=blip_number, value=0.5)
            await call("number", "set_value", entity_id=hold_number, value=0.5)
            await asyncio.sleep(2)

            print("--- scenario 1: lys pa 20 s -> aldri i bruk")
            await call("input_boolean", "turn_on", entity_id=lys_eid)
            await asyncio.sleep(20 * S)
            st = await state(sensor)
            assert st == "off", f"scenario 1 feilet: {st}"
            await call("input_boolean", "turn_off", entity_id=lys_eid)
            await asyncio.sleep(3)
            print("OK")

            print("--- scenario 2: lys pa 45 s -> i bruk")
            await call("input_boolean", "turn_on", entity_id=lys_eid)
            await asyncio.sleep(45 * S)
            st = await state(sensor)
            assert st == "on", f"scenario 2 feilet: {st}"
            print("OK")

            print("--- scenario 3: lys av -> hold ~30 s -> av")
            await call("input_boolean", "turn_off", entity_id=lys_eid)
            await asyncio.sleep(5 * S)
            st = await state(sensor)
            assert st == "on", f"scenario 3 feilet (hold forventet): {st}"
            await asyncio.sleep(30 * S)
            st = await state(sensor)
            assert st == "off", f"scenario 3 feilet (hold burde utl\u00f8pt): {st}"
            print("OK")

            print("--- scenario 4a: options-flow legger til skjerm -> tracker ombygges")
            # options flow via REST: full merged submission
            entry_id = done["result"]["entry_id"]
            r = await s.post(
                f"{BASE}/config/config_entries/options/flow",
                json={"handler": entry_id},
            )
            oflow = await r.json()
            assert oflow["step_id"] == "init", oflow
            r = await s.post(
                f"{BASE}/config/config_entries/options/flow/{oflow['flow_id']}",
                json={
                    "indicators": [lys_eid, skjerm_eid],
                    "blip_minutes": 0.5,
                    "hold_minutes": 0.5,
                },
            )
            done2 = await r.json()
            assert done2.get("type") == "create_entry", done2
            await asyncio.sleep(3)
            print("OK")

            print("--- scenario 4: lys av + skjerm pa -> i bruk (OR)")
            await call("input_boolean", "turn_on", entity_id=skjerm_eid)
            await asyncio.sleep(35 * S)
            st = await state(sensor)
            assert st == "on", f"scenario 4 feilet: {st}"
            print("OK")

            print("--- scenario 5: alt av -> hold utloper -> av")
            await call("input_boolean", "turn_off", entity_id=skjerm_eid)
            await asyncio.sleep(35 * S)
            st = await state(sensor)
            assert st == "off", f"scenario 5 feilet: {st}"
            print("OK")

            print("--- scenario 6: indikator lagt til senere teller med en gang")
            await call("input_boolean", "turn_on", entity_id=lys_eid)
            await asyncio.sleep(35 * S)  # over blip-terskelen
            st = await state(sensor)
            assert st == "on", f"scenario 6 (a) feilet: {st}"
            await call("input_boolean", "turn_off", entity_id=lys_eid)
            await call("input_boolean", "turn_on", entity_id=skjerm_eid)
            await asyncio.sleep(3)
            st = await state(sensor)
            assert st == "on", f"scenario 6 (b) feilet (skjerm teller etter ombygging): {st}"
            await call("input_boolean", "turn_off", entity_id=skjerm_eid)
            await call("input_boolean", "turn_off", entity_id=lys_eid)
            await asyncio.sleep(35 * S)
            print("M2-GATE OK")

    finally:
        await ha.close()


asyncio.run(main())
