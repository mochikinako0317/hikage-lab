"""Assemble web/dist/data.json.

pts  settlements judged by their houses (>= 5 buildings within 400 m of the place point): skyline of the median house,
     median-house sunshine, number of houses and of houses without solstice sun;
     plus the 日向/日影-named sites (judged at their point, as in the name test).
Skylines (100..260 deg, 1 deg) are packed as bytes (deg + 5) * 4.
"""
import base64, json, pathlib
import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
KIND = {"village": "村", "hamlet": "集落", "isolated_dwelling": "小さな集落", "neighbourhood": "町内", "quarter": "地区",
        "suburb": "地区", "town": "町", "locality": "地名", "settlement": "集落", "mountain": "山の名", "water": "川・泉の名", "other": "地名"}


def pack(hz):
    v = np.clip((np.asarray(hz, float) + 5) * 4, 0, 255).round().astype(np.uint8)
    return base64.b64encode(v.tobytes()).decode()


def main():
    s1 = pd.read_csv(ROOT / "results/stage1.csv").drop_duplicates("id")
    s2 = pd.read_csv(ROOT / "results/stage2.csv").drop_duplicates("id").set_index("id")
    b = pd.read_csv(ROOT / "results/buildings.csv")
    rp = pd.read_csv(ROOT / "results/repr.csv").set_index("place")
    sites = {s["id"]: s for s in json.loads((ROOT / "data/sun_sites.json").read_text())}

    pts, idx = [], {}
    g = b.groupby("place")
    for pid, r in rp.iterrows():
        hb = g.get_group(pid)
        nm, pl = s2.loc[pid, "name"], s2.loc[pid, "place"]
        if pl in ("water", "mountain", "other", "locality"):    # judged settlements only
            continue
        idx[pid] = len(pts)
        pts.append(dict(n=nm, k=KIND.get(pl, "地名"), x=round(r.lon, 5), y=round(r.lat, 5), g=int(r.ground), m=int(r.sun_min),
                        nd=int(r.sunless_days), nb=int(len(hb)), n0=int((hb.sun_min == 0).sum()), h=pack([float(v) for v in r.hz.split()])))
    rank = sorted(range(len(pts)), key=lambda j: (pts[j]["m"], -pts[j]["n0"] / pts[j]["nb"]))
    sidx = {}
    for sid, s in sites.items():
        if sid not in s2.index:
            continue
        r = s2.loc[sid]
        sidx[sid] = len(pts)
        pts.append(dict(n=s["name"].replace(" provisional", ""), k=("「日向」の名・" if s["group"] == "sunny" else "「日影」の名・") + KIND.get(s["kind"], "地名"),
                        x=round(r.lon, 5), y=round(r.lat, 5), g=int(r.ground), m=int(r.sun_min), nd=int(r.sunless_days),
                        h=pack([float(v) for v in str(r.hz).split()]), s=1))
    order = sorted(range(len(pts)), key=lambda j: -pts[j]["m"])

    judged = [pts[j] for j in rank]
    meta = dict(n_points=int(len(s1)), n_settle=len(judged), n_houses=int(sum(p["nb"] for p in judged)),
                n_houses0=int(sum(p["n0"] for p in judged)),
                n_half=int(sum(p["n0"] * 2 >= p["nb"] for p in judged)),
                n_lt60=int(sum(p["m"] < 60 for p in judged)))
    ex, seen = [], set()
    for j in rank:
        if pts[j]["n"] not in seen:
            seen.add(pts[j]["n"]); ex.append([j, pts[j]["n"]])
        if len(ex) >= 5:
            break

    R = json.loads((ROOT / "results/sunnames.json").read_text())["settlement"]
    P = json.loads((ROOT / "results/pairs.json").read_text())
    names = dict(n_sunny=R["n_sunny"], n_shady=R["n_shady"], mean_sunny=R["mean_sunny"], mean_shady=R["mean_shady"],
                 ctrl_sunny=R["mean_sunny"] - R["sunny_vs_neigh"]["mean_diff"], ctrl_shady=R["mean_shady"] - R["shady_vs_neigh"]["mean_diff"],
                 p_shady=R["shady_vs_neigh"]["p"], p_sunny=R["sunny_vs_neigh"]["p"], p_mw=R["p_mw"],
                 pairs=dict(n=P["n"], win=P["sunny_brighter"], med=P["median_diff"], p=P["p"],
                            list=[[sidx[q["sid"]], sidx[q["hid"]], q["km"]] for q in sorted(P["pairs"], key=lambda q: q["m_shady"] - q["m_sunny"])
                                  if q["sid"] in sidx and q["hid"] in sidx]))
    D = dict(meta=meta, map=dict(lon0=128.6, lat0=30.9, lon1=146.0, lat1=45.6), pts=pts, rank=rank, order=order, examples=ex, names=names)
    out = ROOT / "web/dist/data.json"
    out.write_text(json.dumps(D, ensure_ascii=False, separators=(",", ":")))
    print(len(pts), "points", meta, "%.2f MB" % (out.stat().st_size / 1e6))


if __name__ == "__main__":
    main()
