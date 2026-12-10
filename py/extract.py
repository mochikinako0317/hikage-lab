"""Read the Geofabrik Japan extract once and keep what the project needs.

data/places.json      named place nodes (village, hamlet, isolated_dwelling, neighbourhood, quarter, locality, suburb, town)
data/sunnames.json    every named node/way whose name contains a sun-side word (日向, 日影, 日陰, 日蔭, 日当, 陽当,
                      ひなた, ひかげ, 向陽, 日南), with its tags and a representative point (way: mean of up to 50 of its nodes)
"""
import json, pathlib, re
import osmium

ROOT = pathlib.Path(__file__).resolve().parent.parent
PLACES = {"village", "hamlet", "isolated_dwelling", "neighbourhood", "quarter", "locality", "suburb", "town"}
SUN = re.compile("日向|日影|日陰|日蔭|日当|陽当|ひなた|ひかげ|向陽|日南")
KEEP = ("place", "natural", "highway", "railway", "landuse", "amenity", "boundary", "waterway", "leisure", "historic", "public_transport")


class H(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.places, self.sun, self.ways = [], [], []

    def node(self, n):
        t = n.tags
        nm = t.get("name")
        if not nm:
            return
        if t.get("place") in PLACES:
            self.places.append(dict(id=n.id, name=nm, place=t.get("place"), lon=n.location.lon, lat=n.location.lat))
        if SUN.search(nm):
            self.sun.append(dict(id=n.id, t="n", name=nm, lon=n.location.lon, lat=n.location.lat, tags={k: t.get(k) for k in KEEP if k in t}))

    def way(self, w):
        nm = w.tags.get("name")
        if not nm or not SUN.search(nm):
            return
        self.ways.append(dict(id=w.id, t="w", name=nm, refs=[nd.ref for nd in w.nodes][:50], tags={k: w.tags.get(k) for k in KEEP if k in w.tags}))


class Locs(osmium.SimpleHandler):
    """Second pass: coordinates of the nodes that the kept ways use (no full location index: Japan is too big)."""
    def __init__(self, want):
        super().__init__()
        self.want, self.loc = want, {}

    def node(self, n):
        if n.id in self.want:
            self.loc[n.id] = (n.location.lon, n.location.lat)


if __name__ == "__main__":
    h = H()
    pbf = str(ROOT / "data/raw/japan-latest.osm.pbf")
    h.apply_file(pbf)
    L = Locs({r for w in h.ways for r in w["refs"]})
    L.apply_file(pbf)
    for w in h.ways:
        pts = [L.loc[r] for r in w.pop("refs") if r in L.loc]
        if pts:
            w["lon"] = sum(a for a, b in pts) / len(pts); w["lat"] = sum(b for a, b in pts) / len(pts)
            h.sun.append(w)
    (ROOT / "data/places.json").write_text(json.dumps(h.places, ensure_ascii=False))
    (ROOT / "data/sunnames.json").write_text(json.dumps(h.sun, ensure_ascii=False))
    import collections
    print(len(h.places), "places", collections.Counter(p["place"] for p in h.places))
    print(len(h.sun), "sun names")
