"""Bygger avisens HTML efter designguiden »Den Røde Tråd« (v1.5).

Al CSS kommer fra design/avis-kerne.css, som indsættes uændret. Her bruges kun kernens klasser.
"""

from __future__ import annotations

import html
import json
import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path

KERNE = (Path(__file__).resolve().parent / "design" / "avis-kerne.css").read_text(encoding="utf-8")

UGEDAGE = ["mandag", "tirsdag", "onsdag", "torsdag", "fredag", "lørdag", "søndag"]
MAANEDER = ["januar", "februar", "marts", "april", "maj", "juni", "juli", "august",
            "september", "oktober", "november", "december"]

FONT_BASE = "family=Fraunces:ital,opsz,wght,SOFT,WONK@0,9..144,100..900,0..100,0..1;1,9..144,100..900,0..100,0..1&family=Libre+Franklin:ital,wght@0,400;0,500;0,600;0,700;0,800;1,400"
FONT_FRAKTUR = {"maguntia": "family=UnifrakturMaguntia", "cook": "family=UnifrakturCook:wght@700"}
FONT_SAET = {
    "redaktion": "family=Source+Serif+4:ital,opsz,wght@0,8..60,400;0,8..60,600;0,8..60,700;1,8..60,400",
    "caslon": "family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,600;0,6..72,700;1,6..72,400",
    "arkiv": "family=Libre+Baskerville:ital,wght@0,400;0,700;1,400",
    "soendag": "family=EB+Garamond:ital,wght@0,400;0,500;0,600;1,400",
}
HOVED_KLASSE = {"H1": "hoved--oerer", "H2": "hoved--rent", "H3": "hoved--venstre", "H4": "hoved--kompakt"}
MAERKE = {"bekraeftet": ("maerke--bekraeftet", "Bekræftet"),
          "paastand": ("maerke--paastand", "Parternes udlægning"),
          "uvist": ("maerke--uvist", "Uvist")}


SITE_BASE = os.environ.get("MORGENAVIS_BASE", "/morgenavis/")
SKRIFT_DIR = Path(__file__).resolve().parent.parent / "site" / "fonts"

# Læseoplevelse på skærm. Ændrer ikke udseendet, kun hvordan siden føles at bruge: blød glidning,
# når man trykker på en sektion i indholdsstrimlen (ikke for dem, der har slået bevægelse fra),
# intet ventetryk på links, ingen sidelæns rokken, når man scroller med fingeren, tekst der ikke
# skifter størrelse, når telefonen vendes, og større trykflader i indholdsstrimlen på touchskærme.
LAESEOPLEVELSE = """html{scroll-behavior:smooth;touch-action:manipulation;-webkit-text-size-adjust:100%;text-size-adjust:100%}
@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
.ark{overflow-x:clip}
.sektion,.kortnyt{scroll-margin-top:12px}
@media (pointer:coarse){.indhold a{padding:10px 0;margin:-10px 0}}
"""


def skrifter_html(fraktur: str, saet: str) -> str:
    """Skrifterne hostet på siden selv (site/fonts) og forudindlæst. Ellers Google Fonts som før."""
    mf = SKRIFT_DIR / "manifest.json"
    if not mf.exists():
        fonts = "&".join([FONT_BASE, FONT_FRAKTUR[fraktur], FONT_SAET[saet]])
        return ('<link rel="preconnect" href="https://fonts.googleapis.com">\n'
                '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
                f'<link href="https://fonts.googleapis.com/css2?{fonts}&display=swap" rel="stylesheet">')
    m = json.loads(mf.read_text(encoding="utf-8"))
    faces, preload = [], []
    for noegle in ("fraunces", fraktur, saet, "franklin"):
        forudindlaest = False
        for f in m["familier"].get(noegle, []):
            url = f'{SITE_BASE}fonts/{f["fil"]}'
            stretch = f'font-stretch:{f["stretch"]};' if f.get("stretch") else ""
            faces.append(f"@font-face{{font-family:'{f['familie']}';font-style:{f['stil']};font-weight:{f['vaegt']};"
                         f"{stretch}font-display:swap;src:url({url}) format('woff2');unicode-range:{f['unicode']}}}")
            if not forudindlaest and f["subset"] == "latin" and f["stil"] == "normal":
                preload.append(f'<link rel="preload" href="{url}" as="font" type="font/woff2" crossorigin>')
                forudindlaest = True
    return "\n".join(preload) + '\n<style id="skrifter">\n' + "\n".join(faces) + "\n</style>"


def html_hoved(titel: str, beskrivelse: str, fraktur: str, saet: str, designlog: str = "") -> str:
    return f"""<!DOCTYPE html>
<html lang="da">
<head>
{designlog}<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<meta name="theme-color" content="#FAF8F3" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#161615" media="(prefers-color-scheme: dark)">
<title>{e(titel)}</title>
<meta name="description" content="{e(beskrivelse)}">
{skrifter_html(fraktur, saet)}
<style id="avis-kerne">
{KERNE}</style>
<style id="laeseoplevelse">
{LAESEOPLEVELSE}</style>
</head>"""


def e(s) -> str:
    return html.escape(str(s or ""), quote=True)


def dansk_dato(d, med_ugedag=True) -> str:
    s = f"{d.day}. {MAANEDER[d.month - 1]} {d.year}"
    return f"{UGEDAGE[d.weekday()]} {s}" if med_ugedag else s


def kort_dato(d) -> str:
    return f"{d.day}. {MAANEDER[d.month - 1]}"


# ---------------------------------------------------------------- små dele

def kicker(h) -> str:
    over = ' <span class="overset">Overset i Danmark</span>' if h.get("overset") else ""
    return f'<p class="kicker">{e(h.get("kicker"))}{over}</p>'


def kildelinje(h, notits=False) -> str:
    kilder = h.get("kildeliste") or []
    dele = [f'<a href="{e(k["url"])}">{e(k["medie"])}</a> <span class="land">({e(k["land"])})</span>' for k in kilder]
    tekst = " · ".join(dele)
    if h.get("kildedato"):
        tekst += f", {e(h['kildedato'])}"
    if notits:
        return f'<p class="kilder">{tekst}</p>'
    ord_ = "Kilde" if len(kilder) == 1 else "Kilder"
    return f'<p class="kilder"><b>{ord_}</b>{tekst}</p>'


def afsnit_html(h, slut=False, faktaboks_efter=2) -> list[str]:
    ud = []
    afsnit = h.get("afsnit") or []
    for i, a in enumerate(afsnit):
        tekst = e(a.get("tekst"))
        maerke = a.get("maerke") if i > 0 else None
        if maerke in MAERKE:
            kl, navn = MAERKE[maerke]
            tekst = f'<span class="maerke {kl}">{navn}</span>{tekst}'
        if i == 0 and h.get("sted"):
            tekst = f'<span class="sted">{e(h["sted"])}</span> – {tekst}'
        cls = ' class="slut"' if slut and i == len(afsnit) - 1 else ""
        ud.append(f"<p{cls}>{tekst}</p>")
        if i + 1 == faktaboks_efter and h.get("faktaboks"):
            ud.append(faktaboks(h["faktaboks"]))
        if i + 1 == 1 and h.get("citat"):
            ud.append(citat(h["citat"]))
    if h.get("faktaboks") and len(afsnit) < faktaboks_efter:
        ud.append(faktaboks(h["faktaboks"]))
    return ud


def faktaboks(f) -> str:
    punkter = "".join(f"<li>{e(p)}</li>" for p in (f.get("punkter") or [])[:4])
    return (f'<aside class="faktaboks"><p class="faktaboks__titel">{e(f.get("titel"))}</p>'
            f"<ol>{punkter}</ol></aside>")


def citat(c) -> str:
    tekst = str(c.get("tekst") or "").strip().strip("»«\"")
    return f'<blockquote class="citat"><p>»{e(tekst)}«</p><cite>{e(c.get("kilde"))}</cite></blockquote>'


# ---------------------------------------------------------------- grafik

def _tal(v):
    m = re.search(r"-?\d[\d.]*(?:,\d+)?", str(v or "").replace(" ", ""))
    if not m:
        return None
    t = m.group(0)
    if "," in t:
        t = t.replace(".", "").replace(",", ".")
    elif "." in t and len(t.split(".")[-1]) == 3:
        t = t.replace(".", "")          # 1.500 er tusind-punktum
    try:
        return float(t)
    except ValueError:
        return None


def _fmt(v: float) -> str:
    if abs(v - round(v)) < 1e-9:
        return f"{int(round(v)):,}".replace(",", ".")
    return f"{v:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _ombryd(tekst, maks: int, linjer_maks: int = 9) -> list[str]:
    linjer, cur = [], ""
    for w in str(tekst or "").split():
        if cur and len(cur) + 1 + len(w) > maks:
            linjer.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        linjer.append(cur)
    if len(linjer) > linjer_maks:
        linjer = linjer[:linjer_maks]
        linjer[-1] = linjer[-1][:maks - 1].rstrip(" ,.;:–") + "…"
    return linjer or [""]


def _figur(g, svg: str) -> str:
    kilder = str(g.get("kilder") or "")
    flertal = "r" if ("," in kilder or " og " in kilder or "·" in kilder) else ""
    return (f'<figure class="grafik"><p class="grafik__titel">{e(g.get("titel"))}</p>'
            f'<p class="grafik__note">{e(g.get("note"))}</p>{svg}'
            f'<figcaption class="kredit">Grafik: Avisen · Kilde{flertal}: {e(kilder)}</figcaption></figure>')


def _visning(p, v) -> str:
    """Værdien som skrevet (»15,4 %«), hvis den er kort nok til at stå på grafen, ellers tallet."""
    raa = str(p.get("vaerdi") or "").strip()
    return raa if raa and len(raa) <= 12 else _fmt(v)


def _soejler(g) -> str:
    punkter = [p for p in g.get("punkter") or [] if p.get("etiket")][:6]
    vals = [_tal(p.get("vaerdi")) for p in punkter]
    if not punkter or any(v is None for v in vals) or max(vals) <= 0:
        return ""
    stjerne = [str(p["etiket"]).startswith("*") for p in punkter]
    if not any(stjerne):
        stjerne = [i == 0 for i in range(len(punkter))]      # som før: første søjle fremhæves
    mx, y, dele, aria = max(vals), 4, [], []
    for p, v, fremhaev in zip(punkter, vals, stjerne):
        etiket = str(p["etiket"]).lstrip("*").strip()
        visning = _visning(p, v)
        linjer = _ombryd(etiket, 27, 2)
        hoej = 22 if len(linjer) == 1 else 32
        for j, linje in enumerate(linjer):
            dele.append(f'<text x="0" y="{y + 15 + j * 13 - (5 if len(linjer) == 2 else 0)}">{e(linje)}</text>')
        bredde = max(2, round(300 * max(v, 0) / mx))
        by = y + 2 + (hoej - 22) // 2
        farve = "--graf-1" if fremhaev else "--graf-3"
        dele.append(f'<rect x="170" y="{by}" width="{bredde}" height="18" style="fill:var({farve})"/>')
        dele.append(f'<text x="{176 + bredde}" y="{by + 13}" class="vaerdi">{e(visning)}</text>')
        aria.append(f"{etiket}: {visning}")
        y += hoej + 12
    return f'<svg viewBox="0 0 560 {y - 8}" role="img" aria-label="{e(". ".join(aria))}.">{"".join(dele)}</svg>'


def _tidslinje(g) -> str:
    punkter = [p for p in g.get("punkter") or [] if p.get("etiket")][:6]
    if len(punkter) < 2:
        return ""
    y, raekker = 14, []
    for p in punkter:
        linjer = _ombryd(p.get("tekst"), 50, 3)
        raekker.append((y, p, linjer))
        y += 30 + 13 * (len(linjer) - 1)
    sidst_y, _, sidst_l = raekker[-1]
    hoejde = sidst_y + 13 * (len(sidst_l) - 1) + 12
    dele = [f'<line x1="6" y1="10" x2="6" y2="{hoejde - 8}" style="stroke:var(--linje);stroke-width:2"/>']
    aria = []
    for i, (ry, p, linjer) in enumerate(raekker):
        sidst = i == len(raekker) - 1
        tk = ' class="vaerdi"' if sidst else ""
        dele.append(f'<circle cx="6" cy="{ry}" r="{7 if sidst else 5}" style="fill:var({"--graf-2" if sidst else "--graf-1"})"/>')
        dele.append(f'<text x="20" y="{ry + 4}" class="vaerdi">{e(p["etiket"])}</text>')
        for j, linje in enumerate(linjer):
            dele.append(f'<text x="96" y="{ry + 4 + 13 * j}"{tk}>{e(linje)}</text>')
        aria.append(f'{p["etiket"]}: {p.get("tekst", "")}')
    return f'<svg viewBox="0 0 440 {hoejde}" role="img" aria-label="Tidslinje. {e(". ".join(aria))}.">{"".join(dele)}</svg>'


def _stablet(g) -> str:
    """Én vandret bjælke delt i blokke (mandater, stemmer, andele), evt. med en stiplet grænse."""
    punkter = [p for p in g.get("punkter") or [] if p.get("etiket")][:5]
    vals = [_tal(p.get("vaerdi")) for p in punkter]
    if len(punkter) < 2 or any(v is None or v < 0 for v in vals) or sum(vals) <= 0:
        return ""
    total, x = sum(vals), 0.0
    farver = ["--graf-1", "--graf-2", "--graf-3", "--graf-4", "--graf-3"]
    blokke, aria, etiketter = [], [], []
    for i, (p, v) in enumerate(zip(punkter, vals)):
        bredde = 600 * v / total
        blokke.append(f'<rect x="{x:.0f}" y="22" width="{max(bredde - 1, 1):.0f}" height="30" style="fill:var({farver[i]})"/>')
        visning = _visning(p, v)
        sidst = i == len(punkter) - 1
        if i == 0:
            ax, anker = x, ""
        elif sidst:
            ax, anker = 600.0, ' text-anchor="end"'
        else:
            ax, anker = x + bredde / 2, ' text-anchor="middle"'
        etiketter.append((ax, anker, visning, str(p["etiket"]), farver[i]))
        aria.append(f'{p["etiket"]}: {visning}')
        x += bredde

    def spaend(ax, anker, tekst):
        w = len(tekst) * 6.4
        return {"": (ax, ax + w), ' text-anchor="end"': (ax - w, ax)}.get(anker, (ax - w / 2, ax + w / 2))

    spaend_liste = [spaend(ax, a, max(vis, et, key=len)) for ax, a, vis, et, _ in etiketter]
    overlap = any(spaend_liste[i][1] + 8 > spaend_liste[i + 1][0] for i in range(len(spaend_liste) - 1))
    dele = list(blokke)
    if not overlap:
        for ax, anker, vis, et, _ in etiketter:
            dele.append(f'<text x="{ax:.0f}" y="76" class="vaerdi"{anker}>{e(vis)}</text>'
                        f'<text x="{ax:.0f}" y="91"{anker}>{e(et)}</text>')
        hoejde = 96
    else:                                  # smalle blokke: forklaring under bjælken i stedet
        lx, ly = 0.0, 76
        for _, _, vis, et, farve in etiketter:
            tekst = f"{et} {vis}"
            w = 16 + len(tekst) * 6.2
            if lx > 0 and lx + w > 600:
                lx, ly = 0.0, ly + 18
            dele.append(f'<rect x="{lx:.0f}" y="{ly - 9}" width="10" height="10" style="fill:var({farve})"/>'
                        f'<text x="{lx + 14:.0f}" y="{ly}">{e(et)} <tspan class="vaerdi">{e(vis)}</tspan></text>')
            lx += w + 14
        hoejde = ly + 6
    if g.get("graense"):
        gx = 600 * float(g["graense"]) / total
        tekst = g.get("graense_tekst") or _fmt(float(g["graense"]))
        tx, anker = (gx + 4, "") if gx < 470 else (gx - 4, ' text-anchor="end"')
        dele.append(f'<line x1="{gx:.0f}" y1="14" x2="{gx:.0f}" y2="60" style="stroke:var(--blaek);stroke-width:1.5;stroke-dasharray:3 3"/>'
                    f'<text x="{tx:.0f}" y="12"{anker}>{e(tekst)}</text>')
        aria.append(str(tekst))
    return f'<svg viewBox="0 0 600 {hoejde}" role="img" aria-label="{e(". ".join(aria))}.">{"".join(dele)}</svg>'


def _fri_grafik(g) -> str:
    """Grafik tegnet af Claude selv (kort, kurve, prikker), renset til sikre former og grafikkens farver."""
    vb = g.get("viewbox") or "0 0 600 300"
    if not re.fullmatch(r"0 0 [0-9]{2,4} [0-9]{2,4}", vb):
        vb = "0 0 600 300"
    indre = rens_svg(g.get("svg", ""), "grafik")
    if not indre:
        return ""
    aria = g.get("beskrivelse") or f'{g.get("titel", "")}. {g.get("note", "")}'
    return f'<svg viewBox="{vb}" role="img" aria-label="{e(aria)}">{indre}</svg>'


GRAFIKTYPER = {"soejler": _soejler, "tidslinje": _tidslinje, "stablet": _stablet, "svg": _fri_grafik}


def grafik(g) -> str:
    if not g:
        return ""
    svg = GRAFIKTYPER.get(g.get("type"), _tidslinje)(g)
    return _figur(g, svg) if svg else ""


# ---------------------------------------------------------------- SVG fra Claude renses grundigt

GEOMETRI = {"d", "cx", "cy", "r", "rx", "ry", "x", "y", "width", "height", "x1", "y1", "x2", "y2", "points", "transform"}
PROFILER = {
    "tegning": {"tags": {"g", "path", "circle", "ellipse", "rect", "line", "polyline", "polygon"},
                "attr": GEOMETRI | {"class", "filter", "style"},
                "klasser": {"flader", "streg", "vand", "f-graa", "f-blaa", "f-roed", "f-okker", "f-groen", "f-moerk", "f-hvid"},
                "stil": re.compile(r"^stroke-width:\s*[0-9.]+$")},
    "grafik": {"tags": {"g", "path", "circle", "ellipse", "rect", "line", "polyline", "polygon", "text", "tspan"},
               "attr": GEOMETRI | {"class", "style", "text-anchor", "dx", "dy"},
               "klasser": {"vaerdi"},
               "stil": re.compile(r"^(fill|stroke|stroke-width|stroke-dasharray|opacity|fill-opacity)\s*:\s*"
                                  r"(var\(--(graf-[1-4]|blaek|blaek-bloed|blaek-svag|linje|papir)\)|none|[0-9.]+(\s+[0-9.]+)*)$")},
}


def _rens(el: ET.Element, profil: dict, filter_id: str) -> str:
    tag = el.tag.split("}")[-1]
    if tag not in profil["tags"]:
        return ""
    attrs = []
    for k, v in el.attrib.items():
        k = k.split("}")[-1]
        if k not in profil["attr"]:
            continue
        if k == "class":
            v = " ".join(c for c in v.split() if c in profil["klasser"])
            if not v:
                continue
        elif k == "filter":
            v = f"url(#{filter_id})"
        elif k == "style":
            v = ";".join(d.strip() for d in v.split(";") if profil["stil"].match(d.strip()))
            if not v:
                continue
        elif k == "text-anchor":
            if v not in ("start", "middle", "end"):
                continue
        elif k in {"d", "points", "transform"}:
            if not re.fullmatch(r"[0-9a-zA-Z .,\-()]*", v):
                continue
        elif not re.fullmatch(r"-?[0-9.]+%?", v):
            continue
        attrs.append(f'{k}="{e(v)}"')
    tekst = tag in ("text", "tspan")
    indre = e(el.text) if tekst and el.text else ""
    for c in el:
        indre += _rens(c, profil, filter_id)
        if tekst and c.tail:
            indre += e(c.tail)
    a = (" " + " ".join(attrs)) if attrs else ""
    return f"<{tag}{a}>{indre}</{tag}>" if indre else f"<{tag}{a}/>"


def rens_svg(svg: str, profil: str, filter_id: str = "") -> str:
    try:
        rod = ET.fromstring(f'<svg xmlns="http://www.w3.org/2000/svg">{svg}</svg>')
    except ET.ParseError:
        return ""
    indre = "".join(_rens(c, PROFILER[profil], filter_id) for c in rod)
    return indre if indre.count("<") >= 3 else ""


def tegning(t, nr: int, lille: bool) -> str:
    if not t or not t.get("svg"):
        return ""
    vb = t.get("viewbox") or "0 0 300 220"
    if not re.fullmatch(r"0 0 [0-9]{2,4} [0-9]{2,4}", vb):
        vb = "0 0 300 220"
    fid = f"skitse-{nr}"
    indre = rens_svg(t["svg"], "tegning", fid)
    if not indre:
        return ""
    defs = (f'<defs><filter id="{fid}" x="-5%" y="-5%" width="110%" height="110%"><feTurbulence type="fractalNoise" '
            f'baseFrequency="0.035" numOctaves="2" seed="4"/><feDisplacementMap in="SourceGraphic" scale="2.4"/></filter></defs>')
    kl = "tegning tegning--lille" if lille else "tegning"
    return (f'<figure class="{kl}"><svg viewBox="{vb}" role="img" aria-label="{e(t.get("beskrivelse"))}">{defs}{indre}</svg>'
            f'<figcaption>{e(t.get("billedtekst"))}<span class="kredit">Tegning: Avisen</span></figcaption></figure>')


# ---------------------------------------------------------------- historier

def artikel(h, felt: int, tag="article", attrs="", tegn_nr=0) -> str:
    niv = h.get("niveau", "T3")
    rk = "rubrik--t2" if niv in ("T1", "T2") else "rubrik--t3"
    dele = [kicker(h), f'<h3 class="rubrik {rk}">{e(h.get("rubrik"))}</h3>']
    if h.get("grafik") and niv in ("T1", "T2") and felt >= 6:
        dele.append(grafik(h["grafik"]))
    if h.get("tegning"):
        dele.append(tegning(h["tegning"], tegn_nr, lille=felt < 12))
    tekst = afsnit_html(h)
    if felt >= 12:
        dele.append('<div class="spalter-3">' + "".join(tekst) + "</div>")
    elif felt >= 8 and niv in ("T1", "T2"):
        dele.append('<div class="spalter-2">' + "".join(tekst) + "</div>")
    else:
        dele.extend(tekst)
    dele.append(kildelinje(h))
    return f"<{tag}{attrs}>" + "".join(dele) + f"</{tag}>"


def top(h, forside: str, kl="omr-top", tegn_nr=0) -> str:
    banner = forside == "B"
    rk = "rubrik--banner" if banner else ("rubrik--t2" if forside == "E" else "rubrik--t1")
    if forside == "C":
        rk += " rubrik--centreret"
    figur = grafik(h.get("grafik")) or tegning(h.get("tegning"), tegn_nr, lille=False)
    tekst = "".join(afsnit_html(h, slut=(kl == "omr-top")))
    dele = [kicker(h), f'<h2 class="rubrik {rk}">{e(h.get("rubrik"))}</h2>']
    if forside == "B":
        dele.append(f'<div class="top-delt">{figur}<div>{tekst}</div></div>')
    elif forside == "F":
        dele.append(f'<div class="top-delt top-delt--omvendt">{figur}<div>{tekst}</div></div>')
    elif forside == "E":
        dele.append(figur + tekst)
    else:
        dele.append(figur + f'<div class="spalter-2">{tekst}</div>')
    dele.append(kildelinje(h))
    return f'<article class="{kl}">' + "".join(dele) + "</article>"


def side(h, tegn_nr=0) -> str:
    dele = [kicker(h), f'<h2 class="rubrik rubrik--t2">{e(h.get("rubrik"))}</h2>']
    if h.get("tegning"):
        dele.append(tegning(h["tegning"], tegn_nr, lille=True))
    dele += afsnit_html(h)
    dele.append(kildelinje(h))
    return '<article class="omr-side">' + "".join(dele) + "</article>"


def kortnyt(notitser, titel: str, variant: str) -> str:
    kl = {"vandret": " kortnyt--vandret", "to": " kortnyt--to-spalter"}.get(variant, "")
    dele = []
    for n in notitser:
        tekst = " ".join(a.get("tekst", "") for a in (n.get("afsnit") or []))
        dele.append(f'<article class="notits"><h3 class="rubrik rubrik--t4">{e(n.get("rubrik"))}</h3>'
                    f"<p>{e(tekst)}</p>{kildelinje(n, notits=True)}</article>")
    return (f'<aside class="omr-rail kortnyt{kl}" id="kortnyt"><h2 class="kortnyt__titel">{e(titel)}</h2>'
            f'<div class="kortnyt__liste">{"".join(dele)}</div></aside>')


# ---------------------------------------------------------------- sektionsmoduler

def modul_html(modul: str, hist: list, tegn) -> str:
    def a(h, felt):
        return artikel(h, felt, attrs=f' class="s-{felt}"', tegn_nr=tegn())
    if modul == "M1":
        return '<div class="gitter">' + a(hist[0], 8) + a(hist[1], 4) + "</div>"
    if modul == "M2":
        return '<div class="gitter">' + "".join(a(h, 4) for h in hist[:3]) + "</div>"
    if modul == "M3":
        return '<div class="gitter">' + a(hist[0], 6) + a(hist[1], 6) + "</div>"
    if modul == "M5":
        return '<div class="gitter">' + "".join(a(h, 3) for h in hist[:4]) + "</div>"
    if modul == "M6":
        return '<div class="gitter">' + a(hist[0], 12) + "</div>"
    if modul == "M4":
        hoejre = (artikel(hist[1], 6, tegn_nr=tegn())
                  + artikel(hist[2], 6, attrs=' style="margin-top:22px;padding-top:20px;border-top:1px solid var(--linje)"', tegn_nr=tegn()))
        return '<div class="gitter">' + a(hist[0], 6) + f'<div class="s-6">{hoejre}</div></div>'
    raise ValueError(modul)


MODUL_ANTAL = {"M1": 2, "M2": 3, "M3": 2, "M4": 3, "M5": 4, "M6": 1}


def sektion(sid: str, navn: str, bogstav: str, hist: list, moduler: list[str], tegn) -> str:
    rest = list(hist)
    raekker = []
    for m in moduler:
        n = MODUL_ANTAL[m]
        raekker.append(modul_html(m, rest[:n], tegn))
        rest = rest[n:]
    antal = len(hist)
    return (f'<section class="sektion" id="{sid}"><header class="sektion__hoved"><h2 class="sektion__navn">{navn}</h2>'
            f'<span class="sektion__info">Sektion {bogstav} · {antal} {"historie" if antal == 1 else "historier"}</span></header>'
            + "".join(raekker) + "</section>")


# ---------------------------------------------------------------- hele avisen

def avis(ud: dict, arkiv_link: str) -> str:
    d = ud["dato_obj"]
    design = ud["design"]
    navn = ud["navn"]
    nr = ud["nr"]
    forside = design["forside"]
    hist = ud["historier"]
    tegn_taeller = iter(range(1, 100))
    tegn = lambda: next(tegn_taeller)  # noqa: E731

    t1 = [h for h in hist if h["niveau"] == "T1"]
    f_side = [h for h in hist if h["sektion"] == "forside" and h["niveau"] == "T2"]
    notitser = [h for h in hist if h["niveau"] == "T4"]
    sek = {s: [h for h in hist if h["sektion"] == s and h["niveau"] in ("T2", "T3")] for s in ("norden", "europa", "verden")}

    antal_hist = len(hist)
    lande = sorted({k["land"] for h in hist for k in h.get("kildeliste", [])})
    kilder = {k["url"] for h in hist for k in h.get("kildeliste", [])}
    L = f"{len(lande)} {'land' if len(lande) == 1 else 'lande'}"
    status = f"{antal_hist} historier · {L}"
    dato_lang = dansk_dato(d)

    # avishoved
    hv = design["hoved"]
    motto = ud.get("motto") or "Verden set fra Norden"
    if hv == "H1":
        if ud.get("dagens_tal"):
            hoejre = f'<b>Dagens tal</b><br>{e(ud["dagens_tal"])}'
        else:
            hoejre = f"<b>I dag</b><br>{antal_hist} historier<br>{len(kilder)} kilder · {L}"
        top_html = (f'<div class="hoved__top"><div class="oere oere--v"><span class="citat-oere">»{e(motto.strip("»«"))}«</span></div>'
                    f'<h1 class="hoved__navn">{e(navn)}</h1><div class="oere oere--h">{hoejre}</div></div>')
        linje = f"<span>Årg. I · Nr. {nr}</span><span>København, {dato_lang}</span><span>{status}</span>"
    elif hv == "H2":
        top_html = (f'<div class="hoved__top"><div><h1 class="hoved__navn">{e(navn)}</h1>'
                    f'<p class="hoved__motto">{e(motto.strip("»«"))}</p></div></div>')
        linje = f"<span>Årg. I · Nr. {nr}</span><span>København, {dato_lang}</span><span>{status}</span>"
    elif hv == "H3":
        top_html = (f'<div class="hoved__top"><div><h1 class="hoved__navn">{e(navn)}</h1>'
                    f'<p class="hoved__motto">{e(motto.strip("»«"))}</p></div>'
                    f'<div class="datoboks"><span class="datoboks__dag">{UGEDAGE[d.weekday()].capitalize()}</span>{dansk_dato(d, False)}</div></div>')
        linje = f"<span>Årg. I · Nr. {nr}</span><span>København</span><span>{status}</span>"
    else:
        top_html = f'<div class="hoved__top"><h1 class="hoved__navn">{e(navn)}</h1></div>'
        linje = f"<span>Årg. I · Nr. {nr}</span><span>København, {dato_lang}</span><span>»{e(motto.strip('»«'))}«</span>"
    hoved = (f'<header class="hoved {HOVED_KLASSE[hv]}">{top_html}<div class="datolinje">{linje}</div>'
             f'<div class="traad"></div></header>')

    nav = ['<b>I dag</b>']
    for sid, sn in (("norden", "Norden"), ("europa", "Europa"), ("verden", "Verden")):
        if sek[sid]:
            nav.append(f'<a href="#{sid}">{sn} <span class="antal">{len(sek[sid])}</span></a>')
    if notitser:
        nav.append(f'<a href="#kortnyt">{e(ud.get("kortnyt_titel") or "Kort nyt")} <span class="antal">{len(notitser)}</span></a>')
    nav_html = f'<nav class="indhold">{"".join(nav)}</nav>'

    # forside: rækkefølge top → top2 → side → rail
    fs = [top(t1[0], forside, tegn_nr=tegn())]
    if forside == "E" and len(t1) > 1:
        fs.append(top(t1[1], forside, kl="omr-top2", tegn_nr=tegn()))
    if forside in ("A", "C", "D", "F") and f_side:
        fs.append(side(f_side[0], tegn_nr=tegn()))
    variant = "vandret" if forside in ("B", "E") else ("to" if forside == "F" else "")
    rail = notitser[:4] if variant == "vandret" else notitser
    if rail:
        fs.append(kortnyt(rail, ud.get("kortnyt_titel") or "Kort nyt", variant))
    forside_html = f'<section class="forside forside--{forside.lower()} gitter" aria-label="Forside">{"".join(fs)}</section>'

    sektioner = []
    for sid, sn, b in (("norden", "Norden", "B"), ("europa", "Europa", "C"), ("verden", "Verden", "D")):
        if sek[sid]:
            sektioner.append(sektion(sid, sn, b, sek[sid], design["moduler"][sid], tegn))

    kolofon = (f'<footer class="kolofon"><div class="traad"></div><p class="kolofon__navn">{e(navn)}</p>'
               f"<p>Nr. {nr} · Årgang I · {dato_lang[0].upper() + dato_lang[1:]}</p>"
               f"<p>Udgaven bygger på {len(kilder)} {'kilde' if len(kilder) == 1 else 'kilder'} fra {L}: {e(liste_dansk(lande))}.</p>"
               '<p><span class="maerke maerke--bekraeftet">Bekræftet</span><span class="maerke maerke--paastand">Parternes udlægning</span>'
               '<span class="maerke maerke--uvist">Uvist</span></p>'
               f'<p><a href="{e(arkiv_link)}">Tidligere udgaver</a></p></footer>')

    body_kl = f'avis saet-{design["saet"]} fraktur-{design["fraktur"]}' + (" margen-lige" if design["margen"] == "lige" else "")
    titel = f"{navn} – Nr. {nr} – {dato_lang}"
    mods = " | ".join(f'{n.capitalize()}:{"+".join(m)}' for n, m in design["moduler"].items() if sek.get(n))
    designlog = (f'<!-- DESIGNLOG: navn="{navn}"; nr={nr}; dato={d.isoformat()}; hoved={hv}; fraktur={design["fraktur"]}; '
                 f'saet={design["saet"]}; forside={forside}; moduler="{mods}"; margen={design["margen"]} -->')
    beskrivelse = "En personlig morgenavis på dansk med dagens vigtigste nyheder fra Norden, Europa og verden, med kildelinks og mærker for bekræftet, påstået og uvist."

    return f"""{html_hoved(titel, beskrivelse, design["fraktur"], design["saet"], designlog + chr(10))}
<body class="{body_kl}">
<div class="ark">
{hoved}
{nav_html}
<main>
{forside_html}
{"".join(sektioner)}
</main>
{kolofon}
</div>
</body>
</html>
"""


def liste_dansk(x: list[str]) -> str:
    if len(x) <= 1:
        return "".join(x)
    return ", ".join(x[:-1]) + " og " + x[-1]


def arkiv_side(udgaver: list[dict]) -> str:
    """Arkivside i samme udtryk: kompakt avishoved og en liste over udgaver."""
    raekker = []
    for u in udgaver:
        raekker.append(f'<article class="notits"><h3 class="rubrik rubrik--t4"><a href="{e(u["fil"])}">{e(u["navn"])} – Nr. {u["nr"]}</a></h3>'
                       f'<p>{e(u["dato_tekst"])}. {e(u.get("top", ""))}</p></article>')
    return f"""{html_hoved("Morgenavisen – arkiv", "Alle udgaver af morgenavisen.", "maguntia", "redaktion")}
<body class="avis saet-redaktion fraktur-maguntia">
<div class="ark">
<header class="hoved hoved--kompakt"><div class="hoved__top"><h1 class="hoved__navn">Arkivet</h1></div>
<div class="datolinje"><span>Morgenavisen</span><span>Alle udgaver</span><span>{len(udgaver)} udgaver</span></div><div class="traad"></div></header>
<main>
<section class="sektion"><header class="sektion__hoved"><h2 class="sektion__navn">Tidligere udgaver</h2><span class="sektion__info"><a href="../">Dagens avis</a></span></header>
<div class="kortnyt kortnyt--to-spalter"><div class="kortnyt__liste">{"".join(raekker)}</div></div>
</section>
</main>
<footer class="kolofon"><div class="traad"></div><p class="kolofon__navn">Morgenavisen</p><p><a href="../">Dagens avis</a></p></footer>
</div>
</body>
</html>
"""
