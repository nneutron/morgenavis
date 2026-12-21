#!/usr/bin/env python3
"""Viser artikelteksterne til de valgte historier i ét kald.

    python3 pipeline/laes.py n12:6000 n40 n41      # standard 2500 tegn pr. artikel, n12 får 6000

Teksterne ligger i /tmp/nyheder/tekster (grenen »nyheder«). Brug --nyheder for en anden mappe.
"""

from __future__ import annotations

import argparse
from pathlib import Path

STANDARD = 2500


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ider", nargs="+", help="id'er fra nyheder.md, evt. med :antal tegn")
    ap.add_argument("--nyheder", default="/tmp/nyheder")
    args = ap.parse_args()
    mappe = Path(args.nyheder) / "tekster"
    for arg in args.ider:
        nid, _, n = arg.partition(":")
        graense = int(n) if n.isdigit() else STANDARD
        f = mappe / f"{nid}.txt"
        if not f.exists():
            print(f"=== {nid}: findes ikke\n")
            continue
        hoved, _, krop = f.read_text(encoding="utf-8").partition("\n\n")
        krop = krop.strip()
        if len(krop) > graense:
            krop = krop[:graense].rsplit(" ", 1)[0] + " […]"
        print(f"=== {nid} · {hoved}\n{krop}\n")


if __name__ == "__main__":
    main()
