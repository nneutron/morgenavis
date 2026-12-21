#!/usr/bin/env python3
"""Henter dagens nyheder til morgenavisen. Kører gratis i GitHub Actions før Claude går i gang.

Resultatet lægges på grenen »nyheder« (overskrives hver dag):
  nyheder.md       Kompakt oversigt, som Claude læser én gang: næste nummer, gårsdagens historier,
                   brugte navne og alle nyheder fra det seneste døgn (26 timer) med korte id'er.
  nyheder.json     Id → medie, land, link, titel og tid. byg.py slår kilderne op her.
  tekster/<id>.txt Artiklens tekst, så Claude kan læse kilderne uden at hente dem på nettet.

    python pipeline/nyheder.py --ud /tmp/nyheder
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import re
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import feedparser
import requests
import trafilatura

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
TZ = ZoneInfo("Europe/Copenhagen")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0 Safari/537.36")
# Nogle medier afviser en browser-signatur fra et datacenter, men tillader en ærlig feedlæser.
UA_LAESER = "Mozilla/5.0 (compatible; Morgenavisen/1.0; +https://nneutron.github.io/morgenavis/)"
VINDUE_TIMER = 26
MAKS_PR_FEED = 15
MIN_TEKST = 600       # kortere tekster regnes ikke som fuld tekst
MAKS_TEKST = 8000

# Stof, avisen aldrig bringer: sport, underholdning, livsstil, video og lyd, debat.
SPRING_OVER = re.compile(
    r"/(sport|sports|football|soccer|cricket|rugby|tennis|golf|f1|formula-1|cycling|olympics|"
    r"entertainment|celebrity|showbiz|lifestyle|travel|food|recipes|video|videos|podcast|podcasts|"
    r"audio|horoscope|style|fashion|music|film|films|movies|tv|gaming|puzzles|quiz|crossword|"
    r"opinion|comment|commentisfree|obituaries|weather|livestyle|culture-and-lifestyle)(/|$|-)",
    re.IGNORECASE)
OMRAADER = [("norden", "Norden og Baltikum"), ("europa", "Europa"), ("verden", "Verden"),
            ("danmark", "Danmark (kun ved særlig betydning for Danmark)")]
UGEDAGE = ["mandag", "tirsdag", "onsdag", "torsdag", "fredag", "lørdag", "søndag"]
MAANEDER = ["januar", "februar", "marts", "april", "maj", "juni", "juli", "august",
            "september", "oktober", "november", "december"]


def log(*a):
    print(*a, flush=True)


def ren(s: str) -> str:
    s = re.sub(r"<[^>]+>", " ", s or "")
    return re.sub(r"\s+", " ", s).strip()


ACCEPT = "application/rss+xml, application/atom+xml, application/xml;q=0.9, text/xml;q=0.9, */*;q=0.8"


def hent(url: str, timeout: int, accept: str = ACCEPT) -> requests.Response:
    """Henter med browser-signatur; afvises det, prøves igen efter et øjeblik som feedlæser."""
    try:
        r = requests.get(url, headers={"User-Agent": UA, "Accept": accept, "Accept-Language": "en,da;q=0.8"},
                         timeout=timeout)
        if r.status_code == 200:
            return r
    except requests.RequestException:
        pass
    time.sleep(2)
    return requests.get(url, headers={"User-Agent": UA_LAESER, "Accept": accept}, timeout=timeout)


def hent_feed(feed: dict, graense: datetime) -> tuple[dict, list[dict], str]:
    try:
        r = hent(feed["url"], 25)
        r.raise_for_status()
        p = feedparser.parse(r.content)
    except requests.HTTPError as ex:
        return feed, [], f"fejl (HTTP {ex.response.status_code})"
    except Exception as ex:  # noqa: BLE001
        return feed, [], f"fejl ({ex.__class__.__name__})"
    ud = []
    for en in p.entries:
        t = en.get("published_parsed") or en.get("updated_parsed")
        tid = datetime(*t[:6], tzinfo=timezone.utc) if t else None
        if tid and tid < graense:
            continue
        link = (en.get("link") or "").strip()
        titel = ren(en.get("title"))
        if not link.startswith("http") or not titel or SPRING_OVER.search(link):
            continue
        ud.append({"medie": feed["medie"], "land": feed["land"], "omraade": feed["omraade"], "url": link,
                   "titel": titel, "resume": ren(en.get("summary"))[:300],
                   "tid": (tid or datetime.now(timezone.utc)).isoformat()})
    ud.sort(key=lambda n: n["tid"], reverse=True)
    return feed, ud[:MAKS_PR_FEED], f"{len(ud[:MAKS_PR_FEED])} nyheder"


def hent_tekst(url: str) -> str:
    try:
        r = hent(url, 20, accept="text/html,application/xhtml+xml,*/*;q=0.8")
        if r.status_code != 200:
            return ""
        tekst = trafilatura.extract(r.text, url=url, include_comments=False, include_tables=False,
                                    favor_precision=True) or ""
        return re.sub(r"\n{3,}", "\n\n", tekst).strip()[:MAKS_TEKST]
    except Exception:  # noqa: BLE001
        return ""


def historik(idag: date) -> tuple[dict, list[str]]:
    udgaver = []
    for f in sorted(DATA.glob("*.json")):
        if f.name == "navne.json":
            continue
        u = json.loads(f.read_text(encoding="utf-8"))
        if u.get("dato", "") < idag.isoformat():
            udgaver.append(u)
    navne = {u.get("navn", "") for u in udgaver}
    nf = DATA / "navne.json"
    if nf.exists():
        navne |= set(json.loads(nf.read_text(encoding="utf-8")))
    seneste = [u.get("navn", "") for u in udgaver]                  # i udgivelsesrækkefølge
    aeldre = sorted(n for n in navne if n and n not in seneste)
    return (udgaver[-1] if udgaver else {}), aeldre + [n for n in seneste if n]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ud", required=True, help="mappe til nyheder.md, nyheder.json og tekster/")
    ap.add_argument("--forrige", help="forrige kørsels mappe; bruges for feeds, der fejler nu")
    args = ap.parse_args()
    ud = Path(args.ud)
    (ud / "tekster").mkdir(parents=True, exist_ok=True)

    nu = datetime.now(timezone.utc)
    lokal = nu.astimezone(TZ)
    idag = lokal.date()
    forrige, navne = historik(idag)
    brugte_urls = {k.get("url") for h in forrige.get("historier", []) for k in h.get("kildeliste", [])}

    feeds = json.loads((ROOT / "pipeline" / "kilder.json").read_text(encoding="utf-8"))["feeds"]
    graense = nu - timedelta(hours=VINDUE_TIMER)
    # Forrige kørsel (en time før): dens nyheder bruges for et feed, der fejler nu
    gamle: dict[tuple, list[dict]] = {}
    fm = Path(args.forrige) if args.forrige else None
    if fm and (fm / "nyheder.json").exists():
        for gid, n in json.loads((fm / "nyheder.json").read_text(encoding="utf-8"))["nyheder"].items():
            if datetime.fromisoformat(n["tid"]) >= nu - timedelta(hours=VINDUE_TIMER):
                gamle.setdefault((n["medie"], n["land"], n["omraade"]), []).append(
                    {**n, "resume": "", "arv": str(fm / "tekster" / f"{gid}.txt")})

    fejl, alle = [], []
    with cf.ThreadPoolExecutor(10) as pool:
        for feed, nyh, status in pool.map(lambda f: hent_feed(f, graense), feeds):
            arv = gamle.get((feed["medie"], feed["land"], feed["omraade"]), []) if not nyh else []
            if arv:
                nyh = arv[:MAKS_PR_FEED]
                status += f"; {len(nyh)} nyheder fra forrige kørsel bruges"
            log(f"{feed['medie']} ({feed['land']}): {status}")
            if not nyh or arv:
                fejl.append(f"{feed['medie']} ({feed['land']}): {status}")
            alle.append((feed, nyh))

    # Sortér efter område og kilde, fjern dubletter og det, gårsdagens avis brugte
    set_, items = set(), []
    orden = {o: i for i, (o, _) in enumerate(OMRAADER)}
    for feed, nyh in sorted(alle, key=lambda x: orden.get(x[0]["omraade"], 9)):
        for n in nyh:
            noegle = n["url"].split("?")[0].split("#")[0].rstrip("/")
            if noegle in set_ or n["url"] in brugte_urls:
                continue
            set_.add(noegle)
            items.append(n)
    for i, n in enumerate(items, 1):
        n["id"] = f"n{i}"

    def tekst_til(n: dict) -> str:
        if n.get("arv"):
            p = Path(n["arv"])
            return p.read_text(encoding="utf-8").partition("\n\n")[2].strip() if p.exists() else ""
        return hent_tekst(n["url"])

    with cf.ThreadPoolExecutor(12) as pool:
        tekster = list(pool.map(tekst_til, items))
    for n, tekst in zip(items, tekster):
        n["tekst"] = len(tekst) >= MIN_TEKST
        tid = datetime.fromisoformat(n["tid"]).astimezone(TZ)
        hoved = (f"{n['titel']}\n{n['medie']} ({n['land']}) · {tid:%d.%m.%Y kl. %H.%M}\n{n['url']}\n\n")
        krop = tekst if n["tekst"] else (n["resume"] or "(ingen tekst)")
        (ud / "tekster" / f"{n['id']}.txt").write_text(hoved + krop + "\n", encoding="utf-8")
    log(f"{len(items)} nyheder, fuld tekst til {sum(n['tekst'] for n in items)}")

    (ud / "nyheder.json").write_text(json.dumps(
        {"dato": idag.isoformat(), "hentet": lokal.isoformat(timespec="minutes"),
         "nyheder": {n["id"]: {k: n[k] for k in ("medie", "land", "omraade", "url", "titel", "tid", "tekst")}
                     for n in items}}, ensure_ascii=False, indent=0), encoding="utf-8")

    # Oversigten: kompakt, så den koster få tokens at læse
    linjer = [f"# Nyheder til morgenavisen · {UGEDAGE[idag.weekday()]} {idag.day}. {MAANEDER[idag.month - 1]} {idag.year} ({idag.isoformat()})",
              f"Hentet kl. {lokal:%H.%M} fra {len(feeds) - len(fejl)} af {len(feeds)} kilder · {len(items)} nyheder fra de seneste "
              f"{VINDUE_TIMER} timer (tid = dag/kl.) · ✓ = fuld tekst: python3 pipeline/laes.py id …", ""]
    if forrige:
        linjer.append(f"Næste nummer: {int(forrige.get('nr', 0)) + 1}")
        linjer.append("Seneste avisnavne (byg.py afviser alle brugte navne): " + ", ".join(navne[-10:]))
        linjer.append(f"Gårsdagens historier (Nr. {forrige.get('nr')}, må ikke gentages):")
        linjer += [f"- {h.get('kicker', '')}: {h.get('rubrik', '')}" for h in forrige.get("historier", [])]
    else:
        linjer.append("Næste nummer: 1")
    for omr, overskrift in OMRAADER:
        gruppe = [n for n in items if n["omraade"] == omr]
        if not gruppe:
            continue
        linjer += ["", f"## {overskrift}"]
        medie = None
        for n in gruppe:
            if (n["medie"], n["land"]) != medie:
                medie = (n["medie"], n["land"])
                linjer.append(f"### {n['medie']} ({n['land']})")
            tid = datetime.fromisoformat(n["tid"]).astimezone(TZ)
            linjer.append(f"{n['id']} {tid:%d/%H:%M} {n['titel']}{' ✓' if n['tekst'] else ''}")
    if fejl:
        linjer += ["", "Kilder med problemer i dag: " + "; ".join(fejl)]
    (ud / "nyheder.md").write_text("\n".join(linjer) + "\n", encoding="utf-8")
    log(f"Oversigt: {len(linjer)} linjer, {sum(len(l) for l in linjer)} tegn")


if __name__ == "__main__":
    main()
