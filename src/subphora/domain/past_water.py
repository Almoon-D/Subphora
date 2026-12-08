# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Evidence of past water (decision 0048): a place whose name in IGN's Nomenclátor speaks of
water, with where the name comes from. Context, and a criterion only where validation
admits it; never a claim that water is there today."""

from datetime import date

from pydantic import AwareDatetime, Field

from subphora.domain import DomainModel


class PastWaterPoint(DomainModel):
    """A named place of past water, as the Nomenclátor records it."""

    # The Nomenclátor's identifier (ES.IGN.NGBE.<n>).
    id: str = Field(min_length=1)
    # The name that holds the word, and the word it holds ("fuente").
    name: str = Field(min_length=1)
    word: str = Field(min_length=1)
    # The Nomenclátor's kind of place ("Hidrónimo puntual", "Edificación").
    kind: str
    # Where the name was taken from ("MITMA.IGN.BTN25"); empty when not given.
    name_source: str
    longitude: float = Field(ge=-180, le=180)
    latitude: float = Field(ge=-90, le=90)
    # When the Nomenclátor's record of the place began; None when not given.
    recorded: date | None


class PastWater(DomainModel):
    """The named places of past water read around an area, and where they came from."""

    area_id: str = Field(pattern=r"^[0-9a-f]{16}$")
    points: tuple[PastWaterPoint, ...]
    publisher: str = Field(min_length=1)
    attribution: str = Field(min_length=1)
    retrieved_at: AwareDatetime
    # The words looked for: a place is listed only if a whole word of its name is one.
    words: tuple[str, ...] = Field(min_length=1)


__all__ = ["PastWater", "PastWaterPoint"]
