"""Judge candidate settlements by their houses, not by the place point.

A place node marks a name, not necessarily the houses: a large 大字 (quarter) can have its point on a mountainside.
For every candidate (stage 2 solstice sunshine < LIM min at the place point) this takes the OSM buildings within
RADIUS m of the point and computes solstice sunshine at each building (z13 near field, same horizon as stage 3).

  python buildings.py extract   -> data/buildings.json  {place id: [[lon, lat], ...]}   (one pass over buildings.osm.pbf)
  python buildings.py gsi       -> adds building outlines from GSI vector tiles (experimental_bvmap z16, layer
                                   "building"), which cover rural Japan far better than OSM; merged, deduplicated at 8 m
  python buildings.py scan      -> results/buildings.csv  place id, building index, lon, lat, ground, sun_min, sunless_days
"""
import csv, json, math, pathlib, sys
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
LIM, RADIUS, MAXB = 240, 400.0, 60


def candidates():
    import pandas as pd
    s2 = pd.read_csv(ROOT / "results/stage2.csv").drop_duplicates("id")
    return s2[s2.sun_min < LIM][["id", "name", "place", "lon", "lat"]]


def extract():
    import osmium
    C = candidates()
    cell = lambda lon, lat: (int(math.floor(lon * 100)), int(math.floor(lat * 100)))   # 0.01 deg cells
    want = {}
    for r in C.itertuples():
        cx, cy = cell(r.lon, r.lat)
        for dx in range(-1, 2):
            for dy in range(-1, 2):
                want.setdefault((cx + dx, cy + dy), []).append(r)

    class H(osmium.SimpleHandler):
        def __init__(self):
            super().__init__()
            self.loc, self.b = {}, []

        def node(self, n):
            if cell(n.location.lon, n.location.lat) in want:
                self.loc[n.id] = (n.location.lon, n.location.lat)

        def way(self, w):
            pts = [self.loc[nd.ref] for nd in w.nodes if nd.ref in self.loc]
            if len(pts) >= 3:
                self.b.append((sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)))

    h = H()
    h.apply_file(str(ROOT / "data/raw/buildings.osm.pbf"))
    B = np.array(h.b) if h.b else np.zeros((0, 2))
    out = {}
    for r in C.itertuples():
        d = np.hypot((B[:, 0] - r.lon) * 111320 * math.cos(math.radians(r.lat)), (B[:, 1] - r.lat) * 110570)
        idx = np.argsort(d)
        idx = idx[d[idx] < RADIUS][:MAXB]           # the nearest MAXB houses within RADIUS
        out[str(r.id)] = [[round(float(B[i, 0]), 6), round(float(B[i, 1]), 6)] for i in idx]
    (ROOT / "data/buildings.json").write_text(json.dumps(out))
    n = [len(v) for v in out.values()]
    print(len(B), "buildings in cells;", len(out), "places;", sum(x > 0 for x in n), "with buildings; total", sum(n))


def gsi():
    import requests, time, mapbox_vector_tile as mvt
    C = candidates()
    B = json.loads((ROOT / "data/buildings.json").read_text())
    cache = ROOT / "data/raw/bvmap"
    cache.mkdir(parents=True, exist_ok=True)
    z, n = 16, 2 ** 16
    tx = lambda lon: (lon + 180) / 360 * n
    ty = lambda lat: (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n
    def get(x, y):
        f = cache / f"{x}_{y}.pbf"
        if not f.exists():
            r = requests.get(f"https://cyberjapandata.gsi.go.jp/xyz/experimental_bvmap/{z}/{x}/{y}.pbf", timeout=30)
            f.write_bytes(r.content if r.ok else b"")
            time.sleep(0.05)
        raw = f.read_bytes()
        if not raw:
            return []
        t = mvt.decode(raw)
        L = t.get("building")
        if not L:
            return []
        ext, out = L["extent"], []
        for ft in L["features"]:
            g = ft["geometry"]
            c = g["coordinates"]
            pts = c if g["type"] == "LineString" else c[0] if g["type"] == "Polygon" else [p for part in c for p in (part[0] if g["type"] == "MultiPolygon" else part)]
            px = sum(p[0] for p in pts) / len(pts); py = sum(p[1] for p in pts) / len(pts)
            X = (x + px / ext); Y = (y + 1 - py / ext)          # mvt decode flips y by default
            lon = X / n * 360 - 180
            lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * Y / n))))
            out.append((lon, lat))
        return out
    added = 0
    for r in C.itertuples():
        dlon = RADIUS / (111320 * math.cos(math.radians(r.lat))); dlat = RADIUS / 110570
        G = []
        for x in range(int(tx(r.lon - dlon)), int(tx(r.lon + dlon)) + 1):
            for y in range(int(ty(r.lat + dlat)), int(ty(r.lat - dlat)) + 1):
                G += get(x, y)
        have = B.get(str(r.id), [])
        allp = [tuple(p) for p in have]
        for lon, lat in G:
            d = math.hypot((lon - r.lon) * 111320 * math.cos(math.radians(r.lat)), (lat - r.lat) * 110570)
            if d >= RADIUS:
                continue
            if any(math.hypot((lon - a) * 91000, (lat - b) * 110570) < 8 for a, b in allp):
                continue
            allp.append((lon, lat)); added += 1
        allp.sort(key=lambda p: math.hypot((p[0] - r.lon) * 111320 * math.cos(math.radians(r.lat)), (p[1] - r.lat) * 110570))
        B[str(r.id)] = [[round(a, 6), round(b, 6)] for a, b in allp[:MAXB]]
    (ROOT / "data/buildings.json").write_text(json.dumps(B))
    n_ = [len(v) for v in B.values()]
    print("added", added, "GSI buildings;", sum(x > 0 for x in n_), "of", len(B), "places with buildings; kept", sum(n_))


_H = None


def init():
    global _H
    from scan import Fine
    _H = Fine(13)


def work(a):
    import datetime as dt
    from horizon import sunshine, sunless_days
    pid, k, lon, lat = a
    azs = np.arange(100, 261, 1.0)
    try:
        hz, h0 = _H(lon, lat, azs)
        m, *_ = sunshine(hz, azs, lat, lon, dt.date(2026, 12, 22))
        nd = sunless_days(hz, azs, lat, lon)[0] if m < 90 else 0
        return [pid, k, lon, lat, round(h0), round(m), nd]
    except Exception as e:
        print("ERR", pid, k, e, flush=True)
        return None


def scan():
    from multiprocessing import Pool
    B = json.loads((ROOT / "data/buildings.json").read_text())
    out = ROOT / "results/buildings.csv"
    done = set()
    if out.exists():
        done = {(r[0], r[1]) for r in csv.reader(out.open()) if r and r[0] != "place"}
    jobs = [(pid, k, lon, lat) for pid, v in B.items() for k, (lon, lat) in enumerate(v) if (pid, str(k)) not in done]
    print(len(jobs), "buildings to do", flush=True)
    new = not out.exists()
    with out.open("a", newline="") as fh, Pool(8, initializer=init) as pool:
        w = csv.writer(fh)
        if new:
            w.writerow(["place", "b", "lon", "lat", "ground", "sun_min", "sunless_days"])
        for i, row in enumerate(pool.imap(work, jobs, chunksize=8)):
            if row:
                w.writerow(row)
            if i % 2000 == 0:
                fh.flush(); print(i, flush=True)


if __name__ == "__main__":
    {"extract": extract, "gsi": gsi, "scan": scan}[sys.argv[1]]()
