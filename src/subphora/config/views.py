# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Schema of ``config/defaults/views.yaml``: the views of an area on one scale for every area,
and the places where water is known (decision 0070)."""

from itertools import pairwise
from typing import Literal, Protocol, Self

from pydantic import Field, PositiveFloat, PositiveInt, model_validator

from subphora.config.base import Section
from subphora.config.comparison import Colour, between
from subphora.domain.potential import Variable

_ID = r"^[a-z0-9]+(-[a-z0-9]+)*$"


class DrawnLayer(Protocol):
    """What drawing a layer and its legend needs, whichever section it comes from: a value
    below the first break takes the first colour, and so on."""

    @property
    def id(self) -> str: ...
    @property
    def variable(self) -> Variable: ...
    @property
    def visible(self) -> bool: ...
    @property
    def opacity(self) -> float: ...
    @property
    def unit(self) -> str: ...
    @property
    def breaks(self) -> list[float]: ...
    @property
    def colours(self) -> list[str]: ...


class Stop(Section):
    at: float = Field(ge=0)
    colour: Colour


class ScaleLayer(Section):
    """A layer coloured by a gradient between fixed values, the same for every area."""

    id: str = Field(pattern=_ID)
    variable: Literal[Variable.WATER_DEPTH_M, Variable.WATER_CHANCE]
    visible: bool
    opacity: float = Field(ge=0, le=1)
    unit: Literal["depth", "chance"]
    # The even steps drawn between two stops.
    steps: PositiveInt
    stops: list[Stop] = Field(min_length=2)

    @model_validator(mode="after")
    def _scale(self) -> Self:
        if any(later.at <= earlier.at for earlier, later in pairwise(self.stops)):
            raise ValueError(f"views: the stops of {self.id} must rise")
        # A palette image holds 256 colours, one of them for "no value".
        if len(self.colours) > 255:
            raise ValueError(f"views: the steps of {self.id} do not fit a palette image")
        return self

    @property
    def breaks(self) -> list[float]:
        """Where each colour but the first starts; the last colour is the last stop's."""
        inner = [
            low.at + (high.at - low.at) * step / self.steps
            for low, high in pairwise(self.stops)
            for step in range(self.steps)
        ]
        return [*inner[1:], self.stops[-1].at]

    @property
    def colours(self) -> list[Colour]:
        stops = [stop.colour for stop in self.stops]
        last = self.steps * (len(stops) - 1)
        return [between(stops, step / last) for step in range(last + 1)]


class DepthView(Section):
    layer: ScaleLayer
    percentiles: tuple[float, float]

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        low, high = self.percentiles
        if not 0 <= low < high <= 100:
            raise ValueError("views.depth.percentiles: low, high")
        return self


class MeasuredShare(Section):
    """The share of the boreholes of a kind of ground that found water, and its interval."""

    share: float = Field(ge=0, le=1)
    low: float = Field(ge=0, le=1)
    high: float = Field(ge=0, le=1)
    boreholes: PositiveInt

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if not self.low <= self.share <= self.high:
            raise ValueError("views.chance.shares: low, share, high")
        return self


class ChanceShares(Section):
    easy: MeasuredShare
    other: MeasuredShare
    outside: MeasuredShare


class ChanceView(Section):
    layer: ScaleLayer
    easy_class: float = Field(gt=0, le=1)
    shares: ChanceShares


class PositionError(Section):
    piezometer: PositiveFloat
    old_well: PositiveFloat
    borehole: PositiveFloat
    registered: PositiveFloat


class KnownWaterSettings(Section):
    within_m: PositiveFloat
    position_m: PositionError


class ViewsSettings(Section):
    depth: DepthView
    chance: ChanceView
    known: KnownWaterSettings

    @model_validator(mode="after")
    def _layers(self) -> Self:
        for view, variable, unit in (
            (self.depth, Variable.WATER_DEPTH_M, "depth"),
            (self.chance, Variable.WATER_CHANCE, "chance"),
        ):
            if (view.layer.variable, view.layer.unit) != (variable, unit):
                raise ValueError(f"views.{unit}.layer draws {variable.value} in {unit}")
        if self.depth.layer.id == self.chance.layer.id:
            raise ValueError("views: two layers have one id")
        return self

    @property
    def layers(self) -> tuple[ScaleLayer, ScaleLayer]:
        return self.depth.layer, self.chance.layer
