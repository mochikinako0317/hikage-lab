"""Base map images for the page (equirectangular, lon/lat boxes given in web/dist/maps.json).
jp.png    : Japan, hillshade from z7 tiles.
"""
import json, pathlib
import numpy as np
from PIL import Image
from dem import Mosaic

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "web/dist"
VIEWS = {"jp": (128.6, 30.9, 146.0, 45.6, 0.01, 8)}


def shade(h, cell_m):
    gy, gx = np.gradient(h, cell_m)
    az, alt = np.radians(315), np.radians(45)
    slope = np.arctan(np.hypot(gx, gy) * 2.0)
    aspect = np.arctan2(-gx, gy)
    s = np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - aspect)
    return np.clip(s, 0, 1)


def render(key):
    lon0, lat0, lon1, lat1, res, z = VIEWS[key]
    m = Mosaic(z, lon0, lat0, lon1, lat1)
    lons = np.arange(lon0, lon1, res) + res / 2
    lats = np.arange(lat1, lat0, -res) - res / 2
    L, B = np.meshgrid(lons, lats)
    h = m.elev(L, B)
    land = h > 0
    cell = res * 111000 * np.array([1.0])
    s = shade(h, cell[0])
    paper = np.array([244, 239, 228], float)
    sea = np.array([214, 226, 232], float)
    ink = np.array([120, 112, 98], float)
    t = (0.35 + 0.65 * s)[..., None]
    img = np.where(land[..., None], paper * t + ink * (1 - t) * 0.0 + paper * 0 , sea)
    hi = np.clip(h / 3000, 0, 1)[..., None]
    img = np.where(land[..., None], img * (1 - 0.25 * hi), img)
    if key == "fuji":
        V = np.load(ROOT / "results/viewshed_z10.npz")
        vi = np.round((V["lats"][0] - B) / 0.005).astype(int).clip(0, len(V["lats"]) - 1)
        vj = np.round((L - V["lons"][0]) / 0.005).astype(int).clip(0, len(V["lons"]) - 1)
        vis = V["v13"][vi, vj]
        tint = np.array([214, 86, 58], float)
        img = np.where(vis[..., None], img * 0.45 + tint * 0.55, img)
    Image.fromarray(img.clip(0, 255).astype(np.uint8)).save(OUT / f"{key}.png", optimize=True)
    return dict(lon0=lon0, lat0=lat0, lon1=lon1, lat1=lat1, w=len(lons), h=len(lats))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    meta = {k: render(k) for k in VIEWS}
    (OUT / "maps.json").write_text(json.dumps(meta))
    print(meta)
