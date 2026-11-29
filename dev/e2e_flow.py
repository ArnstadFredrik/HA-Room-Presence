"""M1-gate: legg til Room Presence-entry via det ekte flow-API-et.

Kjores i containeren:
  docker exec -i -e HA_TOKEN=<token> room-climate-dev-ha python3 - < dev/e2e_flow.py
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import aiohttp  # noqa: E402

from wslib import BASE, Ha, hdr  # noqa: E402

ENTRY_WAIT = 2


async def main():
    ha = Ha()
    try:
        areas = await ha.ws("config/area_registry/list")
        for a in areas:
            print("omrade:", a["area_id"], "|", a["name"])
        area_id = areas[0]["area_id"] if areas else "Testkontor"

        # hengende flows fra tidligere kjoringer
        for f in await ha.ws("config_entries/flow/progress") or []:
            if f.get("handler") == "room_presence":
                d = await ha.post(
                    f"/config/config_entries/flow/{f['flow_id']}/dismiss"
                )
                print("dismiss:", d.status)

        entries = await ha.ws("config_entries/get")
        for e in entries:
            if e.get("domain") == "room_presence":
                d = await ha.delete(f"/config/config_entries/entry/{e['entry_id']}")
                print("slettet gammel test-entry:", d.status)
        await asyncio.sleep(ENTRY_WAIT)

        async with aiohttp.ClientSession(headers=hdr()) as s:
            # steg 1: omrade + navn-overstyring
            r = await s.post(
                f"{BASE}/config/config_entries/flow",
                json={"handler": "room_presence"},
            )
            flow = await r.json()
            print("flow-steg:", flow.get("type"), flow.get("step_id"))
            if flow.get("type") != "form" or flow["step_id"] != "user":
                print("FLOW-SVAR:", flow)
                raise SystemExit(1)

            r = await s.post(
                f"{BASE}/config/config_entries/flow/{flow['flow_id']}",
                json={"area_id": area_id, "name": "Testkontor"},
            )
            step2 = await r.json()
            print("steg 2:", step2.get("type"), step2.get("step_id"))
            if step2.get("step_id") != "indicators":
                print("STEG-2-SVAR:", step2)
                raise SystemExit(1)
            flow_id = step2["flow_id"]

            # steg 2: indikatorer
            r = await s.post(
                f"{BASE}/config/config_entries/flow/{flow_id}",
                json={"indicators": []},
            )
            done = await r.json()
            print("resultat:", done.get("type"), "| title:", done.get("title"))
            if done.get("type") != "create_entry":
                print("SLUTTSVAR:", done)
                raise SystemExit(1)
            entry_id = done["result"]["entry_id"]

        await asyncio.sleep(ENTRY_WAIT)
        state = None
        for e in await ha.ws("config_entries/get"):
            if e["entry_id"] == entry_id:
                state = e.get("state")
        print("entry-state:", state)
        if state != "loaded":
            raise SystemExit(f"entry ikke loaded: {state}")
        print("M1-GATE OK")
    finally:
        await ha.close()


asyncio.run(main())
