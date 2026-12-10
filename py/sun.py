"""Solar position (NOAA general solar position equations; accuracy ~0.01 deg for 1950-2050).

sun_altaz(lat, lon, t_jst_hours, date) -> (altitude deg with refraction, azimuth deg clockwise from north)
Times are Japan Standard Time (UTC+9) on the given calendar date.
"""
import math
import datetime as dt
import numpy as np


def julian_day(date):
    y, m, d = date.year, date.month, date.day
    if m <= 2:
        y, m = y - 1, m + 12
    A = y // 100
    B = 2 - A + A // 4
    return int(365.25 * (y + 4716)) + int(30.6001 * (m + 1)) + d + B - 1524.5


def sun_altaz(lat, lon, hours_jst, date, refraction=True):
    h = np.asarray(hours_jst, float)
    jd = julian_day(date) + (h - 9.0) / 24.0          # JST -> UT
    T = (jd - 2451545.0) / 36525.0
    L0 = (280.46646 + T * (36000.76983 + 0.0003032 * T)) % 360
    M = 357.52911 + T * (35999.05029 - 0.0001537 * T)
    e = 0.016708634 - T * (0.000042037 + 0.0000001267 * T)
    Mr = np.radians(M)
    C = (np.sin(Mr) * (1.914602 - T * (0.004817 + 0.000014 * T)) + np.sin(2 * Mr) * (0.019993 - 0.000101 * T)
         + np.sin(3 * Mr) * 0.000289)
    true_long = L0 + C
    omega = 125.04 - 1934.136 * T
    lam = true_long - 0.00569 - 0.00478 * np.sin(np.radians(omega))
    eps0 = 23 + (26 + (21.448 - T * (46.815 + T * (0.00059 - T * 0.001813))) / 60) / 60
    eps = eps0 + 0.00256 * np.cos(np.radians(omega))
    decl = np.degrees(np.arcsin(np.sin(np.radians(eps)) * np.sin(np.radians(lam))))
    y = np.tan(np.radians(eps / 2)) ** 2
    L0r = np.radians(L0)
    eqt = 4 * np.degrees(y * np.sin(2 * L0r) - 2 * e * np.sin(Mr) + 4 * e * y * np.sin(Mr) * np.cos(2 * L0r)
                         - 0.5 * y * y * np.sin(4 * L0r) - 1.25 * e * e * np.sin(2 * Mr))   # minutes
    tst = (h * 60 - 9 * 60 + eqt + 4 * lon) % 1440      # true solar time, minutes
    ha = tst / 4 - 180
    latr, dr, har = math.radians(lat), np.radians(decl), np.radians(ha)
    cosz = np.sin(latr) * np.sin(dr) + np.cos(latr) * np.cos(dr) * np.cos(har)
    zen = np.degrees(np.arccos(np.clip(cosz, -1, 1)))
    az = (np.degrees(np.arctan2(np.sin(har), np.cos(har) * math.sin(latr) - np.tan(dr) * math.cos(latr))) + 180) % 360
    alt = 90 - zen
    if refraction:  # Bennett/Saemundsson-style standard refraction (degrees)
        R = 1.02 / np.tan(np.radians(alt + 10.3 / (alt + 5.11))) / 60
        alt = np.where(alt > -1.5, alt + R, alt)
    return alt, az


if __name__ == "__main__":
    # check against 国立天文台 (Tokyo 2026-12-22, sunrise/sunset defined by the upper limb on a sea horizon)
    t = np.arange(0, 24, 1 / 600)
    for name, lat, lon, date in [("Tokyo 2026-12-22", 35.6581, 139.7414, dt.date(2026, 12, 22)),
                                 ("Tokyo 2026-06-21", 35.6581, 139.7414, dt.date(2026, 6, 21)),
                                 ("Sapporo 2026-12-22", 43.0642, 141.3469, dt.date(2026, 12, 22))]:
        alt, az = sun_altaz(lat, lon, t, date)
        up = alt > -0.2666  # upper limb: centre above -16'
        i0, i1 = np.argmax(up), len(up) - 1 - np.argmax(up[::-1])
        f = lambda x: f"{int(x)}:{int(round((x % 1) * 60)):02d}"
        print(name, "rise", f(t[i0]), "set", f(t[i1]), "noon alt %.2f" % alt.max(), "rise az %.1f" % az[i0])
