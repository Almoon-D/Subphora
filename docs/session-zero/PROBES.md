<!-- Copyright (c) 2026 Almoon-D. All rights reserved. -->

# Session 0 · Reproduction notebook

Run each Bash block from a clean **v0.27.0** checkout with the locked environment, no owner overrides or private data for synthetic runs. The separate historical mode in probe 2 is optional and local only. Use the report system libraries listed in CI. The snippets use synthetic arrays and the project's mocked test services, local temporary directories and default settings except where test helpers specify a smaller workload. No service credentials are required. Keep these coordinates inside the mocks. No single result below estimates real-world predictive accuracy.

[Review and claim classifications](REVIEW.md) · [Programme and decision thresholds](PROGRAMME.md)

## 1. Pin movement, missingness, repeated sites and private update

```bash
uv run --locked python - <<'PY'
from datetime import datetime, UTC
import numpy as np
from subphora.config import load_settings
from subphora.model.candidates import select_candidates, complete_cells
from subphora.model.learning import update_at, KnownWell, weight
from subphora.domain.wells import WellOutcome
from subphora.model.validation import Labelled, validate_domain
from subphora.services.validation import labelled_wells

s = load_settings()
a = np.full((41, 141), 0.25, dtype="f4")
a[:21, :21] = a[:, 100:] = 0.75
for h in (50, 100):
    print(
        h,
        select_candidates(
            a, np.full_like(a, 0.8), np.ones_like(a, bool), 5, 1, 0.4, 50, neighbourhood_m=h
        ),
    )
print("top cells", (a == 0.75).sum())
print(
    complete_cells(
        {"a": np.array([[1, np.nan]]), "b": np.array([[np.nan, 1]])}, np.ones((1, 2), bool), 0.5
    )
)
v = s.validation
features = [
    dict(
        geometry=dict(coordinates=[i * 10000, 1]),
        properties=dict(Naturaleza="Pozo", Caudal_Referencia_L_s=0.01),
    )
    for i in range(5)
]
for n in (1, 6):
    xy = labelled_wells(features * n, s.national.datasets.water_points, v.labels).productive
    pos = Labelled.of([0.75] * len(xy), xy, v.block_m)
    bg = Labelled.of([0.25] * 5, [(x + 500, y) for x, y in xy[:5]], v.block_m)
    r = validate_domain(
        "ES0",
        "Demo",
        pos,
        Labelled.of([], [], v.block_m),
        bg,
        v,
        datetime(2026, 12, 1, tzinfo=UTC),
        np.random.default_rng(42),
    )
    print(r.state, r.productive, r.blocks, r.auc)
u = s.wells.update
print(weight(np.array([0, 150, 600, 601]), u))
for n in (0, 1, 2):
    wells = [KnownWell(str(i), WellOutcome.PRODUCTIVE, 0, 0) for i in range(n)]
    r = update_at(0.5, "index", 0, 0, wells, u)
    print(n, r.value, r.low, r.high)
PY
```

Expect 2,122 maxima among 5,781 cells. Grid positions (row 10, column 10) and (row 20, column 120) are 552.27 m apart. Both have score 0.75. The whole top set is unchanged. The two complementary masks yield zero eligible cells. Five locations become 30 rows, passing the configured label threshold with AUC 1 [1, 1] against deliberately separated background scores. The last three update values are 0.5, 0.6667 and 0.75. The duplicate stress test has one physical site in the update, five in the validation test.

## 2. Recompute the same detailed map with and without a national build

```bash
uv run --locked python - <<'PY'
from collections import Counter
import os, math, asyncio, tempfile
from pathlib import Path
import numpy as np
from subphora.config import load_settings
from subphora.geo.grid import GridWindow
from subphora.geo.raster import burn
from subphora.store.national import read_manifests, read_bands, region_tif
from subphora.store.parcels import read_analysis, read_outline
from subphora.model.evaluate import evaluate, InputGrids, Quality, Category
from subphora.model.candidates import select_candidates, complete_cells
from subphora.domain.potential import Variable as V
from subphora.services.validation import admitted_grids


def compare(root, m):
    key = m.region_id
    a = read_analysis(root, key)
    polygons = read_outline(root, key)
    if not a or not polygons or m.grid != "parcel" or a.built_at != m.built_at:
        raise ValueError()
    w = GridWindow(m.crs, m.cell_m, m.west, m.north, m.width, m.height)
    g, affine, crs = read_bands(region_tif(root, key), [v.value for v in m.bands])
    inside = burn(w, [(p, 1.0) for p in polygons], fill=0.0) == 1
    if w.transform != affine or crs != m.crs or inside.sum() != a.summary.cells:
        raise ValueError()
    values = {v: g[v.value] for v in m.bands}
    cat = {v: [Category(c.cls, c.label) for c in cc] for v, cc in m.categories.items()}
    q = {k: Quality(t.resolution, t.age) for k, t in m.quality.items()}
    gate = admitted_grids(
        values[V.GROUNDWATER_BODY],
        cat[V.GROUNDWATER_BODY],
        {v.domain: v for v in m.validation},
        m.model,
    )
    opts = load_settings().parcel.candidates
    previous = [w.cell_of(c.local.x, c.local.y) for c in a.candidates]
    result = []
    for mode in ("base", "no-score", "no-evidence", "neither"):
        raw = values.copy()
        d = raw[V.WATER_POINT_DISTANCE_M]
        if mode in ("no-score", "neither"):
            raw.pop(V.WATER_POINT_DISTANCE_M)
        if mode in ("no-evidence", "neither"):
            d = np.full_like(d, np.nan)
        e = evaluate(m.model, InputGrids(raw, cat), q, d, values[V.SKILL], gate)
        i, c = e.index.astype("f4"), e.confidence.astype("f4")
        valid = inside & np.isfinite(i)
        complete = complete_cells(e.suitability, inside, opts.min_input_share)
        for half in dict.fromkeys([opts.neighbourhood_m, 50, 100]):
            picks = select_candidates(
                i,
                c,
                inside,
                m.cell_m,
                opts.count,
                opts.min_confidence,
                opts.min_separation_m,
                complete,
                half,
            )
            if mode == "base" and half == opts.neighbourhood_m:
                np.testing.assert_array_equal(values[V.INDEX], i)
                np.testing.assert_array_equal(values[V.CONFIDENCE], c)
                if picks != previous or valid.sum() != a.summary.scored_cells:
                    raise ValueError()
            shift = (
                round(math.dist(picks[0], previous[0]) * m.cell_m, 2)
                if picks and previous
                else None
            )
            peak = i[valid].max() if valid.any() else np.nan
            result.append(
                (
                    mode,
                    half,
                    int(valid.sum()),
                    float(peak),
                    int((valid & (i == peak)).sum()),
                    int((valid & (i.round(2) == peak.round(2))).sum()) if valid.any() else 0,
                    int((valid & (c >= m.model.confidence.thresholds.high)).sum()),
                    shift,
                )
            )
    print("mode, half-width, scored, max, exact tops, rounded tops, high, first movement m")
    for row in result:
        print(row)
    print(
        "depth states", dict(Counter(str(c.depth.reason or c.depth.state) for c in a.candidates))
    )
    for v in a.summary.validation:
        print(
            "productive, dry, background, blocks, AUC",
            v.productive,
            v.dry,
            v.background,
            v.blocks,
            None if v.auc is None else (v.auc.value, v.auc.low, v.auc.high),
        )


def replay_copy(root):
    try:
        cases = read_manifests(root)
        if len(cases) != 1:
            raise ValueError()
        compare(root, cases[0])
    except Exception:
        raise SystemExit(
            "Replay refused. Check single-job copy, version, settings, geometry and stored grids."
        ) from None


async def synthetic():
    from tests.parcel_support import parcel_settings, serve, point_area
    from tests.national_support import FakeSpain
    from tests.unit.test_parcel_jobs import analyse
    from tests.unit.test_national_build import build

    s = parcel_settings(resolution_m=5.0, point_radius_m=250.0)
    for national in (False, True):
        with tempfile.TemporaryDirectory(dir=".") as t:
            root = Path(t).resolve()
            if national:
                await build(s, root, FakeSpain(wells=700), "-3.80,40.30,-3.55,40.55")
            async with serve(s, root, FakeSpain(whole_body=True)) as client:
                _, b = await analyse(client, point_area())
            a = b["job"]["analysis"]
            print("national, mean confidence", national, a["summary"]["mean_confidence"]["value"])
            replay_copy(s.parcel.jobs.output_path(root))


if os.environ.get("REPLAY_COPY") == "1":
    replay_copy(Path("data/session-zero-copy"))
else:
    asyncio.run(synthetic())
PY
```

In the two synthetic builds the maximum is 0.79944444, shared by 323 of 7,841 scored cells. The number above the high-confidence threshold changes from zero to 7,841. Mean confidence moves from 0.621422 to 0.821422. Five candidates in each build have depth reason `not_imported`. Changing the half-width moves first place from (42, 14) to (49, 24), 61.03 m. Removing both water-point suitability and proximity evidence lowers the maximum to 0.774375 with the same first choices in this example. This synthetic national comparison used 40 positive rows, zero dry, 2,000 background cells and five blocks, AUC 0.993 (interval 0.990–0.997). With national skill retained, removing only the proximity confidence channel takes the high count back to zero while preserving the index. The test helper reduces the national buffer to 1 km and maximum tile zoom to 9. The 5 m job uses a 250 m disc. Values can change with source-age calculations in later years. Rows report all inside scored cells before candidate filtering. The first movement is relative to the stored first candidate. The grid positions quoted above were recorded in the original synthetic run.

**Local history only.** On the authorised offline machine, use a checkout with the original release, matching candidate settings and no untrusted files. Put a read-only copy of one finished job under ignored `data/session-zero-copy/` preserving `regions/` (TIFF and JSON), `outlines/` and `analyses/` with matching names. Run block 2 with `REPLAY_COPY=1` before `uv run`. Repeat in a separate clean copy for each area. The check reads stored national skill and admissions embedded in that job. It compares current re-evaluation to stored bands, footprint counts and saved shortlist before reporting aggregate sensitivities. Changing the score input alone keeps the confidence distance channel, but removing the criterion also affects coverage. Changing evidence alone preserves score. Retain all output locally. No original labels are reconstructed. If any check fails, a different neighbourhood, data edition, code revision or job state must be investigated before comparisons.

## 3. Fixed terrain, changing upstream extent

```bash
uv run --locked python - <<'PY'
import numpy as np
from subphora.geo.grid import window_around, buffered
from subphora.geo.terrain import derive

for north in (100, 1100):
    w = window_around("EPSG:25830", 5, buffered((440000, 4475000, 440100, 4475000 + north), 2000))
    y = w.north - (np.arange(w.height)[:, None] + 0.5) * 5 - 4475052.5
    x = abs(w.west + (np.arange(w.width) + 0.5) * 5 - 440052.5)
    dem = (600 + 0.05 * np.minimum(x, 400 - x) + 0.01 * y).astype(np.float32)
    t = derive(dem, w, 1.0, 0.1, 2000)
    k = w.cell_of(440052.5, 4475052.5)
    print(
        north,
        *(
            round(float(a[k]), 4)
            for a in (dem, t.slope_deg, t.upstream_km2, t.twi, t.drainage_distance_m)
        ),
    )
    from tests.unit.test_legal import facts, run, finding, Distance, LayerAnswer

    for official in ((), None):
        scenario = facts(
            layers={"public-water-domain": LayerAnswer(features=official)},
            channel=Distance(float(t.drainage_distance_m[k]), 2000, "terrain"),
        )
        status = run(scenario)
        f = finding(status, "rdph-87-4-policia")
        print(status.state, f.outcome, f.message, f.values)
PY
```

At the identical projected centre, ground and slope stay at 600 m and about 0.573°. Increasing the northern extent by 1 km changes the captured catchment from 0.78 to 1.18 km². The channel threshold is crossed. Drainage distance changes from 550 to 0 m. In a separate legal fixture the two distances switch the individual `rdph-87-4-policia` finding from `clear` to `authorisation` both for an empty official layer and for an unreadable one. Overall `conditions_apply` persists. This probes the actual terrain routine on a constructed valley. It does not show how often this happens in Spain.

## 4. Heads, disagreement, section direction, missing geology and trend arithmetic

```bash
uv run --locked python - <<'PY'
from tests.unit.test_depth import SETTINGS as s, BODY, TABLE, depth, piezometer
from subphora.model.depth import depth_grid, drilling_cost
from subphora.model.section import (
    Line,
    BeddingPoint,
    place_bedding,
    surface_units,
    contacts_of,
    columns_of,
)
from subphora.domain.section import Borehole
import numpy as np

for h in (100, 140):
    d = depth([piezometer(-1000, 100), piezometer(1000, h)], ground=200)
    w, cost = d.water_table, drilling_cost(d, s.drilling)
    print(
        "heads", w.elevation_m, w.low_m, w.high_m, "depth", d.depth_m, "cost", cost.low, cost.high
    )
p = [piezometer(0, 100), piezometer(0, 140)]
z = np.zeros((1, 1))
for points in (p, p[::-1]):
    print(
        "tie",
        depth(points, ground=200).depth_m,
        depth_grid(z, z, z + 200, z, [BODY[0]], points, TABLE).depth.item(),
    )


def cut(right="A", bore=(), reverse=False, dip=()):
    line = Line(100, 0, 0, 0) if reverse else Line(0, 0, 100, 0)
    x = list(range(0, 101, 5))
    labels = ["A" if line.point_at(i)[0] < 50 else right for i in x]
    ground = [200] * len(x)
    u, positions = surface_units(x, labels, 100)
    b = place_bedding(line, dip)
    c = contacts_of(line, positions, x, ground, b, [], s.section)
    cols = columns_of(line, x, ground, u, c, [], b, bore, s.section, s.model.confidence)
    for col in cols:
        cell = col.cells[5]
        print(
            line.point_at(col.distance_m)[0],
            col.reach_m,
            cell.state,
            u[cell.unit].label if cell.unit is not None else "-",
            cell.confidence,
        )


cut()
cut(bore=[Borehole(distance_m=12.5, offset_m=0, kind="Sondeo", depth_m=200, ground_m=200)])
for r in (False, True):
    cut("B", reverse=r, dip=[BeddingPoint(50, 0, 30, 0, "dip")])
cut(None, dip=[BeddingPoint(87.5, 0, 30, None, "dip")])
from tests.unit.test_trend import _point, _depth, TREND, FALLING, depth_scenario

p = [_point(100, 605, FALLING)]
d = _depth(p)
scenario = depth_scenario(0, 0, d, p, TABLE, TREND)
print(
    scenario.slope_m_per_year,
    d.depth_m,
    scenario.horizons[-1].depth_m,
    max(0, 600 - (605 + scenario.slope_m_per_year * 20)),
)
PY
```

| Probe | Observed result | Why it matters |
|---|---|---|
| Two stations ±1 km with ±1 m ranges, ground at 200 m | Heads 100/100 yield 100 [97,103] m. Heads 100/140 yield 120 [117,123] m. Estimated depths 100 and 80 m, costs €4,796–17,760 and €4,036–15,360. | Both historical head examples supported. Weighted within-station half-ranges plus 2 m/km to nearest ignore between-station disagreement. A head gradient could be real. Investigate gradients and barriers before treating every discrepancy as noise. |
| Two colocated heads 100 and 140, same ground and body | Point depth 100 m and export grid 60 m. Input reversal gives 60 and 100. | `model/depth.py` stable sorting vs cKDTree, each takes just one station within 1 m. A tied neighbour order can differ between library versions. Reconcile aliases and screens, abstain on unresolved conflict and demand parity under permutations. |
| Flat 100 m line on unit A, 5 m samples, no dip | Unknown at 55 m becomes A, confidence 0.816667 at x=12.5 m, when only a 200 m borehole there is added. All four columns then reach 200 m. | Historical example supported. A length measures drilling effort. It cannot certify what was penetrated. |
| Reverse endpoints on the same flat A/B line. Dip 30° north, line east–west | At 55 m all four A cells turn into B at the same physical positions. | `model/section.py:209–238` sends nearly horizontal contacts to positive infinity below ground, choosing the first unit in either direction. A degenerate geometry should show ambiguity. Neither direction establishes truth. |
| Partial hole in the geological map and a bedding point with direction missing | At x=87.5 m and 55 m down, an interpreted cell has a unit index whose label is missing and confidence 0.816667. | `services/section.py:_assemble` handles a fully empty line separately. `column_evidence` counts even measurements unusable by `contacts_of`. The 3D client colours by numeric unit, including a unit with missing label. |
| Ground 600 m, head 605 m, falling by ~0.50045 m/yr | At 20 years candidate 10.01 m vs block formula 5.01 m. | `model/trend.py:192–200` moves the zero-clipped depth. `web/src/block/block.ts:waterLevel` moves head first, then `BlockPanel.tsx` clips displayed depth. Above-ground head warrants a flag for confinement, datum or model error. This compares arithmetic, not rendered screens. |


## 5. Private registry boundary and legal threshold

```bash
uv run --locked python - <<'PY'
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from tests.unit.test_auth import serve, add_user, login, PASSWORD, cheap, fast_settings
from tests.unit.test_wells import well, body
from tests.unit.test_legal import facts, run


async def trial(root):
    s = cheap(fast_settings())
    w = well()
    for i, folder in enumerate([root / "one", root / "one", root / "two"]):
        name = f"synthetic{i}"
        await add_user(s, folder, name)
        async with serve(s, folder) as client:
            (await login(client, name, PASSWORD)).raise_for_status()
            if i == 0:
                (await client.put(f"/api/wells/{w.id}", content=body(w))).raise_for_status()
            response = await client.get("/api/wells")
            print(i, response.status_code, len(response.json()["wells"]))


with TemporaryDirectory(dir=".") as d:
    asyncio.run(trial(Path(d).resolve()))
for amount in [6999, 7000, 7001]:
    result = run(facts(volume_m3_year=amount))
    print(
        amount,
        result.state,
        [
            (r.rule_id, r.outcome.value)
            for r in result.findings
            if r.rule_id in ("rdph-85-notice", "rdph-87-1-concession")
        ],
    )
PY
```

The authenticated reads return HTTP 200 and counts 1, 1, 0. The first two logins share one installation. The third uses a different root. The synthetic district stays at `conditions_apply` for all three volumes. At 7,001 the national concession finding changes to `authorisation` and the small-use notice ceases to apply. At 6,999 and 7,000 the opposite holds. This verifies the encoded rules, without establishing current law.

## 6. Five plots through the API, field data, report, section and block

```bash
uv run --locked python - <<'PY'
import asyncio, sqlite3, uuid
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import numpy as np
import rasterio
from pyproj import Transformer
from subphora.services.parcels import ParcelService
from subphora.domain.parcels import CadastralParcel, ParcelLookupError, LookupFailure
from subphora.domain.aoi import AreaOfInterest
from subphora.geo import bbox_of
from subphora.store.national import region_tif
from tests.parcel_support import SOURCE, parcel_settings, serve
from tests.unit.test_parcel_jobs import analyse
from tests.unit.test_report import observations, pdf_text, unpack

s = parcel_settings(resolution_m=5)
refs = [f"28001A001{i:05}" for i in range(1, 6)]
X, Y = 440000, 4475000
ll = Transformer.from_crs(25830, 4326, always_xy=True).transform


def pos(x, y):
    return ll(X + x, Y + y)


def box(x, y, w, h):
    return [pos(x, y), pos(x + w, y), pos(x + w, y + h), pos(x, y + h), pos(x, y)]


async def lookup(self, r):
    if r not in refs:
        raise ParcelLookupError(LookupFailure.NOT_FOUND, "synthetic")
    i = refs.index(r)
    x = [0, 100, 210, 310, 900][i]
    rings = [box(x, 0, 100, 100)] + ([box(30, 30, 40, 40)[::-1]] if i == 0 else [])
    return CadastralParcel(
        reference=r,
        area_m2=8400 if i == 0 else 10000,
        municipality="Test",
        province="Test",
        province_code="ES-M",
        region_code="ES-MD",
        geometry={"coordinates": [rings]},
        bbox=bbox_of([rings]),
        sources=(SOURCE,),
        reference_point=pos(x + 15, 15),
        reference_point_local={"crs": "EPSG:25830", "x": X + x + 15, "y": Y + 15},
    )


async def run(root):
    with patch.object(ParcelService, "lookup", lookup):
        async with serve(s, root) as c:
            f = dict(id=str(uuid.uuid4()), name="Five", references=refs)
            url = "/api/farms/" + f["id"]
            missing = "28001A00100099"
            group = (
                await c.post("/api/farms/group", json=dict(references=refs + [refs[1], missing]))
            ).json()
            print(
                "groups",
                [len(g["references"]) for g in group["groups"]],
                len(group["unresolved"]),
            )
            for members in (refs, refs[:-1], refs, refs + [missing], refs):
                (await c.put(url, json={**f, "references": members})).raise_for_status()
                opened = await c.get(url + "/area")
                print("open", len(opened.json().get("references", [])), opened.status_code)
            area = AreaOfInterest.model_validate(opened.json())
            assert list(area.references) == refs

            async def map_of(a):
                start, result = await analyse(c, a)
                return result["job"]["analysis"]

            farm = await map_of(area)
            rooturl = "/api/parcel/" + farm["id"]
            print("farm", farm["area_m2"], farm["summary"]["cells"], len(farm["candidates"]))
            print(
                "ranks",
                [
                    (round(p["local"]["x"] - X, 1), p["legal"]["state"])
                    for p in farm["candidates"]
                ],
            )
            for x in (15, 50, 105, 205, 600, 950):
                lon, lat = pos(x, 50)
                response = await c.get(rooturl + "/explain", params=dict(lon=lon, lat=lat))
                print("tap at", x, response.status_code, response.json().get("code"))
            profile = farm["soil"]
            print(
                "soil x",
                Transformer.from_crs(4326, 25830, always_xy=True).transform(
                    profile["longitude"], profile["latitude"]
                )[0]
                - X,
            )
            note = dict(observations(farm["id"], *pos(600, 50))[0], target=None, text="GapMarker")
            (
                await c.post("/api/field/observations", json={"observations": [note]})
            ).raise_for_status()
            pdf = pdf_text((await c.get(rooturl + "/report.pdf")).raise_for_status().content)
            pack, _ = unpack(
                (await c.get(rooturl + "/pack.zip")).raise_for_status().content, root / "out"
            )
            print(
                "gap note PDF and zip",
                "GapMarker" in pdf,
                b"GapMarker" in pack.read("observations.csv"),
            )
            print("IDs in PDF", sum(r in pdf for r in refs))
            with sqlite3.connect(root / "out/layers.gpkg") as db:
                print(db.execute("select count(*),sum(area_m2) from area").fetchone())
            block = (await c.get(rooturl + "/block")).raise_for_status().json()
            print(
                "columns", len(block["columns"]), sum(col["inside"] for col in block["columns"])
            )
            section = (
                (await c.post("/api/section", json=dict(start=pos(5, 50), end=pos(995, 50))))
                .raise_for_status()
                .json()
            )
            print("section spans", len(section["columns"]), "columns")
            (await c.put(url, json={**f, "name": "Renamed"})).raise_for_status()
            again = await map_of(
                AreaOfInterest.model_validate((await c.get(url + "/area")).json())
            )
            print("same id, label", again["id"] == farm["id"], again["label"])
            single = await map_of(
                AreaOfInterest.model_validate(
                    (await c.get("/api/aoi/cadastral/" + refs[0])).json()
                )
            )

            def read(a):
                with rasterio.open(region_tif(s.parcel.jobs.output_path(root), a["id"])) as src:
                    return dict(zip(src.descriptions, src.read(), strict=True))

            grids, one = read(farm), read(single)
            print("bands", list(grids))
            print("shapes", next(iter(grids.values())).shape, next(iter(one.values())).shape)
            print(
                "single changed vs farm",
                {
                    k: int((~np.isclose(v, grids[k][:, :20], equal_nan=True)).sum())
                    for k, v in one.items()
                },
            )
            polygon = area.geometry.model_dump(mode="json")
            polygon["coordinates"] = [[box(0, 0, 200, 100), box(30, 30, 40, 40)[::-1]]] + polygon[
                "coordinates"
            ][2:]
            joined = await map_of(
                AreaOfInterest.model_validate(
                    dict(
                        area.model_dump(),
                        origin="drawn_polygon",
                        label=None,
                        references=[],
                        geometry=polygon,
                    )
                )
            )
            print(
                "split vs joined",
                all(np.array_equal(v, grids[k], equal_nan=True) for k, v in read(joined).items()),
            )


with TemporaryDirectory(dir=".") as d:
    asyncio.run(run(Path(d)))
PY
```

Expected on this fixture — groups of four and one, one unresolved reference, opens of five, four, five, refusal, five. The union has 1,936 cells. Taps in the hole, track and gap are outside. A note in the gap appears in both exports. The five features in the GeoPackage sum to 242,000 m². Renaming retains the previous analysis label. Joining adjoining outlines leaves all bands identical. The single-area comparison deliberately illustrates why a mock that moves features with the request is unsuitable for a causal comparison. Use the fixed terrain probe above to isolate the extent effect.

**Browser repeat.** Use the Playwright settings in `web/playwright.config.ts` with the Desktop Chrome and Pixel 7 descriptors, Spanish locale and service workers blocked. Follow `web/e2e/parcel.spec.ts` to intercept requests. Deny external traffic, serve the repository map fixture, stub the authenticated session and a memory-only farms GET/PUT by id, and use the area and completed job JSON from probe 6 as the area and map responses. Use the synthetic layer PNGs emitted in the temporary parcel directory and a fixture legal response for the centre. Enter the five references plus one duplicate in the named farm form, save, reload, edit to four, restore five, open and calculate. Assert PUT counts 5/4/5, five candidate entries, no page-width overflow and readable missing-depth and legal states. Inspect pin collisions at initial fit. This checks UI wiring. Run the server probe separately to test persistence and geography. Real GPS, touch, licences, site conditions and comprehension require their own checks.
