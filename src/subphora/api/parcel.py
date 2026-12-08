# Copyright (c) 2026 Almoon-D. All rights reserved.
"""``/api/parcel``: an area's detailed potential map as a job, with the map layers the
front end draws once it is done: one image per layer over the area, with the legend of
the national layer of the same variable; last, the index updated with the owner's wells
(decision 0040), whose image address carries the registry's stamp so that a well logged
since is drawn at once."""

from subphora.api.national import LegendClass, legend
from subphora.config import Settings
from subphora.domain import DomainModel
from subphora.domain.parcel_map import ParcelJob
from subphora.domain.potential import Variable

# The API's route of a layer's image, and of the 3D view's elevation tiles.
PARCEL_IMAGE = "/api/parcel/{area_id}/layers/{layer_id}"
PARCEL_ELEVATION = "/api/parcel/{area_id}/elevation/{{z}}/{{x}}/{{y}}.png"


class ParcelLayer(DomainModel):
    id: str
    variable: Variable
    image: str
    opacity: float
    # Whether the layer is shown when the map is first drawn.
    visible: bool
    unit: str
    legend: tuple[LegendClass, ...]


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


class ParcelAnswer(DomainModel):
    job: ParcelJob
    # The layers to draw over the area; none until the job is done.
    layers: tuple[ParcelLayer, ...]
    # The 3D view; None until the job is done.
    relief: ParcelRelief | None = None


def parcel_answer(settings: Settings, job: ParcelJob, wells_stamp: str) -> ParcelAnswer:
    if job.analysis is None:
        return ParcelAnswer(job=job, layers=())
    tiles = settings.national.tiles
    layers = [
        ParcelLayer(
            id=layer.id,
            variable=layer.variable,
            image=PARCEL_IMAGE.format(area_id=job.id, layer_id=layer.id),
            opacity=layer.opacity,
            visible=layer.visible,
            unit=layer.unit,
            legend=legend(layer),
        )
        for layer in (
            *(tiles.layer(layer_id) for layer_id in settings.parcel.layers),
            *settings.soil.layers,
        )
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
    )
