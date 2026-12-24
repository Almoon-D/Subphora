# Copyright (c) 2026 Almoon-D. All rights reserved.
"""``GET /api/map``: the view and every layer the front end draws, from the map config and
the source catalogue, so that no host, layer name or attribution is written in the front end.

The base maps, the cadastre and the overlays whose services have CORS and EPSG:3857 are
drawn by the browser from the service; the other overlays come from the API's tile proxy.
Each overlay is one map theme: its national layer, and the regional layers that detail it
inside their areas (decision 0023), which the browser clips to the boundaries it reads
from ``GET /api/areas/{id}``.
"""

from typing import Literal
from urllib.parse import urlencode

from subphora.config import Settings
from subphora.config.map import BaseMap as BaseMapSettings
from subphora.config.map import Legend
from subphora.config.map import Overlay as OverlaySettings
from subphora.config.regional import RegionalLayer as RegionalSettings
from subphora.config.sources import Service
from subphora.domain import DomainModel
from subphora.domain.layers import LayerDetail
from subphora.services.layers import is_proxied
from subphora.sources.wms import WEB_MERCATOR, legend_params

# MapLibre replaces these in a tile URL.
_TILE_PLACEHOLDERS = {"tilematrix": "{z}", "tilerow": "{y}", "tilecol": "{x}"}
_BBOX_PLACEHOLDER = "{bbox-epsg-3857}"
# The proxy's route (api/app.py), with MapLibre's placeholders.
PROXY_TILES = "/api/layers/{layer_id}/tiles/{{z}}/{{x}}/{{y}}"


class View(DomainModel):
    longitude: float
    latitude: float
    zoom: float


class BaseMap(DomainModel):
    id: str
    service_id: str
    tiles: tuple[str, ...]
    tile_size: int
    max_zoom: int
    attribution: str


class CadastreOverlay(DomainModel):
    service_id: str
    # GetMap URL without the view: the front end adds BBOX, WIDTH and HEIGHT.
    url: str
    params: dict[str, str]
    min_zoom: float
    refresh_delay_ms: int
    max_image_px: int
    attribution: str
    visible: bool
    opacity: float


class RegionalOverlay(DomainModel):
    """A regional layer, drawn inside its areas over its theme's national layer."""

    id: str
    service_id: str
    publisher: str
    tiles: tuple[str, ...]
    proxied: bool
    min_zoom: int
    # The deepest zoom its service draws; the browser enlarges that level beyond it.
    max_zoom: int
    # The areas it is drawn and asked inside, and the box enclosing them all.
    area_ids: tuple[str, ...]
    bounds: tuple[float, float, float, float]
    legend_url: str | None
    feature_info: bool
    attribution: str
    detail: LayerDetail


class Overlay(DomainModel):
    id: str
    group: str
    service_id: str
    # Absolute URLs to the service, or the API's relative proxy route.
    tiles: tuple[str, ...]
    proxied: bool
    tile_size: int
    min_zoom: int
    max_zoom: int
    opacity: float
    visible: bool
    # None: the service has no legend a person can read.
    legend_url: str | None
    # Whether a tap asks the API what the national layer holds (each regional layer says
    # the same of itself, inside its bounds).
    feature_info: bool
    attribution: str
    publisher: str
    detail: LayerDetail
    regional: tuple[RegionalOverlay, ...]


class SearchConfig(DomainModel):
    """What the browser needs of the search settings: drawing and the session's list."""

    max_vertices: int
    session_areas: int


class TappedLine(DomainModel):
    length_m: float
    lengths_m: tuple[float, ...]
    turn_deg: float


class SectionLimits(DomainModel):
    """How long a cross-section's line may be, and the one drawn for a tapped point."""

    min_length_m: float
    max_length_m: float
    from_tap: TappedLine


class FieldGeolocation(DomainModel):
    high_accuracy: bool
    timeout_ms: int
    maximum_age_ms: int


class FieldConfig(DomainModel):
    """What field mode needs in the browser (MASTER_PLAN §4.7)."""

    at_spot_m: float
    note_max_chars: int
    geolocation: FieldGeolocation
    track_min_interval_s: float
    track_min_distance_m: float
    sync_batch_size: int
    sync_retry_s: float
    media_max_bytes: int
    media_types: tuple[str, ...]


class PackBaseMap(DomainModel):
    id: str
    tile_bytes: int


class ExcludedLayer(DomainModel):
    """A map layer an offline pack does not carry, and why: its service's terms forbid
    storing it, they were not read for that use (hard rule 4), or packs.yaml leaves it out."""

    id: str
    kind: Literal["base_map", "cadastre", "overlay", "regional"]
    service_id: str
    reason: Literal["forbidden", "not_evaluated", "not_chosen"]


class PacksConfig(DomainModel):
    """What the browser needs to plan, estimate and download an offline pack."""

    buffer_m: float
    min_zoom: int
    max_zoom: int
    max_bytes: int
    base_maps: tuple[PackBaseMap, ...]
    # National tile layers, stored as tiles and as the detailed map's images.
    layers: tuple[str, ...]
    national_tile_bytes: int
    parcel_image_bytes: int
    concurrency: int
    retries: int
    progress_every: int
    network_timeout_ms: int
    # The services whose terms allow storing their data: an area's geometry is stored only
    # when every source of it is one of them.
    storable_services: tuple[str, ...]
    excluded: tuple[ExcludedLayer, ...]


class MapConfig(DomainModel):
    initial_view: View
    area_padding_px: int
    point_zoom: float
    search: SearchConfig
    section: SectionLimits
    field: FieldConfig
    packs: PacksConfig
    base_maps: tuple[BaseMap, ...]
    cadastre: CadastreOverlay
    overlay_groups: tuple[str, ...]
    overlays: tuple[Overlay, ...]


def _with_query(base_url: str, query: str) -> str:
    # Some base URLs carry a query of their own (?map=…).
    return f"{base_url}{'&' if '?' in base_url else '?'}{query}"


def _base_map(settings: Settings, base: BaseMapSettings) -> BaseMap:
    service = settings.sources.service(base.service)
    query = {
        "service": "WMTS",
        "request": "GetTile",
        "version": "1.0.0",
        "layer": base.layer,
        "style": "default",
        "format": base.format,
        "tilematrixset": base.tile_matrix_set,
    }
    # The placeholders must reach MapLibre unescaped.
    template = "&".join(
        [urlencode(query)] + [f"{key}={value}" for key, value in _TILE_PLACEHOLDERS.items()]
    )
    return BaseMap(
        id=base.id,
        service_id=service.id,
        tiles=(_with_query(service.base_url, template),),
        tile_size=base.tile_size,
        max_zoom=base.max_zoom,
        attribution=service.attribution,
    )


def _tiles(settings: Settings, service: Service, layer_id: str, layer: str, style: str) -> str:
    if is_proxied(service):
        return PROXY_TILES.format(layer_id=layer_id)
    size = str(settings.map.overlays.tile_size)
    query = urlencode(
        {
            "SERVICE": "WMS",
            "VERSION": "1.3.0",
            "REQUEST": "GetMap",
            "LAYERS": layer,
            "STYLES": style,
            "CRS": WEB_MERCATOR,
            "WIDTH": size,
            "HEIGHT": size,
            "FORMAT": "image/png",
            "TRANSPARENT": "true",
        }
    )
    return _with_query(service.base_url, f"{query}&BBOX={_BBOX_PLACEHOLDER}")


def _legend(service: Service, legend: Legend, layer: str, style: str) -> str | None:
    match legend.kind:
        case "wms":
            return _with_query(service.base_url, urlencode(legend_params(layer, style)))
        case "url":
            return legend.url
        case "none":
            return None


def _regional(settings: Settings, layer: RegionalSettings) -> RegionalOverlay:
    service = settings.sources.service(layer.service)
    boxes = [settings.regional.area(area_id).bbox for area_id in layer.areas]
    return RegionalOverlay(
        id=layer.id,
        service_id=service.id,
        publisher=service.publisher,
        tiles=(_tiles(settings, service, layer.id, layer.layer, layer.style),),
        proxied=is_proxied(service),
        min_zoom=layer.min_zoom,
        max_zoom=settings.map.overlays.max_zoom if layer.max_zoom is None else layer.max_zoom,
        area_ids=tuple(layer.areas),
        bounds=(
            min(box[0] for box in boxes),
            min(box[1] for box in boxes),
            max(box[2] for box in boxes),
            max(box[3] for box in boxes),
        ),
        legend_url=_legend(service, layer.legend, layer.layer, layer.style),
        feature_info=layer.info is not None,
        attribution=service.attribution,
        detail=layer.evidence.detail,
    )


def _overlay(settings: Settings, overlay: OverlaySettings) -> Overlay:
    service = settings.sources.service(overlay.service)
    overlays = settings.map.overlays
    regional = tuple(_regional(settings, layer) for layer in settings.regional.of_theme(overlay.id))
    return Overlay(
        id=overlay.id,
        group=overlay.group,
        service_id=service.id,
        tiles=(_tiles(settings, service, overlay.id, overlay.layer, overlay.style),),
        proxied=is_proxied(service),
        tile_size=overlays.tile_size,
        min_zoom=overlay.min_zoom,
        max_zoom=overlays.max_zoom,
        opacity=overlay.opacity,
        visible=overlay.id in overlays.visible_at_start,
        legend_url=_legend(service, overlay.legend, overlay.layer, overlay.style),
        feature_info=overlay.info is not None,
        attribution=service.attribution,
        publisher=service.publisher,
        detail=overlay.detail,
        regional=regional,
    )


def _field(settings: Settings) -> FieldConfig:
    field = settings.field
    geolocation = field.geolocation
    return FieldConfig(
        at_spot_m=field.at_spot_m,
        note_max_chars=field.note_max_chars,
        geolocation=FieldGeolocation(
            high_accuracy=geolocation.high_accuracy,
            timeout_ms=geolocation.timeout_ms,
            maximum_age_ms=geolocation.maximum_age_ms,
        ),
        track_min_interval_s=field.track.min_interval_s,
        track_min_distance_m=field.track.min_distance_m,
        sync_batch_size=field.sync.batch_size,
        sync_retry_s=field.sync.retry_s,
        media_max_bytes=field.media.max_bytes,
        media_types=tuple(field.media.types),
    )


def _excluded(
    settings: Settings, layer_id: str, kind: str, service_id: str, chosen: bool
) -> ExcludedLayer | None:
    offline = settings.sources.service(service_id).offline
    if offline == "allowed" and chosen:
        return None
    reason = "not_chosen" if offline == "allowed" else offline
    return ExcludedLayer.model_validate(
        {"id": layer_id, "kind": kind, "service_id": service_id, "reason": reason}
    )


def _packs(settings: Settings) -> PacksConfig:
    packs = settings.packs
    chosen = {base.id for base in packs.base_maps}
    layers = [
        ("base_map", base.id, base.service, base.id in chosen) for base in settings.map.base_maps
    ]
    layers.append(("cadastre", "cadastre", settings.map.cadastre.service, False))
    for overlay in settings.map.overlays.layers:
        layers.append(("overlay", overlay.id, overlay.service, False))
        layers += [
            ("regional", r.id, r.service, False) for r in settings.regional.of_theme(overlay.id)
        ]
    excluded = (_excluded(settings, i, kind, service, c) for kind, i, service, c in layers)
    return PacksConfig(
        buffer_m=packs.buffer_m,
        min_zoom=packs.zoom.min,
        max_zoom=packs.zoom.max,
        max_bytes=packs.max_bytes,
        base_maps=tuple(PackBaseMap(id=b.id, tile_bytes=b.tile_bytes) for b in packs.base_maps),
        layers=tuple(packs.layers),
        national_tile_bytes=packs.national_tile_bytes,
        parcel_image_bytes=packs.parcel_image_bytes,
        concurrency=packs.download.concurrency,
        retries=packs.download.retries,
        progress_every=packs.download.progress_every,
        network_timeout_ms=packs.network_timeout_ms,
        storable_services=tuple(s.id for s in settings.sources.services if s.offline == "allowed"),
        excluded=tuple(layer for layer in excluded if layer is not None),
    )


def map_config(settings: Settings) -> MapConfig:
    cadastre = settings.map.cadastre
    cadastre_service = settings.sources.service(cadastre.service)
    view = settings.map.initial_view
    return MapConfig(
        initial_view=View(longitude=view.longitude, latitude=view.latitude, zoom=view.zoom),
        area_padding_px=settings.map.area_padding_px,
        point_zoom=settings.map.point_zoom,
        search=SearchConfig(
            max_vertices=settings.search.drawn_polygon.max_vertices,
            session_areas=settings.search.session_areas,
        ),
        section=SectionLimits(
            min_length_m=settings.section.min_length_m,
            max_length_m=settings.section.max_length_m,
            from_tap=TappedLine.model_validate(settings.section.from_tap.model_dump()),
        ),
        field=_field(settings),
        packs=_packs(settings),
        base_maps=tuple(_base_map(settings, base) for base in settings.map.base_maps),
        cadastre=CadastreOverlay(
            service_id=cadastre_service.id,
            url=cadastre_service.base_url,
            params={
                "SERVICE": "WMS",
                "VERSION": "1.3.0",
                "REQUEST": "GetMap",
                "LAYERS": cadastre.layer,
                "STYLES": cadastre.style,
                "CRS": WEB_MERCATOR,
                "FORMAT": cadastre.format,
                "TRANSPARENT": "true",
            },
            min_zoom=cadastre.min_zoom,
            refresh_delay_ms=cadastre.refresh_delay_ms,
            max_image_px=cadastre.max_image_px,
            attribution=cadastre_service.attribution,
            visible=cadastre.visible,
            opacity=cadastre.opacity,
        ),
        overlay_groups=tuple(settings.map.overlays.groups),
        overlays=tuple(_overlay(settings, overlay) for overlay in settings.map.overlays.layers),
    )
