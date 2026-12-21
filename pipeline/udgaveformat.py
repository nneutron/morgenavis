"""Læser udgavens tekstformat (udgave.md), som Claude skriver hver morgen.

Formatet er lavet til at være kort at skrive (færre tokens end JSON) og svært at lave fejl i:

    navne: Østersøens Budstikke | Baltisk Tidende
    forside: A
    motto: Verden set fra Norden
    dagens tal: 61 mandater kræves for flertal i Knesset

    === T1
    kicker: Libanon · Magtkamp
    rubrik: Hizbollah fylder Beiruts centrum …
    sted: Beirut
    kilder: n12 n40
    faktaboks: Det kræver Hizbollah
    - Første punkt
    grafik: tidslinje | Titel | Note | Euronews, AP
    - Marts | Regeringen forbyder …

    Første afsnit …

    [bekræftet] Andet afsnit …

Se CLAUDE.md for hele beskrivelsen.
"""

from __future__ import annotations

import re

HOVEDFELTER = {"navne": "navne", "navn": "navne", "forside": "forside", "saet": "saet", "sæt": "saet",
               "motto": "motto", "dagens tal": "dagens_tal", "kort nyt": "kortnyt_titel", "dato": "dato", "nr": "nr"}
FELTER = ("kicker", "rubrik", "sted", "kilder", "kilde", "faktaboks", "citat", "grafik", "tegning")
MAERKER = {"bekræftet": "bekraeftet", "bekraeftet": "bekraeftet", "påstand": "paastand", "paastand": "paastand",
           "parternes udlægning": "paastand", "uvist": "uvist"}
SEKTIONER = ("forside", "norden", "europa", "verden", "kortnyt")
GRAFIKTYPER = {"søjler": "soejler", "soejler": "soejler", "sojler": "soejler", "tidslinje": "tidslinje",
               "stablet": "stablet", "svg": "svg"}

FELT_RE = re.compile(r"^(" + "|".join(FELTER) + r")\s*:\s*(.*)$", re.IGNORECASE)
MAERKE_RE = re.compile(r"^\[(" + "|".join(MAERKER) + r")\]\s*", re.IGNORECASE)


class FormatFejl(ValueError):
    pass


def _dele(v: str) -> list[str]:
    return [d.strip() for d in v.split("|")]


def _hoved(linje: str, nr: int) -> dict:
    h = {"niveau": None, "sektion": None, "omraade": None, "overset": False}
    for tok in linje.strip("= ").replace(",", " ").split():
        t = tok.lower()
        if re.fullmatch(r"t[1-4]", t):
            h["niveau"] = t.upper()
        elif t == "overset":
            h["overset"] = True
        elif t in SEKTIONER:
            if h["sektion"] == "forside" and t in ("norden", "europa", "verden"):
                h["omraade"] = t
            elif h["sektion"] is None:
                h["sektion"] = t
            else:
                h["omraade"] = t
        else:
            raise FormatFejl(f"Historie {nr}: ukendt ord »{tok}« i linjen »{linje.strip()}«")
    if not h["niveau"]:
        raise FormatFejl(f"Historie {nr}: mangler niveau (T1–T4) i »{linje.strip()}«")
    return h


def _felt(h: dict, navn: str, vaerdi: str, nr: int) -> str | None:
    """Gemmer et felt og returnerer navnet på en liste eller SVG-blok, der følger efter."""
    if navn == "kilder":
        h["kilder"] += [k for k in re.split(r"[\s,]+", vaerdi) if k]
    elif navn == "kilde":
        d = _dele(vaerdi)
        if len(d) < 3:
            raise FormatFejl(f"Historie {nr}: kilde skal være »Medie | Land | link | ÅÅÅÅ-MM-DD«")
        h["kilder"].append({"medie": d[0], "land": d[1], "url": d[2], "dato": d[3] if len(d) > 3 else ""})
    elif navn == "faktaboks":
        h["faktaboks"] = {"titel": vaerdi, "punkter": []}
        return "faktaboks"
    elif navn == "citat":
        d = _dele(vaerdi)
        h["citat"] = {"tekst": d[0].strip("»«\" "), "kilde": d[1] if len(d) > 1 else ""}
    elif navn == "grafik":
        d = _dele(vaerdi) + [""] * 6
        typ = GRAFIKTYPER.get(d[0].lower())
        if not typ:
            raise FormatFejl(f"Historie {nr}: ukendt grafiktype »{d[0]}« (søjler, tidslinje, stablet eller svg)")
        h["grafik"] = {"type": typ, "titel": d[1], "note": d[2], "kilder": d[3], "punkter": [], "svg": ""}
        if typ == "stablet" and d[4]:
            m = re.match(r"\s*([\d.,]+)\s*=?\s*(.*)", d[4])
            if m:
                h["grafik"]["graense"] = float(m.group(1).replace(",", "."))
                h["grafik"]["graense_tekst"] = m.group(2) or m.group(1)
        if typ == "svg":
            h["grafik"]["viewbox"] = d[4] or "0 0 600 300"
            h["grafik"]["beskrivelse"] = d[5]
            return "grafik_svg"
        return "grafik"
    elif navn == "tegning":
        d = _dele(vaerdi) + ["", "", ""]
        h["tegning"] = {"viewbox": d[0] or "0 0 300 220", "beskrivelse": d[1], "billedtekst": d[2], "svg": ""}
        return "tegning"
    else:
        h[navn] = vaerdi
    return None


def laes(tekst: str) -> dict:
    hoved: dict = {}
    historier: list[dict] = []
    h = None
    blok = None        # aktiv liste eller SVG-blok
    i_tekst = False    # er vi nået til brødteksten?
    afsnit: list[str] = []

    def luk_afsnit():
        if h is not None and afsnit:
            linje = " ".join(s.strip() for s in afsnit).strip()
            m = MAERKE_RE.match(linje)
            maerke = MAERKER[m.group(1).lower()] if m else None
            h["afsnit"].append({"maerke": maerke, "tekst": linje[m.end():].strip() if m else linje})
        afsnit.clear()

    for raa in tekst.splitlines():
        linje = raa.rstrip()
        s = linje.strip()
        if s.startswith("==="):
            luk_afsnit()
            h = {**_hoved(s, len(historier) + 1), "kicker": "", "rubrik": "", "sted": "", "kilder": [],
                 "afsnit": [], "faktaboks": None, "citat": None, "grafik": None, "tegning": None}
            historier.append(h)
            blok, i_tekst = None, False
            continue
        if h is None:
            if ":" in s:
                k, _, v = s.partition(":")
                k = HOVEDFELTER.get(k.strip().lower())
                if k == "navne":
                    hoved["navneforslag"] = _dele(v)
                elif k:
                    hoved[k] = v.strip()
            continue
        if not i_tekst:
            if not s:
                blok = None
                continue
            if blok in ("tegning", "grafik_svg"):
                maal = h["tegning"] if blok == "tegning" else h["grafik"]
                # SVG-linjer starter med »<«; en lang sti må gerne fortsætte på næste linje
                if s.startswith("<") or (maal["svg"] and not maal["svg"].endswith(">")):
                    maal["svg"] += ("" if s.startswith("<") else " ") + s
                    continue
            if s.startswith("- ") and blok in ("faktaboks", "grafik"):
                v = s[2:].strip()
                if blok == "faktaboks":
                    h["faktaboks"]["punkter"].append(v)
                else:
                    d = _dele(v)
                    h["grafik"]["punkter"].append({"etiket": d[0], "tekst": d[1] if len(d) > 1 else "",
                                                   "vaerdi": d[1] if len(d) > 1 else ""})
                continue
            m = FELT_RE.match(s)
            if m:
                blok = _felt(h, m.group(1).lower(), m.group(2).strip(), len(historier))
                continue
            i_tekst = True
        if not afsnit and (m := FELT_RE.match(s)) and m.group(1).lower() in ("kilder", "kilde"):
            _felt(h, m.group(1).lower(), m.group(2).strip(), len(historier))
            continue
        if not s:
            luk_afsnit()
        else:
            afsnit.append(s)
    luk_afsnit()
    hoved["historier"] = historier
    return hoved
