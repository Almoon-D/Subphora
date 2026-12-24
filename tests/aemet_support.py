# Copyright (c) 2026 Almoon-D. All rights reserved.
"""A fake AEMET OpenData behind an httpx.MockTransport, answering from the recorded
answers in tests/fixtures/aemet/ (no key, no network).

The first step answers a ``datos`` URL on the same host; the second serves the recorded
data. A station without a recorded file answers AEMET's "no data" (estado 404). Tests can
make the first calls answer HTTP 429, or a ``datos`` URL answer "datos expirados".
"""

from collections import Counter
from pathlib import Path

import httpx

FIXTURES = Path(__file__).parent / "fixtures" / "aemet"
API = "/opendata/api"
DATA = "/opendata/sh/"
HOST = "https://opendata.aemet.es"


class FakeAemet:
    def __init__(
        self, *, limited: int = 0, expired: int = 0, broken: int = 0, key: str = "a.b.c"
    ) -> None:
        # The next ``limited`` first steps answer HTTP 429; the next ``expired`` second
        # steps answer "datos expirados"; the next ``broken`` first steps answer HTTP 500.
        self.limited = limited
        self.expired = expired
        self.broken = broken
        self.key = key
        self.calls: Counter[str] = Counter()
        self.keys_seen: list[str] = []
        self._data: dict[str, bytes] = {}

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self._handle)

    def _recorded(self, path: str) -> bytes | None:
        name = None
        parts = path.removeprefix(API).strip("/").split("/")
        if parts[-1] == "todasestaciones":
            name = "inventory.json"
        elif parts[:3] == ["valores", "climatologicos", "normales"]:
            name = f"normals_{parts[-1]}.json"
        elif parts[:3] == ["valores", "climatologicos", "mensualesanuales"]:
            name = f"monthly_{parts[-1]}.json"
        file = FIXTURES / name if name else None
        return file.read_bytes() if file and file.exists() else None

    def _handle(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        self.calls[path] += 1
        if path.startswith(DATA):
            if self.expired:
                self.expired -= 1
                return httpx.Response(200, content=(FIXTURES / "expired.json").read_bytes())
            return httpx.Response(
                200,
                content=self._data[path],
                headers={"content-type": "text/plain;charset=ISO-8859-15"},
            )
        self.keys_seen.append(request.headers.get("api_key", ""))
        if request.headers.get("api_key") != self.key:
            return httpx.Response(401, content=(FIXTURES / "bad_key.json").read_bytes())
        if self.broken:
            self.broken -= 1
            return httpx.Response(500)
        if self.limited:
            self.limited -= 1
            return httpx.Response(429, content=(FIXTURES / "rate_limited.json").read_bytes())
        data = self._recorded(path)
        if data is None:
            return httpx.Response(200, content=(FIXTURES / "no_data.json").read_bytes())
        token = f"{DATA}{len(self._data):08x}"
        self._data[token] = data
        body = (FIXTURES / "step_one.json").read_text("iso-8859-15")
        start = body.index('"datos" : "') + len('"datos" : "')
        end = body.index('"', start)
        return httpx.Response(200, content=(body[:start] + HOST + token + body[end:]).encode())
