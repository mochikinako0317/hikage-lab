"""Validate the horizon + sun method on documented sunless villages abroad (global AWS terrain tiles).
Viganella (Italy): no direct sun from about 11 Nov to 2 Feb (83 days), hence the mirror installed in 2006.
Rjukan (Norway): the town square gets no direct sun from late September to mid March (mirror since 2013).
Sun dates are computed for the 2026/27 winter; local time zone is irrelevant for counting sunless days.
"""
import datetime as dt
import numpy as np
import horizon
from dem import LazyTerrarium
from sun import sun_altaz


class H(horizon.Horizon):
    def __init__(self):
        self.dn, self.df = LazyTerrarium(13, 400), LazyTerrarium(11, 400)
        self.near, self.far, self.sn, self.sf = 3000.0, 25000.0, 15.0, 60.0


def sunless(hz, azs, lat, lon):
    d0 = dt.date(2026, 8, 1)
    t = np.arange(0, 24, 2 / 60)
    dark = []
    for k in range(260):
        d = d0 + dt.timedelta(days=k)
        alt, az = sun_altaz(lat, lon, t, d)
        hzi = np.interp(az, azs, hz, left=90, right=90)
        dark.append(not np.any((alt > hzi) & (alt > -0.833)))
    dark = np.array(dark)
    idx = np.where(dark)[0]
    if not len(idx):
        return 0, None, None
    return int(dark.sum()), d0 + dt.timedelta(days=int(idx[0])), d0 + dt.timedelta(days=int(idx[-1]))


h = H()
azs = np.arange(60, 301, 1.0)
for name, lat, lon in [("Viganella church square", 46.0517, 8.1932), ("Rjukan town square (Torget)", 59.8787, 8.5935)]:
    hz, h0 = h(lon, lat, azs)
    n, a, b = sunless(hz, azs, lat, lon)
    print(f"{name}: ground {h0:.0f} m, south skyline {hz[120]:.1f} deg; sunless days {n}, first {a}, last {b}")
    # sensitivity: 100 m around
    for dlat, dlon in [(0.001, 0), (-0.001, 0), (0, 0.0015), (0, -0.0015)]:
        hz2, _ = h(lon + dlon, lat + dlat, azs)
        print("   nearby", dlat, dlon, sunless(hz2, azs, lat + dlat, lon + dlon)[0])
