# Copyright (c) 2026 Almoon-D. All rights reserved.
"""``/api/parcel``: an area's detailed potential map as a job, with the map layers the
front end draws once it is done: one image per layer over the area, with the legend of
the national layer of the same variable; last, the index updated with the owner's wells
(decision 0040), whose image address carries the registry's stamp so that a well logged
since is drawn at once."""

from subphora.api.national import LegendClass, legend
from subphora.config import Settings
from subphora.config.views import DrawnLayer, ScaleLayer
from subphora.domain import DomainModel
from subphora.domain.parcel_map import ContextState, ParcelJob
from subphora.domain.potential import Variable

# The API's route of a layer's image, and of the 3D view's elevation tiles.
PARCEL_IMAGE = "/api/parcel/{area_id}/layers/{layer_id}"
PARCEL_ELEVATION = "/api/parcel/{area_id}/elevation/{{z}}/{{x}}/{{y}}.png"
# The places named for water around it (decision 0048).
PARCEL_PAST_WATER = "/api/parcel/{area_id}/past-water"


class ScaleStop(DomainModel):
    """A value of a scale that is the same for every area, and its colour."""

    at: float
    colour: str


class ParcelLayer(DomainModel):
    id: str
    variable: Variable
    image: str
    opacity: float
    # Whether the layer is shown when the map is first drawn.
    visible: bool
    unit: str
    legend: tuple[LegendClass, ...]
    # Of a layer on one scale for every area (decision 0070): the values to write under it.
    stops: tuple[ScaleStop, ...] = ()


class SoilColumn(DomainModel):
    height_per_m: float
    side_m: float
    rock_m: float


class ParcelRelief(DomainModel):
    """The 3D view of a finished detailed map: Terrarium elevation tiles of its window."""

    tiles: str
    encoding: str = "terrarium"
    tile_size: int
    min_zoom: int
    max_zoom: int
    exaggeration: float
    pitch_deg: float
    column: SoilColumn


class ParcelPastWater(DomainModel):
    """The places named for water around a finished detailed map (decision 0048): the
    context layer's id and state, where to read them, and a tap's reach on screen."""

    layer_id: str
    state: ContextState
    detail: str | None
    url: str
    tap_radius_px: int


class ParcelAnswer(DomainModel):
    job: ParcelJob
    # The layers to draw over the area; none until the job is done.
    layers: tuple[ParcelLayer, ...]
    # The 3D view; None until the job is done.
    relief: ParcelRelief | None = None
    # The places named for water; None until the job is done, or for a map made before
    # they were read.
    past_water: ParcelPastWater | None = None


def parcel_answer(settings: Settings, job: ParcelJob, wells_stamp: str) -> ParcelAnswer:
    if job.analysis is None:
        return ParcelAnswer(job=job, layers=())
    tiles = settings.national.tiles
    comparison = settings.comparison.layer
    # One layer is shown at first: the first view this area's map drew (the depth to the
    # water, the chance of it, the comparison of its spots), or the index without any.
    views: tuple[DrawnLayer, ...] = (*settings.views.layers, comparison)
    first = next((v.id for v in views if v.visible and v.variable in job.analysis.layers), None)
    drawable: tuple[DrawnLayer, ...] = (
        *views,
        *(tiles.layer(layer_id) for layer_id in settings.parcel.layers),
        *settings.soil.layers,
    )
    layers = [
        ParcelLayer(
            id=layer.id,
            variable=layer.variable,
            image=PARCEL_IMAGE.format(area_id=job.id, layer_id=layer.id),
            opacity=layer.opacity,
            visible=layer.visible if first is None else layer.id == first,
            unit=layer.unit,
            legend=legend(layer),
            stops=tuple(ScaleStop(at=s.at, colour=s.colour) for s in layer.stops)
            if isinstance(layer, ScaleLayer)
            else (),
        )
        for layer in drawable
        # Only the layers this area's map drew (not the vegetation where it was not read).
        if layer.variable in job.analysis.layers
    ]
    update = settings.wells.update
    base = tiles.layer(update.legend_layer)
    layers.append(
        ParcelLayer(
            id=update.layer_id,
            variable=base.variable,
            image=PARCEL_IMAGE.format(area_id=job.id, layer_id=update.layer_id)
            + f"?wells={wells_stamp}",
            opacity=base.opacity,
            visible=False,
            unit=base.unit,
            legend=legend(base),
        )
    )
    relief = settings.parcel.relief
    past = settings.parcel.past_water
    context = next((c for c in job.analysis.context if c.layer_id == past.layer_id), None)
    return ParcelAnswer(
        job=job,
        layers=tuple(layers),
        relief=ParcelRelief(
            tiles=PARCEL_ELEVATION.format(area_id=job.id),
            tile_size=relief.tile_size,
            min_zoom=relief.min_zoom,
            max_zoom=relief.max_zoom,
            exaggeration=relief.exaggeration,
            pitch_deg=relief.pitch_deg,
            column=SoilColumn(**relief.column.model_dump()),
        ),
        past_water=None
        if context is None
        else ParcelPastWater(
            layer_id=past.layer_id,
            state=context.state,
            detail=context.detail,
            url=PARCEL_PAST_WATER.format(area_id=job.id),
            tap_radius_px=past.tap_radius_px,
        ),
    )
