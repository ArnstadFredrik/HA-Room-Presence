"""Liten REST + WebSocket-klient for E2E-scripts mot dev-instansen.

Kjores i containeren (python3 inne i room-climate-dev-ha); krever
HA_TOKEN i miljovariabelen. HA svarer pa 8123 internt i containeren.
"""
import os

import aiohttp

TOKEN = os.environ.get("HA_TOKEN", "")
HDR = {"Authorization": f"Bearer {TOKEN}"} if TOKEN else {}
BASE = "http://localhost:8123/api"


def hdr():
    """Friske headers for en egen aiohttp-session."""
    return dict(HDR)


class Ha:
    """REST + websocket-klient. ws(wtype, **payload) eksempel:
    areas = await ha.ws('config/area_registry/list')."""

    def __init__(self) -> None:
        self._id = 0
        self._ws = None
        self._session: aiohttp.ClientSession | None = None

    async def _ensure_session(self) -> aiohttp.ClientSession:
        if self._session is None:
            self._session = aiohttp.ClientSession()
        return self._session

    async def get(self, path, headers=None):
        s = await self._ensure_session()
        return await s.get(f"{BASE}{path}", headers=headers or hdr())

    async def post(self, path, json=None, headers=None):
        s = await self._ensure_session()
        return await s.post(f"{BASE}{path}", headers=headers or hdr(), json=json)

    async def delete(self, path, headers=None):
        s = await self._ensure_session()
        return await s.delete(f"{BASE}{path}", headers=headers or hdr())

    async def _send(self, payload):
        assert self._ws is not None
        try:
            await self._ws.send_json(payload)
        except Exception:
            # stengt idle-WS: koble til pa nytt og proev igjen
            self._ws = None
            s = await self._ensure_session()
            self._ws = await s.ws_connect(f"{BASE.replace('/api', '')}/api/websocket")
            hello = await self._ws.receive_json()
            assert hello["type"] == "auth_required", hello
            await self._ws.send_json({"type": "auth", "access_token": TOKEN})
            ok = await self._ws.receive_json()
            assert ok["type"] == "auth_ok", ok
            await self._ws.send_json(payload)

    async def ws(self, wtype: str, **payload):
        """Send en websocket-kommando og returner 'result'."""
        if self._ws is None:
            s = await self._ensure_session()
            self._ws = await s.ws_connect(f"{BASE.replace('/api', '')}/api/websocket")
            hello = await self._ws.receive_json()
            assert hello["type"] == "auth_required", hello
            await self._send({"type": "auth", "access_token": TOKEN})
            ok = await self._ws.receive_json()
            assert ok["type"] == "auth_ok", ok
        self._id += 1
        await self._send({"id": self._id, "type": wtype, **payload})
        while True:
            msg = await self._ws.receive_json()
            if msg.get("id") != self._id:
                continue
            assert msg["type"] == "result", msg
            if not msg["success"]:
                raise RuntimeError(f"ws {wtype} feilet: {msg['error']}")
            return msg["result"]

    async def close(self):
        if self._ws is not None:
            await self._ws.close()
        if self._session is not None:
            await self._session.close()
