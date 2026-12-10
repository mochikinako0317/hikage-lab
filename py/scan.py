"""Stage 1 (coarse, all settlements) and stage 2 (fine, the darkest candidates) winter-sun scan.

Stage 1: z11 near (<3 km, 50 m steps) + z10 far (<20 km, 150 m), azimuths 110..250 every 2 deg.
Stage 2: z12 near (<2 km, 30 m) + z12 mid (<8 km, 40 m) + z11 far (<30 km, 80 m), every 1 deg from 100 to 260.
Stage 3: as stage 2 with z13 near (15 m steps) for the final ranking.
(On 30 mountain hamlets z12 vs z13 differ by a median 2 min, 90th pct 22 min; z11 coarse overestimates by ~30 min.)
Output CSV rows: id, name, place, lon, lat, ground, sun_min (solstice), day_min (sea horizon), sunless_days, longest_run.
"""
import csv, datetime as dt, json, pathlib, sys
from multiprocessing import Pool
import numpy as np
from horizon import Horizon, sunshine, sunless_days, dest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SOLSTICE = dt.date(2026, 12, 22)
CFG = {
    1: dict(kw=dict(z_near=11, z_far=10, near=3000, far=20000, step_near=50, step_far=150, maxtiles=250), azs=np.arange(110, 251, 2.0)),
    2: dict(kw=None, azs=np.arange(100, 261, 1.0)),
    3: dict(kw=None, azs=np.arange(100, 261, 1.0)),
}
_H = None


class Fine:
    """Three-zoom horizon for stage 2."""
    def __init__(self, z=12):
        self.a = Horizon(z_near=z, z_far=12, near=2000, far=8000, step_near=15 if z >= 13 else 30, step_far=40, maxtiles=250)
        self.b = Horizon(z_near=11, z_far=11, near=8000, far=30000, step_near=80, step_far=80, maxtiles=250)

    def __call__(self, lon, lat, azs):
        h1, h0 = self.a(lon, lat, azs)
        h2, _ = self.b(lon, lat, azs, ground=h0)
        return np.maximum(h1, h2), h0


def init(stage):
    global _H
    _H = Horizon(**CFG[stage]["kw"]) if stage == 1 else Fine(12 if stage == 2 else 13)


def work(args):
    stage, p = args
    azs = CFG[stage]["azs"]
    try:
        hz, h0 = _H(p["lon"], p["lat"], azs)
        if h0 <= 0:
            return None
        m, m0, *_ = sunshine(hz, azs, p["lat"], p["lon"], SOLSTICE)
        extra = []
        if stage == 3:
            mc, best = m, (m, hz, h0, p["lon"], p["lat"])
            for a in range(0, 360, 45):
                lo, la = dest(p["lon"], p["lat"], a, 100.0)
                lo, la = float(lo), float(la)
                hz2, g2 = _H(lo, la, azs)
                m2, *_ = sunshine(hz2, azs, la, lo, SOLSTICE)
                if m2 > best[0]:
                    best = (m2, hz2, g2, lo, la)
            m, hz, h0 = best[0], best[1], best[2]
            extra = [round(mc), round(best[3], 5), round(best[4], 5)]
        nd, run = sunless_days(hz, azs, p["lat"], p["lon"]) if m < 90 else (0, 0)
        row = [p["id"], p["name"], p["place"], round(p["lon"], 5), round(p["lat"], 5), round(h0), round(m), round(m0), nd, run]
        if stage >= 2:
            row.append(" ".join(f"{v:.2f}" for v in hz))
        row += extra
        return row
    except Exception as e:
        print("ERR", p["id"], e, flush=True)
        return None


def load_places():
    """data/places.json from extract.py (Geofabrik Japan extract)."""
    return json.loads((ROOT / "data/places.json").read_text())


def run(stage, places, out):
    done = set()
    if out.exists():
        done = {int(r[0]) for r in csv.reader(out.open()) if r and r[0].isdigit()}
    todo = [p for p in places if p["id"] not in done]
    todo.sort(key=lambda p: (int(p["lat"] * 4), int(p["lon"] * 4)))   # tile locality
    print(f"stage {stage}: {len(todo)} to do ({len(done)} done)", flush=True)
    new = not out.exists()
    with out.open("a", newline="") as fh, Pool(8, initializer=init, initargs=(stage,)) as pool:
        w = csv.writer(fh)
        if new:
            w.writerow(["id", "name", "place", "lon", "lat", "ground", "sun_min", "day_min", "sunless_days", "longest_run"] + (["hz"] if stage >= 2 else []) + (["sun_centre", "best_lon", "best_lat"] if stage == 3 else []))
        for k, row in enumerate(pool.imap(work, [(stage, p) for p in todo], chunksize=16)):
            if row:
                w.writerow(row)
            if k % 2000 == 0:
                fh.flush(); print(k, flush=True)


if __name__ == "__main__":
    stage = int(sys.argv[1])
    if stage == 1:
        run(1, load_places(), ROOT / "results/stage1.csv")
    elif stage == 2:
        # candidates: coarse sun < 240 min (coarse overestimates), plus the sun-name sites and their neighbours
        import pandas as pd
        s1 = pd.read_csv(ROOT / "results/stage1.csv")
        cand = s1[s1.sun_min < 240]
        extra = json.loads((ROOT / "data/sun_targets.json").read_text()) if (ROOT / "data/sun_targets.json").exists() else []
        P = [dict(id=int(r.id), name=r.name, place=r.place, lon=r.lon, lat=r.lat) for r in cand.itertuples()] + extra
        run(2, P, ROOT / "results/stage2.csv")
    else:
        import pandas as pd
        s2 = pd.read_csv(ROOT / "results/stage2.csv")
        lim = int(sys.argv[2]) if len(sys.argv) > 2 else 150     # centre minutes; best-of-nine can only raise them
        cand = s2[s2.sun_min < lim]
        run(3, [dict(id=int(r.id), name=r.name, place=r.place, lon=r.lon, lat=r.lat) for r in cand.itertuples()], ROOT / "results/stage3.csv")
