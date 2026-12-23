# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Self-contained Spanish view. Only synthetic maps enter this renderer."""

import base64
import io

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import binary_erosion, find_objects

from subphora.geo.render import colour_png


def number(value):
    return "—" if value is None else f"{value:.2f}".replace(".", ",")


def picture(run, layer, mask=None, pins=False):
    png = colour_png(np.where(run.inside, run.index, np.nan), layer.breaks, layer.colours)
    raw = Image.open(io.BytesIO(png)).convert("RGBA")
    frame = find_objects(run.inside.astype(int))[0]
    scale = 6
    size = raw.width * scale, raw.height * scale
    background = Image.new("RGB", size, "#f3f5f6")
    image = raw.resize(size, Image.Resampling.NEAREST)
    background.paste(image, mask=image)
    draw = ImageDraw.Draw(background)

    def paint(cells, colour, outline=False):
        pixels = cells.repeat(scale, axis=0).repeat(scale, axis=1)
        if outline:
            pixels &= ~binary_erosion(pixels, iterations=2)
        background.paste(colour, (0, 0, *size), Image.fromarray(pixels))

    paint(run.inside & ~np.isfinite(run.index), "#9c9c9c")
    if mask is not None:
        paint(mask, "#ff9951", True)
    for member in np.unique(run.member[run.inside]):
        paint(run.inside & (run.member == member), "#142b3a", True)
    if pins:
        for i, (r, c) in enumerate(run.picks, 1):
            x, y = int((c + 0.5) * scale), int((r + 0.5) * scale)
            draw.circle((x, y), 13, "#93233a", "white", 2)
            draw.text((x, y), str(i), font=ImageFont.load_default(size=17), anchor="mm")
    out = io.BytesIO()
    rows, cols = frame
    background.crop(
        (cols.start * scale, rows.start * scale, cols.stop * scale, rows.stop * scale)
    ).save(out, "PNG")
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
        inputs = " · ".join(
            f"{k} {number(v['mean_contribution'])}" for k, v in means["criteria"].items()
        )
        missing = ", ".join(k for k, v in m["missing"].items() if v["missing"]) or "ninguna"
        inactive = ", ".join(k for k, v in m["missing"].items() if v["inapplicable"]) or "ninguna"
        parts = " · ".join(f"{k} {number(v)}" for k, v in means["components"].items())
        source = f"""<details><summary>Contribuciones y confianza medias</summary>
        <p>{inputs}</p><p>Componentes de confianza · {parts}</p>
        <p>Capas ausentes · {missing}. Fuera del modelo en esta zona · {inactive}.</p></details>"""
    else:
        source = "<p>Control artificial con índice y confianza prefijados. Sin observaciones.</p>"
    verdict = (
        "Área para comparar en una visita simulada" if case["zone_pass"] else "Sin preferencia"
    )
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
    rows = ""
    for key, r in data["cases"].items():
        worst = r["worst"]
        rows += f"""<tr><th>{key}</th><td>{number(r["median"])}</td>
        <td>{number(worst["common_rank_jaccard"] if worst else None)}</td>
        <td>{r["unsupported_pairs"]}</td><td>{int(r["core_m2"])}</td>
        <td>{"Zona" if r["zone_pass"] else "Sin preferencia"}</td></tr>"""
    policy = data["specification"]["selection"]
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
    <p>La tesela y la consulta discrepan en {data["geography"]["mismatches"]} comprobaciones.
    Con regiones superpuestas hay que verificar la procedencia antes de usar el resultado.
    En el valle, ampliar el terreno calculado cambió la distancia al cauce de
    {data["valley"][0]["distance_m"]:g} a {data["valley"][1]["distance_m"]:g} m y
    cambió un requisito de autorización simulado.</p></section></main></html>"""
