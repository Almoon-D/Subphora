# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The owner's farms: named groups of cadastral parcels (decision 0050).

1. A farm is saved with references checked in form only (``countries.es``): naming a
   parcel never calls out. Its area is asked for when the owner opens it: every parcel is
   looked up (cached, ``ParcelService``) and their outlines together make one area of
   interest, which the detailed map, the legal filter and the report take as they take a
   parcel. One parcel that cannot be read fails the area and names that parcel.
2. A grouping proposes farms from a list of references: each is looked up, and the
   parcels within ``adjacency_gap_m`` of each other form a group. It rests on the outlines
   only: who owns a parcel is protected data no public service returns (hard rule 6).

References and names are never logged: they are the owner's.
"""

from pathlib import Path

from subphora.config import Settings
from subphora.countries.es import parse_reference
from subphora.domain.aoi import AoiOrigin, AreaOfInterest
from subphora.domain.farms import (
    Farm,
    FarmGroup,
    Farms,
    FarmSaved,
    FarmsError,
    FarmsFailure,
    Grouping,
    UnresolvedReference,
)
from subphora.domain.parcels import CadastralParcel, MultiPolygon, ParcelLookupError
from subphora.domain.provenance import Provenance
from subphora.geo import bbox_of
from subphora.geo.adjacency import groups_within
from subphora.services.parcels import ParcelService
from subphora.store.farms import FarmsStore


class FarmService:
    def __init__(self, settings: Settings, root: Path, parcels: ParcelService) -> None:
        self._farms = settings.farms
        store = self._farms.store
        self._store = FarmsStore(store.database_path(root), store.busy_timeout_s)
        self._parcels = parcels

    async def farms(self) -> Farms:
        return Farms(farms=tuple(await self._store.farms()))

    async def save(self, farm: Farm) -> FarmSaved:
        if len(farm.name) > self._farms.name_max_chars:
            raise FarmsError(
                FarmsFailure.INVALID_FARM,
                f"a name has at most {self._farms.name_max_chars} characters",
            )
        self._check_count(len(farm.references))
        for reference in farm.references:
            try:
                parse_reference(reference)
            except ParcelLookupError as exc:
                raise FarmsError(
                    FarmsFailure.INVALID_FARM, exc.detail, reference, exc.failure
                ) from exc
        created = await self._store.put(farm)
        return FarmSaved(farm=farm, created=created)

    async def delete(self, farm_id: str) -> None:
        if not await self._store.delete(farm_id):
            raise FarmsError(FarmsFailure.UNKNOWN_FARM, "no such farm")

    async def area(self, farm_id: str) -> AreaOfInterest:
        """The farm's parcels as one area of interest; raises FarmsError."""
        farm = await self._store.farm(farm_id)
        if farm is None:
            raise FarmsError(FarmsFailure.UNKNOWN_FARM, "no such farm")
        parcels: list[CadastralParcel] = []
        for reference in farm.references:
            try:
                parcels.append(await self._parcels.lookup(reference))
            except ParcelLookupError as exc:
                raise FarmsError(
                    FarmsFailure.PARCEL_FAILED, exc.detail, reference, exc.failure
                ) from exc
        return _area(farm, parcels)

    async def group(self, raw_references: tuple[str, ...]) -> Grouping:
        """The list's parcels grouped by what lies next to what; raises FarmsError when
        the list is too long."""
        references: list[str] = []
        unresolved: dict[str, UnresolvedReference] = {}
        for raw in raw_references:
            try:
                reference = parse_reference(raw).parcel
            except ParcelLookupError as exc:
                text = raw.strip().upper()
                unresolved.setdefault(
                    text,
                    UnresolvedReference(reference=text, failure=exc.failure, detail=exc.detail),
                )
                continue
            if reference not in references:
                references.append(reference)
        self._check_count(len(references))
        parcels: list[CadastralParcel] = []
        for reference in references:
            try:
                parcels.append(await self._parcels.lookup(reference))
            except ParcelLookupError as exc:
                unresolved[reference] = UnresolvedReference(
                    reference=reference, failure=exc.failure, detail=exc.detail
                )
        gap = self._farms.adjacency_gap_m
        groups: list[FarmGroup] = []
        if parcels:
            crs = parcels[0].reference_point_local.crs
            outlines = [parcel.geometry.coordinates for parcel in parcels]
            for indices in groups_within(outlines, gap, crs):
                members = [parcels[i] for i in indices]
                groups.append(
                    FarmGroup(
                        references=tuple(p.reference for p in members),
                        area_m2=sum(p.area_m2 for p in members),
                        municipalities=tuple(sorted({p.municipality for p in members})),
                    )
                )
        return Grouping(groups=tuple(groups), unresolved=tuple(unresolved.values()), gap_m=gap)

    def _check_count(self, count: int) -> None:
        if count > self._farms.max_references:
            raise FarmsError(
                FarmsFailure.TOO_MANY_PARCELS,
                f"at most {self._farms.max_references} parcels at a time",
            )


def _area(farm: Farm, parcels: list[CadastralParcel]) -> AreaOfInterest:
    """One area of every parcel: placed by the largest, measured as their sum."""
    largest = max(parcels, key=lambda p: p.area_m2)
    polygons = tuple(polygon for p in parcels for polygon in p.geometry.coordinates)
    municipalities = {p.municipality for p in parcels}
    # One provenance per service: the oldest answer, so the date shown is never too recent.
    oldest: dict[str, Provenance] = {}
    for source in (s for p in parcels for s in p.sources):
        kept = oldest.get(source.service_id)
        if kept is None or source.retrieved_at < kept.retrieved_at:
            oldest[source.service_id] = source
    return AreaOfInterest(
        origin=AoiOrigin.FARM,
        label=farm.name,
        geometry=MultiPolygon(coordinates=polygons),
        bbox=bbox_of(polygons),
        centre=largest.reference_point,
        centre_local=largest.reference_point_local,
        area_m2=sum(p.area_m2 for p in parcels),
        municipality=largest.municipality if len(municipalities) == 1 else None,
        province=largest.province,
        province_code=largest.province_code,
        region_code=largest.region_code,
        land_checked=True,
        sources=tuple(oldest.values()),
        references=farm.references,
    )
