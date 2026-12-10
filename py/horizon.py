"""Terrain horizon and direct-sun duration for a point.

horizon(lon, lat, azs): elevation angle (deg) of the terrain skyline in each azimuth, seen from 1.5 m above ground,
with Earth curvature and refraction k=0.13. Near field (< NEAR m) from a finer zoom than the far field.
sunshine(hz, azs, lat, lon, date): minutes the sun's centre is above the skyline (terrain only; no clouds, trees,
buildings), plus the astronomical (sea-horizon) minutes for comparison.
"""
import math
import datetime as dt
import numpy as np
from dem import LazyDEM
from sun import sun_altaz

R = 6371000.0
REFF = R / (1 - 0.13)
EYE = 1.5


def dest(lon, lat, az, r):
    p1, l1 = math.radians(lat), math.radians(lon)
    dd = np.asarray(r) / R
    az = np.radians(az)
    p2 = np.arcsin(math.sin(p1) * np.cos(dd) + math.cos(p1) * np.sin(dd) * np.cos(az))
    l2 = l1 + np.arctan2(np.sin(az) * np.sin(dd) * math.cos(p1), np.cos(dd) - math.sin(p1) * np.sin(p2))
    return np.degrees(l2), np.degrees(p2)


class Horizon:
    def __init__(self, z_near=12, z_far=11, near=4000.0, far=25000.0, step_near=25.0, step_far=80.0, maxtiles=1500):
        self.dn, self.df = LazyDEM(z_near, maxtiles), LazyDEM(z_far, maxtiles)
        self.near, self.far, self.sn, self.sf = near, far, step_near, step_far

    def __call__(self, lon, lat, azs, ground=None):
        azs = np.asarray(azs, float)
        h0 = float(self.dn.elev(np.array([lon]), np.array([lat]))[0]) if ground is None else ground
        out = np.full(len(azs), -90.0)
        for dem, r in ((self.dn, np.arange(self.sn, self.near, self.sn)), (self.df, np.arange(self.near, self.far, self.sf))):
            A, Rr = np.meshgrid(azs, r, indexing="ij")
            pl, pb = dest(lon, lat, A.ravel(), Rr.ravel())
            h = dem.elev(pl, pb).reshape(A.shape)
            ang = np.degrees(np.arctan((h - h0 - EYE - Rr ** 2 / (2 * REFF)) / Rr))
            out = np.maximum(out, ang.max(1))
        return out, h0


def sunshine(hz, azs, lat, lon, date, step_min=2.0):
    """Direct-sun minutes on a date with the skyline hz(azs) (azs ascending), and sea-horizon minutes."""
    t = np.arange(4, 20, step_min / 60)
    alt, az = sun_altaz(lat, lon, t, date)
    sky = alt > -0.833 + 0.0  # astronomical day (centre below upper-limb convention)
    hzi = np.interp(az, azs, hz, left=90, right=90)   # outside the sampled arc: treat as blocked
    lit = (alt > hzi) & (alt > -0.833)
    return float(lit.sum() * step_min), float(sky.sum() * step_min), t, alt, az, lit


def sunless_days(hz, azs, lat, lon, year=2026):
    """Days from Oct 1 to Mar 15 (around the given winter) with no direct sun at all; also the longest run."""
    d0 = dt.date(year, 10, 1)
    days, runs, cur, best = [], [], 0, 0
    t = np.arange(6, 18, 2 / 60)
    for k in range((dt.date(year + 1, 3, 15) - d0).days + 1):
        d = d0 + dt.timedelta(days=k)
        alt, az = sun_altaz(lat, lon, t, d)
        hzi = np.interp(az, azs, hz, left=90, right=90)
        dark = not np.any((alt > hzi) & (alt > -0.833))
        days.append(dark)
        cur = cur + 1 if dark else 0
        best = max(best, cur)
    return int(sum(days)), best


if __name__ == "__main__":
    H = Horizon()
    azs = np.arange(90, 271, 1.0)
    for name, lon, lat in [("東京駅", 139.7671, 35.6812), ("黒部峡谷 欅平", 137.6537, 36.7468), ("祖谷 かずら橋", 133.8021, 33.8752)]:
        hz, h0 = H(lon, lat, azs)
        m, m0, *_ = sunshine(hz, azs, lat, lon, dt.date(2026, 12, 22))
        print(f"{name}: ground {h0:.0f} m, south horizon {hz[90]:.1f} deg, solstice sun {m:.0f} of {m0:.0f} min, sunless days {sunless_days(hz, azs, lat, lon)}")
