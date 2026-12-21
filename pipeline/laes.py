#!/usr/bin/env python3
"""Samler artikelteksterne til de valgte historier i én eller to filer, der læses med Read.

    python3 pipeline/laes.py n12:5000 n40:5000 n7:3000 n31 n77:900

Standard er 2000 tegn pr. artikel; tallet efter kolon giver flere eller færre. Teksterne ligger i
/tmp/nyheder/tekster (grenen »nyheder«). Resultatet skrives til /tmp/kilder-1.txt (og -2, -3 …),
hver på højst 60.000 tegn, fordi lange kommandoudskrifter bliver afkortet, mens Read kan tage
en hel fil af den størrelse.
"""

from __future__ import annotations

import argparse
from pathlib import Path

STANDARD = 2000
FIL_MAKS = 60000
LINJE_MAKS = 1500        # meget lange linjer afkortes af Read; de brydes ved et punktum


def bryd(linje: str) -> list[str]:
    ud = []
    while len(linje) > LINJE_MAKS:
        i = linje.rfind(". ", 0, LINJE_MAKS)
        i = i + 1 if i > LINJE_MAKS // 2 else LINJE_MAKS
        ud.append(linje[:i].strip())
        linje = linje[i:].strip()
    return ud + [linje]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ider", nargs="+", help="id'er fra nyheder.md, evt. med :antal tegn")
    ap.add_argument("--nyheder", default="/tmp/nyheder")
    ap.add_argument("--ud", default="/tmp/kilder")
    args = ap.parse_args()
    mappe = Path(args.nyheder) / "tekster"
    for gammel in Path(args.ud).parent.glob(Path(args.ud).name + "-*.txt"):
        gammel.unlink()

    blokke, mangler = [], []
    for arg in args.ider:
        nid, _, n = arg.strip(",").partition(":")
        graense = int(n) if n.isdigit() else STANDARD
        f = mappe / f"{nid}.txt"
        if not f.exists():
            mangler.append(nid)
            continue
        hoved, _, krop = f.read_text(encoding="utf-8").partition("\n\n")
        titel, meta = (hoved.splitlines() + ["", ""])[:2]       # tredje linje er linket; det slår byg.py op
        krop = krop.strip()
        if len(krop) > graense:
            krop = krop[:graense].rsplit(" ", 1)[0] + " […]"
        linjer = [l for linje in krop.splitlines() for l in bryd(linje) if l.strip()]
        blokke.append(f"=== {nid} · {meta}\n{titel}\n" + "\n".join(linjer) + "\n")

    filer, cur = [], ""
    for b in blokke:
        if cur and len(cur) + len(b) > FIL_MAKS:
            filer.append(cur)
            cur = ""
        cur += b + "\n"
    if cur:
        filer.append(cur)
    navne = []
    for i, indhold in enumerate(filer, 1):
        p = Path(f"{args.ud}-{i}.txt")
        p.write_text(indhold, encoding="utf-8")
        navne.append(f"{p} ({len(indhold):,} tegn)".replace(",", "."))
    print(f"{len(blokke)} artikler skrevet til " + " og ".join(navne) + ". Læs filen/filerne med Read (samme tur).")
    if mangler:
        print("Findes ikke: " + " ".join(mangler))


if __name__ == "__main__":
    main()
