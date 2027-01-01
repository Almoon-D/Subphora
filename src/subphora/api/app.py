# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The HTTP API: ``create_app(settings)``, served by ``subphora serve``.

Every route below needs a signed-in session (``api/auth.py``: the login, the logout,
who is signed in, and the health check, the only routes open without one).

- ``GET /api/search?q=``: every reading of what was typed (a cadastral or SIGPAC
  reference, coordinates, CartoCiudad's places for a name), each with the path that
  resolves it, or an error whose ``code`` says why there is none.
- ``GET /api/aoi/cadastral/{reference}``, ``/api/aoi/sigpac/{code}``,
  ``/api/aoi/place?type=&id=``, ``/api/aoi/point?crs=&x=&y=&origin=`` and
  ``POST /api/aoi/polygon`` (a GeoJSON Polygon drawn on the map): the area of interest.
- ``GET /api/map``: the base maps, the cadastral overlay and the official layers the front
  end draws, built from the catalogues so that no host or attribution is written in it.
- ``GET /api/layers/{id}/tiles/{z}/{x}/{y}``: a PNG tile of an official layer, national or
  regional, the browser cannot draw from its service (no CORS or no EPSG:3857).
- ``GET /api/layers/{id}/info?lon=&lat=&zoom=``: the allowed fields of a map theme's
  features under a tapped point, from the regional layer whose area holds it or the
  national one, saying which answered.
- ``GET /api/areas/{id}``: the official boundary a regional layer is drawn inside.
- ``GET /api/national``: the national water-potential map's layers, legends and regions.
- ``GET /api/national/tiles/{layer}/{z}/{x}/{y}``: a PNG tile of a national layer.
- ``GET /api/national/explain?lon=&lat=``: the index at a point with its confidence, the
  contribution and source of every input, and the inputs missing there.
- ``POST /api/parcel`` (an area of interest): the job of its detailed map, started unless
  it is running or done; ``GET /api/parcel/{id}``: the job, with the analysis (summary
  and ranked candidates) and its layers once done.
- ``GET /api/parcel/{id}/explain?lon=&lat=``: the detailed map's estimate at a point.
- ``GET /api/parcel/{id}/layers/{layer}``: a layer of the detailed map as one PNG.
- ``GET /api/parcel/{id}/soil?lon=&lat=``: the soil profile to 2 m at a point of the area,
  with its available water and the geological map's unit under it (context, decision
  0047); ``GET /api/parcel/{id}/elevation/{z}/{x}/{y}.png``: the 3D view's Terrarium
  elevation tiles of the area's window.
- ``GET /api/parcel/{id}/block``: the interpretive block of ground under the area (decision
  0051): its cross-sections on west-to-east lines, column by column, with each row's unit
  and confidence or "unknown", the water table and its trend, and the soil at the centre.
- ``GET /api/parcel/{id}/past-water``: the places of IGN's Nomenclátor named for water
  around the area, with their source (context, decision 0048).
- ``GET /api/parcel/{id}/report.pdf``: the area's PDF report; ``GET
  /api/parcel/{id}/pack.zip?media=``: the export pack (the PDF, a GeoPackage, COGs and CSV
  tables; photos and voice memos only with ``media=true``, the owner's wells there only
  with ``wells=true``). Both are downloads, sent
  nowhere else.
- ``GET /api/legal?lon=&lat=&region=``: the legal status at a point of a region (ISO
  3166-2): its water authority, groundwater body and status, the rules that apply there
  with their sources and dates, the verdict and the disclaimer; an area's legal panel.
- ``POST /api/section`` (a line's two ends): the interpretive geological cross-section
  under it, with the confidence of every cell and "unknown" below the evidence.
- ``GET /api/wells``: the owner's well registry, with a stamp that changes with the wells
  that update the map; ``PUT /api/wells/{id}`` (a well) stores or replaces one, ``DELETE
  /api/wells/{id}`` removes it with its readings, ``POST /api/wells/{id}/readings`` adds a
  water level once (a retried one changes nothing), ``POST /api/wells/readings`` takes a
  batch from the device's outbox (each reading created, a duplicate, a conflict or of an
  unknown well, on its own), ``POST /api/wells/import`` reads a CSV
  file of existing records, and ``GET /api/wells/validation`` grades the national index
  against the owner's wells, apart from the public wells. The registry is private: it is
  never logged, and an export holds it only when asked (``wells=true``).
- ``GET /api/farms``: the owner's farms (named groups of cadastral parcels, decision 0050);
  ``PUT /api/farms/{id}`` (a farm) stores or replaces one, ``DELETE /api/farms/{id}``
  removes it, ``GET /api/farms/{id}/area`` gives its parcels as one area of interest, and
  ``POST /api/farms/group`` (a list of references) proposes farms from the parcels that lie
  next to each other, never from who owns them. Farms are private and never logged.
- ``POST /api/field/observations`` (a batch of field records): each stored once, its
  outcome (created, duplicate or conflict) in the answer; a retried batch changes nothing.
- ``PUT /api/field/observations/{id}/media``: a photo's or voice memo's file, once its
  record is stored and only if it is the file the record declared.
"""

import asyncio
import logging
import os
import tempfile
from collections.abc import AsyncIterator
from concurrent.futures import Executor, ProcessPoolExecutor
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

import fastapi
from fastapi import FastAPI, Query, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from pydantic import Field, ValidationError
from starlette.background import BackgroundTask

from subphora import __version__
from subphora.api.auth import AuthGate, add_auth_routes
from subphora.api.map import MapConfig, map_config
from subphora.api.national import NationalMap, national_map
from subphora.api.parcel import ParcelAnswer, parcel_answer
from subphora.config import REPO_ROOT, Settings
from subphora.domain import DomainModel
from subphora.domain.aoi import AoiOrigin, AreaOfInterest, SearchAnswer, SearchError, SearchFailure
from subphora.domain.areas import AreaBoundary
from subphora.domain.block import BlockError, BlockFailure, SubsurfaceBlock
from subphora.domain.farms import (
    Farm,
    Farms,
    FarmSaved,
    FarmsError,
    FarmsFailure,
    Grouping,
    GroupingRequest,
)
from subphora.domain.field import (
    FieldError,
    FieldFailure,
    MediaAnswer,
    Observation,
    Outcome,
    SyncAnswer,
)
from subphora.domain.layers import LayerError, LayerFailure, LayerFeatureInfo
from subphora.domain.legal import LegalStatus
from subphora.domain.parcel_map import JobState, ParcelError, ParcelExplanation, ParcelFailure
from subphora.domain.parcels import LookupFailure, Position
from subphora.domain.past_water import PastWater
from subphora.domain.potential import CellExplanation, NationalError, NationalFailure
from subphora.domain.rainfall import RainfallMap
from subphora.domain.section import CrossSection, SectionError, SectionFailure
from subphora.domain.soil import SoilProfile
from subphora.domain.wells import (
    Change,
    ImportReport,
    OwnerValidation,
    ReadingBatch,
    ReadingBatchAnswer,
    Registry,
    Well,
    WellReading,
    WellSaved,
    WellsError,
    WellsFailure,
)
from subphora.geo import MAX_TILE_ZOOM
from subphora.report import CatalogueError, ReportService
from subphora.services.aoi import AoiService
from subphora.services.areas import AreaService
from subphora.services.auth import AuthService
from subphora.services.export import ExportService
from subphora.services.farms import FarmService
from subphora.services.field import FieldService
from subphora.services.layers import LayerService
from subphora.services.legal import LegalService
from subphora.services.national_map import NationalMapService
from subphora.services.parcel import ParcelMapService
from subphora.services.parcels import ParcelService
from subphora.services.rainfall import rainfall_map, rainfall_path, read_rainfall
from subphora.services.section import SectionService
from subphora.services.vegetation import BandReader
from subphora.services.wells import WellsService
from subphora.sources import CatalogueClient
from subphora.sources.client import Transport
from subphora.sources.sentinel import read_band
from subphora.store import FileCache

_log = logging.getLogger(__name__)

# Each failure has its own status, so the front end and logs tell them apart.
_STATUS = {
    SearchFailure.EMPTY: 400,
    SearchFailure.MALFORMED_REFERENCE: 400,
    SearchFailure.MALFORMED_SIGPAC: 400,
    SearchFailure.MALFORMED_COORDINATES: 400,
    SearchFailure.INVALID_POLYGON: 400,
    SearchFailure.NOT_FOUND: 404,
    SearchFailure.NO_MATCH: 404,
    SearchFailure.WRONG_UTM_ZONE: 422,
    SearchFailure.OUTSIDE_COUNTRY: 422,
    SearchFailure.TERRITORY_NOT_SUPPORTED: 422,
    SearchFailure.UPSTREAM_ERROR: 502,
    SearchFailure.UPSTREAM_TIMEOUT: 504,
}
_UPSTREAM_FAILURES = (SearchFailure.UPSTREAM_ERROR, SearchFailure.UPSTREAM_TIMEOUT)
_LAYER_STATUS = {
    LayerFailure.UNKNOWN_LAYER: 404,
    LayerFailure.UNKNOWN_AREA: 404,
    LayerFailure.NOT_PROXIED: 404,
    LayerFailure.NO_FEATURE_INFO: 404,
    LayerFailure.INVALID_TILE: 400,
    LayerFailure.OUTSIDE_ZOOM_RANGE: 422,
    LayerFailure.UPSTREAM_ERROR: 502,
    LayerFailure.UPSTREAM_TIMEOUT: 504,
}
_UPSTREAM_LAYER_FAILURES = (LayerFailure.UPSTREAM_ERROR, LayerFailure.UPSTREAM_TIMEOUT)
_NATIONAL_STATUS = {
    NationalFailure.NOT_BUILT: 404,
    NationalFailure.OUTSIDE_BUILT_AREA: 404,
    NationalFailure.UNKNOWN_LAYER: 404,
    NationalFailure.INVALID_TILE: 400,
    NationalFailure.UNREADABLE: 500,
}
_PARCEL_STATUS = {
    ParcelFailure.INVALID_AREA: 400,
    ParcelFailure.TOO_LARGE: 422,
    ParcelFailure.OUTSIDE_COVERAGE: 422,
    ParcelFailure.UNKNOWN_JOB: 404,
    ParcelFailure.NOT_READY: 409,
    ParcelFailure.OUTSIDE_GRID: 404,
    ParcelFailure.UNKNOWN_LAYER: 404,
    ParcelFailure.UNREADABLE: 500,
    ParcelFailure.CONTEXT_UNAVAILABLE: 503,
}
_SECTION_STATUS = {
    SectionFailure.INVALID_LINE: 400,
    SectionFailure.TOO_SHORT: 422,
    SectionFailure.TOO_LONG: 422,
    SectionFailure.OUTSIDE_TERRITORY: 422,
    SectionFailure.OUTSIDE_COVERAGE: 422,
    SectionFailure.UPSTREAM_ERROR: 502,
    SectionFailure.UPSTREAM_TIMEOUT: 504,
}
_BLOCK_STATUS = {
    BlockFailure.TOO_LARGE: 422,
    BlockFailure.OUTSIDE_COVERAGE: 422,
    BlockFailure.UPSTREAM_ERROR: 502,
    BlockFailure.UPSTREAM_TIMEOUT: 504,
}
_FIELD_STATUS = {
    FieldFailure.INVALID_OBSERVATION: 400,
    FieldFailure.TOO_MANY: 413,
    FieldFailure.NOTE_TOO_LONG: 422,
    FieldFailure.UNKNOWN_OBSERVATION: 404,
    FieldFailure.NO_MEDIA: 422,
    FieldFailure.MEDIA_TYPE: 415,
    FieldFailure.MEDIA_TOO_LARGE: 413,
    FieldFailure.MEDIA_MISMATCH: 400,
    FieldFailure.STORE_UNAVAILABLE: 503,
}
_WELLS_STATUS = {
    WellsFailure.INVALID_WELL: 400,
    WellsFailure.INVALID_CSV: 422,
    WellsFailure.TOO_LARGE: 413,
    WellsFailure.UNKNOWN_WELL: 404,
    WellsFailure.CONFLICT: 409,
    WellsFailure.STORE_UNAVAILABLE: 503,
}
_FARMS_STATUS = {
    FarmsFailure.INVALID_FARM: 400,
    FarmsFailure.UNKNOWN_FARM: 404,
    FarmsFailure.TOO_MANY_PARCELS: 413,
    FarmsFailure.STORE_UNAVAILABLE: 503,
}
# A farm's parcel that cannot be read: its lookup's own status.
_FARM_PARCEL_STATUS = {
    LookupFailure.MALFORMED: 400,
    LookupFailure.NOT_FOUND: 404,
    LookupFailure.NOT_SUPPORTED: 422,
    LookupFailure.UPSTREAM_ERROR: 502,
    LookupFailure.UPSTREAM_TIMEOUT: 504,
}
_AREA_ID = fastapi.Path(pattern=r"^[0-9a-f]{16}$")
_UUID = fastapi.Path(pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
_OBSERVATION_ID = fastapi.Path(
    pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
)
_PNG = "image/png"
_ZOOM = Query(ge=0, le=MAX_TILE_ZOOM)
_TILE_INDEX = fastapi.Path(ge=0)


class DrawnPolygon(DomainModel):
    """The body of ``POST /api/aoi/polygon``: a GeoJSON Polygon of one ring, no holes."""

    type: Literal["Polygon"]
    coordinates: tuple[tuple[Position, ...]] = Field(min_length=1, max_length=1)


class FieldBatch(DomainModel):
    """The body of ``POST /api/field/observations``: the outbox's next records."""

    observations: tuple[Observation, ...] = Field(min_length=1)


class DrawnLine(DomainModel):
    """The body of ``POST /api/section``: a straight line's two ends, in degrees."""

    start: Position
    end: Position


def create_app(
    settings: Settings,
    root: Path = REPO_ROOT,
    transport: Transport | None = None,
    executor: Executor | None = None,
    band_reader: BandReader = read_band,
) -> FastAPI:
    """The application; ``transport`` replaces the network, ``executor`` the worker
    processes of the detailed maps and ``band_reader`` GDAL's reader of Sentinel-2 bands
    in tests."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with AsyncExitStack() as stack:
            # One client for the life of the server: its per-host limits hold across requests.
            client = await stack.enter_async_context(
                CatalogueClient(settings.sources, __version__, transport)
            )
            workers = executor or stack.enter_context(
                ProcessPoolExecutor(max_workers=settings.parcel.jobs.workers)
            )
            app.state.auth = AuthService(settings, root)
            cache = FileCache(settings.store.cache_path(root))
            parcels = ParcelService(client, settings.sources, cache)
            app.state.aoi = AoiService(client, settings, cache, parcels)
            app.state.areas = AreaService(client, settings, cache)
            app.state.layers = LayerService(client, settings, cache, app.state.areas)
            app.state.national = NationalMapService(settings, root)
            app.state.legal = LegalService(app.state.layers, settings)
            app.state.parcel = ParcelMapService(
                client, settings, cache, root, workers, app.state.legal, band_reader=band_reader
            )
            app.state.section = SectionService(client, settings, cache, root)
            app.state.field = FieldService(settings, root)
            app.state.wells = WellsService(settings, root)
            app.state.farms = FarmService(settings, root, parcels)
            app.state.report = ReportService(
                settings,
                ExportService(settings, app.state.parcel, app.state.field, app.state.wells),
            )
            stack.callback(app.state.national.close)
            stack.push_async_callback(app.state.parcel.close)
            yield

    app = FastAPI(title="Subphora", version=__version__, lifespan=lifespan)
    app.add_middleware(AuthGate, settings=settings)
    add_auth_routes(app, settings)
    map_body = map_config(settings)

    @app.exception_handler(SearchError)
    async def search_failed(_request: Request, exc: SearchError) -> JSONResponse:
        if exc.failure in _UPSTREAM_FAILURES:
            # The detail names the service and the failure, never the query.
            _log.warning("search failed upstream: %s", exc.detail)
        # `code` and `source` are for the front end, which shows its own message; `detail`
        # is for people reading the answer.
        return JSONResponse(
            status_code=_STATUS[exc.failure],
            content={"code": exc.failure.value, "detail": exc.detail, "source": exc.source},
        )

    @app.exception_handler(LayerError)
    async def layer_failed(_request: Request, exc: LayerError) -> JSONResponse:
        if exc.failure in _UPSTREAM_LAYER_FAILURES:
            _log.warning("layer request failed upstream: %s", exc.detail)
        return JSONResponse(
            status_code=_LAYER_STATUS[exc.failure],
            content={"code": exc.failure.value, "detail": exc.detail},
        )

    @app.exception_handler(NationalError)
    async def national_failed(_request: Request, exc: NationalError) -> JSONResponse:
        if exc.failure is NationalFailure.UNREADABLE:
            _log.error("the national map cannot be read: %s", exc.detail)
        return JSONResponse(
            status_code=_NATIONAL_STATUS[exc.failure],
            content={"code": exc.failure.value, "detail": exc.detail},
        )

    @app.exception_handler(CatalogueError)
    async def catalogue_failed(_request: Request, exc: CatalogueError) -> JSONResponse:
        _log.error("the report's catalogue cannot be used: %s", exc)
        return JSONResponse(
            status_code=500, content={"code": "catalogue_unreadable", "detail": str(exc)}
        )

    @app.exception_handler(ParcelError)
    async def parcel_failed(_request: Request, exc: ParcelError) -> JSONResponse:
        if exc.failure is ParcelFailure.UNREADABLE:
            _log.error("a detailed map cannot be read: %s", exc.detail)
        return JSONResponse(
            status_code=_PARCEL_STATUS[exc.failure],
            content={"code": exc.failure.value, "detail": exc.detail},
        )

    def aoi(request: Request) -> AoiService:
        service: AoiService = request.app.state.aoi
        return service

    @app.get("/api/search")
    async def search(q: str, request: Request) -> SearchAnswer:
        return await aoi(request).search(q)

    @app.get("/api/aoi/cadastral/{reference}")
    async def cadastral(reference: str, request: Request) -> AreaOfInterest:
        return await aoi(request).cadastral(reference)

    @app.get("/api/aoi/sigpac/{code}")
    async def sigpac(code: str, request: Request) -> AreaOfInterest:
        return await aoi(request).sigpac(code)

    @app.get("/api/aoi/parcel")
    async def parcel_at(lon: float, lat: float, request: Request) -> AreaOfInterest:
        return await aoi(request).parcel_at(lon, lat)

    @app.get("/api/aoi/place")
    async def place(
        place_type: Annotated[str, Query(alias="type", min_length=1)],
        place_id: Annotated[str, Query(alias="id", min_length=1)],
        request: Request,
    ) -> AreaOfInterest:
        return await aoi(request).place(place_type, place_id)

    @app.get("/api/aoi/point")
    async def point(
        crs: str, x: float, y: float, origin: AoiOrigin, request: Request
    ) -> AreaOfInterest:
        return await aoi(request).point(crs, x, y, origin)

    @app.post("/api/aoi/polygon")
    async def polygon(request: Request) -> AreaOfInterest:
        try:
            drawn = DrawnPolygon.model_validate_json(await request.body())
        except ValidationError as exc:
            raise SearchError(
                SearchFailure.INVALID_POLYGON, "the body is not a GeoJSON Polygon of one ring"
            ) from exc
        return await aoi(request).polygon(drawn.coordinates[0])

    @app.get("/api/map")
    async def map_layers() -> MapConfig:
        return map_body

    @app.get("/api/layers/{layer_id}/tiles/{z}/{x}/{y}", response_class=Response)
    async def layer_tile(
        layer_id: str,
        z: Annotated[int, _TILE_INDEX],
        x: Annotated[int, _TILE_INDEX],
        y: Annotated[int, _TILE_INDEX],
        request: Request,
    ) -> Response:
        layers: LayerService = request.app.state.layers
        tile = await layers.tile(layer_id, z, x, y)
        return Response(
            content=tile.content,
            media_type=_PNG,
            headers={"Cache-Control": f"public, max-age={tile.max_age_s}"},
        )

    @app.get("/api/layers/{layer_id}/info")
    async def layer_info(
        layer_id: str,
        lon: Annotated[float, Query(ge=-180, le=180)],
        lat: Annotated[float, Query(ge=-85, le=85)],
        zoom: Annotated[float, _ZOOM],
        request: Request,
    ) -> LayerFeatureInfo:
        layers: LayerService = request.app.state.layers
        return await layers.info(layer_id, lon, lat, zoom)

    def national(request: Request) -> NationalMapService:
        service: NationalMapService = request.app.state.national
        return service

    @app.get("/api/national")
    async def national_layers(request: Request) -> NationalMap:
        return national_map(settings, await national(request).describe())

    @app.get("/api/national/tiles/{layer_id}/{z}/{x}/{y}", response_class=Response)
    async def national_tile(
        layer_id: str,
        z: Annotated[int, _TILE_INDEX],
        x: Annotated[int, _TILE_INDEX],
        y: Annotated[int, _TILE_INDEX],
        request: Request,
    ) -> Response:
        content = await national(request).tile(layer_id, z, x, y)
        max_age = settings.national.tiles.browser_cache_s
        return Response(
            content=content,
            media_type=_PNG,
            headers={"Cache-Control": f"public, max-age={max_age}"},
        )

    @app.get("/api/national/rainfall")
    async def national_rainfall() -> RainfallMap:
        """AEMET's stations: the last hydrological year against the normal (context)."""
        try:
            layer = await asyncio.to_thread(read_rainfall, rainfall_path(settings, root))
        except ValueError as exc:
            _log.warning("the rainfall layer cannot be read: %s", exc)
            layer = None
        return rainfall_map(settings.national.context.rainfall, layer)

    @app.get("/api/national/explain")
    async def national_explain(
        lon: Annotated[float, Query(ge=-180, le=180)],
        lat: Annotated[float, Query(ge=-85, le=85)],
        request: Request,
    ) -> CellExplanation:
        return await national(request).explain(lon, lat)

    def parcel(request: Request) -> ParcelMapService:
        service: ParcelMapService = request.app.state.parcel
        return service

    @app.post("/api/parcel")
    async def parcel_start(request: Request, response: Response) -> ParcelAnswer:
        try:
            area = AreaOfInterest.model_validate_json(await request.body())
        except ValidationError as exc:
            raise ParcelError(
                ParcelFailure.INVALID_AREA, "the body is not an area of interest"
            ) from exc
        job = await parcel(request).submit(area)
        if job.state in (JobState.QUEUED, JobState.RUNNING):
            response.status_code = 202
        return parcel_answer(settings, job, await wells(request).current_stamp())

    @app.get("/api/parcel/{area_id}")
    async def parcel_job(area_id: Annotated[str, _AREA_ID], request: Request) -> ParcelAnswer:
        job = await parcel(request).job(area_id)
        return parcel_answer(settings, job, await wells(request).current_stamp())

    @app.get("/api/parcel/{area_id}/explain")
    async def parcel_explain(
        area_id: Annotated[str, _AREA_ID],
        lon: Annotated[float, Query(ge=-180, le=180)],
        lat: Annotated[float, Query(ge=-85, le=85)],
        request: Request,
    ) -> ParcelExplanation:
        return await wells(request).explain(parcel(request), area_id, lon, lat)

    @app.get("/api/parcel/{area_id}/soil")
    async def parcel_soil(
        area_id: Annotated[str, _AREA_ID],
        lon: Annotated[float, Query(ge=-180, le=180)],
        lat: Annotated[float, Query(ge=-85, le=85)],
        request: Request,
    ) -> SoilProfile:
        return await parcel(request).soil(area_id, lon, lat)

    @app.get("/api/parcel/{area_id}/block")
    async def parcel_block(
        area_id: Annotated[str, _AREA_ID], request: Request, response: Response
    ) -> SubsurfaceBlock:
        analysis = await parcel(request).analysis(area_id)
        outline = await parcel(request).outline(area_id)
        service: SectionService = request.app.state.section
        # It holds the owner's wells: never kept (the registry is private and changes).
        response.headers["Cache-Control"] = "no-store"
        return await service.block(
            area_id,
            analysis.crs,
            analysis.bbox,
            outline,
            analysis.soil,
            analysis.known_water,
            await wells(request).records_within(analysis.bbox),
        )

    @app.exception_handler(BlockError)
    async def block_failed(_request: Request, exc: BlockError) -> JSONResponse:
        if exc.failure in (BlockFailure.UPSTREAM_ERROR, BlockFailure.UPSTREAM_TIMEOUT):
            _log.warning("a block failed upstream: %s", exc.detail)
        return JSONResponse(
            status_code=_BLOCK_STATUS[exc.failure],
            content={"code": exc.failure.value, "detail": exc.detail},
        )

    @app.get("/api/parcel/{area_id}/past-water")
    async def parcel_past_water(area_id: Annotated[str, _AREA_ID], request: Request) -> PastWater:
        return await parcel(request).past_water(area_id)

    @app.get("/api/parcel/{area_id}/elevation/{z}/{x}/{y}.png", response_class=Response)
    async def parcel_elevation(
        area_id: Annotated[str, _AREA_ID],
        z: Annotated[int, _TILE_INDEX],
        x: Annotated[int, _TILE_INDEX],
        y: Annotated[int, _TILE_INDEX],
        request: Request,
    ) -> Response:
        content = await parcel(request).elevation_tile(area_id, z, x, y)
        # An area's id changes with its settings and code: its tiles never change.
        return Response(
            content=content, media_type=_PNG, headers={"Cache-Control": "private, max-age=86400"}
        )

    def report(request: Request) -> ReportService:
        service: ReportService = request.app.state.report
        return service

    @app.get("/api/parcel/{area_id}/report.pdf", response_class=Response)
    async def parcel_report(area_id: Annotated[str, _AREA_ID], request: Request) -> Response:
        content = await report(request).pdf(area_id)
        return Response(
            content=content,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="subphora-{area_id}.pdf"',
                "Cache-Control": "no-store",
            },
        )

    @app.get("/api/parcel/{area_id}/pack.zip", response_class=FileResponse)
    async def parcel_pack(
        area_id: Annotated[str, _AREA_ID],
        request: Request,
        media: bool = False,
        wells: bool = False,
    ) -> FileResponse:
        handle, name = tempfile.mkstemp(prefix="subphora-pack-", suffix=".zip")
        os.close(handle)
        target = Path(name)
        try:
            await report(request).pack(area_id, media, wells, target)
        except BaseException:
            target.unlink(missing_ok=True)
            raise
        return FileResponse(
            target,
            media_type="application/zip",
            filename=f"subphora-{area_id}.zip",
            headers={"Cache-Control": "no-store"},
            background=BackgroundTask(target.unlink, missing_ok=True),
        )

    @app.get("/api/parcel/{area_id}/layers/{layer_id}", response_class=Response)
    async def parcel_layer(
        area_id: Annotated[str, _AREA_ID], layer_id: str, request: Request
    ) -> Response:
        if layer_id == settings.wells.update.layer_id:
            # Drawn from the wells known now: never kept (the registry is private and
            # changes).
            return Response(
                content=await wells(request).layer(parcel(request), area_id),
                media_type=_PNG,
                headers={"Cache-Control": "no-store"},
            )
        content = await parcel(request).image(area_id, layer_id)
        # An area's id changes with its settings and code: its images never change.
        return Response(
            content=content, media_type=_PNG, headers={"Cache-Control": "private, max-age=86400"}
        )

    @app.exception_handler(SectionError)
    async def section_failed(_request: Request, exc: SectionError) -> JSONResponse:
        if exc.failure in (SectionFailure.UPSTREAM_ERROR, SectionFailure.UPSTREAM_TIMEOUT):
            _log.warning("a section failed upstream: %s", exc.detail)
        return JSONResponse(
            status_code=_SECTION_STATUS[exc.failure],
            content={"code": exc.failure.value, "detail": exc.detail},
        )

    @app.get("/api/legal")
    async def legal(
        lon: Annotated[float, Query(ge=-180, le=180)],
        lat: Annotated[float, Query(ge=-85, le=85)],
        region: Annotated[str, Query(pattern=r"^[A-Z]{2}-[A-Z]{2}$")],
        request: Request,
    ) -> LegalStatus:
        service: LegalService = request.app.state.legal
        return await service.place(lon, lat, region)

    @app.post("/api/section")
    async def section(request: Request) -> CrossSection:
        try:
            line = DrawnLine.model_validate_json(await request.body())
        except ValidationError as exc:
            raise SectionError(SectionFailure.INVALID_LINE, "the body is not a line") from exc
        for lon, lat in (line.start, line.end):
            if not (-180 <= lon <= 180 and -90 <= lat <= 90):
                raise SectionError(SectionFailure.INVALID_LINE, "an end is not in degrees")
        service: SectionService = request.app.state.section
        return await service.section(line.start, line.end)

    @app.exception_handler(FieldError)
    async def field_failed(_request: Request, exc: FieldError) -> JSONResponse:
        if exc.failure is FieldFailure.STORE_UNAVAILABLE:
            _log.error("the field store failed: %s", exc.detail)
        return JSONResponse(
            status_code=_FIELD_STATUS[exc.failure],
            content={"code": exc.failure.value, "detail": exc.detail},
        )

    def field(request: Request) -> FieldService:
        service: FieldService = request.app.state.field
        return service

    @app.post("/api/field/observations")
    async def field_sync(request: Request) -> SyncAnswer:
        try:
            batch = FieldBatch.model_validate_json(await request.body())
        except ValidationError as exc:
            # Where the batch is wrong, never what it holds (a record may be private).
            where = ".".join(str(part) for part in exc.errors()[0]["loc"])
            raise FieldError(
                FieldFailure.INVALID_OBSERVATION, f"the batch is not valid at {where or 'root'}"
            ) from exc
        return SyncAnswer(results=await field(request).sync(batch.observations))

    @app.put("/api/field/observations/{observation_id}/media")
    async def field_media(
        observation_id: Annotated[str, _OBSERVATION_ID], request: Request, response: Response
    ) -> MediaAnswer:
        limit = settings.field.media.max_bytes
        declared = request.headers.get("content-length", "")
        if declared.isdigit() and int(declared) > limit:
            raise FieldError(FieldFailure.MEDIA_TOO_LARGE, f"a file has at most {limit} bytes")
        content_type = request.headers.get("content-type", "")
        content = bytearray()
        async for chunk in request.stream():
            content += chunk
            if len(content) > limit:
                raise FieldError(FieldFailure.MEDIA_TOO_LARGE, f"a file has at most {limit} bytes")
        outcome = await field(request).media(observation_id, content_type, bytes(content))
        if outcome is Outcome.CREATED:
            response.status_code = 201
        return MediaAnswer(id=observation_id, outcome=outcome)

    @app.exception_handler(WellsError)
    async def wells_failed(_request: Request, exc: WellsError) -> JSONResponse:
        if exc.failure is WellsFailure.STORE_UNAVAILABLE:
            _log.error("the well registry failed: %s", exc.detail)
        return JSONResponse(
            status_code=_WELLS_STATUS[exc.failure],
            content={"code": exc.failure.value, "detail": exc.detail},
        )

    def wells(request: Request) -> WellsService:
        service: WellsService = request.app.state.wells
        return service

    def _body_of[T: DomainModel](model: type[T], raw: bytes, what: str) -> T:
        try:
            return model.model_validate_json(raw)
        except ValidationError as exc:
            # Where the record is wrong, never what it holds (it is private).
            where = ".".join(str(part) for part in exc.errors()[0]["loc"])
            raise WellsError(
                WellsFailure.INVALID_WELL, f"the {what} is not valid at {where or 'root'}"
            ) from exc

    @app.get("/api/wells")
    async def wells_list(request: Request, response: Response) -> Registry:
        response.headers["Cache-Control"] = "no-store"
        return await wells(request).registry()

    @app.get("/api/wells/validation")
    async def wells_validation(request: Request) -> OwnerValidation:
        return await wells(request).validation()

    @app.post("/api/wells/import")
    async def wells_import(request: Request) -> ImportReport:
        limit = settings.wells.csv.max_bytes
        content = bytearray()
        async for chunk in request.stream():
            content += chunk
            if len(content) > limit:
                raise WellsError(WellsFailure.TOO_LARGE, f"a file has at most {limit} bytes")
        return await wells(request).import_csv(bytes(content))

    @app.post("/api/wells/readings")
    async def wells_readings(request: Request) -> ReadingBatchAnswer:
        batch = _body_of(ReadingBatch, await request.body(), "batch")
        return ReadingBatchAnswer(results=tuple(await wells(request).add_readings(batch.readings)))

    @app.put("/api/wells/{well_id}")
    async def wells_put(
        well_id: Annotated[str, _UUID], request: Request, response: Response
    ) -> WellSaved:
        well = _body_of(Well, await request.body(), "well")
        if well.id != well_id:
            raise WellsError(WellsFailure.INVALID_WELL, "the well's id is not the address's")
        saved = await wells(request).save(well)
        if saved.change is Change.CREATED:
            response.status_code = 201
        return saved

    @app.delete("/api/wells/{well_id}", status_code=204)
    async def wells_delete(well_id: Annotated[str, _UUID], request: Request) -> Response:
        await wells(request).delete(well_id)
        return Response(status_code=204)

    @app.post("/api/wells/{well_id}/readings")
    async def wells_reading(
        well_id: Annotated[str, _UUID], request: Request, response: Response
    ) -> WellSaved:
        reading = _body_of(WellReading, await request.body(), "reading")
        if reading.well_id != well_id:
            raise WellsError(WellsFailure.INVALID_WELL, "the reading's well is not the address's")
        saved = await wells(request).add_reading(reading)
        if saved.change is Change.CREATED:
            response.status_code = 201
        return saved

    @app.exception_handler(FarmsError)
    async def farms_failed(_request: Request, exc: FarmsError) -> JSONResponse:
        if exc.failure is FarmsFailure.STORE_UNAVAILABLE:
            _log.error("the farms failed: %s", exc.detail)
        if exc.failure is FarmsFailure.PARCEL_FAILED and exc.lookup is not None:
            status = _FARM_PARCEL_STATUS[exc.lookup]
        else:
            status = _FARMS_STATUS[exc.failure]
        # The reference is the owner's: it goes back to them, never to a log.
        return JSONResponse(
            status_code=status,
            content={
                "code": exc.failure.value,
                "detail": exc.detail,
                "reference": exc.reference,
                "lookup": None if exc.lookup is None else exc.lookup.value,
            },
        )

    def farms(request: Request) -> FarmService:
        service: FarmService = request.app.state.farms
        return service

    def _farm_body[T: DomainModel](model: type[T], raw: bytes) -> T:
        try:
            return model.model_validate_json(raw)
        except ValidationError as exc:
            where = ".".join(str(part) for part in exc.errors()[0]["loc"])
            raise FarmsError(
                FarmsFailure.INVALID_FARM, f"the body is not valid at {where or 'root'}"
            ) from exc

    @app.get("/api/farms")
    async def farms_list(request: Request, response: Response) -> Farms:
        response.headers["Cache-Control"] = "no-store"
        return await farms(request).farms()

    @app.post("/api/farms/group")
    async def farms_group(request: Request) -> Grouping:
        body = _farm_body(GroupingRequest, await request.body())
        return await farms(request).group(body.references)

    @app.put("/api/farms/{farm_id}")
    async def farms_put(
        farm_id: Annotated[str, _UUID], request: Request, response: Response
    ) -> FarmSaved:
        farm = _farm_body(Farm, await request.body())
        if farm.id != farm_id:
            raise FarmsError(FarmsFailure.INVALID_FARM, "the farm's id is not the address's")
        saved = await farms(request).save(farm)
        if saved.created:
            response.status_code = 201
        return saved

    @app.delete("/api/farms/{farm_id}", status_code=204)
    async def farms_delete(farm_id: Annotated[str, _UUID], request: Request) -> Response:
        await farms(request).delete(farm_id)
        return Response(status_code=204)

    @app.get("/api/farms/{farm_id}/area")
    async def farms_area(farm_id: Annotated[str, _UUID], request: Request) -> AreaOfInterest:
        return await farms(request).area(farm_id)

    @app.get("/api/areas/{area_id}")
    async def area(area_id: str, request: Request, response: Response) -> AreaBoundary:
        areas: AreaService = request.app.state.areas
        boundary = await areas.boundary(area_id)
        # The browser may keep it as long as the server's cache does.
        lifetime = settings.sources.service(boundary.source.service_id).politeness
        response.headers["Cache-Control"] = f"public, max-age={lifetime.cache_lifetime_s}"
        return boundary

    return app
