# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Schema of ``config/defaults/farms.yaml``: the owner's farms (decision 0050)."""

from pathlib import Path

from pydantic import NonNegativeFloat, PositiveFloat, PositiveInt

from subphora.config.base import Section


class FarmsStoreSettings(Section):
    database: Path
    busy_timeout_s: PositiveFloat

    def database_path(self, root: Path) -> Path:
        return self.database if self.database.is_absolute() else root / self.database


class FarmsSettings(Section):
    store: FarmsStoreSettings
    name_max_chars: PositiveInt
    max_references: PositiveInt
    adjacency_gap_m: NonNegativeFloat
