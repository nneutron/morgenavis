#!/usr/bin/env python3
"""Sætter dagens udgave op og udgiver den.

Claude skriver kun indholdet i en tekstfil (udgave.md, formatet står i CLAUDE.md). Scriptet slår
kilde-id'erne op i nyheder.json, retter typografiske småting, tjekker de redaktionelle regler,
nummererer udgaven, tjekker navnet mod alle tidligere navne, vælger dagens design efter
designguidens variationsregler og bygger HTML med kerne-CSS'en uændret.

    python3 pipeline/byg.py /tmp/udgave.md --udgiv   # tjek, byg, commit og push (siden opdateres)
    python3 pipeline/byg.py /tmp/udgave.md --tjek    # kun tjek
    python3 pipeline/byg.py /tmp/udgave.md           # byg i site/ uden at udgive
    python3 pipeline/byg.py --status                 # næste nummer, seneste udgave, brugte navne
    python3 pipeline/byg.py --mock                   # testudgave til /tmp/morgenavis-test

Fejl stopper altid. Advarsler stopper --udgiv; er en advarsel bevidst, køres igen med
--trods-advarsler. Noter er rettelser, scriptet selv har lavet.

Kun Pythons standardbibliotek bruges.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import render
import udgaveformat

ROOT = Path(__file__).resolve().parent.parent
PIPE = ROOT / "pipeline"
SITE = ROOT / "site"
DATA = SITE / "data"
ARKIV = SITE / "arkiv"
TZ = ZoneInfo("Europe/Copenhagen")
PAGES_URL = "https://nneutron.github.io/morgenavis/"

SEKTIONER = ("norden", "europa", "verden")
# Forsidens rotation, når Claudes forslag ikke kan bruges. B (banner) kun på Claudes forslag, E kun med to T1.
UGEDAGS_FORSIDE = ["A", "C", "D", "F", "A", "D", "C"]
MODUL_PLANER = {
    1: [["M6"]],
    2: [["M1"], ["M3"]],
    3: [["M4"], ["M2"]],
    4: [["M1", "M3"], ["M5"], ["M3", "M3"], ["M3", "M1"]],
    5: [["M4", "M3"], ["M2", "M1"], ["M1", "M2"], ["M3", "M4"]],
    6: [["M4", "M2"], ["M2", "M4"], ["M1", "M5"], ["M3", "M5"], ["M2", "M2"]],
}
ORD = {"T1": (350, 500), "T2": (200, 300), "T3": (110, 180), "T4": (35, 70)}       # designguidens længder
ORD_TOLERANCE = {"T1": (300, 560), "T2": (170, 340), "T3": (90, 200), "T4": (25, 85)}  # advarsel udenfor
AVISORD = ("Tidende", "Dagblad", "Posten", "Budstikken", "Budstikke", "Kureren", "Telegrafen", "Herolden",
           "Vægteren", "Vægter", "Morgenblad", "Avis", "Avisen", "Journal", "Journalen")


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


# ---------------------------------------------------------------- tekst

def ret_tekst(s: str) -> str:
    """Dansk typografi: tankestreg med mellemrum og »citationstegn«."""
    s = re.sub(r"\s+(?:-{1,2}|—)\s+", " – ", str(s or ""))
    s = re.sub(r'"([^"\n]{1,400})"', r"»\1«", s)
    s = re.sub(r"[“„]([^”“\n]{1,400})[”“]", r"»\1«", s)
    return re.sub(r"\s{2,}", " ", s).strip()


def ret_kicker(s: str) -> str:
    s = ret_tekst(s)
    if s and "·" not in s:
        s = re.sub(r"\s+[|/–—-]\s+", " · ", s)
    return s


def ord_antal(h) -> int:
    return sum(len(str(a.get("tekst", "")).split()) for a in h.get("afsnit") or [])


# ---------------------------------------------------------------- design (designguidens afsnit 14)

def vaelg_design(forrige: dict, raw: dict, d: date, navn: str, sek: dict, antal_t1: int, antal_t4: int) -> dict:
    fr = forrige or {}
    raekke = d.toordinal()
    forslag = str(raw.get("forside") or "").strip().upper()[:1]

    rotation = UGEDAGS_FORSIDE[d.weekday():] + UGEDAGS_FORSIDE[:d.weekday()] + list("ACDF")
    if antal_t1 >= 2:
        kandidater = ["E"] + rotation
    elif forslag == "B":
        kandidater = ["B"] + rotation
    else:
        kandidater = ([forslag] if forslag and forslag in "ACDF" else []) + rotation
    forside = next(f for f in kandidater if f != fr.get("forside"))

    if forside == "B":
        hoveder = ["H4", "H2", "H3", "H1"]
    else:
        hoveder = ["H1", "H2", "H3", "H4"]
        hoveder = hoveder[raekke % 4:] + hoveder[:raekke % 4]
    hoved = next(h for h in hoveder if h != fr.get("hoved") and not (h == "H1" and len(navn) > 18))

    fraktur = "cook" if fr.get("fraktur") == "maguntia" else "maguntia"

    hint = {"redaktion": "redaktion", "caslon": "caslon", "arkiv": "arkiv", "soendag": "soendag", "søndag": "soendag"}.get(
        str(raw.get("saet") or "").strip().lower())
    if d.weekday() >= 5:
        saet_valg = ["soendag", "caslon", "redaktion"]
    else:
        saet_valg = ["redaktion", "caslon"]
        saet_valg = saet_valg[raekke % 2:] + saet_valg[:raekke % 2] + ["arkiv"]
    if hint:
        saet_valg = [hint] + saet_valg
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

def gaet_omraade(kilder: list[dict]) -> str:
    for k in kilder:
        o = k.get("omraade")
        if o in SEKTIONER:
            return o
        if o == "danmark":
            return "norden"
    return "verden"


def slaa_kilder_op(h: dict, navn: str, nyheder: dict, fejl: list) -> list[dict]:
    liste, set_ = [], set()
    for k in h.get("kilder") or []:
        if isinstance(k, dict):
            if not str(k.get("url", "")).startswith("http"):
                fejl.append(f"{navn}: kilden »{k.get('medie', '?')}« mangler et link (https://…)")
                continue
            ny = {"medie": k.get("medie") or "?", "land": k.get("land") or "?", "url": k["url"], "dato": k.get("dato", "")}
        else:
            n = nyheder.get(str(k))
            if not n:
                fejl.append(f"{navn}: kilde-id »{k}« findes ikke i nyheder.json")
                continue
            dato = datetime.fromisoformat(n["tid"]).astimezone(TZ).date().isoformat() if n.get("tid") else ""
            ny = {"medie": n["medie"], "land": n["land"], "url": n["url"], "dato": dato, "omraade": n.get("omraade")}
        if ny["medie"].lower() not in set_:          # samme medie kun én gang i kildelinjen
            set_.add(ny["medie"].lower())
            liste.append(ny)
    return liste


def normaliser(raw: dict, d: date, nyheder: dict, brugte_urls: set[str]):
    """Retter det, der kan rettes, og returnerer historier, fejl, advarsler og noter."""
    fejl, adv, noter = [], [], []
    gaar = d - timedelta(days=1)
    historier = []
    for i, h in enumerate(raw.get("historier") or [], 1):
        h = dict(h)
        niv = h["niveau"]
        h["rubrik"] = ret_tekst(h.get("rubrik")).rstrip(".").strip()
        navn = f"»{h['rubrik']}«" if h["rubrik"] else f"Historie {i}"
        h["kicker"] = ret_kicker(h.get("kicker"))
        h["sted"] = ret_tekst(h.get("sted")).rstrip("–- ").strip()
        h["afsnit"] = [{"maerke": a.get("maerke"), "tekst": ret_tekst(a.get("tekst"))} for a in h.get("afsnit") or []
                       if str(a.get("tekst") or "").strip()]
        if h.get("faktaboks"):
            h["faktaboks"]["punkter"] = [ret_tekst(p) for p in h["faktaboks"].get("punkter") or []]
        if h.get("citat"):
            h["citat"]["tekst"] = ret_tekst(h["citat"].get("tekst"))
        if h.get("tegning"):
            h["tegning"]["billedtekst"] = ret_tekst(h["tegning"].get("billedtekst"))
        if not h["rubrik"] or not h["afsnit"]:
            fejl.append(f"{navn}: mangler rubrik eller tekst")
            continue

        kilder = slaa_kilder_op(h, navn, nyheder, fejl)
        if not kilder:
            fejl.append(f"{navn}: har ingen kilder (skriv »kilder: n12 n40«)")
            continue
        if len(kilder) > 4:
            noter.append(f"{navn}: højst fire kilder vises; de første fire er brugt")
            kilder = kilder[:4]
        h["kildeliste"] = [{"medie": k["medie"], "land": k["land"], "url": k["url"]} for k in kilder]
        h.pop("kilder", None)
        datoer = [date.fromisoformat(k["dato"]) for k in kilder if re.fullmatch(r"\d{4}-\d{2}-\d{2}", k.get("dato") or "")]
        if datoer and max(datoer) < gaar:
            h["kildedato"] = render.kort_dato(max(datoer))
        if any(k["url"] in brugte_urls for k in kilder):
            adv.append(f"{navn}: en af kilderne blev også brugt i gårsdagens avis. Er historien ny i dag?")

        if niv == "T4":
            h["sektion"], h["sted"] = "kortnyt", ""
        elif niv == "T1":
            h["omraade"] = h.get("omraade") or (h["sektion"] if h.get("sektion") in SEKTIONER else gaet_omraade(kilder))
            h["sektion"] = "forside"
        else:
            if h.get("sektion") not in ("forside",) + SEKTIONER:
                h["sektion"] = gaet_omraade(kilder)
                noter.append(f"{navn}: ingen sektion angivet; sat i {h['sektion']} efter kilderne")
            if h["sektion"] == "forside" and h.get("omraade") not in SEKTIONER:
                h["omraade"] = gaet_omraade(kilder)

        if re.search(r"[?!]", h["rubrik"]):
            adv.append(f"{navn}: rubrikken må ikke have spørgsmåls- eller udråbstegn")
        if niv != "T4" and ":" in h["rubrik"]:
            adv.append(f"{navn}: rubrikken må ikke have kolon (det må kun notitser: »Estland: …«)")
        if niv != "T4" and not h["kicker"]:
            adv.append(f"{navn}: mangler kicker (»Land · Emne«)")
        if niv != "T4" and not h["sted"]:
            adv.append(f"{navn}: mangler sted (stedmærket, fx »sted: Tallinn«)")
        n = ord_antal(h)
        lo, hi = ORD_TOLERANCE[niv]
        if not lo <= n <= hi:
            adv.append(f"{navn}: {n} ord, men {niv} skal have {ORD[niv][0]}–{ORD[niv][1]}")

        if h["afsnit"][0].get("maerke"):
            h["afsnit"][0]["maerke"] = None
            noter.append(f"{navn}: første afsnit har aldrig et faktamærke; mærket er fjernet")
        if h["sted"]:
            m = re.match(rf"\s*{re.escape(h['sted'])}\s*[–-]\s*", h["afsnit"][0]["tekst"], re.IGNORECASE)
            if m:
                h["afsnit"][0]["tekst"] = h["afsnit"][0]["tekst"][m.end():]
                noter.append(f"{navn}: stednavnet stod også i teksten; det sættes på automatisk og er fjernet")
        if any("**" in a["tekst"] or a["tekst"].startswith("#") for a in h["afsnit"]):
            adv.append(f"{navn}: teksten indeholder markdown (** eller #), som ville stå som tegn i avisen")
        if niv == "T4":
            for a in h["afsnit"]:
                a["maerke"] = None
        maerker = [a for a in h["afsnit"] if a.get("maerke")]
        for a in maerker[4:]:
            a["maerke"] = None
        if len(maerker) > 4:
            noter.append(f"{navn}: højst fire faktamærker pr. historie; de sidste er fjernet")
        historier.append(h)

    t1 = [h for h in historier if h["niveau"] == "T1"]
    if not t1:
        fejl.append("Ingen tophistorie (=== T1)")
    for h in t1[2:]:
        h["niveau"], h["sektion"] = "T2", h.get("omraade") or "verden"
        adv.append(f"»{h['rubrik']}«: højst to T1 (to giver tvillingforsiden); den er gjort til T2")
    for j, h in enumerate(t1[:2]):
        figur = render.grafik(h.get("grafik")) or render.tegning(h.get("tegning"), 0, False)
        if not figur:
            (fejl if j == 0 else adv).append(
                f"»{h['rubrik']}«: tophistorien skal have en grafik eller tegning, der kan tegnes (tjek tal, punkter og SVG)")

    for h in historier:
        if h.get("grafik") and h["niveau"] not in ("T1", "T2"):
            h["grafik"] = None
            noter.append(f"»{h['rubrik']}«: grafik kun på T1 og T2; den er fjernet")
        elif h.get("grafik") and not render.grafik(h["grafik"]):
            adv.append(f"»{h['rubrik']}«: grafikken kunne ikke tegnes (tjek type, tal og punkter)")
        if h.get("tegning") and not render.tegning(h["tegning"], 0, False):
            adv.append(f"»{h['rubrik']}«: tegningen kunne ikke tegnes (SVG'en er ugyldig eller tom efter rensning)")
        if h.get("faktaboks") and h["niveau"] not in ("T1", "T2"):
            h["faktaboks"] = None
            noter.append(f"»{h['rubrik']}«: faktaboks kun på de helt store historier (T1/T2); den er fjernet")
    for h in [h for h in historier if h.get("faktaboks")][2:]:
        h["faktaboks"] = None
        noter.append(f"»{h['rubrik']}«: højst to faktabokse pr. udgave; denne er fjernet")
    citat = False
    for h in historier:
        if not h.get("citat"):
            continue
        if h["niveau"] in ("T1", "T2") and not citat:
            citat = True
        else:
            h["citat"] = None
            noter.append(f"»{h['rubrik']}«: højst ét citat pr. udgave og kun i T1/T2; dette er fjernet")
    tegninger = [h for h in historier if h.get("tegning") and h["niveau"] != "T4"]
    for h in historier:
        if h.get("tegning") and h not in tegninger[:2]:
            h["tegning"] = None
            noter.append(f"»{h['rubrik']}«: højst to tegninger pr. udgave og ingen i notitser; denne er fjernet")
    oversete = [h for h in historier if h.get("overset")]
    if len(oversete) < 2:
        adv.append(f"Kun {len(oversete)} historie(r) er markeret »overset« (der skal være 2–4)")
    for h in oversete[4:]:
        h["overset"] = False
        noter.append(f"»{h['rubrik']}«: højst fire »Overset i Danmark«; markeringen er fjernet")
    return historier, fejl, adv, noter


def find_navn(raw: dict, brugte: set[str], historier) -> tuple[str, list[str], list[str]]:
    adv, noter = [], []
    for n in raw.get("navneforslag") or []:
        n = re.sub(r"\s+", " ", str(n).strip().strip("»«\""))
        if not n:
            continue
        if n.lower() in brugte:
            noter.append(f"Navnet »{n}« er brugt før og springes over")
        elif len(n) > 22 or len(n.split()) > 3:
            noter.append(f"Navnet »{n}« er for langt (højst 3 ord og 22 tegn) og springes over")
        elif not any(n.split()[-1].lower().endswith(a.lower()) for a in AVISORD):
            noter.append(f"Navnet »{n}« slutter ikke med et avisord (Tidende, Posten, Kureren …) og springes over")
        else:
            return n, adv, noter
    top = next((h for h in historier if h["niveau"] == "T1"), historier[0])
    land = (top.get("kicker") or "Nordlige").split("·")[0].strip()
    for avisord in ("Posten", "Tidende", "Kureren", "Telegrafen", "Herolden", "Journal", "Morgenblad", "Dagblad"):
        n = f"{land}-{avisord}"
        if len(n) <= 22 and n.lower() not in brugte:
            adv.append(f"Intet brugbart navneforslag; bruger »{n}«. Skriv hellere et navn, der passer til tophistorien")
            return n, adv, noter
    adv.append("Intet brugbart navneforslag")
    return "Nordlige Morgenblad", adv, noter


def opstil(historier: list[dict], design_fn) -> tuple[list[dict], dict, list[str]]:
    noter = []
    sek = {s: [h for h in historier if h["sektion"] == s and h["niveau"] in ("T2", "T3")] for s in SEKTIONER}
    for s in sek.values():
        s.sort(key=lambda h: 0 if h["niveau"] == "T2" else 1)
    notitser = [h for h in historier if h["niveau"] == "T4"]
    design = design_fn(sek, len(notitser))
    forside_t2 = [h for h in historier if h["sektion"] == "forside" and h["niveau"] == "T2"]
    # Banner og tvilling har ikke plads til en anden historie på forsiden, og Kort nyt er et bånd med fire notitser.
    flyt = forside_t2 if design["forside"] in ("B", "E") else forside_t2[1:]
    if not forside_t2 and design["forside"] not in ("B", "E"):
        kandidat = next((h for s in SEKTIONER for h in sek[s] if h["niveau"] == "T2"), None)
        if kandidat:
            sek[kandidat["sektion"]].remove(kandidat)
            kandidat["omraade"], kandidat["sektion"] = kandidat["sektion"], "forside"
            noter.append(f"»{kandidat['rubrik']}« er flyttet til forsiden som anden historie")
    for h in flyt:
        h["sektion"] = h.get("omraade") or "verden"
        sek[h["sektion"]].insert(0, h)
    if design["forside"] in ("B", "E") and len(notitser) > 4:
        noter.append(f"Forside {design['forside']} viser præcis fire notitser; {len(notitser) - 4} er udeladt")
        notitser = notitser[:4]
    design = design_fn(sek, len(notitser))
    ordnet = ([h for h in historier if h["sektion"] == "forside"] + notitser
              + [h for s in SEKTIONER for h in sek[s][:6]])
    return ordnet, design, noter


def tjek_opstilling(ordnet: list[dict], design: dict) -> tuple[list[str], list[str]]:
    adv, noter = [], []
    for s in SEKTIONER:
        n = sum(1 for h in ordnet if h["sektion"] == s)
        if n and not 3 <= n <= 6:
            adv.append(f"Sektion {s} har {n} {'historie' if n == 1 else 'historier'} (skal have 3–6)")
    n = len(ordnet)
    if not 14 <= n <= 20:
        adv.append(f"Udgaven har {n} historier (skal have 14–20)")
    n4 = sum(1 for h in ordnet if h["niveau"] == "T4")
    if not 4 <= n4 <= 8:
        adv.append(f"Kort nyt har {n4} {'notits' if n4 == 1 else 'notitser'} (skal have 4–8)")
    return adv, noter


# ---------------------------------------------------------------- gem og udgiv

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


def git(*args, tjek=True):
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=tjek)


def udgiv(navn: str, nr: int, d: date) -> bool:
    git("add", "site")
    if git("diff", "--cached", "--quiet", tjek=False).returncode == 0:
        print("Intet nyt at udgive (siden er allerede opdateret).")
        return True
    git("-c", "user.name=Claude (Morgenavisen)", "-c", "user.email=noreply@anthropic.com",
        "commit", "-q", "-m", f"Nr. {nr}: {navn} ({d.isoformat()})")
    r = None
    for _ in range(3):
        r = git("push", "-q", "origin", "HEAD:main", tjek=False)
        if r.returncode == 0:
            return True
        git("pull", "-q", "--rebase", "origin", "main", tjek=False)
    print("Push mislykkedes:\n" + (r.stderr if r else ""))
    return False


# ---------------------------------------------------------------- main

def status():
    idag = datetime.now(TZ).date()
    udgaver = tidligere_udgaver(idag.isoformat())
    forrige = udgaver[-1] if udgaver else {}
    print(f"I dag: {render.dansk_dato(idag)} ({idag.isoformat()})")
    print(f"Næste nummer: {int(forrige.get('nr', 0)) + 1}")
    print(f"Seneste udgave: {forrige.get('navn')} – Nr. {forrige.get('nr')} – {forrige.get('dato')}")
    print(f"Seneste forside: {forrige.get('design', {}).get('forside')}")
    print("Seneste udgaves historier (må ikke gentages):")
    for h in forrige.get("historier", []):
        print(f"- {h.get('kicker', '')}: {h.get('rubrik', '')}")
    print("Brugte avisnavne: " + ", ".join(sorted(brugte_navne(udgaver))))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fil", nargs="?", help="udgave.md skrevet efter CLAUDE.md")
    ap.add_argument("--nyheder", default="/tmp/nyheder", help="mappe med nyheder.json (grenen »nyheder«)")
    ap.add_argument("--tjek", action="store_true", help="tjek kun indholdet, gem intet")
    ap.add_argument("--udgiv", action="store_true", help="byg, commit og push, så siden opdateres")
    ap.add_argument("--trods-advarsler", action="store_true", help="udgiv selv om der er advarsler")
    ap.add_argument("--mock", action="store_true", help="testudgave fra pipeline/testdata til /tmp/morgenavis-test")
    ap.add_argument("--status", action="store_true", help="vis næste nummer, seneste udgave og brugte navne")
    args = ap.parse_args()

    if args.status:
        return status()
    if args.mock:
        fil, nyh_mappe = PIPE / "testdata" / "mock.md", PIPE / "testdata"
    elif args.fil:
        fil, nyh_mappe = Path(args.fil), Path(args.nyheder)
    else:
        ap.error("angiv udgave.md eller --mock")

    try:
        raw = udgaveformat.laes(fil.read_text(encoding="utf-8"))
    except udgaveformat.FormatFejl as ex:
        sys.exit(f"FEJL i {fil.name}: {ex}")
    nyh_fil = nyh_mappe / "nyheder.json"
    nyh = json.loads(nyh_fil.read_text(encoding="utf-8")) if nyh_fil.exists() else {}
    nyheder = nyh.get("nyheder", {})

    d = date.fromisoformat(raw["dato"]) if raw.get("dato") else datetime.now(TZ).date()
    udgaver = tidligere_udgaver(d.isoformat())
    forrige = udgaver[-1] if udgaver else {}
    if args.mock:
        forrige = {"nr": 48, "design": {"forside": "A", "hoved": "H1", "fraktur": "cook", "saet": "redaktion", "margen": "venstre"}}
    brugte_urls = {k.get("url") for h in forrige.get("historier", []) for k in h.get("kildeliste", [])}

    historier, fejl, adv, noter = normaliser(raw, d, nyheder, brugte_urls)
    if nyh and nyh.get("dato") != d.isoformat() and any(isinstance(k, str) for h in raw["historier"] for k in h.get("kilder") or []):
        adv.append(f"nyheder.json er fra {nyh.get('dato')}, ikke fra i dag")
    if fejl:
        for x in fejl:
            print("FEJL:", x)
        for x in adv:
            print("ADVARSEL:", x)
        sys.exit("Ret fejlene i udgave.md og kør igen.")

    nr = int(raw.get("nr") or (int(forrige.get("nr", 0)) + 1))
    navn, nadv, nnoter = find_navn(raw, brugte_navne(udgaver), historier)
    adv += nadv
    noter += nnoter
    antal_t1 = sum(h["niveau"] == "T1" for h in historier)
    if antal_t1 >= 2 and forrige.get("design", {}).get("forside") == "E":
        for h in [h for h in historier if h["niveau"] == "T1"][1:]:
            h["niveau"], h["sektion"] = "T2", h.get("omraade") or "verden"
        noter.append("To tophistorier, men tvillingforsiden (E) blev brugt i går; den anden er gjort til T2")
        antal_t1 = 1

    ordnet, design, onoter = opstil(historier, lambda sek, n4: vaelg_design(
        forrige.get("design"), raw, d, navn, sek, antal_t1, n4))
    noter += onoter
    oadv, onoter = tjek_opstilling(ordnet, design)
    adv += oadv
    noter += onoter

    ud = {"nr": nr, "dato": d.isoformat(), "navn": navn, "design": design,
          "motto": ret_tekst(raw.get("motto")) or None, "dagens_tal": ret_tekst(raw.get("dagens_tal")) or None,
          "kortnyt_titel": raw.get("kortnyt_titel") or "Kort nyt",
          "historier": ordnet, "dato_obj": d}
    side = render.avis(ud, PAGES_URL + "arkiv/")
    grafikker = sum(1 for h in ordnet if h.get("grafik"))
    if side.count('<figure class="grafik">') < grafikker:
        noter.append("En grafik på en T2 i en smal spalte vises ikke; brug hellere en tegning dér")

    for x in noter:
        print("NOTE:", x)
    for x in adv:
        print("ADVARSEL:", x)
    m = design["moduler"]
    resume = (f"{navn} – Nr. {nr} – {render.dansk_dato(d)} · {len(ordnet)} historier · forside {design['forside']}, "
              f"{design['hoved']}, {design['fraktur']}, {design['saet']}, "
              + ", ".join(f"{s} {'+'.join(v)}" for s, v in m.items()))

    if args.tjek:
        print(("Tjek færdigt: " if not adv else "Tjek færdigt med advarsler: ") + resume)
        return
    if args.mock:
        mappe = Path("/tmp/morgenavis-test")
        mappe.mkdir(parents=True, exist_ok=True)
        (mappe / "index.html").write_text(side, encoding="utf-8")
        print(f"Testudgave: {mappe / 'index.html'} · {resume}")
        return
    if args.udgiv and adv and not args.trods_advarsler:
        sys.exit("Ikke udgivet. Ret advarslerne i udgave.md og kør igen "
                 "(eller tilføj --trods-advarsler, hvis en advarsel er bevidst).")

    gem(ud, d)
    if not args.udgiv:
        print(f"Bygget i site/ (ikke udgivet): {resume}")
        return
    if not udgiv(navn, nr, d):
        sys.exit("Udgaven er bygget, men kunne ikke skubbes til GitHub.")
    top = next(h for h in ordnet if h["niveau"] == "T1")
    print(f"Udgivet: {resume}")
    print(f"Tophistorie: {top['rubrik']}")
    print(f"Siden er opdateret om et par minutter: {PAGES_URL}")


if __name__ == "__main__":
    main()
