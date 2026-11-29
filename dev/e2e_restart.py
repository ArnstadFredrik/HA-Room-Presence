"""M2-gate scenario 7: warm start etter HA-restart.

Fase "pre"  (for restart): rp_lampe pa -> confirm at rommet blir "i bruk".
Fase "post" (etter restart): sensoren skal vaere "on" umiddelbart
(warm start), uten aa vente blip-terskelen.

Kjores i containeren: python3 /config/e2e_room_presence/e2e_restart.py pre|post
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import aiohttp  # noqa: E402

from wslib import Ha, BASE, hdr  # noqa: E402

PHASE = sys.argv[1] if len(sys.argv) > 1 else "pre"
LYS = "input_boolean.rp_lampe"


async def main():
    ha = Ha()
    try:
        await ha._ensure_session()
        entries = [
            e for e in await ha.ws("config_entries/get")
            if e.get("domain") == "room_presence"
        ]
        assert entries, "ingen room_presence-entry"
        entry_id = entries[0]["entry_id"]

        sensor = None
        for ent in await ha.ws("config/entity_registry/list"):
            if ent.get("config_entry_id") == entry_id and ent["entity_id"].startswith("binary_sensor"):
                sensor = ent["entity_id"]
        assert sensor

        async with aiohttp.ClientSession(headers=hdr()) as s:
            async def state(eid):
                r = await s.get(f"{BASE}/states/{eid}")
                return None if r.status != 200 else (await r.json())["state"]

            if PHASE == "pre":
                r = await s.post(
                    f"{BASE}/services/input_boolean/turn_on", json={"entity_id": LYS}
                )
                assert r.status == 200, await r.text()
                await asyncio.sleep(36)
                st = await state(sensor)
                print("pre:", sensor, "=", st)
                assert st == "on", f"forventet on for restart, fao {st}"
                print("PHASE-PRE-OK")
            else:
                st = None
                for _ in range(60):
                    st = await state(sensor)
                    if st is not None:
                        break
                    await asyncio.sleep(1)
                print("post:", sensor, "=", st)
                assert st == "on", f"warm start feilet sensor state = {st}"

                # verdifiser changed_at-attributt (bevart via RestoreEntity)
                r = await s.get(f"{BASE}/states/{sensor}")
                attrs = (await r.json())["attributes"]
                print("changed_at:", attrs.get("changed_at"))
                assert attrs.get("changed_at"), "changed_at mangler"

                # rydd opp: slukk dummies, slett entry + omraade
                await s.post(f"{BASE}/services/input_boolean/turn_off", json={"entity_id": LYS})
                await s.post(f"{BASE}/services/input_boolean/turn_off", json={"entity_id": "input_boolean.rp_skjerm"})
                d = await s.delete(f"{BASE}/config/config_entries/entry/{entry_id}")
                print("rydder entry:", d.status)
                await asyncio.sleep(2)
                areas = await ha.ws("config/area_registry/list")
                for a in areas:
                    if a["name"] == "E2E Rom":
                        await ha.ws("config/area_registry/delete", area_id=a["area_id"])
                print("PHASE-POST-OK")
    finally:
        await ha.close()


asyncio.run(main())
