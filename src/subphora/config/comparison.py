# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Schema of ``config/defaults/comparison.yaml``: the spots of an area compared with each
other (decision 0060)."""

from itertools import pairwise
from typing import Annotated, Literal, Self

from pydantic import Field, PositiveFloat, PositiveInt, model_validator

from subphora.config.base import Section
from subphora.domain.potential import Variable

_ID = r"^[a-z0-9]+(-[a-z0-9]+)*$"
_COLOUR = r"^#[0-9a-f]{6}$"
type Colour = Annotated[str, Field(pattern=_COLOUR)]


def between(stops: list[Colour], share: float) -> Colour:
    """The colour at a share (0-1) of the way along evenly spaced stops."""
    at = share * (len(stops) - 1)
    first = min(int(at), len(stops) - 2)
    ends = [[int(stop[i : i + 2], 16) for i in (1, 3, 5)] for stop in stops[first : first + 2]]
    mixed = (round(a + (b - a) * (at - first)) for a, b in zip(*ends, strict=True))
    return "#" + "".join(f"{channel:02x}" for channel in mixed)


class ZoneLayer(Section):
    """The layer of the zones: a ramp of its own for each ground, shaded by height, and the
    line between two zones. Its values are ``model.comparison.zone_shades``."""

    id: str = Field(pattern=_ID)
    variable: Literal[Variable.SPOT_RATING]
    visible: bool
    opacity: float = Field(ge=0, le=1)
    unit: Literal["zone"]
    # Per ground, the best first: its colours from the lowest part to the highest.
    ramps: list[Annotated[list[Colour], Field(min_length=2)]] = Field(min_length=1)
    # The colours each ramp is drawn with.
    steps: int = Field(ge=2)
    line_colour: Colour
    line_share: float = Field(gt=0, lt=1)

    @model_validator(mode="after")
    def _palette(self) -> Self:
        # A palette image holds 256 colours, one of them for "no value".
        if len(self.colours) > 255:
            raise ValueError("comparison.layer: ramps times steps do not fit a palette image")
        return self

    @property
    def breaks(self) -> list[float]:
        """Where each colour starts: the line below 0, then each ramp's steps."""
        return [step / self.steps for step in range(len(self.ramps) * self.steps)]

    @property
    def colours(self) -> list[Colour]:
        grounds = range(len(self.ramps))
        return [self.line_colour, *(colour for k in grounds for colour in self.shades(k))]

    def shades(self, ground: int) -> list[Colour]:
        """The colours of a ground (0 the best), from its lowest part to its highest."""
        last = self.steps - 1
        return [between(self.ramps[ground], k / last) for k in range(self.steps)]


class GroundTested(Section):
    """How ``subphora comparison check`` tests the order of the grounds against what old
    boreholes near each other gave, and its result."""

    # Pairs of boreholes at most this far apart are compared.
    within_m: PositiveFloat
    interval: float = Field(gt=0, lt=1)
    resamples: PositiveInt
    boreholes: PositiveInt
    pairs: PositiveInt
    # The share of pairs where the better ground gave more water, and its interval.
    right: float = Field(ge=0, le=1)
    low: float = Field(ge=0, le=1)
    high: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if not self.low <= self.right <= self.high:
            raise ValueError("comparison.ground.tested: low, right, high")
        return self


class GroundSettings(Section):
    min_class_gap: float = Field(gt=0, le=1)
    min_unit_share: float = Field(ge=0, lt=1)
    # By the flow they gave, and by which of the two found water.
    tested: GroundTested
    found: GroundTested


class Agreement(Section):
    relief_m: PositiveFloat
    share: float = Field(ge=0, le=1)


class WaterSettings(Section):
    metres_per_metre: PositiveFloat
    min_relief_m: PositiveFloat
    agreement: list[Agreement] = Field(min_length=1)
    pair_distance_m: tuple[PositiveFloat, PositiveFloat]
    smooth_half_m: float = Field(ge=0)

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        reliefs = [a.relief_m for a in self.agreement]
        if any(later <= earlier for earlier, later in pairwise(reliefs)):
            raise ValueError("comparison.water.agreement: relief_m must rise")
        if reliefs[0] != self.min_relief_m:
            raise ValueError("comparison.water.agreement starts at min_relief_m")
        if self.pair_distance_m[0] >= self.pair_distance_m[1]:
            raise ValueError("comparison.water.pair_distance_m: near, far")
        return self

    def share_at(self, relief_m: float) -> float:
        """The measured share for a difference of height of at least ``min_relief_m``."""
        return next(a.share for a in reversed(self.agreement) if relief_m >= a.relief_m)


class ComparisonSettings(Section):
    ground: GroundSettings
    water: WaterSettings
    max_zones: int = Field(ge=2)
    layer: ZoneLayer

    @model_validator(mode="after")
    def _layer(self) -> Self:
        if self.max_zones > len(self.layer.ramps):
            raise ValueError("comparison.max_zones: more zones than ramps")
        return self
