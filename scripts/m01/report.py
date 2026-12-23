# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Self-contained Spanish view. Only synthetic maps enter this renderer."""

import base64
import io
from html import escape

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import binary_erosion, find_objects

from subphora.config import REPO_ROOT
from subphora.geo.render import colour_png
from subphora.report.catalogue import Catalogue


def number(value):
    return "—" if value is None else Catalogue.number(value, 2)


def picture(run, layer, mask=None, pins=False):
    png = colour_png(np.where(run.inside, run.index, np.nan), layer.breaks, layer.colours)
    raw = Image.open(io.BytesIO(png)).convert("RGBA")
    frame = find_objects(run.inside.astype(int))[0]
    scale = 6
    size = raw.width * scale, raw.height * scale
    background = Image.new("RGB", size, "#f3f5f6")
    image = raw.resize(size, Image.Resampling.NEAREST)
    background.paste(image, mask=image)

    def paint(cells, colour, outline=False):
        pixels = cells.repeat(scale, axis=0).repeat(scale, axis=1)
        if outline:
            pixels &= ~binary_erosion(pixels, iterations=2)
        background.paste(colour, (0, 0, *size), Image.fromarray(pixels))

    paint(run.inside & ~np.isfinite(run.index), "#9c9c9c")
    for member in np.unique(run.member[run.inside]):
        paint(run.inside & (run.member == member), "#142b3a", True)
    if mask is not None:
        paint(mask, "#ff9951", True)
    # Pad the shared frame before drawing so edge pins remain visible.
    margin = 20
    rows, cols = frame
    box = cols.start * scale, rows.start * scale, cols.stop * scale, rows.stop * scale
    image = Image.new(
        "RGB", (box[2] - box[0] + 2 * margin, box[3] - box[1] + 2 * margin), "#f3f5f6"
    )
    image.paste(background.crop(box), (margin, margin))
    draw = ImageDraw.Draw(image)
    if pins:
        for i, (r, c) in enumerate(run.picks, 1):
            x, y = int((c + 0.5) * scale), int((r + 0.5) * scale)
            x, y = x - box[0] + margin, y - box[1] + margin
            draw.circle((x, y), 16, "#93233a", "white", 2)
            draw.text((x, y), str(i), font=ImageFont.load_default(size=21), anchor="mm")
    out = io.BytesIO()
    image.save(out, "PNG")
    return "data:image/png;base64," + base64.b64encode(out.getvalue()).decode()


def panel(title, case, runs, core, settings):
    base = runs["base"]
    layer = settings.national.tiles.layer("potential-index")
    m = base.metrics
    wide = case["runs"]["wide"]
    figures = [
        ("Puntos actuales", picture(base, layer, pins=True)),
        (f"Máximos empatados · {m['tied_m2']:g} m²", picture(base, layer, base.tied)),
        (f"Intersección · {case['core_m2']:g} m²", picture(base, layer, core)),
        ("Sin preferencia", picture(base, layer)),
    ]
    charts = "".join(
        f'<figure><figcaption>{label}</figcaption><img src="{img}" alt="{label}"></figure>'
        for label, img in figures
    )
    means = m.get("model_means")
    if means:
        catalogue = Catalogue.load(
            settings.report.catalogue_path(REPO_ROOT), settings.report.zone(base.window.crs)
        )

        def title_of(key, group="criterion"):
            return escape(catalogue.t(f"{group}.{key}"))

        inputs = " · ".join(
            f"{title_of(k)} {number(v['mean_contribution'])}" for k, v in means["criteria"].items()
        )
        missing = (
            ", ".join(title_of(k) for k, v in m["missing"].items() if v["missing"]) or "ninguna"
        )
        inactive = (
            ", ".join(title_of(k) for k, v in m["missing"].items() if v["inapplicable"])
            or "ninguna"
        )
        parts = " · ".join(
            f"{title_of(k, 'component')} {number(v)}" for k, v in means["components"].items()
        )
        source = f"""<details><summary>Contribuciones y confianza medias</summary>
        <p>{inputs}</p><p>Componentes de confianza · {parts}</p>
        <p>Capas ausentes · {missing}. Fuera del modelo en esta zona · {inactive}.</p></details>"""
    else:
        source = "<p>Control artificial con índice y confianza prefijados. Sin observaciones.</p>"
    if "legal_states" in case:
        blocked = case["legal_states"].get("probably_not_allowed", 0)
        source += f"""<p>El filtro legal simulado marcó {blocked} de {m["pins"]} puntos como
        probablemente no permitidos. Faltan niveles de agua. Ningún punto se propone para perforar.
        Reglas de aguas de España aplicadas a datos simulados el {case["legal_date"]}.
        Orientación, no asesoramiento legal.</p>"""
    verdict = "Contraste estable en la simulación" if case["zone_pass"] else "Sin preferencia"
    return f"""<section><h2>{title}</h2><strong>{verdict}</strong>
    <p>{m["cells"]} celdas de {base.window.cell_m:g} m · confianza media
    {number(m["mean_confidence"])} · {m["high"]} con confianza alta ·
    {m["cells"] - m["eligible"]} sin opción de selección.</p>
    <div class="grid">{charts}</div>
    <p>El primer punto se desplaza <b>{number(wide["first_move_m"])} m</b> al cambiar
    el semiancho de 50 a 100 m. Coincidencia del decil superior en el terreno común
    {number(wide["common_rank_jaccard"])}. Mayor desplazamiento observado
    {number(case["largest_move"])} m.</p>{source}</section>"""


def report(data, panels, settings):
    layer = settings.national.tiles.layer("potential-index")
    legend = "".join(
        f'<span><i style="background:{c}"></i>≥ {number(b)}</span>'
        for b, c in zip([0, *layer.breaks], layer.colours, strict=True)
    )
    titles = {
        "disc": "Disco",
        "national": "Disco con validación",
        "levels": "Disco con niveles",
        "plateau": "Mesetas",
        "flat": "Uniforme",
        "farm": "Cinco parcelas",
    }
    rows = ""
    for key, r in data["cases"].items():
        worst = r["worst"]
        title = titles.get(
            key,
            key.replace("development", "Desarrollo")
            .replace("reserved", "Reserva")
            .replace("_", " "),
        )
        rows += f"""<tr><th>{title}</th><td>{number(r["median"])}</td>
        <td>{number(worst["common_rank_jaccard"] if worst else None)}</td>
        <td>{r["unsupported_pairs"]}</td><td>{int(r["core_m2"])}</td>
        <td>{"Zona" if r["zone_pass"] else "Sin preferencia"}</td></tr>"""
    policy = data["specification"]["selection"]
    changes = data["scale_comparisons"]
    by_scale = " · ".join(number(r["base"]["jaccard"]) for r in changes.values())
    cost = data["cases"]["levels"]["runs"]["wide"]["cost_change_eur"]
    return f"""<!doctype html><html lang="es"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>¿Se distinguen los lugares de una finca?</title>
    <style>body{{margin:3% auto;padding:0 4%;max-width:1080px;background:#f3f5f6;color:#142b3a;
    font:17px/1.48 system-ui}} h1{{font: bold 2.2em/1.1 Georgia}}h2{{margin:0 0 .4em}}
    strong,summary{{color:#006454}}section{{padding:2.5%;margin:1em 0;background:white;
    border-radius:12px;overflow:auto}}.grid{{display:grid;grid-template-columns:1fr 1fr;gap:14px}}
    figure{{margin:0;text-align:center;background:#f3f5f6;padding:8px;min-width:0}}
    img{{max-width:100%;max-height:300px;image-rendering:pixelated}}
    figcaption{{font-weight:600;margin-bottom:8px}}i{{display:inline-block;width:1em;height:1em;
    border:1px solid #ccc;vertical-align:middle;margin-right:.3em}}span{{white-space:nowrap;
    margin-right:1em}}table{{border-collapse:collapse;width:100%;font-size:.92em}}td,th{{
    padding:6px;border-bottom:1px solid #ddd;text-align:right}}th:first-child{{text-align:left}}
    @media(max-width:640px){{.grid{{grid-template-columns:1fr}}body{{font-size:15px}}}}
    </style><main><b>SUBPHORA · M01 · ENSAYO SINTÉTICO</b>
    <h1>¿Se distinguen los lugares de una finca?</h1>
    <p>Evitaría elegir un punto de perforación. El desempate puede moverlo más de
    {policy["max_move_m"]} m sin cambiar los datos. Compararía zonas solo si mantienen
    un contraste estable. Cuando todo empata, la respuesta es «sin preferencia».</p>
    <p>El índice es relativo. La confianza resume las entradas. La precisión en campo sigue
    pendiente. Ninguna zona tiene autorización evaluada. Orientación, no asesoramiento legal.</p>
    <section><h2>Cómo leer los mapas</h2>{legend}
    <p>Índice creciente de amarillo a azul. El contorno oscuro delimita las parcelas,
    el naranja señala la selección y el gris claro queda fuera. Gris oscuro indica falta
    de índice. Norte arriba. El mismo encuadre se repite en los cuatro mapas de cada caso.</p>
    <p>La cuadrícula de 5 m no mejora el detalle de todas las fuentes. La permeabilidad
    representa unos 100 m y el suelo 250 m. Los puntos numerados reproducen la selección
    actual. La intersección conserva solo celdas del decil superior en todas las variantes,
    incluidos los empates del corte.</p></section>
    {"".join(panels)}
    <section><h2>Estabilidad por caso</h2>
    <p>Jaccard divide la superficie compartida por la unión. Se exige mediana ≥
    {number(policy["median_jaccard"])} y mínimo ≥ {number(policy["worst_stratum"])}.
    Un guion indica que no se puede comparar. Sin contraste o intersección, nos abstenemos.</p>
    <table><thead><tr><th>Caso</th><th>Mediana</th><th>Peor</th><th>Pares sin contraste</th>
    <th>Intersección m²</th><th>Ensayo</th></tr></thead><tbody>{rows}</tbody></table>
    <p>Se incluyen casos reservados y las dos escalas. Los cambios de contorno alteran
    los competidores. El desplazamiento de la cuadrícula cambia dónde se muestrea.
    Ponderar de otra forma o retirar la proximidad cambia la fórmula sin aportar mediciones.</p>
    <h2>Qué cambia en la práctica</h2>
    <p>En las cinco parcelas, al retirar parte de la finca el primer punto cambió de parcela.
    Los índices del terreno común se mantuvieron. No quedó una zona compartida por todas las
    variantes. El cambio de cuadrícula también influyó en las dos reservas de 100 m.</p>
    <p>Comparamos {changes["development"]["base"]["footprints"]} superficies de 100 por 100 m.
    Al promediar los índices
    de 5 m dentro de ellas, la coincidencia del decil superior con la cuadrícula de 100 m fue
    {by_scale} (desarrollo y dos reservas).</p>
    <p>En el disco con niveles simulados, al ampliar el semiancho, los extremos del presupuesto
    cambiaron en {cost[0]} y {cost[1]} €. Son diferencias entre estimaciones del modelo.</p>
    <p>La tesela y la consulta discrepan en {data["geography"]["mismatches"]} comprobaciones.
    Con regiones superpuestas hay que verificar la procedencia antes de usar el resultado.
    En el valle, ampliar el terreno calculado cambió la distancia al cauce de
    {data["valley"][0]["distance_m"]:g} a {data["valley"][1]["distance_m"]:g} m y
    cambió un requisito de autorización simulado.</p></section></main></html>"""
