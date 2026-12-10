"""Exploratory (not pre-specified): 日向 and 日影 sites within 3 km of each other, compared directly (same valley/region).
Each shady site is paired with its nearest sunny site of the same kind (settlement with settlement, other natural names
with each other) within 3 km; sign-flip permutation on the within-pair difference."""
import json, pathlib
import numpy as np, pandas as pd
from sunnames import km, perm_p
ROOT = pathlib.Path(__file__).resolve().parent.parent
S = json.loads((ROOT / "data/sun_sites.json").read_text())
sun = pd.read_csv(ROOT / "results/stage2.csv").drop_duplicates("id").set_index("id").sun_min.to_dict()
S = [s for s in S if s["id"] in sun and s["kind"] != "other"]
A = [s for s in S if s["group"] == "sunny"]
pairs = []
for b in (s for s in S if s["group"] == "shady"):
    c = [a for a in A if (a["kind"] == "settlement") == (b["kind"] == "settlement")]
    if not c: continue
    d = km(b["lon"], b["lat"], [a["lon"] for a in c], [a["lat"] for a in c])
    i = int(np.argmin(d))
    if d[i] < 3.0:
        pairs.append(dict(sunny=c[i]["name"], shady=b["name"], sid=c[i]["id"], hid=b["id"], km=round(float(d[i]), 2),
                          m_sunny=sun[c[i]["id"]], m_shady=sun[b["id"]], settle=b["kind"] == "settlement"))
diff = np.array([p["m_sunny"] - p["m_shady"] for p in pairs])
res = dict(n=len(pairs), sunny_brighter=int((diff > 0).sum()), shady_brighter=int((diff < 0).sum()),
           median_diff=float(np.median(diff)), mean_diff=float(diff.mean()), p=perm_p(diff), pairs=pairs)
(ROOT / "results/pairs.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
print({k: v for k, v in res.items() if k != "pairs"})
for p in sorted(pairs, key=lambda p: p["m_shady"] - p["m_sunny"])[:12]:
    print(p["sunny"], p["m_sunny"], "|", p["shady"], p["m_shady"], p["km"], "km")
