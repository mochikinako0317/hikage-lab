"""Named OSM place nodes in Japan, fetched in 2x2 degree cells (Overpass is slow for one nationwide query).
Writes data/raw/places/<lat>_<lon>.json. Kinds: village, hamlet, isolated_dwelling, neighbourhood, quarter, locality, suburb, town.
"""
import json, os, pathlib, time, requests
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data/raw/places"
OUT.mkdir(parents=True, exist_ok=True)
URLS = [os.environ.get("OVERPASS", "https://overpass-api.de/api/interpreter"), "https://overpass.kumi.systems/api/interpreter"]
cells = [(la, lo) for la in range(24, 46, 2) for lo in range(122, 148, 2)]
if os.environ.get("REVERSE"):
    cells = cells[::-1]
for la, lo in cells:
    f = OUT / f"{la}_{lo}.json"
    if f.exists():
        continue
    q = (f'[out:json][timeout:600];node["place"~"^(village|hamlet|isolated_dwelling|neighbourhood|quarter|locality|suburb|town)$"]["name"]'
         f'({la},{lo},{la + 2},{lo + 2});out;')
    for a in range(6):
        try:
            r = requests.post(URLS[a % 2], data={"data": q}, timeout=700, headers={"User-Agent": "hikage-lab research script"})
            if r.ok and r.text.lstrip().startswith("{"):
                json.loads(r.text)
                break
        except Exception as e:
            r = None
        time.sleep(15 * (a + 1))
    else:
        print("FAILED", la, lo, flush=True)
        continue
    f.write_text(r.text)
    print(la, lo, len(json.loads(r.text)["elements"]), flush=True)
    time.sleep(2)
print("DONE", flush=True)
