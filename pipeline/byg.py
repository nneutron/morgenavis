#!/usr/bin/env python3
"""Sætter dagens udgave op ud fra en indholdsfil (JSON), som Claude har skrevet.

Claude skriver kun indholdet: historier, rubrikker, tekst, kilder, grafikdata og evt. tegninger.
Scriptet nummererer udgaven, tjekker navnet mod tidligere navne, vælger dagens design efter
designguidens variationsregler (afsnit 14) og bygger HTML med kerne-CSS'en uændret.

    python pipeline/byg.py udgave.json            # bygger og gemmer i site/
    python pipeline/byg.py udgave.json --tjek     # tjekker kun indholdet og viser advarsler
    python pipeline/byg.py --mock                 # testudgave fra pipeline/testdata/mock.json til /tmp

Kun Pythons standardbibliotek bruges.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import render

ROOT = Path(__file__).resolve().parent.parent
PIPE = ROOT / "pipeline"
SITE = ROOT / "site"
DATA = SITE / "data"
ARKIV = SITE / "arkiv"
TZ = ZoneInfo("Europe/Copenhagen")
PAGES_URL = "https://nneutron.github.io/morgenavis/"

SEKTIONER = ("norden", "europa", "verden")
UGEDAGS_FORSIDE = ["A", "C", "D", "F", "A", "E", "B"]
MODUL_PLANER = {
    1: [["M6"]],
    2: [["M1"], ["M3"]],
    3: [["M4"], ["M2"]],
    4: [["M1", "M3"], ["M5"], ["M3", "M3"], ["M3", "M1"]],
    5: [["M4", "M3"], ["M2", "M1"], ["M1", "M2"], ["M3", "M4"]],
    6: [["M4", "M2"], ["M2", "M4"], ["M1", "M5"], ["M3", "M5"], ["M2", "M2"]],
}


# ---------------------------------------------------------------- historik

def tidligere_udgaver(foer: str) -> list[dict]:
    ud = []
    for f in sorted(DATA.glob("*.json")):
        if f.name == "navne.json":
            continue
        u = json.loads(f.read_text(encoding="utf-8"))
        if u.get("dato", "") < foer:
            ud.append(u)
    return sorted(ud, key=lambda u: u["dato"])


def brugte_navne(udgaver) -> set[str]:
    navne = {u.get("navn", "") for u in udgaver}
    f = DATA / "navne.json"
    if f.exists():
        navne |= set(json.loads(f.read_text(encoding="utf-8")))
    return {n.strip().lower() for n in navne if n}


# ---------------------------------------------------------------- design (designguidens afsnit 14)

def ord_antal(h) -> int:
    return sum(len(str(a.get("tekst", "")).split()) for a in h.get("afsnit") or [])


def vaelg_design(forrige: dict, forslag: str, d: date, navn: str, sek: dict, antal_t1: int) -> dict:
    fr = forrige or {}
    raekke = d.toordinal()

    kandidater = [forslag] + UGEDAGS_FORSIDE[d.weekday():] + UGEDAGS_FORSIDE[:d.weekday()] + list("ADCFB")
    forside = next(f for f in kandidater if f in "ABCDEF" and f != fr.get("forside") and (f != "E" or antal_t1 >= 2))

    if forside == "B":
        hoveder = ["H4", "H1", "H2", "H3"]
    else:
        hoveder = ["H1", "H2", "H3", "H4"]
        hoveder = hoveder[raekke % 4:] + hoveder[:raekke % 4]
    hoved = next(h for h in hoveder if h != fr.get("hoved") and not (h == "H1" and len(navn) > 18))

    fraktur = "cook" if fr.get("fraktur") == "maguntia" else "maguntia"
    if d.weekday() >= 5:
        saet_valg = ["soendag", "caslon", "redaktion"]
    else:
        saet_valg = ["redaktion", "caslon", "arkiv"]
        saet_valg = saet_valg[raekke % 3:] + saet_valg[:raekke % 3]
    saet = next(s for s in saet_valg if s != fr.get("saet"))
    margen = "lige" if fr.get("margen") != "lige" else "venstre"

    moduler, forrige_foerste, m6_brugt = {}, None, False
    for i, sid in enumerate(SEKTIONER):
        hist = sek.get(sid) or []
        if not hist:
            continue
        planer = MODUL_PLANER[min(len(hist), 6)]
        skift = (raekke + i) % len(planer)
        planer = planer[skift:] + planer[:skift]
        valgt = None
        for p in planer:
            if p[0] == forrige_foerste and len(planer) > 1:
                continue
            if "M6" in p and m6_brugt and len(planer) > 1:
                continue
            if "M5" in p:
                start = sum(render.MODUL_ANTAL[m] for m in p[:p.index("M5")])
                if any(h["niveau"] != "T3" or ord_antal(h) > 140 for h in hist[start:start + 4]):
                    continue
            valgt = p
            break
        valgt = valgt or planer[0]
        m6_brugt = m6_brugt or "M6" in valgt
        moduler[sid] = valgt
        forrige_foerste = valgt[0]
    return {"forside": forside, "hoved": hoved, "fraktur": fraktur, "saet": saet, "margen": margen, "moduler": moduler}


# ---------------------------------------------------------------- indhold

def normaliser(raw: dict, d: date) -> tuple[list[dict], list[str]]:
    """Retter det, der kan rettes, og returnerer advarsler om resten."""
    adv = []
    gaar = d - timedelta(days=1)
    historier = []
    for i, h in enumerate(raw.get("historier") or [], 1):
        h = dict(h)
        navn = h.get("rubrik") or f"historie {i}"
        niv = h.get("niveau")
        if niv not in ("T1", "T2", "T3", "T4"):
            adv.append(f"{navn}: ukendt niveau {niv!r}, sat til T3")
            niv = h["niveau"] = "T3"
        if niv == "T4":
            h["sektion"] = "kortnyt"
            h.pop("sted", None)
        elif niv == "T1":
            h["sektion"] = "forside"
        if h.get("sektion") not in ("forside", "kortnyt") + SEKTIONER:
            adv.append(f"{navn}: ukendt sektion {h.get('sektion')!r}, sat til verden")
            h["sektion"] = "verden"
        if not h.get("rubrik") or not h.get("afsnit"):
            adv.append(f"{navn}: mangler rubrik eller tekst og er sprunget over")
            continue
        if isinstance(h["afsnit"], str):
            h["afsnit"] = [{"maerke": None, "tekst": t} for t in h["afsnit"].split("\n\n") if t.strip()]
        kilder = [k for k in (h.get("kilder") or h.get("kildeliste") or []) if str(k.get("url", "")).startswith("http")]
        if not kilder:
            adv.append(f"{navn}: har ingen kilder med link og er sprunget over")
            continue
        h["kildeliste"] = [{"medie": k.get("medie", "?"), "land": k.get("land", "?"), "url": k["url"]} for k in kilder]
        datoer = [date.fromisoformat(k["dato"]) for k in kilder if k.get("dato")]
        if datoer and max(datoer) < gaar and not h.get("kildedato"):
            h["kildedato"] = render.kort_dato(max(datoer))
        h.pop("kilder", None)
        if niv != "T4" and not h.get("kicker"):
            adv.append(f"{navn}: mangler kicker")
        if niv in ("T1", "T2", "T3") and not h.get("sted"):
            adv.append(f"{navn}: mangler sted (stedmærke)")
        if niv == "T4":
            for a in h["afsnit"]:
                a["maerke"] = None
        if h.get("afsnit") and h["afsnit"][0].get("maerke"):
            h["afsnit"][0]["maerke"] = None
        historier.append(h)

    t1 = [h for h in historier if h["niveau"] == "T1"]
    if not t1:
        adv.append("FEJL: ingen tophistorie (T1)")
    elif not (t1[0].get("grafik") or t1[0].get("tegning")):
        adv.append("Tophistorien mangler grafik eller tegning")
    for h in historier:
        if h["niveau"] != "T1":
            h["grafik"] = None
        if h["niveau"] not in ("T1", "T2"):
            h["faktaboks"] = None
    faktabokse = [h for h in historier if h.get("faktaboks")]
    for h in faktabokse[2:]:
        h["faktaboks"] = None
    citat = False
    for h in historier:
        if h.get("citat") and h["niveau"] in ("T1", "T2") and not citat:
            citat = True
        else:
            h["citat"] = None
    tegninger = [h for h in historier if h.get("tegning") and h["niveau"] != "T4"]
    for h in historier:
        if h.get("tegning") and h not in tegninger[:2]:
            h["tegning"] = None
    oversete = [h for h in historier if h.get("overset")]
    if len(oversete) < 2:
        adv.append(f"Kun {len(oversete)} historier er markeret »Overset i Danmark« (skal være 2–4)")
    for h in oversete[4:]:
        h["overset"] = False
    for sid in SEKTIONER:
        n = sum(1 for h in historier if h["sektion"] == sid)
        if n and not 3 <= n <= 6:
            adv.append(f"Sektion {sid} har {n} historier (skal være 3–6)")
    if not 14 <= len(historier) <= 20:
        adv.append(f"Udgaven har {len(historier)} historier (normalt 14–20)")
    return historier, adv


def find_navn(raw: dict, brugte: set[str], historier) -> tuple[str, list[str]]:
    forslag = raw.get("navneforslag") or []
    if raw.get("navn"):
        forslag = [raw["navn"]] + list(forslag)
    adv = []
    for n in forslag:
        n = str(n).strip().strip("»«\"")
        if not n:
            continue
        if n.lower() in brugte:
            adv.append(f"Navnet »{n}« er brugt før og springes over")
            continue
        if len(n) > 22:
            adv.append(f"Navnet »{n}« er over 22 tegn og springes over")
            continue
        return n, adv
    top = next((h for h in historier if h["niveau"] == "T1"), historier[0])
    land = (top.get("kicker") or "Nordlige").split("·")[0].strip()
    for avisord in ("Posten", "Tidende", "Kureren", "Telegrafen", "Herolden", "Journal", "Morgenblad", "Dagblad"):
        n = f"{land}-{avisord}"
        if len(n) <= 22 and n.lower() not in brugte:
            adv.append(f"Intet brugbart navneforslag; bruger »{n}«")
            return n, adv
    return "Nordlige Morgenblad", adv


def opstil(historier: list[dict], design_fn) -> tuple[list[dict], dict]:
    sek = {s: [h for h in historier if h["sektion"] == s and h["niveau"] in ("T2", "T3")] for s in SEKTIONER}
    for s in sek.values():
        s.sort(key=lambda h: 0 if h["niveau"] == "T2" else 1)
    design = design_fn(sek)
    forside_t2 = [h for h in historier if h["sektion"] == "forside" and h["niveau"] == "T2"]
    # Banner og tvilling har ikke plads til en anden historie på forsiden, og Kort nyt er et bånd med fire notitser.
    flyt = forside_t2 if design["forside"] in ("B", "E") else forside_t2[1:]
    if not forside_t2 and design["forside"] not in ("B", "E"):
        kandidat = next((h for s in SEKTIONER for h in sek[s] if h["niveau"] == "T2"), None)
        if kandidat:
            sek[kandidat["sektion"]].remove(kandidat)
            kandidat["sektion"] = "forside"
    for h in flyt:
        h["sektion"] = h.get("omraade") or "verden"
        sek.setdefault(h["sektion"], []).insert(0, h)
    notitser = [h for h in historier if h["niveau"] == "T4"]
    if design["forside"] in ("B", "E"):
        notitser = notitser[:4]
    for s in SEKTIONER:
        sek[s] = sek[s][:6]
    design = design_fn(sek)
    ordnet = ([h for h in historier if h["sektion"] == "forside"] + notitser
              + [h for s in SEKTIONER for h in sek[s]])
    return ordnet, design


# ---------------------------------------------------------------- gem

def gem(ud: dict, d: date):
    DATA.mkdir(parents=True, exist_ok=True)
    ARKIV.mkdir(parents=True, exist_ok=True)
    data = {k: v for k, v in ud.items() if k != "dato_obj"}
    (DATA / f"{d.isoformat()}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    (SITE / "index.html").write_text(render.avis(ud, PAGES_URL + "arkiv/"), encoding="utf-8")
    (ARKIV / f"{d.isoformat()}.html").write_text(render.avis(ud, "./"), encoding="utf-8")
    byg_arkiv()


def byg_arkiv():
    udgaver = []
    for f in sorted(DATA.glob("*.json"), reverse=True):
        if f.name == "navne.json":
            continue
        u = json.loads(f.read_text(encoding="utf-8"))
        if not (ARKIV / f"{u['dato']}.html").exists():
            continue
        d = date.fromisoformat(u["dato"])
        top = next((h.get("rubrik") for h in u.get("historier", []) if h.get("niveau") == "T1"), "")
        udgaver.append({"fil": f"{u['dato']}.html", "navn": u["navn"], "nr": u["nr"],
                        "dato_tekst": render.dansk_dato(d).capitalize(), "top": top})
    (ARKIV / "index.html").write_text(render.arkiv_side(udgaver), encoding="utf-8")


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fil", nargs="?", help="indholdsfil (JSON) skrevet efter OPGAVE.md")
    ap.add_argument("--tjek", action="store_true", help="tjek kun indholdet, gem intet")
    ap.add_argument("--mock", action="store_true", help="testudgave fra pipeline/testdata/mock.json til /tmp/morgenavis-test")
    ap.add_argument("--status", action="store_true", help="vis næste nummer, gårsdagens historier og brugte navne")
    args = ap.parse_args()

    if args.status:
        idag = datetime.now(TZ).date()
        udgaver = tidligere_udgaver(idag.isoformat())
        forrige = udgaver[-1] if udgaver else {}
        print(f"I dag: {render.dansk_dato(idag)} ({idag.isoformat()})")
        print(f"Næste nummer: {int(forrige.get('nr', 0)) + 1}")
        print(f"Seneste udgave: {forrige.get('navn')} – Nr. {forrige.get('nr')} – {forrige.get('dato')}")
        print(f"Seneste forside: {forrige.get('design', {}).get('forside')}  (vælg ikke samme)")
        print("Seneste udgaves historier (må ikke gentages):")
        for h in forrige.get("historier", []):
            print(f"  - {h.get('kicker', '')}: {h.get('rubrik', '')}")
        print("Brugte avisnavne (må ikke genbruges): " + ", ".join(sorted(brugte_navne(udgaver))))
        return

    if args.mock:
        raw = json.loads((PIPE / "testdata" / "mock.json").read_text(encoding="utf-8"))
    elif args.fil:
        raw = json.loads(Path(args.fil).read_text(encoding="utf-8"))
    else:
        ap.error("angiv en indholdsfil eller --mock")

    d = date.fromisoformat(raw["dato"]) if raw.get("dato") else datetime.now(TZ).date()
    historier, adv = normaliser(raw, d)
    if not any(h["niveau"] == "T1" for h in historier):
        for a in adv:
            print("ADVARSEL:", a)
        sys.exit("Kan ikke bygge en udgave uden tophistorie.")

    udgaver = tidligere_udgaver(d.isoformat())
    forrige = udgaver[-1] if udgaver else {}
    nr = int(raw.get("nr") or (int(forrige.get("nr", 0)) + 1))
    navn, nadv = find_navn(raw, brugte_navne(udgaver), historier)
    adv += nadv

    antal_t1 = sum(h["niveau"] == "T1" for h in historier)
    forslag = raw.get("forside") if raw.get("forside") in list("ABCDEF") else "A"
    if antal_t1 >= 2 and forrige.get("design", {}).get("forside") != "E":
        forslag = "E"
    elif antal_t1 >= 2:
        for h in [h for h in historier if h["niveau"] == "T1"][1:]:
            h["niveau"], h["sektion"] = "T2", h.get("omraade") or "verden"
        adv.append("To tophistorier, men forside E blev brugt i går; den anden er gjort til T2")
        antal_t1 = 1

    ordnet, design = opstil(historier, lambda sek: vaelg_design(
        raw.get("design_forrige") or forrige.get("design"), forslag, d, navn, sek, antal_t1))

    for a in adv:
        print("ADVARSEL:", a)
    if args.tjek:
        print(f"Tjek færdigt: {len(ordnet)} historier, navn »{navn}«, design {design}")
        return

    ud = {"nr": nr, "dato": d.isoformat(), "navn": navn, "design": design,
          "motto": raw.get("motto"), "dagens_tal": raw.get("dagens_tal"),
          "kortnyt_titel": raw.get("kortnyt_titel") or "Kort nyt",
          "historier": ordnet, "dato_obj": d}
    if args.mock:
        mappe = Path("/tmp/morgenavis-test")
        mappe.mkdir(parents=True, exist_ok=True)
        (mappe / "index.html").write_text(render.avis(ud, PAGES_URL + "arkiv/"), encoding="utf-8")
        print(f"Testudgave: {mappe / 'index.html'} · design {design}")
        return
    gem(ud, d)
    print(f"Færdig: {navn} – Nr. {nr} – {render.dansk_dato(d)} · {len(ordnet)} historier · design {design}")
    print(f"Titel til artifactet: {navn} – Nr. {nr} – {render.dansk_dato(d)}")


if __name__ == "__main__":
    main()
