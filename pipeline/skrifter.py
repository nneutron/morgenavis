#!/usr/bin/env python3
"""Henter avisens skrifter fra Google Fonts og lægger dem på siden selv (site/fonts/).

Samme skriftfiler som før, men hostet sammen med avisen, så de kan forudindlæses og kommer
hurtigere frem. Det giver færre hop i teksten, mens siden indlæses og scrolles.
Kun latin og latin-ext (dansk, polsk, baltisk osv.) gemmes. Kører i GitHub Actions.

    python pipeline/skrifter.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
UD = ROOT / "site" / "fonts"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0 Safari/537.36")
SUBSETS = ("latin", "latin-ext")

# (nøgle, forespørgsler i prioriteret rækkefølge). Den første, der virker, bruges.
# Fraunces: kun de vægte, avisen bruger (700 opret, 400 kursiv); SOFT og WONK beholdes som akser,
# så kernens font-variation-settings ("SOFT" 50, "WONK" 0) virker præcis som før.
FAMILIER = [
    ("fraunces", ["Fraunces:ital,opsz,wght,SOFT,WONK@0,9..144,700,0..100,0..1;1,9..144,400,0..100,0..1",
                  "Fraunces:ital,opsz,wght,SOFT,WONK@0,9..144,100..900,0..100,0..1;1,9..144,100..900,0..100,0..1"]),
    ("franklin", ["Libre+Franklin:wght@400..800",
                  "Libre+Franklin:ital,wght@0,400;0,500;0,600;0,700;0,800;1,400"]),
    ("maguntia", ["UnifrakturMaguntia"]),
    ("cook", ["UnifrakturCook:wght@700"]),
    ("redaktion", ["Source+Serif+4:ital,opsz,wght@0,8..60,400..700;1,8..60,400",
                   "Source+Serif+4:ital,opsz,wght@0,8..60,400;0,8..60,600;0,8..60,700;1,8..60,400"]),
    ("caslon", ["Newsreader:ital,opsz,wght@0,6..72,400..700;1,6..72,400",
                "Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,600;0,6..72,700;1,6..72,400"]),
    ("arkiv", ["Libre+Baskerville:ital,wght@0,400;0,700;1,400"]),
    ("soendag", ["EB+Garamond:ital,wght@0,400..600;1,400",
                 "EB+Garamond:ital,wght@0,400;0,500;0,600;1,400"]),
]
BLOK = re.compile(r"/\*\s*([\w-]+)\s*\*/\s*@font-face\s*{([^}]*)}")


def felt(navn: str, tekst: str) -> str:
    m = re.search(navn + r":\s*([^;]+);", tekst)
    return m.group(1).strip() if m else ""


def main():
    UD.mkdir(parents=True, exist_ok=True)
    for gammel in UD.glob("*.woff2"):
        gammel.unlink()
    manifest = {"familier": {}, "forespoergsler": {}}
    for noegle, forslag in FAMILIER:
        css = None
        for q in forslag:
            r = requests.get(f"https://fonts.googleapis.com/css2?family={q}&display=swap",
                             headers={"User-Agent": UA}, timeout=30)
            print(f"{noegle}: {r.status_code} {q}")
            if r.status_code == 200 and "@font-face" in r.text:
                css = r.text
                manifest["forespoergsler"][noegle] = q
                break
        if css is None:
            raise SystemExit(f"Kunne ikke hente {noegle}")
        filer = []
        for subset, krop in BLOK.findall(css):
            if subset not in SUBSETS:
                continue
            # Google giver enten .../navn.woff2 eller .../l/font?kit=... (når en vægt skal skæres til)
            m = re.search(r"url\((https://[^)]+)\)\s*format\(['\"]?woff2", krop)
            if not m:
                print(f"  springer {subset} over: ingen woff2-fil i svaret")
                continue
            url = m.group(1)
            familie = felt("font-family", krop).strip("'\"")
            stil = felt("font-style", krop)
            vaegt = felt("font-weight", krop)
            fil = f"{noegle}-{stil}-{vaegt.replace(' ', '-')}-{subset}.woff2"
            data = requests.get(url, headers={"User-Agent": UA}, timeout=60).content
            if data[:4] != b"wOF2":
                print(f"  springer {fil} over: svaret er ikke en woff2-fil")
                continue
            (UD / fil).write_bytes(data)
            filer.append({"familie": familie, "stil": stil, "vaegt": vaegt, "subset": subset, "fil": fil,
                          "unicode": felt("unicode-range", krop), "stretch": felt("font-stretch", krop)})
        if not any(f["subset"] == "latin" for f in filer):
            raise SystemExit(f"Ingen latin-fil for {noegle}; siden bruger fortsat Google Fonts")
        manifest["familier"][noegle] = filer
        print(f"  {len(filer)} filer")
    (UD / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    total = sum(f.stat().st_size for f in UD.glob("*.woff2"))
    print(f"I alt {total // 1024} kB")


if __name__ == "__main__":
    main()
