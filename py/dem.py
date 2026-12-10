import os
"""GSI elevation tiles (dem_png, DEM10B-derived) -> numpy mosaic in Web-Mercator pixel space.

Tile encoding: x = R*65536 + G*256 + B; h = x*0.01 m (x < 2^23), (x - 2^24)*0.01 (x > 2^23), no data at 2^23 (sea) -> 0.
Mosaic: one float32 array for a tile range at zoom Z; lookups by (lat, lon) with bilinear interpolation.
"""
import io, math, pathlib, time
import numpy as np
import requests
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE = ROOT / "data/raw/tiles"
URL = "https://cyberjapandata.gsi.go.jp/xyz/dem_png/{z}/{x}/{y}.png"
_sess = requests.Session()
_sess.headers["User-Agent"] = "fujimi-lab research script"


def lonlat_to_px(lon, lat, z):
    """Global pixel coordinates (256 px tiles)."""
    n = 256 * 2 ** z
    x = (np.asarray(lon) + 180.0) / 360.0 * n
    s = np.sin(np.radians(lat))
    y = (0.5 - np.log((1 + s) / (1 - s)) / (4 * math.pi)) * n
    return x, y


def px_to_lonlat(x, y, z):
    n = 256 * 2 ** z
    lon = np.asarray(x) / n * 360.0 - 180.0
    lat = np.degrees(np.arctan(np.sinh(math.pi * (1 - 2 * np.asarray(y) / n))))
    return lon, lat


def tile(z, x, y):
    """Elevation array 256x256 (sea / missing = 0)."""
    f = CACHE / f"{z}/{x}/{y}.png"
    miss = f.with_suffix(".none")
    if miss.exists():
        return None
    for _ in range(2):
        if not f.exists():
            if _fetch(z, x, y, f, miss) is None:
                return None
        try:
            a = np.asarray(Image.open(f).convert("RGB")).astype(np.int64)
            break
        except Exception:      # a partial file from an older, non-atomic writer: fetch again
            f.unlink(missing_ok=True)
    else:
        raise RuntimeError(f"tile {z}/{x}/{y} unreadable")
    return _decode(a)


def _fetch(z, x, y, f, miss):
    """Download one tile; write atomically (several worker processes share the cache)."""
    if True:
        f.parent.mkdir(parents=True, exist_ok=True)
        for attempt in range(4):
            try:
                r = _sess.get(URL.format(z=z, x=x, y=y), timeout=30)
                break
            except requests.RequestException:
                time.sleep(2 + 4 * attempt)
        else:
            raise RuntimeError(f"tile {z}/{x}/{y} failed")
        time.sleep(0.05)
        if r.status_code == 404:
            miss.touch()
            return None
        r.raise_for_status()
        tmp = f.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_bytes(r.content)
        os.replace(tmp, f)
        return True


def _decode(a):
    v = (a[..., 0] << 16) + (a[..., 1] << 8) + a[..., 2]
    h = np.where(v < 2 ** 23, v, v - 2 ** 24).astype(np.float32) * 0.01
    h[v == 2 ** 23] = 0.0
    return h


class Mosaic:
    def __init__(self, z, lon0, lat0, lon1, lat1):
        """Mosaic covering the lon/lat box (lon0 < lon1, lat0 < lat1)."""
        self.z = z
        x0, y1 = lonlat_to_px(lon0, lat0, z)
        x1, y0 = lonlat_to_px(lon1, lat1, z)
        self.tx0, self.ty0 = int(x0 // 256), int(y0 // 256)
        tx1, ty1 = int(x1 // 256), int(y1 // 256)
        nx, ny = tx1 - self.tx0 + 1, ty1 - self.ty0 + 1
        self.h = np.zeros((ny * 256, nx * 256), np.float32)
        for j in range(ny):
            for i in range(nx):
                t = tile(z, self.tx0 + i, self.ty0 + j)
                if t is not None:
                    self.h[j * 256:(j + 1) * 256, i * 256:(i + 1) * 256] = t
        self.ox, self.oy = self.tx0 * 256, self.ty0 * 256

    def local(self, lon, lat):
        x, y = lonlat_to_px(lon, lat, self.z)
        return x - self.ox, y - self.oy

    def elev(self, lon, lat):
        """Bilinear elevation at lon/lat arrays (pixel centres at +0.5); outside -> 0."""
        x, y = self.local(lon, lat)
        x = np.asarray(x) - 0.5
        y = np.asarray(y) - 0.5
        H, W = self.h.shape
        x0 = np.clip(np.floor(x).astype(np.int64), 0, W - 2)
        y0 = np.clip(np.floor(y).astype(np.int64), 0, H - 2)
        fx = np.clip(x - x0, 0, 1)
        fy = np.clip(y - y0, 0, 1)
        h = self.h
        v = (h[y0, x0] * (1 - fx) * (1 - fy) + h[y0, x0 + 1] * fx * (1 - fy)
             + h[y0 + 1, x0] * (1 - fx) * fy + h[y0 + 1, x0 + 1] * fx * fy)
        inside = (x >= 0) & (y >= 0) & (x <= W - 1) & (y <= H - 1)
        return np.where(inside, v, 0.0)


if __name__ == "__main__":
    import sys
    z = int(sys.argv[1]) if len(sys.argv) > 1 else 11
    # Fuji viewshed box: ~360 km around the summit
    m = Mosaic(z, 134.7, 32.2, 142.8, 38.4)
    print(m.h.shape, m.h.max())
    lon, lat = 138.7274, 35.3606
    print("Fuji summit elev", m.elev(np.array([lon]), np.array([lat])))


class LazyDEM:
    """Tile-backed sampler without building a mosaic (for scattered profiles)."""
    def __init__(self, z, maxtiles=3000):
        self.z, self.cache, self.max = z, {}, maxtiles

    def _t(self, tx, ty):
        k = (tx, ty)
        if k not in self.cache:
            if len(self.cache) >= self.max:
                self.cache.pop(next(iter(self.cache)))
            self.cache[k] = tile(self.z, tx, ty)
        return self.cache[k]

    def elev(self, lon, lat):
        x, y = lonlat_to_px(lon, lat, self.z)
        x = np.atleast_1d(np.asarray(x, float)) - 0.5
        y = np.atleast_1d(np.asarray(y, float)) - 0.5
        x0, y0 = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
        fx, fy = x - x0, y - y0
        out = np.zeros(len(x))
        for dx, dy, w in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
            px, py = x0 + dx, y0 + dy
            tx, ty = px // 256, py // 256
            keys = tx * 100000 + ty
            for k in np.unique(keys):
                sel = keys == k
                t = self._t(int(k // 100000), int(k % 100000))
                if t is not None:
                    out[sel] += w[sel] * t[py[sel] % 256, px[sel] % 256]
        return out


TERRARIUM = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"


def tile_terrarium(z, x, y):
    """Global elevation tile (Mapzen/AWS terrain tiles, terrarium encoding): h = R*256 + G + B/256 - 32768."""
    f = CACHE.parent / f"terrarium/{z}/{x}/{y}.png"
    if not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        r = _sess.get(TERRARIUM.format(z=z, x=x, y=y), timeout=30)
        r.raise_for_status()
        f.write_bytes(r.content)
        time.sleep(0.05)
    a = np.asarray(Image.open(f).convert("RGB")).astype(np.float32)
    return a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768


class LazyTerrarium(LazyDEM):
    def _t(self, tx, ty):
        k = (tx, ty)
        if k not in self.cache:
            if len(self.cache) >= self.max:
                self.cache.pop(next(iter(self.cache)))
            self.cache[k] = tile_terrarium(self.z, tx, ty)
        return self.cache[k]
