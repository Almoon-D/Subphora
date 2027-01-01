# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The most probable composition of the ground (decision 0061): an estimate, labelled so.

Each row of each column gives its first and second group of materials with their shares of
the evidence, how many boreholes' logs reach that row, and ``right``: how often such an
estimate was right on boreholes left out of the sum. A share is an index, never a
probability; ``right`` is a measured frequency.
"""

from collections.abc import Sequence
from typing import Literal, Self

from pydantic import Field, model_validator

from subphora.domain import DomainModel

_UNIT = Field(ge=0, le=1)


class LogStretch(DomainModel):
    """A stretch a borehole crossed, as the inventory describes it."""

    top_m: float = Field(ge=0)
    bottom_m: float = Field(gt=0)
    text: str
    age: str | None
    # The groups its text names (``CompositionGroup.index``), in its order.
    groups: tuple[int, ...]

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.bottom_m <= self.top_m:
            raise ValueError("a stretch ends below its top")
        return self


class CompositionGroup(DomainModel):
    index: int = Field(ge=0)
    id: str = Field(min_length=1)
    # Whether such ground usually stores and yields water.
    water: Literal["usual", "variable", "rare"]


class CompositionColumn(DomainModel):
    """The rows below the ground, top first."""

    first: tuple[int, ...] = Field(min_length=1)
    first_share: tuple[float, ...]
    second: tuple[int, ...]
    second_share: tuple[float, ...]
    logs: tuple[int, ...]
    right: tuple[float, ...]
    # Plan distance to the nearest borehole with a log; None when there is none.
    nearest_log_m: float | None = Field(ge=0)

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        rows = len(self.first)
        others = (self.first_share, self.second, self.second_share, self.logs, self.right)
        if any(len(o) != rows for o in others):
            raise ValueError("every row has its groups, shares, logs and measured frequency")
        if any(not 0 <= v <= 1 for o in (self.first_share, self.second_share) for v in o):
            raise ValueError("a share lies between 0 and 1")
        if any(not 0 <= v <= 1 for v in self.right):
            raise ValueError("a measured frequency lies between 0 and 1")
        if any(b > a for a, b in zip(self.first_share, self.second_share, strict=True)):
            raise ValueError("the first group has the largest share")
        if any(self.logs) and self.nearest_log_m is None:
            raise ValueError("a row with logs has the nearest one's distance")
        return self


class CompositionCheck(DomainModel):
    """The check behind ``right``: Spain's boreholes, each estimated without its own log."""

    wells: int = Field(gt=0)
    rows: int = Field(gt=0)
    right: float = _UNIT
    map_right: float = _UNIT
    surface_right: float = _UNIT
    commonest_right: float = _UNIT


class Composition(DomainModel):
    label: Literal["estimate"] = "estimate"
    groups: tuple[CompositionGroup, ...] = Field(min_length=2)
    # Below this ``right`` the first group is more a guess than an answer: said unclear.
    min_right: float = _UNIT
    # From this ``right`` up it is drawn as sure; between the two, as in between.
    sure_right: float = _UNIT
    # Boreholes with a log used, and boreholes near whose log was asked for.
    logs_used: int = Field(ge=0)
    logs_asked: int = Field(ge=0)
    check: CompositionCheck
    # None where the column has no ground elevation.
    columns: tuple[CompositionColumn | None, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if [g.index for g in self.groups] != list(range(len(self.groups))):
            raise ValueError("groups are numbered from 0")
        if self.min_right > self.sure_right:
            raise ValueError("what is sure is clear too")
        if self.logs_used > self.logs_asked:
            raise ValueError("no more logs are used than were asked for")
        count = len(self.groups)
        for column in self.columns:
            if column and any(not 0 <= g < count for g in (*column.first, *column.second)):
                raise ValueError("a row's groups are among the composition's")
            if column and self.logs_used == 0 and any(column.logs):
                raise ValueError("no row has logs when none was used")
        return self

    def fits(self, grounded: Sequence[bool], rows: int) -> None:
        """Raises ValueError unless there is a column of ``rows`` rows for each grounded
        column of the section or block, and none for the others."""
        if [c is not None for c in self.columns] != list(grounded):
            raise ValueError("a composition column for each column with ground")
        if any(c is not None and len(c.first) != rows for c in self.columns):
            raise ValueError("a composition row for each row")


__all__ = [
    "Composition",
    "CompositionCheck",
    "CompositionColumn",
    "CompositionGroup",
    "LogStretch",
]
