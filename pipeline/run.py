#!/usr/bin/env python3
"""Morgenavisen: laver dagens udgave og gemmer den som HTML til GitHub Pages.

1. Henter de seneste nyheder fra RSS-feeds i pipeline/kilder.json (rigtige artikler med rigtige links).
2. Gemini vælger og rangerer dagens historier (prompts/redaktion.md).
3. Henter artikelteksten til de valgte historier, så teksten bygger på kilderne.
4. Gemini skriver historierne (prompts/skrivning.md).
5. Python vælger dagens design efter designguidens variationsregler og bygger siden (render.py).
6. Gemmer site/index.html, site/arkiv/<dato>.html, site/arkiv/index.html og site/data/<dato>.json.

    python pipeline/run.py             # rigtig kørsel (kræver GEMINI_API_KEY), kun efter kl. 6 dansk tid
    python pipeline/run.py --force     # kør uanset klokkeslæt, og overskriv dagens udgave
    python pipeline/run.py --mock      # testudgave fra pipeline/testdata/mock.json, uden nøgler og net
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import os
import re
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import render

ROOT = Path(__file__).resolve().parent.parent
PIPE = ROOT / "pipeline"
SITE = ROOT / "site"
DATA = SITE / "data"
ARKIV = SITE / "arkiv"
TZ = ZoneInfo("Europe/Copenhagen")

MODELLER = [m.strip() for m in os.environ.get("GEMINI_MODEL", "gemini-3.1-flash-lite").split(",") if m.strip()]
for _m in ("gemini-3.1-flash-lite", "gemini-2.5-flash"):
    if _m not in MODELLER:
        MODELLER.append(_m)
VINDUE_TIMER = int(os.environ.get("VINDUE_TIMER", "36"))
MAKS_PR_FEED = int(os.environ.get("MAKS_PR_FEED", "40"))
UA = "Mozilla/5.0 (compatible; Morgenavisen/1.0; +https://github.com/nneutron/morgenavis)"


def log(*a):
    print(*a, flush=True)


# ---------------------------------------------------------------- historik

def tidligere_udgaver() -> list[dict]:
    ud = []
    for f in sorted(DATA.glob("*.json")):
        if f.name == "navne.json":
            continue
        try:
            ud.append(json.loads(f.read_text(encoding="utf-8")))
        except Exception as ex:  # noqa: BLE001
            log(f"Kunne ikke læse {f.name}: {ex}")
    return sorted(ud, key=lambda u: u.get("dato", ""))


def alle_navne(udgaver) -> set[str]:
    navne = set()
    f = DATA / "navne.json"
    if f.exists():
        navne |= set(json.loads(f.read_text(encoding="utf-8")))
    navne |= {u.get("navn", "") for u in udgaver}
    return {n.strip().lower() for n in navne if n}


# ---------------------------------------------------------------- RSS

def hent_feeds(nu: datetime) -> list[dict]:
    import feedparser
    import requests

    kilder = json.loads((PIPE / "kilder.json").read_text(encoding="utf-8"))["feeds"]
    graense = nu - timedelta(hours=VINDUE_TIMER)

    def et(feed):
        try:
            r = requests.get(feed["url"], headers={"User-Agent": UA}, timeout=25)
            r.raise_for_status()
            p = feedparser.parse(r.content)
        except Exception as ex:  # noqa: BLE001
            return feed, [], f"fejl: {ex.__class__.__name__}"
        ud = []
        for en in p.entries[:MAKS_PR_FEED]:
            t = en.get("published_parsed") or en.get("updated_parsed")
            tid = datetime(*t[:6], tzinfo=timezone.utc) if t else None
            if tid and tid < graense:
                continue
            link = en.get("link") or ""
            titel = re.sub(r"\s+", " ", en.get("title") or "").strip()
            if not link.startswith("http") or not titel:
                continue
            resume = re.sub(r"<[^>]+>", " ", en.get("summary") or "")
            resume = re.sub(r"\s+", " ", resume).strip()[:400]
            ud.append({"medie": feed["medie"], "land": feed["land"], "omraade": feed["omraade"],
                       "url": link, "titel": titel, "resume": resume,
                       "tid": (tid or nu).isoformat()})
        return feed, ud, f"{len(ud)} nyheder"

    alle = []
    with cf.ThreadPoolExecutor(8) as pool:
        for feed, ud, status in pool.map(et, kilder):
            log(f"  {feed['medie']} ({feed['land']}): {status}")
            alle.extend(ud)
    set_ = set()
    unikke = []
    for n in alle:
        nogle = n["url"].split("?")[0].rstrip("/")
        if nogle in set_:
            continue
        set_.add(nogle)
        unikke.append(n)
    return unikke


def hent_tekst(url: str) -> str:
    try:
        import requests
        import trafilatura
        r = requests.get(url, headers={"User-Agent": UA}, timeout=25)
        if r.status_code != 200:
            return ""
        tekst = trafilatura.extract(r.text, include_comments=False, include_tables=False) or ""
        return re.sub(r"\n{3,}", "\n\n", tekst).strip()[:5000]
    except Exception:  # noqa: BLE001
        return ""


# ---------------------------------------------------------------- Gemini

def gemini(prompt: str, temperatur: float = 0.4) -> dict:
    import requests

    noegle = (os.environ.get("GEMINI_API_KEY") or "").strip()
    if not noegle:
        sys.exit("GEMINI_API_KEY mangler. Tilføj den som secret i GitHub, eller brug --mock.")
    krop = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": temperatur, "responseMimeType": "application/json",
                                 "maxOutputTokens": 32768}}
    sidste_fejl = ""
    for model in MODELLER:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        for forsoeg in range(4):
            try:
                r = requests.post(url, headers={"x-goog-api-key": noegle}, json=krop, timeout=300)
            except Exception as ex:  # noqa: BLE001
                sidste_fejl = str(ex)
                time.sleep(10)
                continue
            if r.status_code in (404, 400) and "not found" in r.text.lower():
                log(f"  Modellen {model} findes ikke, prøver næste")
                break
            if r.status_code in (429, 500, 502, 503, 504):
                vent = min(90, 15 * (forsoeg + 1))
                log(f"  Gemini {model} svarede {r.status_code}, prøver igen om {vent}s")
                sidste_fejl = r.text[:300]
                time.sleep(vent)
                continue
            if r.status_code != 200:
                sidste_fejl = f"{r.status_code}: {r.text[:300]}"
                log(f"  Gemini {model} fejl {sidste_fejl}")
                break
            try:
                dele = r.json()["candidates"][0]["content"]["parts"]
                tekst = "".join(p.get("text", "") for p in dele)
                tekst = re.sub(r"^```(?:json)?|```$", "", tekst.strip()).strip()
                log(f"  Gemini {model}: OK")
                return json.loads(tekst)
            except Exception as ex:  # noqa: BLE001
                sidste_fejl = f"ugyldigt svar: {ex}"
                log(f"  Gemini {model}: {sidste_fejl}, prøver igen")
                continue
    sys.exit(f"Gemini kunne ikke svare: {sidste_fejl}")


# ---------------------------------------------------------------- redaktion og skrivning

def redaktion(nyheder, udgaver, nr, d) -> dict:
    navne = sorted({u.get("navn") for u in udgaver if u.get("navn")})
    ekstra = DATA / "navne.json"
    if ekstra.exists():
        navne = sorted(set(navne) | set(json.loads(ekstra.read_text(encoding="utf-8"))))
    gaar = udgaver[-1] if udgaver else {}
    gaar_txt = "\n".join(f"- {h.get('kicker', '')}: {h.get('rubrik', '')}" for h in gaar.get("historier", [])) or "(ingen)"
    linjer = []
    for i, n in enumerate(nyheder, 1):
        n["id"] = f"n{i}"
        tid = datetime.fromisoformat(n["tid"]).astimezone(TZ)
        linjer.append(f"[{n['id']}] {n['medie']} ({n['land']}, {n['omraade']}), {tid:%d.%m %H:%M}: {n['titel']}. {n['resume']}")
    prompt = (PIPE / "prompts" / "redaktion.md").read_text(encoding="utf-8").format(
        dato=render.dansk_dato(d), nr=nr, tidligere_navne=", ".join(navne) or "(ingen)",
        gaarsdagens=gaar_txt, nyheder="\n".join(linjer))
    log(f"Redaktion: {len(nyheder)} nyheder sendes til Gemini")
    return gemini(prompt, 0.3)


def skriv(plan_hist, nyheder_idx, d) -> dict:
    # Hent artikeltekst til T1–T3
    urls = {kid for h in plan_hist if h["niveau"] != "T4" for kid in h["kilder"][:3]}
    tekster = {}
    with cf.ThreadPoolExecutor(8) as pool:
        for kid, tekst in zip(urls, pool.map(lambda k: hent_tekst(nyheder_idx[k]["url"]), urls)):
            tekster[kid] = tekst
    log(f"Artikeltekst hentet til {sum(1 for t in tekster.values() if t)} af {len(urls)} artikler")

    def opgave(h):
        dele = [f"### {h['id']} · {h['niveau']} · sektion {h['sektion']}{' · overset i Danmark' if h.get('overset') else ''}",
                f"Emne: {h.get('emne', '')}", "Kildemateriale:"]
        for kid in h["kilder"]:
            n = nyheder_idx[kid]
            tid = datetime.fromisoformat(n["tid"]).astimezone(TZ)
            dele.append(f"[{n['medie']} ({n['land']}), {tid:%d.%m %H:%M}] {n['titel']}. {n['resume']}")
            if tekster.get(kid):
                dele.append("Artikeltekst: " + tekster[kid])
        return "\n".join(dele)

    resultat = {"historier": []}
    forside = [h for h in plan_hist if h["sektion"] in ("forside", "kortnyt")]
    resten = [h for h in plan_hist if h not in forside]
    for portion in (forside, resten):
        if not portion:
            continue
        prompt = (PIPE / "prompts" / "skrivning.md").read_text(encoding="utf-8").format(
            dato=render.dansk_dato(d), opgaver="\n\n".join(opgave(h) for h in portion))
        log(f"Skrivning: {len(portion)} historier")
        svar = gemini(prompt, 0.5)
        for k in ("motto", "dagens_tal", "kortnyt_titel"):
            if svar.get(k) and not resultat.get(k):
                resultat[k] = svar[k]
        resultat["historier"].extend(svar.get("historier") or [])
    return resultat


# ---------------------------------------------------------------- design (afsnit 14 i designguiden)

UGEDAGS_FORSIDE = ["A", "C", "D", "F", "A", "E", "B"]
MODUL_PLANER = {
    1: [["M6"]],
    2: [["M1"], ["M3"]],
    3: [["M4"], ["M2"]],
    4: [["M1", "M3"], ["M5"], ["M3", "M3"], ["M3", "M1"]],
    5: [["M4", "M3"], ["M2", "M1"], ["M1", "M2"], ["M3", "M4"]],
    6: [["M4", "M2"], ["M2", "M4"], ["M1", "M5"], ["M3", "M5"], ["M2", "M2"]],
}


def ord_antal(h) -> int:
    return sum(len(a.get("tekst", "").split()) for a in h.get("afsnit") or [])


def vaelg_design(forrige: dict, forslag: str, d: date, navn: str, sek: dict, antal_t1: int) -> dict:
    fr = forrige or {}
    raekke = d.toordinal()

    # Forside: indholdets forslag, ellers ugedagsrotationen, aldrig samme som i går
    kandidater = [forslag] + UGEDAGS_FORSIDE[d.weekday():] + UGEDAGS_FORSIDE[:d.weekday()] + list("ADCFB")
    forside = next(f for f in kandidater if f in "ABCDEF" and f != fr.get("forside") and (f != "E" or antal_t1 >= 2))

    hoveder = ["H4", "H1", "H2", "H3"] if forside == "B" else ["H1", "H2", "H3", "H4"]
    hoveder = hoveder[raekke % 4:] + hoveder[:raekke % 4] if forside != "B" else hoveder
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
    for i, sid in enumerate(("norden", "europa", "verden")):
        hist = sek.get(sid) or []
        n = len(hist)
        if not n:
            continue
        planer = MODUL_PLANER[min(n, 6)]
        skift = (raekke + i) % len(planer)
        planer = planer[skift:] + planer[:skift]
        valgt = None
        for p in planer:
            if p[0] == forrige_foerste and len(planer) > 1:
                continue
            if "M6" in p and m6_brugt and len(planer) > 1:
                continue
            if "M5" in p:
                start = sum(MODUL_ANTAL[m] for m in p[:p.index("M5")])
                if any(h["niveau"] != "T3" or ord_antal(h) > 140 for h in hist[start:start + 4]):
                    continue
            valgt = p
            break
        valgt = valgt or planer[0]
        m6_brugt = m6_brugt or "M6" in valgt
        moduler[sid] = valgt
        forrige_foerste = valgt[0]
    return {"forside": forside, "hoved": hoved, "fraktur": fraktur, "saet": saet, "margen": margen, "moduler": moduler}


MODUL_ANTAL = render.MODUL_ANTAL


# ---------------------------------------------------------------- saml udgaven

def saml(plan, skrevet, nyheder_idx, udgaver, d, nr) -> dict:
    skrevet_idx = {h.get("id"): h for h in skrevet.get("historier", [])}
    gaar = d - timedelta(days=1)
    historier = []
    for p in plan:
        s = skrevet_idx.get(p["id"])
        if not s or not s.get("rubrik") or not s.get("afsnit"):
            log(f"  Springer {p['id']} over: ikke skrevet")
            continue
        h = {**s, "niveau": p["niveau"], "sektion": p["sektion"], "overset": bool(p.get("overset"))}
        kl, set_ = [], set()
        nyeste = None
        for kid in p["kilder"]:
            n = nyheder_idx.get(kid)
            if not n or n["url"] in set_:
                continue
            set_.add(n["url"])
            kl.append({"medie": n["medie"], "land": n["land"], "url": n["url"]})
            t = datetime.fromisoformat(n["tid"]).astimezone(TZ).date()
            nyeste = max(nyeste, t) if nyeste else t
        if not kl:
            continue
        h["kildeliste"] = kl
        o = nyheder_idx[p["kilder"][0]]["omraade"]
        h["omraade"] = {"danmark": "norden"}.get(o, o)
        if nyeste and nyeste < gaar:
            h["kildedato"] = render.kort_dato(nyeste)
        if h["niveau"] == "T4":
            h.pop("sted", None)
            for a in h.get("afsnit", []):
                a["maerke"] = None
        historier.append(h)

    # Grænser fra designguiden
    t1 = [h for h in historier if h["niveau"] == "T1"]
    for h in historier:
        if h["niveau"] != "T1":
            h["faktaboks"] = None
            h["grafik"] = None
    for h in t1[1:]:
        h["faktaboks"] = None
    citat_set = False
    for h in historier:
        if h.get("citat") and h["niveau"] in ("T1", "T2") and not citat_set:
            citat_set = True
        else:
            h["citat"] = None
    tegninger = 0
    for h in historier:
        if h.get("tegning") and tegninger < 2 and h["niveau"] != "T4":
            tegninger += 1
        else:
            h["tegning"] = None
    oversete = 0
    for h in historier:
        if h.get("overset"):
            oversete += 1
            h["overset"] = oversete <= 4
    return historier


def find_navn(forslag, brugte, historier) -> str:
    for n in forslag or []:
        n = str(n).strip().strip("»«\"")
        if n and len(n) <= 22 and n.lower() not in brugte:
            return n
    top = next((h for h in historier if h["niveau"] == "T1"), historier[0])
    land = (top.get("kicker") or "Nordlige").split("·")[0].strip()
    for avisord in ("Posten", "Tidende", "Kureren", "Telegrafen", "Herolden", "Journal", "Morgenblad", "Dagblad"):
        n = f"{land}-{avisord}"
        if len(n) <= 22 and n.lower() not in brugte:
            return n
    return f"Morgenbladet {datetime.now(TZ):%j}"


def normaliser_plan(plan_raw, nyheder_idx) -> tuple[list, str]:
    plan = []
    for i, p in enumerate(plan_raw.get("historier") or [], 1):
        kilder = [k for k in (p.get("kilder") or []) if k in nyheder_idx]
        niv = p.get("niveau") if p.get("niveau") in ("T1", "T2", "T3", "T4") else "T3"
        sekt = p.get("sektion") if p.get("sektion") in ("forside", "norden", "europa", "verden", "kortnyt") else None
        if not kilder:
            continue
        if not sekt or (sekt == "forside" and niv not in ("T1", "T2")):
            o = nyheder_idx[kilder[0]]["omraade"]
            sekt = {"danmark": "norden"}.get(o, o)
        if niv == "T4":
            sekt = "kortnyt"
        if niv == "T1":
            sekt = "forside"
        plan.append({"id": f"h{i}", "niveau": niv, "sektion": sekt, "kilder": kilder,
                     "overset": bool(p.get("overset")), "emne": p.get("emne", "")})
    # Præcis én T2 på forsiden; de andre flyttes til deres sektion
    fs = [p for p in plan if p["sektion"] == "forside" and p["niveau"] == "T2"]
    for p in fs[1:]:
        o = nyheder_idx[p["kilder"][0]]["omraade"]
        p["sektion"] = {"danmark": "norden"}.get(o, o)
    if not fs:
        t2 = next((p for p in plan if p["niveau"] == "T2"), None)
        if t2:
            t2["sektion"] = "forside"
    t1 = [p for p in plan if p["niveau"] == "T1"]
    if not t1 and plan:
        plan[0]["niveau"], plan[0]["sektion"] = "T1", "forside"
    forslag = plan_raw.get("forside") if plan_raw.get("forside") in list("ABCDEF") else "A"
    if len(t1) > 2:
        for p in t1[2:]:
            p["niveau"] = "T2"
            o = nyheder_idx[p["kilder"][0]]["omraade"]
            p["sektion"] = {"danmark": "norden"}.get(o, o)
    if len(t1) == 2 and forslag != "E":
        p = t1[1]
        p["niveau"] = "T2"
        o = nyheder_idx[p["kilder"][0]]["omraade"]
        p["sektion"] = {"danmark": "norden"}.get(o, o)
    # Højst 6 historier pr. sektion
    for sid in ("norden", "europa", "verden"):
        s = [p for p in plan if p["sektion"] == sid]
        for p in s[6:]:
            plan.remove(p)
    return plan, forslag


# ---------------------------------------------------------------- gem

def gem(ud: dict, d: date):
    DATA.mkdir(parents=True, exist_ok=True)
    ARKIV.mkdir(parents=True, exist_ok=True)
    data = {k: v for k, v in ud.items() if k != "dato_obj"}
    (DATA / f"{d.isoformat()}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    (SITE / "index.html").write_text(render.avis(ud, "arkiv/"), encoding="utf-8")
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
    ap.add_argument("--force", action="store_true", help="kør uanset klokkeslæt og overskriv dagens udgave")
    ap.add_argument("--mock", action="store_true", help="testudgave uden nøgler og net")
    ap.add_argument("--ud", help="mappe til mock-output (standard: /tmp/morgenavis-test)")
    args = ap.parse_args()

    nu = datetime.now(TZ)
    d = nu.date()

    if args.mock:
        mock = json.loads((PIPE / "testdata" / "mock.json").read_text(encoding="utf-8"))
        d = date.fromisoformat(mock["dato"])
        sek = {s: [h for h in mock["historier"] if h["sektion"] == s and h["niveau"] in ("T2", "T3")] for s in ("norden", "europa", "verden")}
        design = mock.get("design") or vaelg_design(mock.get("forrige_design"), mock.get("forside", "A"), d, mock["navn"], sek,
                                                    sum(h["niveau"] == "T1" for h in mock["historier"]))
        ud = {**mock, "design": design, "dato_obj": d}
        mappe = Path(args.ud or "/tmp/morgenavis-test")
        mappe.mkdir(parents=True, exist_ok=True)
        (mappe / "index.html").write_text(render.avis(ud, "arkiv/"), encoding="utf-8")
        log(f"Testudgave skrevet til {mappe / 'index.html'} med design {design}")
        return

    if not args.force:
        if nu.hour < 6:
            log(f"Klokken er {nu:%H:%M} i København. Udgaven laves først efter kl. 6.")
            return
        if (DATA / f"{d.isoformat()}.json").exists():
            log(f"Dagens udgave ({d}) findes allerede.")
            return

    udgaver = [u for u in tidligere_udgaver() if u.get("dato") and u["dato"] < d.isoformat()]
    forrige = udgaver[-1] if udgaver else {}
    nr = int(forrige.get("nr", 0)) + 1
    log(f"Laver Nr. {nr} for {d}")

    gaar_urls = {k["url"] for h in forrige.get("historier", []) for k in h.get("kildeliste", [])}
    nyheder = [n for n in hent_feeds(nu) if n["url"] not in gaar_urls]
    log(f"{len(nyheder)} nye nyheder fra feeds")
    if len(nyheder) < 20:
        sys.exit("For få nyheder fra feeds. Tjek loggen for feeds, der fejler.")

    plan_raw = redaktion(nyheder, udgaver, nr, d)
    nyheder_idx = {n["id"]: n for n in nyheder}
    plan, forslag = normaliser_plan(plan_raw, nyheder_idx)
    log(f"Plan: {len(plan)} historier, forside {forslag}")

    skrevet = skriv(plan, nyheder_idx, d)
    historier = saml(plan, skrevet, nyheder_idx, udgaver, d, nr)
    if not any(h["niveau"] == "T1" for h in historier):
        sys.exit("Ingen tophistorie blev skrevet.")

    navn = find_navn(plan_raw.get("navneforslag"), alle_navne(udgaver), historier)
    sek = {s: [h for h in historier if h["sektion"] == s and h["niveau"] in ("T2", "T3")] for s in ("norden", "europa", "verden")}
    for s in sek.values():
        s.sort(key=lambda h: 0 if h["niveau"] == "T2" else 1)
    ordnet = ([h for h in historier if h["sektion"] in ("forside", "kortnyt")]
              + [h for s in ("norden", "europa", "verden") for h in sek[s]])
    design = vaelg_design(forrige.get("design"), forslag, d, navn, sek, sum(h["niveau"] == "T1" for h in ordnet))
    if design["forside"] in ("B", "E"):
        # Banner og tvilling har ingen plads til en anden historie på forsiden: den flyttes til sin sektion,
        # og Kort nyt er et vandret bånd med præcis fire notitser.
        for h in [h for h in ordnet if h["sektion"] == "forside" and h["niveau"] == "T2"]:
            h["sektion"] = h.get("omraade", "verden")
            sek[h["sektion"]].insert(0, h)
        notitser = [h for h in ordnet if h["niveau"] == "T4"]
        for h in notitser[4:]:
            ordnet.remove(h)
        for sid in sek:
            sek[sid] = sek[sid][:6]
        ordnet = ([h for h in ordnet if h["sektion"] in ("forside", "kortnyt")]
                  + [h for s in ("norden", "europa", "verden") for h in sek[s]])
        design = vaelg_design(forrige.get("design"), forslag, d, navn, sek, sum(h["niveau"] == "T1" for h in ordnet))

    ud = {"nr": nr, "dato": d.isoformat(), "navn": navn, "design": design,
          "motto": skrevet.get("motto"), "dagens_tal": skrevet.get("dagens_tal"),
          "kortnyt_titel": skrevet.get("kortnyt_titel") or "Kort nyt",
          "historier": ordnet, "dato_obj": d}
    gem(ud, d)
    log(f"Færdig: {navn} – Nr. {nr}, {len(ordnet)} historier, design {design}")


if __name__ == "__main__":
    main()
