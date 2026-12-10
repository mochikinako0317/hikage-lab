"""Assemble web/dist/data.json from the scan results.

pts: settlements whose fine-scan solstice sunshine is under 4 h (stage 3 value when available, else stage 2),
     plus every sun-named site, each with its skyline (100..260 deg, 1 deg) packed as bytes (deg + 5) * 4.
"""
import base64, json, pathlib
import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
KIND = {"village": "村", "hamlet": "集落", "isolated_dwelling": "小さな集落", "neighbourhood": "町内", "quarter": "地区",
        "suburb": "地区", "town": "町", "locality": "地名", "settlement": "集落", "mountain": "山の名", "water": "川・泉の名", "other": "地名"}
SETTLE = {"village", "hamlet", "isolated_dwelling", "neighbourhood", "quarter", "suburb", "town"}


def pack(hz):
    v = np.clip((np.asarray(hz, float) + 5) * 4, 0, 255).round().astype(np.uint8)
    return base64.b64encode(v.tobytes()).decode()


def main():
    s1 = pd.read_csv(ROOT / "results/stage1.csv").drop_duplicates("id")
    s2 = pd.read_csv(ROOT / "results/stage2.csv").drop_duplicates("id").set_index("id")
    s3p = ROOT / "results/stage3.csv"
    s3 = pd.read_csv(s3p).drop_duplicates("id").set_index("id") if s3p.exists() else s2.iloc[:0]
    fine = s2.copy()
    fine.update(s3)                     # z13 near field where computed
    sp = ROOT / "data/sun_sites.json"
    sites = {s["id"]: s for s in json.loads(sp.read_text())} if sp.exists() else {}

    settled = s1[s1.place.isin(SETTLE)]
    keep = fine[(fine.place.isin(SETTLE) & (fine.sun_min < 240)) | fine.index.isin(list(sites))]
    keep = keep.sort_values("sun_min")
    pts, idx = [], {}
    for i, r in keep.iterrows():
        hz = [float(v) for v in str(r.hz).split()]
        kind = KIND.get(r.place, "地名")
        if i in sites:
            kind = ("日向の名・" if sites[i]["group"] == "sunny" else "日影の名・") + KIND.get(sites[i]["kind"], "地名")
        idx[i] = len(pts)
        pts.append(dict(n=r["name"], k=kind, x=round(r.lon, 4), y=round(r.lat, 4), g=int(r.ground), m=int(r.sun_min),
                        nd=int(r.sunless_days), h=pack(hz)))
    # final settlement figures: fine value where we have one, coarse otherwise (coarse >= 240 min never reached the fine scan)
    fs = fine[fine.place.isin(SETTLE)]
    n_zero = int((fs.sun_min == 0).sum())
    n_lt60 = int((fs.sun_min < 60).sum())
    rank = [idx[i] for i in keep.index if keep.loc[i, "place"] in SETTLE]
    order = sorted(range(len(pts)), key=lambda j: -pts[j]["m"])    # draw darkest last (on top)

    # examples: the darkest few with distinct names, plus a famous bright reference (none needed: Tokyo is in the table)
    ex, seen = [], set()
    for j in rank:
        p = pts[j]
        if p["n"] in seen:
            continue
        seen.add(p["n"])
        ex.append([j, p["n"]])
        if len(ex) >= 5:
            break
    names = None
    sn = ROOT / "results/sunnames.json"
    if sn.exists():
        R = json.loads(sn.read_text())["settlement"]
        names = dict(med_sunny=R["med_sunny"], med_shady=R["med_shady"],
                     ctrl_sunny=R["med_sunny"] - R["sunny_vs_neigh"]["mean_diff"], ctrl_shady=R["med_shady"] - R["shady_vs_neigh"]["mean_diff"],
                     scale=max(R["med_sunny"], R["med_shady"], 1) * 1.1, raw=R, note="")
    meta = dict(n_all=int(len(settled)), n_zero=n_zero, n_lt60=n_lt60,
                mapnote=f"冬至の日照が 4 時間に満たない {len(rank):,} 集落。")
    D = dict(meta=meta, map=dict(lon0=128.6, lat0=30.9, lon1=146.0, lat1=45.6), pts=pts, rank=rank, order=order, examples=ex, names=names)
    out = ROOT / "web/dist/data.json"
    out.write_text(json.dumps(D, ensure_ascii=False, separators=(",", ":")))
    print(len(pts), "points", meta, "%.1f MB" % (out.stat().st_size / 1e6))


if __name__ == "__main__":
    main()
