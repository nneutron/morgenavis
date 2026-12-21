#!/usr/bin/env python3
"""Viser artikelteksterne til de valgte historier i ét kald.

    python3 pipeline/laes.py n12:5000 n40:3000 n41 n77:900

Standard er 2000 tegn pr. artikel; tallet efter kolon giver flere eller færre. Teksterne ligger i
/tmp/nyheder/tekster (grenen »nyheder«). Brug --nyheder for en anden mappe.
"""

from __future__ import annotations

import argparse
from pathlib import Path

STANDARD = 2000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ider", nargs="+", help="id'er fra nyheder.md, evt. med :antal tegn")
    ap.add_argument("--nyheder", default="/tmp/nyheder")
    args = ap.parse_args()
    mappe = Path(args.nyheder) / "tekster"
    for arg in args.ider:
        nid, _, n = arg.strip(",").partition(":")
        graense = int(n) if n.isdigit() else STANDARD
        f = mappe / f"{nid}.txt"
        if not f.exists():
            print(f"=== {nid}: findes ikke\n")
            continue
        hoved, _, krop = f.read_text(encoding="utf-8").partition("\n\n")
        titel, meta = (hoved.splitlines() + ["", ""])[:2]       # tredje linje er linket; det slår byg.py op
        krop = krop.strip()
        if len(krop) > graense:
            krop = krop[:graense].rsplit(" ", 1)[0] + " […]"
        print(f"=== {nid} · {meta}\n{titel}\n{krop}\n")


if __name__ == "__main__":
    main()
