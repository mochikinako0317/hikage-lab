"""Skyline of one representative house per judged settlement (the house with the median solstice sunshine), for the page.
Writes results/repr.csv: place, lon, lat, ground, sun_min, sunless_days, hz (100..260 deg)."""
import csv, datetime as dt, pathlib
from multiprocessing import Pool
import numpy as np
import pandas as pd
from horizon import sunshine, sunless_days

ROOT = pathlib.Path(__file__).resolve().parent.parent
MINB = 5
_H = None


def init():
    global _H
    from scan import Fine
    _H = Fine(13)


def work(a):
    pid, lon, lat = a
    azs = np.arange(100, 261, 1.0)
    hz, h0 = _H(lon, lat, azs)
    m, *_ = sunshine(hz, azs, lat, lon, dt.date(2026, 12, 22))
    nd = sunless_days(hz, azs, lat, lon)[0] if m < 90 else 0
    return [pid, lon, lat, round(h0), round(m), nd, " ".join(f"{v:.2f}" for v in hz)]


if __name__ == "__main__":
    b = pd.read_csv(ROOT / "results/buildings.csv")
    jobs = []
    for pid, g in b.groupby("place"):
        if len(g) < MINB:
            continue
        g = g.sort_values(["sun_min", "b"])
        r = g.iloc[(len(g) - 1) // 2]                      # lower median house
        jobs.append((int(pid), float(r.lon), float(r.lat)))
    with Pool(8, initializer=init) as pool, (ROOT / "results/repr.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["place", "lon", "lat", "ground", "sun_min", "sunless_days", "hz"])
        for row in pool.imap(work, jobs, chunksize=4):
            w.writerow(row)
    print(len(jobs), "representative houses")
