# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The owner's farms: named groups of cadastral parcels (decision 0050).

A farm (a "finca" or "cortijo") has an id (a UUID made where it was first saved), the
owner's name for it and the 14-character references of its parcels. It is private data:
it lives only in ``data/`` (hard rule 6).

A grouping proposes farms from a list of references: the parcels that lie within the
configured gap of each other, a chain counting, form one group. It is built from the
parcels' outlines only. Who owns a parcel is protected cadastral data that no public
service returns, so a grouping never says the parcels of a group share an owner: its
``owner`` is always "not evaluated".
"""

from enum import StrEnum
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from subphora.domain import DomainModel
from subphora.domain.parcels import LookupFailure
from subphora.domain.wells import canonical_uuid

# A parcel reference: 14 capital letters or digits (validated in full by the country).
_REFERENCE = r"^[0-9A-Z]{14}$"


class Farm(DomainModel):
    id: str
    name: str = Field(min_length=1)
    references: tuple[str, ...] = Field(min_length=1)

    @field_validator("id")
    @classmethod
    def _uuid(cls, value: str) -> str:
        return canonical_uuid(value)

    @field_validator("name")
    @classmethod
    def _trimmed(cls, value: str) -> str:
        if value != value.strip():
            raise ValueError("a name has no spaces around it")
        return value

    @field_validator("references")
    @classmethod
    def _references(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        for reference in value:
            if len(reference) != 14 or not reference.isalnum() or reference != reference.upper():
                raise ValueError("a reference is the 14-character parcel part, in capitals")
        if len(set(value)) != len(value):
            raise ValueError("a parcel is listed once")
        return value


class Farms(DomainModel):
    farms: tuple[Farm, ...]


class FarmSaved(DomainModel):
    farm: Farm
    created: bool


class FarmGroup(DomainModel):
    """Parcels that lie next to each other, within the grouping's gap."""

    references: tuple[str, ...] = Field(min_length=1)
    # The sum of the parcels' cadastral areas, in square metres.
    area_m2: float = Field(gt=0)
    # Every municipality the parcels are in, sorted.
    municipalities: tuple[str, ...] = Field(min_length=1)


class UnresolvedReference(DomainModel):
    """A reference of the list that could not be placed, and why."""

    reference: str
    failure: LookupFailure
    detail: str


class Grouping(DomainModel):
    groups: tuple[FarmGroup, ...]
    unresolved: tuple[UnresolvedReference, ...]
    # The largest distance between two parcels of a group, in metres.
    gap_m: float = Field(ge=0)
    # What the groups rest on: where the parcels are, never who owns them.
    basis: Literal["adjacency"] = "adjacency"
    owner: Literal["not_evaluated"] = "not_evaluated"

    @model_validator(mode="after")
    def _each_once(self) -> Self:
        listed = [r for g in self.groups for r in g.references]
        listed += [u.reference for u in self.unresolved]
        if len(set(listed)) != len(listed):
            raise ValueError("a reference is in one group or unresolved, once")
        return self


class GroupingRequest(DomainModel):
    references: tuple[str, ...] = Field(min_length=1)


class FarmsFailure(StrEnum):
    """Why a farm request fails. Each maps to its own HTTP status."""

    INVALID_FARM = "invalid_farm"
    UNKNOWN_FARM = "unknown_farm"
    TOO_MANY_PARCELS = "too_many_parcels"
    PARCEL_FAILED = "parcel_failed"
    STORE_UNAVAILABLE = "store_unavailable"


class FarmsError(Exception):
    def __init__(
        self,
        failure: FarmsFailure,
        detail: str,
        reference: str | None = None,
        lookup: LookupFailure | None = None,
    ) -> None:
        super().__init__(detail)
        self.failure = failure
        self.detail = detail
        # The parcel that failed, and why its lookup failed (PARCEL_FAILED).
        self.reference = reference
        self.lookup = lookup
