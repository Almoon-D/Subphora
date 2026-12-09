# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The owner's farms: one SQLite database in ``data/farms/`` (git-ignored; hard rule 6).

A farm is kept as its canonical JSON under its id; saving it again replaces it. Nothing
here logs a farm's content. SQLite's calls block, so each runs in a worker thread.
"""

import asyncio
import contextlib
import sqlite3
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

from subphora.domain.farms import Farm, FarmsError, FarmsFailure

_SCHEMA = """
CREATE TABLE IF NOT EXISTS farms (
    id TEXT PRIMARY KEY,
    body TEXT NOT NULL,
    saved_at TEXT NOT NULL
) STRICT;
"""


class FarmsStore:
    def __init__(self, database: Path, busy_timeout_s: float) -> None:
        self._database = database
        self._timeout = busy_timeout_s
        # One writer at a time in this process; SQLite's busy timeout covers the others.
        self._lock = asyncio.Lock()

    @contextlib.contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        try:
            self._database.parent.mkdir(parents=True, exist_ok=True)
            connection = sqlite3.connect(self._database, timeout=self._timeout)
        except (OSError, sqlite3.Error) as exc:
            raise FarmsError(FarmsFailure.STORE_UNAVAILABLE, "the farms cannot be opened") from exc
        try:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.executescript(_SCHEMA)
            yield connection
        except sqlite3.Error as exc:
            raise FarmsError(FarmsFailure.STORE_UNAVAILABLE, "the farms failed") from exc
        finally:
            connection.close()

    async def put(self, farm: Farm) -> bool:
        """Store a farm, replacing the one under its id; True when it is new."""
        async with self._lock:
            return await asyncio.to_thread(self._put, farm)

    def _put(self, farm: Farm) -> bool:
        with self._connect() as db, db:
            known = db.execute("SELECT 1 FROM farms WHERE id = ?", (farm.id,)).fetchone()
            db.execute(
                "INSERT INTO farms (id, body, saved_at) VALUES (?, ?, ?) ON CONFLICT(id)"
                " DO UPDATE SET body = excluded.body, saved_at = excluded.saved_at",
                (farm.id, farm.model_dump_json(), datetime.now(UTC).isoformat()),
            )
        return known is None

    async def delete(self, farm_id: str) -> bool:
        """Remove a farm; False when there was none."""
        async with self._lock:
            return await asyncio.to_thread(self._delete, farm_id)

    def _delete(self, farm_id: str) -> bool:
        with self._connect() as db, db:
            return db.execute("DELETE FROM farms WHERE id = ?", (farm_id,)).rowcount > 0

    async def farms(self) -> list[Farm]:
        """Every farm, by name then id."""
        return await asyncio.to_thread(self._farms)

    def _farms(self) -> list[Farm]:
        with self._connect() as db:
            farms = [Farm.model_validate_json(b) for (b,) in db.execute("SELECT body FROM farms")]
        farms.sort(key=lambda f: (f.name.casefold(), f.id))
        return farms

    async def farm(self, farm_id: str) -> Farm | None:
        return await asyncio.to_thread(self._farm, farm_id)

    def _farm(self, farm_id: str) -> Farm | None:
        with self._connect() as db:
            row = db.execute("SELECT body FROM farms WHERE id = ?", (farm_id,)).fetchone()
        return None if row is None else Farm.model_validate_json(row[0])
