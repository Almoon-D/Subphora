# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Command-line entry point: ``uv run subphora --help``."""

import argparse
import asyncio
import json
import logging
import math
import statistics
import sys
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from subphora import __version__
from subphora.config import Settings, load_settings
from subphora.sources import CatalogueClient, CheckStatus, check_catalogue, format_table

if TYPE_CHECKING:
    from subphora.model.depth import HeldOut

EXIT_FAILED_CHECK = 1
EXIT_USAGE = 2


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="subphora")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command")
    config = sub.add_parser("config", help="validate the configuration and print it")
    config.add_argument("key", nargs="?", help="print only this dotted key, e.g. api.port")
    serve = sub.add_parser("serve", help="run the API server (host and port from config/api.yaml)")
    serve.add_argument("--host", help="listen on this address instead (the container: 0.0.0.0)")
    users = sub.add_parser("users", help="the people who may sign in (no public sign-up)")
    users_sub = users.add_subparsers(dest="users_command", required=True)
    for command, text in (
        ("add", "add a user; the password is asked twice"),
        ("password", "set a user's password; their devices sign in again"),
        ("remove", "remove a user and end their sessions"),
    ):
        parser_ = users_sub.add_parser(command, help=text)
        parser_.add_argument("name", help="the login name: lower case, digits, '.', '-', '_'")
        if command != "remove":
            parser_.add_argument(
                "--password-stdin",
                action="store_true",
                help="read the password from the first line of standard input",
            )
    users_sub.add_parser("list", help="the users' names")
    backup = sub.add_parser("backup", help="backups of data/ (config/defaults/backup.yaml)")
    backup_sub = backup.add_subparsers(dest="backup_command", required=True)
    backup_sub.add_parser("create", help="write one archive, read it back, prune old ones")
    backup_sub.add_parser("list", help="the archives in the destination")
    verify = backup_sub.add_parser("verify", help="read an archive back: files, sums, databases")
    verify.add_argument("archive", help="the .tar.gz to check")
    restore = backup_sub.add_parser(
        "restore", help="put an archive's files in place of data/ (stop the server first)"
    )
    restore.add_argument("archive", help="the .tar.gz to restore")
    backup_sub.add_parser("nightly", help="run the backup every night, for ever (the service)")
    sources = sub.add_parser("sources", help="the catalogue of external services")
    sources_sub = sources.add_subparsers(dest="sources_command", required=True)
    check = sources_sub.add_parser(
        "check", help="check every service live: capabilities, EPSG:3857, CORS, a sample"
    )
    check.add_argument(
        "--only", action="append", metavar="ID", help="check only this service (repeatable)"
    )
    sources_sub.add_parser("list", help="print the catalogue: services, licences, limits")
    national = sub.add_parser("national", help="the national water-potential map")
    national_sub = national.add_subparsers(dest="national_command", required=True)
    build = national_sub.add_parser(
        "build",
        help="download the nationwide inputs, compute the index and confidence grids, "
        "and write the map's tiles (data/national)",
    )
    target = build.add_mutually_exclusive_group(required=True)
    target.add_argument(
        "--region",
        action="append",
        metavar="AREA",
        help="a province (ES-Z), a region (ES-AR) or a box west,south,east,north in "
        "degrees (repeatable)",
    )
    target.add_argument("--all", action="store_true", help="every province of Spain")
    rainfall = national_sub.add_parser(
        "rainfall",
        help="read AEMET's stations: the last hydrological year's rainfall against the "
        "normal, a context layer of the map (needs $AEMET_API_KEY)",
    )
    rainfall.add_argument(
        "--box",
        metavar="W,S,E,N",
        help="only the stations inside this box in degrees (default: every station)",
    )
    piezometry = sub.add_parser("piezometry", help="the piezometric levels (depth to water)")
    piezometry_sub = piezometry.add_subparsers(dest="piezometry_command", required=True)
    piezometry_import = piezometry_sub.add_parser(
        "import",
        help="summarise the national piezometry database you downloaded by hand "
        "(config/defaults/piezometry.yaml: input) for the depth to water",
    )
    piezometry_import.add_argument(
        "--file", metavar="PATH", help="the downloaded .zip or .accdb instead of the configured one"
    )
    piezometry_trend = piezometry_sub.add_parser(
        "trend",
        help="one imported piezometer's water-table trend and seasonal cycle, with its interval",
    )
    piezometry_trend.add_argument("code", help="the piezometer's code, e.g. 04.04.002")
    piezometry_sub.add_parser(
        "check",
        help="estimate each imported piezometer from its neighbours alone: how often the "
        "depth range holds the real level",
    )
    piezometry_sub.add_parser(
        "relief",
        help="how often the water is deeper under the higher of two near piezometers, and by "
        "how much: what comparing the spots of a farm rests on",
    )
    piezometry_sub.add_parser(
        "check-drought",
        help="how well the piezometers around a place tell how far its water falls in a drought",
    )
    rain_memory = piezometry_sub.add_parser(
        "rain-memory",
        help="measure which rain each piezometer follows, from the monthly recharge grids you "
        "downloaded and unpacked by hand (config/defaults/rain_memory.yaml)",
    )
    rain_memory.add_argument("folder", help="the folder with the unpacked .asc grids")
    recharge = sub.add_parser("recharge", help="the rain that soaks down to the aquifers")
    recharge_build = recharge.add_subparsers(dest="recharge_command", required=True).add_parser(
        "build",
        help="write a grid's yearly figures again from the monthly grids you downloaded and "
        "unpacked by hand (config/defaults/recharge.yaml)",
    )
    recharge_build.add_argument("grid", help="one of recharge.yaml's files, e.g. mainland")
    recharge_build.add_argument("folder", help="the folder with the unpacked .asc grids")
    old_wells = piezometry_sub.add_parser(
        "check-old-wells",
        help="estimate a sample of the imported piezometers from the inventory's old wells "
        "around them: how near those come where there is no piezometer",
    )
    old_wells.add_argument(
        "--piezometers", type=int, metavar="N", help="piezometers to pick, not the configured"
    )
    composition = sub.add_parser(
        "composition", help="the most probable composition of the ground, from borehole logs"
    )
    composition_check = composition.add_subparsers(
        dest="composition_command", required=True
    ).add_parser(
        "check",
        help="estimate a sample of Spain's logged boreholes without their own log: how often "
        "the most probable material is right (reads IGME; the full sample takes about an hour)",
    )
    composition_check.add_argument(
        "--wells", type=int, metavar="N", help="boreholes to ask for instead of the configured"
    )
    comparison = sub.add_parser("comparison", help="the spots of an area compared (decision 0060)")
    comparison.add_subparsers(dest="comparison_command", required=True).add_parser(
        "check",
        help="whether the better ground gave more water in IRYDA's old pumping tests (reads "
        "IGME; about half an hour, less after `composition check`)",
    )
    field = sub.add_parser("field", help="the field observations synced to this server")
    field_sub = field.add_subparsers(dest="field_command", required=True)
    field_sub.add_parser(
        "summary", help="count the stored records by kind, their files and tracks (data/field)"
    )
    wells = sub.add_parser("wells", help="your private well registry (data/wells)")
    wells_sub = wells.add_subparsers(dest="wells_command", required=True)
    wells_import = wells_sub.add_parser(
        "import", help="read a CSV file of existing wells and water levels into the registry"
    )
    wells_import.add_argument("file", metavar="PATH", help="the CSV file")
    wells_sub.add_parser("summary", help="count the wells by outcome, and their readings")
    wells_sub.add_parser(
        "validate", help="grade the national index against your wells, apart from IGME's"
    )
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    settings = load_settings()
    logging.basicConfig(level=settings.core.log_level)
    if args.command == "config":
        return _print_config(settings, args.key)
    if args.command == "serve":
        return _serve(settings, args.host)
    if args.command == "users":
        return _users(settings, args.users_command, args)
    if args.command == "backup":
        return _backup(settings, args.backup_command, getattr(args, "archive", None))
    if args.command == "national" and args.national_command == "rainfall":
        return _national_rainfall(settings, args.box)
    if args.command == "national":
        return _national_build(settings, args.region, all_provinces=args.all)
    if args.command == "piezometry" and args.piezometry_command == "trend":
        return _piezometry_trend(settings, args.code)
    if args.command == "piezometry" and args.piezometry_command == "check":
        return _piezometry_check(settings)
    if args.command == "piezometry" and args.piezometry_command == "rain-memory":
        return _rain_memory(settings, args.folder)
    if args.command == "piezometry" and args.piezometry_command == "check-drought":
        return _drought_check(settings)
    if args.command == "piezometry" and args.piezometry_command == "check-old-wells":
        return _old_wells_check(settings, args.piezometers)
    if args.command == "piezometry" and args.piezometry_command == "relief":
        return _piezometry_relief(settings)
    if args.command == "piezometry":
        return _piezometry_import(settings, args.file)
    if args.command == "recharge":
        return _recharge_build(settings, args.grid, args.folder)
    if args.command == "composition":
        return _composition_check(settings, args.wells)
    if args.command == "comparison":
        return _ground_check(settings)
    if args.command == "field":
        return _field_summary(settings)
    if args.command == "wells":
        return _wells(settings, args.wells_command, getattr(args, "file", None))
    if args.sources_command == "list":
        print(_catalogue_table(settings))
        return 0
    return _sources_check(settings, args.only)


def _print_config(settings: Settings, key: str | None) -> int:
    if key is None:
        print(settings.model_dump_json(indent=2))
        return 0
    value: Any = settings.model_dump(mode="json")
    for part in key.split("."):
        if not isinstance(value, dict) or part not in value:
            print(f"unknown configuration key: {key}")
            return EXIT_USAGE
        value = value[part]
    print(value if isinstance(value, str | int | float) else json.dumps(value))
    return 0


def _serve(settings: Settings, host: str | None) -> int:
    # Imported here: the other commands do not need the web stack.
    import uvicorn

    from subphora.api import create_app

    # No access log: request paths carry cadastral references, which may be the owner's
    # private parcels (hard rule 6).
    uvicorn.run(
        create_app(settings),
        host=host or settings.api.host,
        port=settings.api.port,
        access_log=False,
        log_level=settings.core.log_level.lower(),
    )
    return 0


def _read_password(from_stdin: bool) -> str | None:
    import getpass
    import sys

    if from_stdin:
        return sys.stdin.readline().rstrip("\r\n")
    first = getpass.getpass("Password: ")
    if getpass.getpass("Again: ") != first:
        print("FAILED: the two passwords differ")
        return None
    return first


def _users(settings: Settings, command: str, args: argparse.Namespace) -> int:
    from subphora.config import REPO_ROOT
    from subphora.domain.auth import AuthError
    from subphora.services.auth import AuthService

    service = AuthService(settings, REPO_ROOT)
    try:
        if command == "list":
            names = asyncio.run(service.users())
            print("\n".join(names) if names else "no users yet: subphora users add <name>")
            return 0
        name = service.check_name(args.name)
        if command == "remove":
            asyncio.run(service.remove_user(name))
            print(f"{name}: removed")
            return 0
        password = _read_password(args.password_stdin)
        if password is None:
            return EXIT_USAGE
        if command == "add":
            asyncio.run(service.add_user(name, password))
            print(f"{name}: added")
        else:
            asyncio.run(service.set_password(name, password))
            print(f"{name}: password set; their devices sign in again")
    except AuthError as exc:
        print(f"FAILED: {exc.detail}")
        return EXIT_FAILED_CHECK
    return 0


def _backup(settings: Settings, command: str, archive: str | None) -> int:
    from pathlib import Path

    from subphora.config import REPO_ROOT
    from subphora.domain.backup import BackupError, BackupSummary
    from subphora.services.backup import BackupService
    from subphora.store.backup import archives

    service = BackupService(settings, REPO_ROOT)

    def show(summary: BackupSummary, what: str) -> None:
        print(
            f"{summary.archive}: {what}; {summary.files} files ({summary.databases} databases), "
            f"{summary.size_bytes} bytes, made {summary.created_at.isoformat()}"
        )

    try:
        if command == "create":
            summary, pruned = service.run()
            show(summary, "written and verified")
            print(f"in {service.destination}; {len(pruned)} older archives deleted")
        elif command == "list":
            found = archives(service.destination)
            print("\n".join(p.name for p in found) if found else "no archives yet")
        elif command == "verify":
            show(service.verify(Path(archive or "")), "verified")
        elif command == "restore":
            previous = service.restore(Path(archive or ""))
            print("restored")
            if previous is not None:
                print(f"the files that were there are kept in {previous}")
        else:
            asyncio.run(service.nightly())
    except BackupError as exc:
        print(f"FAILED ({exc.failure.value}): {exc.detail}")
        return EXIT_FAILED_CHECK
    return 0


def _field_summary(settings: Settings) -> int:
    from subphora.config import REPO_ROOT
    from subphora.services.field import FieldService

    summary = asyncio.run(FieldService(settings, REPO_ROOT).summary())
    for count in summary.kinds:
        files = f", {count.with_media} with their file" if count.with_media else ""
        print(f"{count.kind.value}: {count.records} records{files}")
    print(f"tracks: {summary.tracks}")
    if summary.first_recorded_at and summary.last_recorded_at:
        first = summary.first_recorded_at.isoformat()
        print(f"recorded from {first} to {summary.last_recorded_at.isoformat()} (UTC)")
    return 0


def _wells(settings: Settings, command: str, file: str | None) -> int:
    """The registry's commands. They print counts and states, never a well's content."""
    from pathlib import Path

    from subphora.config import REPO_ROOT
    from subphora.domain.wells import WellsError
    from subphora.services.wells import WellsService

    service = WellsService(settings, REPO_ROOT)
    try:
        if command == "import" and file is not None:
            report = asyncio.run(service.import_csv(Path(file).read_bytes()))
            wells = ", ".join(f"{n} {c.value}" for c, n in report.wells.items() if n)
            readings = ", ".join(f"{n} {c.value}" for c, n in report.readings.items() if n)
            print(f"{report.rows} rows: wells {wells or 'none'}; readings {readings or 'none'}")
            if report.conflict_rows:
                rows = ", ".join(str(r) for r in report.conflict_rows)
                print(f"Kept what the registry held (rows that disagree with it): {rows}")
            return 0
        if command == "summary":
            registry = asyncio.run(service.registry())
            outcomes: dict[str, int] = {}
            for record in registry.wells:
                outcomes[record.well.outcome.value] = outcomes.get(record.well.outcome.value, 0) + 1
            readings_count = sum(len(r.readings) for r in registry.wells)
            counted = ", ".join(f"{n} {o}" for o, n in sorted(outcomes.items())) or "none"
            print(f"{len(registry.wells)} wells ({counted}); {readings_count} readings")
            return 0
        result = asyncio.run(service.validation())
    except (OSError, WellsError) as exc:
        print(f"FAILED: {exc}")
        return EXIT_FAILED_CHECK
    for v in result.validations:
        auc = "" if v.auc is None else f", AUC {v.auc.value:.2f} ({v.auc.low:.2f}-{v.auc.high:.2f})"
        print(f"{v.domain}: {v.state.value}, {v.productive} productive, {v.dry} dry{auc}")
    print(f"not on the national map: {result.off_map}; outcome unknown: {result.unknown_outcome}")
    return 0


def _sources_check(settings: Settings, only: list[str] | None) -> int:
    services = settings.sources.services
    if only:
        known = {service.id for service in services}
        unknown = sorted(set(only) - known)
        if unknown:
            print(f"unknown service id: {', '.join(unknown)}; see `subphora sources list`")
            return EXIT_USAGE
        services = [service for service in services if service.id in only]

    async def run() -> int:
        async with CatalogueClient(settings.sources, __version__) as client:
            origin = settings.sources.client.cors_probe_origin
            results = await check_catalogue(client, services, origin)
        print(format_table(results))
        return EXIT_FAILED_CHECK if any(r.status is CheckStatus.FAILED for r in results) else 0

    return asyncio.run(run())


def _national_build(settings: Settings, specs: list[str] | None, *, all_provinces: bool) -> int:
    # Imported here: the other commands do not need the raster stack.
    import os
    from concurrent.futures import ProcessPoolExecutor

    from subphora.config import REPO_ROOT
    from subphora.services.national import (
        NationalBuilder,
        RegionSpecError,
        all_regions,
        resolve_region,
    )
    from subphora.store import FileCache

    try:
        regions = (
            all_regions(settings)
            if all_provinces
            else [r for spec in specs or [] for r in resolve_region(settings, spec)]
        )
    except RegionSpecError as exc:
        print(exc)
        return EXIT_USAGE
    workers = settings.national.build.workers or os.cpu_count() or 1

    async def run() -> int:
        async with CatalogueClient(settings.sources, __version__) as client:
            cache = FileCache(settings.store.cache_path(REPO_ROOT))
            builder = NationalBuilder(client, settings, cache, REPO_ROOT)
            with ProcessPoolExecutor(max_workers=workers) as executor:
                report = await builder.build(regions, executor, workers)
        for result in report.built:
            print(
                f"{result.region_id}: built, {result.scored} of {result.cells} cells scored; "
                f"domains: {result.validated} validated, {result.chance} no better than "
                f"chance, {result.unmeasured} without enough wells"
            )
        for failure in report.failed:
            print(f"{failure.region_id}: FAILED: {failure.detail}")
        for layer, count in report.tiles.items():
            print(f"{layer}: {count} tiles")
        if report.built:
            print(f"Written to {builder.output}")
        return EXIT_FAILED_CHECK if report.failed else 0

    return asyncio.run(run())


def _box(text: str) -> tuple[float, float, float, float] | None:
    try:
        west, south, east, north = (float(part) for part in text.split(","))
    except ValueError:
        return None
    if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
        return None
    return west, south, east, north


def _national_rainfall(settings: Settings, box_text: str | None) -> int:
    import os

    from subphora.config import REPO_ROOT
    from subphora.domain.rainfall import RainfallState
    from subphora.services.fetching import UpstreamFailure
    from subphora.services.rainfall import RainfallBuilder, rainfall_path, write_rainfall
    from subphora.store import FileCache

    box = None if box_text is None else _box(box_text)
    if box_text is not None and box is None:
        print(f"not a box west,south,east,north in degrees: {box_text!r}")
        return EXIT_USAGE
    service = settings.sources.service(settings.national.context.rainfall.service)
    key = os.environ.get(service.key_env or "", "")
    if not key:
        print(f"FAILED: ${service.key_env} is not set (the owner's AEMET key)")
        return EXIT_FAILED_CHECK

    async def run() -> int:
        async with CatalogueClient(settings.sources, __version__) as client:
            cache = FileCache(settings.store.cache_path(REPO_ROOT))
            builder = RainfallBuilder(client, settings, cache, key)
            try:
                layer = await builder.build(box)
            except UpstreamFailure as exc:
                print(f"FAILED: {exc.detail}")
                return EXIT_FAILED_CHECK
        path = rainfall_path(settings, REPO_ROOT)
        await asyncio.to_thread(write_rainfall, path, layer)
        counts = dict.fromkeys(RainfallState, 0)
        for station in layer.stations:
            counts[station.state] += 1
        print(
            f"{len(layer.stations)} stations, {layer.first_month:%Y-%m} to "
            f"{layer.last_month:%Y-%m}: {counts[RainfallState.COMPARED]} compared with "
            f"their normal, {counts[RainfallState.NO_NORMAL]} without a normal, "
            f"{counts[RainfallState.INCOMPLETE_YEAR]} with months missing"
        )
        print(f"Written to {path}")
        return 0

    return asyncio.run(run())


def _piezometry_import(settings: Settings, file: str | None) -> int:
    from collections import Counter
    from datetime import UTC, datetime
    from pathlib import Path

    from subphora.config import REPO_ROOT
    from subphora.services.piezometry import import_piezometry
    from subphora.sources.piezometry import PiezometryReadError

    if file is not None:
        piezometry = settings.piezometry.model_copy(update={"input": Path(file).resolve()})
        settings = settings.model_copy(update={"piezometry": piezometry})
    try:
        dataset = import_piezometry(settings, REPO_ROOT, datetime.now(UTC))
    except (PiezometryReadError, ValueError) as exc:
        print(f"FAILED: {exc}")
        return EXIT_FAILED_CHECK
    print(
        f"{len(dataset.piezometers)} piezometers kept of {dataset.piezometers_read} "
        f"({dataset.left_out} left out), from {dataset.levels_read} levels"
    )
    for source in dataset.sources:
        used = sum(1 for p in dataset.piezometers if source.service_id in p.sources)
        print(
            f"  {source.service_id} ({source.file_name}): {used} piezometers, "
            f"levels {source.levels_from} to {source.levels_to}"
        )
    trends = Counter(p.trend.reason or "computed" for p in dataset.piezometers)
    flagged = sum(p.trend.left_out_flagged for p in dataset.piezometers)
    print(
        f"Trends over the last {settings.piezometry.trend.window_years:g} years: "
        f"{trends.pop('computed', 0)} computed; "
        + ", ".join(f"{count} {reason}" for reason, count in sorted(trends.items()))
        + f"; {flagged} readings flagged as pumping, doubtful or wrong left out"
    )
    imported = {s.service_id for s in dataset.sources}
    for basin in settings.piezometry.basins:
        if basin.service not in imported:
            print(f"  {basin.service}: not imported ({basin.input} missing or no level kept)")
    print(f"Written to {settings.piezometry.output_path(REPO_ROOT)}")
    return 0


def _print_held_out(name: str, checks: Sequence[HeldOut]) -> None:
    held = sum(c.inside for c in checks) / len(checks)
    print(
        f"  {name}: {len(checks)} checked, the range held the level {held:.0%} of the time; "
        f"median error {statistics.median(c.error_m for c in checks):.1f} m, "
        f"median half-range {statistics.median(c.half_width_m for c in checks):.1f} m"
    )


def _old_wells_check(settings: Settings, piezometers: int | None) -> int:
    from subphora.config import REPO_ROOT
    from subphora.services.old_wells import OldWellsCheck, OldWellsCheckService
    from subphora.services.piezometry import held_out_bands
    from subphora.store import FileCache
    from subphora.store.piezometry import read_piezometry

    try:
        dataset = read_piezometry(settings.piezometry.output_path(REPO_ROOT))
    except ValueError as exc:
        print(f"FAILED: {exc}")
        return EXIT_FAILED_CHECK
    if dataset is None:
        print("FAILED: no levels imported yet: run `subphora piezometry import`")
        return EXIT_FAILED_CHECK

    async def run() -> OldWellsCheck:
        async with CatalogueClient(settings.sources, __version__) as client:
            cache = FileCache(settings.store.cache_path(REPO_ROOT))
            service = OldWellsCheckService(client, settings, cache)
            asked = piezometers or settings.piezometry.old_wells.check.piezometers
            return await service.check(dataset, asked, print)

    result = asyncio.run(run())
    if result.failed:
        print(f"{result.failed} piezometers got no answer; run it again to read them")
    if not result.checks:
        print("FAILED: no piezometer of the sample has enough old wells around it")
        return EXIT_FAILED_CHECK
    print(f"{len(result.checks)} of {result.picked} piezometers estimated from old wells alone")
    bands = held_out_bands(result.checks, settings)
    for name, checks in (("all", result.checks), *bands):
        if checks:
            _print_held_out(name, checks)
    return 0


def _piezometry_check(settings: Settings) -> int:
    from subphora.config import REPO_ROOT
    from subphora.services.piezometry import held_out_bands, held_out_levels
    from subphora.store.piezometry import read_piezometry

    try:
        dataset = read_piezometry(settings.piezometry.output_path(REPO_ROOT))
    except ValueError as exc:
        print(f"FAILED: {exc}")
        return EXIT_FAILED_CHECK
    if dataset is None:
        print("FAILED: no levels imported yet: run `subphora piezometry import`")
        return EXIT_FAILED_CHECK
    everything = held_out_levels(dataset, settings)
    if not everything:
        print("FAILED: no piezometer has another of its body near enough to be checked")
        return EXIT_FAILED_CHECK
    print(
        f"{len(everything)} of {len(dataset.piezometers)} piezometers estimated from their "
        "neighbours alone"
    )
    for name, checks in (("all", everything), *held_out_bands(everything, settings)):
        if not checks:
            continue
        _print_held_out(name, checks)
    return 0


def _rain_memory(settings: Settings, folder: str) -> int:
    from pathlib import Path

    from subphora.config import REPO_ROOT
    from subphora.services.rain_memory import as_config, measure
    from subphora.sources.piezometry import PiezometryReadError

    try:
        kinds = measure(
            Path(folder), settings, REPO_ROOT, lambda text: print(text, file=sys.stderr)
        )
    except (PiezometryReadError, ValueError) as exc:
        print(f"FAILED: {exc}")
        return EXIT_FAILED_CHECK
    print(as_config(kinds))
    return 0


def _recharge_build(settings: Settings, grid: str, folder: str) -> int:
    from pathlib import Path

    from subphora.config import CONFIG_DIR
    from subphora.services.recharge import build

    if grid not in settings.recharge.files:
        print(f"unknown grid: {grid} (one of {', '.join(settings.recharge.files)})")
        return EXIT_USAGE
    try:
        path = build(
            Path(folder), grid, settings, CONFIG_DIR, lambda text: print(text, file=sys.stderr)
        )
    except ValueError as exc:
        print(f"FAILED: {exc}")
        return EXIT_FAILED_CHECK
    print(f"{path} written")
    return 0


def _drought_check(settings: Settings) -> int:
    from subphora.config import REPO_ROOT
    from subphora.model.drought import held_out_shares
    from subphora.services.piezometry import held_out_droughts
    from subphora.store.piezometry import read_piezometry

    try:
        dataset = read_piezometry(settings.piezometry.output_path(REPO_ROOT))
    except ValueError as exc:
        print(f"FAILED: {exc}")
        return EXIT_FAILED_CHECK
    if dataset is None:
        print("FAILED: no levels imported yet: run `subphora piezometry import`")
        return EXIT_FAILED_CHECK
    drought = settings.piezometry.drought
    shares = held_out_shares(held_out_droughts(dataset, settings), drought)
    if shares is None:
        print("FAILED: too few piezometers with a long series are near enough to be checked")
        return EXIT_FAILED_CHECK
    records = sum(p.drought is not None for p in dataset.piezometers)
    print(
        f"{shares.piezometers} of {records} piezometers with a drought record estimated from "
        f"their neighbours alone (since {drought.from_year})"
    )
    print(
        f"  fall: median error {shares.error_m:.1f} m; the range holds it in "
        f"{shares.range_holds:.0%}"
    )
    print(
        f"  a well of the safe depth stayed in the water in {shares.safe_holds:.0%} of "
        f"{shares.with_depth}"
    )
    print(
        f"  the level falls where the others say so in {shares.falling_right:.0%} of "
        f"{shares.falling}, and does not where they say not in {shares.not_falling_right:.0%} "
        f"of {shares.not_falling}; not clear in {shares.unclear}"
    )
    rain = {kind: right / count for kind, (count, right) in shares.rain.items() if count}
    print(f"  the rain each one follows, as measured on {settings.rain_memory.measured_on}:")
    for kind, (count, right) in shares.rain.items():
        print(f"    {kind.value}: the others say so of {count}, right in {right}")
    print(
        "  config: check: {"
        f"piezometers: {shares.piezometers}, range_holds: {shares.range_holds:.2f}, "
        f"safe_holds: {shares.safe_holds:.2f}, falling_right: {shares.falling_right:.2f}, "
        f"not_falling_right: {shares.not_falling_right:.2f}" + "}"
    )
    print(
        "  config: rain_memory.right: {"
        + ", ".join(f"{kind.value}: {share:.2f}" for kind, share in rain.items())
        + "}"
    )
    return 0


def _piezometry_relief(settings: Settings) -> int:
    from subphora.config import REPO_ROOT
    from subphora.services.piezometry import relief_pairs
    from subphora.store.piezometry import read_piezometry

    try:
        dataset = read_piezometry(settings.piezometry.output_path(REPO_ROOT))
    except ValueError as exc:
        print(f"FAILED: {exc}")
        return EXIT_FAILED_CHECK
    if dataset is None:
        print("FAILED: no levels imported yet: run `subphora piezometry import`")
        return EXIT_FAILED_CHECK
    bands = relief_pairs(dataset, settings)
    if not bands:
        print("FAILED: no two piezometers of one body are near enough to be compared")
        return EXIT_FAILED_CHECK
    near, far = settings.comparison.water.pair_distance_m
    print(f"Pairs of piezometers of one groundwater body, {near:g} to {far:g} m apart")
    for band in bands:
        above = f"{band.relief_m:g} m or more"
        if math.isfinite(band.below_m):
            above = f"{band.relief_m:g} to {band.below_m:g} m"
        print(
            f"  {above} of relief: {band.pairs} pairs, the water is deeper under the higher one "
            f"in {band.agreement:.0%}, by {band.metres_per_metre:.2f} m per metre (median)"
        )
    return 0


def _composition_check(settings: Settings, wells: int | None) -> int:
    from subphora.config import REPO_ROOT
    from subphora.services.composition_check import CompositionCheckService, as_config
    from subphora.store import FileCache

    async def run() -> int:
        async with CatalogueClient(settings.sources, __version__) as client:
            cache = FileCache(settings.store.cache_path(REPO_ROOT))
            service = CompositionCheckService(client, settings, cache)
            asked = wells or settings.composition.calibration.wells
            sample = await service.sample(asked, print)
        if sample.failed:
            print(f"{sample.failed} requests got no answer; run it again to read them")
        if not sample.wells:
            print("FAILED: no borehole of the sample has a log with depths")
            return EXIT_FAILED_CHECK
        result = service.measure(sample)
        if result.rows == 0:
            print("FAILED: the logs of the sample name no material the configuration knows")
            return EXIT_FAILED_CHECK
        print(
            f"{result.wells} boreholes, {result.rows} stretches of {settings.section.row_m:g} m: "
            f"the most probable material was there {result.right:.0%} of the time "
            f"(from the map alone {result.map_right:.0%}; the surface carried down "
            f"{result.surface_right:.0%}; always the commonest {result.commonest_right:.0%})"
        )
        for name, right in (
            ("the inventory", result.inventory_right),
            ("the land-reform institute (IRYDA)", result.iryda_right),
        ):
            if right is not None:
                print(f"  on the boreholes of {name}: {right:.0%}")
        print("# for config/defaults/composition.yaml:")
        print(as_config(result, settings))
        return 0

    return asyncio.run(run())


def _ground_check(settings: Settings) -> int:
    from subphora.config import REPO_ROOT
    from subphora.services.ground_check import GroundCheckService
    from subphora.store import FileCache

    async def run() -> int:
        async with CatalogueClient(settings.sources, __version__) as client:
            cache = FileCache(settings.store.cache_path(REPO_ROOT))
            service = GroundCheckService(client, settings, cache)
            sample = await service.sample(print)
        if sample.failed:
            print(f"{sample.failed} requests got no answer; run it again to read them")
        ground = settings.comparison.ground
        failed = False
        for key, tested, result, did in (
            ("tested", ground.tested, service.flows(sample), "gave more water"),
            ("found", ground.found, service.found(sample), "was the one with water"),
        ):
            if result is None:
                print(f"FAILED: no two boreholes to compare for ground.{key}")
                failed = True
                continue
            print(
                f"{result.pairs} pairs up to {tested.within_m:g} m apart: the better ground "
                f"{did} {result.right:.0%} of the time ({tested.interval:.0%}: "
                f"{result.low:.0%} to {result.high:.0%})"
            )
            print(f"# for config/defaults/comparison.yaml, ground.{key}:")
            for name in ("boreholes", "pairs"):
                print(f"{name}: {getattr(result, name)}")
            for name in ("right", "low", "high"):
                print(f"{name}: {getattr(result, name):.2f}")
        print("# for config/defaults/views.yaml, chance.shares:")
        for kind, share in service.shares(sample).items():
            print(
                f"{kind.value}: {{share: {share.share:.2f}, low: {share.low:.2f}, "
                f"high: {share.high:.2f}, boreholes: {share.boreholes}}}"
            )
        return EXIT_FAILED_CHECK if failed else 0

    return asyncio.run(run())


def _piezometry_trend(settings: Settings, code: str) -> int:
    from subphora.config import REPO_ROOT
    from subphora.store.piezometry import read_piezometry

    try:
        dataset = read_piezometry(settings.piezometry.output_path(REPO_ROOT))
    except ValueError as exc:
        print(f"FAILED: {exc}")
        return EXIT_FAILED_CHECK
    if dataset is None:
        print("FAILED: no levels imported yet: run `subphora piezometry import`")
        return EXIT_FAILED_CHECK
    found = [p for p in dataset.piezometers if code in {p.code, p.id}]
    if not found:
        print(f"FAILED: no imported piezometer has the code {code!r}")
        return EXIT_FAILED_CHECK
    for p in found:
        trend = p.trend
        print(f"{p.code} {p.name} ({p.body_label or p.body}), sources {', '.join(p.sources)}")
        print(f"  level {p.level_m:.2f} m a.s.l. ({p.level_low_m:.2f} to {p.level_high_m:.2f})")
        if trend.first is not None and trend.last is not None:
            print(
                f"  window {trend.first} to {trend.last} ({trend.years or 0:.1f} years, "
                f"{trend.months} months; last {trend.window_years:g} years at most)"
            )
        print(f"  {trend.left_out_flagged} readings flagged as pumping, doubtful or wrong left out")
        if trend.state != "computed":
            print(f"  no trend: {trend.reason}")
            continue
        level = f"{trend.confidence:.0%}"
        print(
            f"  trend {trend.slope_m_per_year:+.3f} m/year "
            f"({level}: {trend.slope_low:+.3f} to {trend.slope_high:+.3f})"
        )
        print(
            f"  seasonal cycle ±{trend.seasonal_m:.2f} m "
            f"({level}: {trend.seasonal_low:.2f} to {trend.seasonal_high:.2f}), "
            f"highest in month {trend.high_month}"
        )
    return 0


def _catalogue_table(settings: Settings) -> str:
    lines = []
    for service in settings.sources.services:
        limits = service.politeness
        cache = "never cached" if limits.cache_lifetime_s == 0 else f"{limits.cache_lifetime_s} s"
        key = f", key from ${service.key_env}" if service.key_env else ""
        area = ", ".join(service.coverage)
        if service.coverage_excludes:
            area += " except " + ", ".join(service.coverage_excludes)
        lines.append(
            f"{service.id} ({service.kind}) {service.host}{key}\n"
            f"  covers: {area}\n"
            f"  {service.name} — {service.publisher}\n"
            f"  licence: {service.licence} ({service.terms_url})\n"
            f"  attribution: {service.attribution}\n"
            f"  layers: {', '.join(service.layers) or '-'}; CRS: {', '.join(service.crs) or '-'}\n"
            f"  limits: {limits.max_concurrent} at a time, {limits.min_interval_s} s apart; "
            f"cache {cache}\n"
            f"  knowledge: {service.knowledge}"
        )
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
