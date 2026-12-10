"""Do 日向 (sunny side) and 日影 (shady side) place names match winter sunshine?  Pre-specified before results.

Sites: OSM features named with a SUNNY word (日向 ひなた 日当 陽当) or a SHADY word (日影 日陰 日蔭 ひかげ).
  - primary: settlements (place=*); secondary: settlements + streams/springs + mountains (natural names).
    (Decided after looking at names only, before any sunshine result: 'other' features were parks, flats and shops,
    and 向陽 is a modern auspicious name (向陽台 housing estates), so both were left out.)
  - 日向 in Miyazaki prefecture is mostly the old province name (ひゅうが: 日向市, 日向灘...), so 日向 features inside
    Miyazaki are dropped; names with 日向市/日向灘/日向国/日向街道 anywhere are dropped too.
  - names containing both kinds of word are dropped; the same name within 1 km is one site.
Controls: the 10 nearest ordinary settlements within 5 km of each site (not sun-named).
Measure: direct-sun minutes on the winter solstice (terrain only), from stage 2 (z12 near field).
Tests:
  P1  SUNNY vs SHADY settlements, Mann-Whitney U (two-sided) on solstice minutes.
  P2  each site minus the mean of its controls; SUNNY expected > 0, SHADY < 0 (sign-flip permutation, two-sided).
Also reported: slope aspect (south-facing share) of each group, from a 200 m DEM gradient.
`python sunnames.py targets` writes data/sun_targets.json (sites + controls) for scan.py stage 2;
`python sunnames.py report` writes results/sunnames.json after stage 2.
"""
import json, pathlib, re, sys
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
SUNNY = re.compile("日向|ひなた|日当|陽当")
SHADY = re.compile("日影|日陰|日蔭|ひかげ")
DROP = re.compile("日向市|日向灘|日向国|日向街道|日向路")
MIYAZAKI = (130.68, 31.35, 131.9, 32.85)
NCTRL, RCTRL = 10, 5.0


def km(lon1, lat1, lon2, lat2):
    return np.hypot((np.asarray(lon2) - lon1) * 111.32 * np.cos(np.radians(lat1)), (np.asarray(lat2) - lat1) * 110.57)


def sites():
    S = json.loads((ROOT / "data/sunnames.json").read_text())
    out = []
    for s in S:
        nm, t = s["name"], s.get("tags", {})
        a, b = bool(SUNNY.search(nm)), bool(SHADY.search(nm))
        if a == b or DROP.search(nm):
            continue
        if a and "日向" in nm and MIYAZAKI[0] < s["lon"] < MIYAZAKI[2] and MIYAZAKI[1] < s["lat"] < MIYAZAKI[3]:
            continue
        if any(k in t for k in ("highway", "railway", "amenity", "public_transport")) and "place" not in t:
            continue
        kind = "settlement" if "place" in t else ("water" if "waterway" in t or t.get("natural") in ("water", "spring") else
                                                  "mountain" if t.get("natural") in ("peak", "saddle", "ridge", "valley") else "other")
        g = "sunny" if a else "shady"
        if any(o["name"] == nm and km(o["lon"], o["lat"], s["lon"], s["lat"]) < 1.0 for o in out):
            continue
        out.append(dict(id=s["id"] if s["t"] == "n" else -s["id"], name=nm, group=g, kind=kind, lon=s["lon"], lat=s["lat"]))
    return out


def controls(S):
    P = json.loads((ROOT / "data/places.json").read_text())
    P = [p for p in P if not (SUNNY.search(p["name"]) or SHADY.search(p["name"]))]
    PL = np.array([p["lon"] for p in P]); PB = np.array([p["lat"] for p in P])
    ctrl = {}
    for s in S:
        d = km(s["lon"], s["lat"], PL, PB)
        idx = [int(i) for i in np.argsort(d)[:NCTRL] if d[i] < RCTRL]
        ctrl[s["id"]] = [P[i]["id"] for i in idx]
    return P, ctrl


def perm_p(x, n=20000, seed=0):
    x = np.asarray(x, float)
    rng = np.random.default_rng(seed)
    sims = (rng.choice([-1, 1], size=(n, len(x))) * x).mean(1)
    return float((np.abs(sims) >= abs(x.mean())).mean())


def report():
    import pandas as pd
    from scipy.stats import mannwhitneyu
    S = json.loads((ROOT / "data/sun_sites.json").read_text())
    ctrl = json.loads((ROOT / "data/sun_ctrl.json").read_text())
    s2 = pd.read_csv(ROOT / "results/stage2.csv").drop_duplicates("id").set_index("id")
    sun = s2.sun_min.to_dict()
    out = {}
    for scope, keep in (("settlement", lambda s: s["kind"] == "settlement"), ("natural", lambda s: s["kind"] != "other")):
        rows = [s for s in S if keep(s) and s["id"] in sun]
        a = np.array([sun[s["id"]] for s in rows if s["group"] == "sunny"])
        b = np.array([sun[s["id"]] for s in rows if s["group"] == "shady"])
        u = mannwhitneyu(a, b, alternative="two-sided")
        res = dict(n_sunny=len(a), n_shady=len(b), med_sunny=float(np.median(a)), med_shady=float(np.median(b)),
                   mean_sunny=float(a.mean()), mean_shady=float(b.mean()), p_mw=float(u.pvalue))
        for g in ("sunny", "shady"):
            diffs = []
            for s in rows:
                if s["group"] != g:
                    continue
                c = [sun[i] for i in ctrl.get(str(s["id"]), []) if i in sun]
                if c:
                    diffs.append(sun[s["id"]] - np.mean(c))
            res[f"{g}_vs_neigh"] = dict(n=len(diffs), mean_diff=float(np.mean(diffs)), p=perm_p(diffs))
        out[scope] = res
        print(scope, json.dumps(res, ensure_ascii=False))
    (ROOT / "results/sunnames.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    if sys.argv[1] == "targets":
        S = sites()
        P, ctrl = controls(S)
        byid = {p["id"]: p for p in P}
        T = [dict(id=s["id"], name=s["name"], place=s["kind"], lon=s["lon"], lat=s["lat"]) for s in S]
        T += [dict(id=i, name=byid[i]["name"], place=byid[i]["place"], lon=byid[i]["lon"], lat=byid[i]["lat"]) for i in {i for v in ctrl.values() for i in v}]
        (ROOT / "data/sun_sites.json").write_text(json.dumps(S, ensure_ascii=False))
        (ROOT / "data/sun_ctrl.json").write_text(json.dumps({str(k): v for k, v in ctrl.items()}))
        (ROOT / "data/sun_targets.json").write_text(json.dumps(T, ensure_ascii=False))
        import collections
        print(len(S), "sites", collections.Counter((s["group"], s["kind"]) for s in S), len(T), "targets")
    else:
        report()
