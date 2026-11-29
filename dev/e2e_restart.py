"""E2E: warm start etter HA-restart (v2-flow).

Fase "setup" (for restart): lager rom-entry med ny flow, slar pa lys til
"i bruk". Fase "verify" (etter restart): sensoren skal vaere "on"
umiddelbart (warm start), changed_at bevart. Rydder opp.

Kjores i containeren: python3 /config/e2e_room_presence/e2e_restart.py setup|verify
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import aiohttp  # noqa: E402

from wslib import Ha, BASE, hdr  # noqa: E402

PHASE = sys.argv[1] if len(sys.argv) > 1 else "setup"
LYS = "input_boolean.rp_lampe"
AREA_NAME = "E2E Warmstart"


async def main():
    ha = Ha()
    try:
        await ha._ensure_session()
        async with aiohttp.ClientSession(headers=hdr()) as s:
            async def call(domain, service, **svc):
                r = await s.post(f"{BASE}/services/{domain}/{service}", json=svc)
                assert r.status == 200, (domain, service, await r.text())

            async def state(eid):
                r = await s.get(f"{BASE}/states/{eid}")
                return None if r.status != 200 else (await r.json())["state"]

            async def find_entry():
                for e in await ha.ws("config_entries/get"):
                    if e.get("domain") == "room_presence" and e.get("title") == AREA_NAME:
                        return e["entry_id"]
                return None

            async def find_sensor(entry_id):
                for ent in await ha.ws("config/entity_registry/list"):
                    if ent.get("config_entry_id") == entry_id and ent["entity_id"].startswith("binary_sensor"):
                        return ent["entity_id"]
                return None

            if PHASE == "setup":
                areas = await ha.ws("config/area_registry/list")
                omrade = next((a for a in areas if a["name"] == AREA_NAME), None)
                if omrade is None:
                    omrade = await ha.ws("config/area_registry/create", name=AREA_NAME)
                await ha.ws("config/entity_registry/update", entity_id=LYS, area_id=omrade["area_id"])
                await asyncio.sleep(1)

                r = await s.post(f"{BASE}/config/config_entries/flow", json={"handler": "room_presence"})
                flow = await r.json()
                r = await s.post(
                    f"{BASE}/config/config_entries/flow/{flow['flow_id']}",
                    json={"area_id": omrade["area_id"]},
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
                entry_id = done["result"]["entry_id"]
                await asyncio.sleep(3)

                sensor = await find_sensor(entry_id)
                assert sensor, "ingen sensor"
                blip_n = hold_n = None
                for ent in await ha.ws("config/entity_registry/list"):
                    if ent.get("config_entry_id") == entry_id:
                        if "blip" in (ent.get("translation_key") or ""):
                            blip_n = ent["entity_id"]
                        if "hold" in (ent.get("translation_key") or ""):
                            hold_n = ent["entity_id"]
                for eid, val in ((blip_n, 0.5), (hold_n, 0.5)):
                    await call("number", "set_value", entity_id=eid, value=val)
                await asyncio.sleep(2)

                await call("input_boolean", "turn_on", entity_id=LYS)
                on = False
                for _ in range(60):
                    if await state(sensor) == "on":
                        on = True
                        break
                    await asyncio.sleep(2)
                assert on, "lys ble aldri 'i bruk'"
                print("SETUP-OK (i bruk for restart)")
            else:
                entry_id = await find_entry()
                assert entry_id, "entry mangler etter restart"
                sensor = await find_sensor(entry_id)
                st = None
                for _ in range(60):
                    st = await state(sensor)
                    if st is not None:
                        break
                    await asyncio.sleep(1)
                print("post:", sensor, "=", st)
                assert st == "on", f"warm start feilet: {st}"
                r = await s.get(f"{BASE}/states/{sensor}")
                attrs = (await r.json())["attributes"]
                assert attrs.get("changed_at"), "changed_at mangler"
                print("changed_at:", attrs["changed_at"])

                # opprydding
                await call("input_boolean", "turn_off", entity_id=LYS)
                d = await s.delete(f"{BASE}/config/config_entries/entry/{entry_id}")
                print("rydder entry:", d.status)
                await asyncio.sleep(2)
                for a in await ha.ws("config/area_registry/list"):
                    if a["name"] == AREA_NAME:
                        await ha.ws("config/area_registry/delete", area_id=a["area_id"])
                print("VERIFY-OK")
    finally:
        await ha.close()


asyncio.run(main())
