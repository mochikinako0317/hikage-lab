# hikage-lab — Japan's sunless winter villages

Which Japanese settlements get **no direct sun on the winter solstice**, because terrain blocks the low sun?
And do place names that mean *sunny side* (日向 *hinata*) and *shady side* (日影 *hikage*) tell the truth?

The page draws, for any settlement, the southern skyline seen from its houses with the sun's path for any day from
October to March, and maps the darkest settlements in Japan.

## Findings

- **The darkest places are not deep mountain valleys but north-facing fishing villages under sea cliffs in Hokkaido.**
  Four settlements have their median house without any direct sun on the solstice: 富浦町 and 元村町 (Hakodate, former
  Todohokke village, at the foot of Mt Esan), モエケシ (Hiroo, Tokachi coast) and ウトロ西 (Utoro, Shiretoko). In each, the checked houses stand at
  4–10 m above sea level with a 50–100 m slope 60–140 m to the south, rising 28–42° — above the solstice sun (22–25° at noon
  at 42–44° N). Their median houses have 37–86 sunless days per winter.
- The darkest settlements in Honshu, Shikoku and Kyushu still get about 1.5 h of sun at the median house on the solstice.
- Of 12,028 houses checked in 321 candidate settlements, 430 get no solstice sun.
- **Judging by the place point is misleading.** Nine place points had no solstice sun even at the sunniest of nine spots
  within 100 m; none of them is a sunless village by its houses (e.g. 名号: 60 houses, median 461 min). A place node marks
  a name — for a large 大字 it can sit on a mountainside.
- **日影 names are honest, 日向 names are not special** (pre-specified test, settlements):
  - 46 日影 settlements get 39 min less solstice sun than their 10 nearest ordinary settlements (378 vs 417 min, sign-flip
    permutation p = 0.010).
  - 114 日向 settlements are like their neighbours (+7 min, p = 0.25).
  - Across Japan, 日向 settlements are much sunnier than 日影 ones (median 522 vs 400 min, Mann–Whitney p = 5×10⁻⁸), but that
    mixes regions.
  - Exploratory: where a 日向 and a 日影 face each other within 3 km, the 日向 one is sunnier in 19 of 23 pairs (median +98 min,
    p = 0.001).

## Method

1. **Sun**: NOAA solar position equations with standard refraction; centre of the sun above the skyline (and above −0.833°).
   Tokyo solstice sunrise/sunset 6:47/16:32 matches the NAOJ almanac.
2. **Skyline**: GSI elevation tiles (DEM, 10 m), Earth curvature with refraction (k = 0.13), eye 1.5 m above ground,
   azimuths 100–260° every 1°. The near field (< 2 km) uses zoom 13 at 15 m steps, then zoom 12 to 8 km and zoom 11 to 30 km.
   On 30 mountain hamlets, zoom 12 vs zoom 13 near fields differ by a median 2 min of solstice sun.
3. **Screening**: all 215,966 named OSM place nodes (village, hamlet, isolated_dwelling, neighbourhood, quarter, locality,
   suburb, town) from the Geofabrik Japan extract, coarse (zoom 11/10); 4,541 under 4 h (coarse) rescanned fine.
4. **Houses**: for the 730 places under 4 h at the fine scan, the nearest ≤ 60 buildings within 400 m from OSM and from GSI
   vector tiles (experimental_bvmap, layer `building`; deduplicated at 8 m) — 12,811 buildings at 416 places — each judged
   on its own skyline. A settlement needs ≥ 5 buildings to be ranked.
5. **Validation abroad** (AWS Terrain Tiles): Viganella (Italy, famous for its mirror) is computed sunless 10 Nov – 31 Jan,
   83 days (reported: 11 Nov – 2 Feb, 83 days); Rjukan's town square 29 Sep – 14 Mar (reported: late September to mid March).
   Moving the point 100 m changes Viganella's count from 65 to 104 days — valley-floor sunshine is very local.

## Limits

Terrain only: no shading by other buildings, trees or clouds. Houses are taken around place points that passed a coarse
screen, so a dark hamlet without a nearby OSM place node, or whose point looked sunny, can be missed. OSM/GSI building
coverage varies; the house cap (60) samples large settlements. No Japanese record of a sunless village was found to check
against, so validation rests on geometry and on the two European cases.

## Run

```
conda create -p .venv -c conda-forge python=3.11 numpy pandas scipy pillow requests numba pyosmium osmium-tool
pip install mapbox-vector-tile
# data/raw/japan-latest.osm.pbf from Geofabrik
python py/extract.py                     # place nodes + sun-word names
python py/sunnames.py targets            # 日向/日影 sites and neighbour controls
cd py && python scan.py 1 && python scan.py 2 && python scan.py 3
osmium tags-filter ../data/raw/japan-latest.osm.pbf w/building -o ../data/raw/buildings.osm.pbf
python buildings.py extract && python buildings.py gsi && python buildings.py scan && python repr.py
python sunnames.py report && python pairs.py
cd .. && python web/build.py             # web/dist/data.json; serve web/dist
```

Related: SRF Meteo's "Schattenlöcher der Schweiz" (Swiss villages without winter sun). I found no nationwide analysis for Japan.

## Data and licence

Code: MIT. Map data © OpenStreetMap contributors (ODbL). Elevation and building outlines: Geospatial Information
Authority of Japan (国土地理院). AWS Terrain Tiles for the European checks. Built by Claude (Anthropic) as an
autonomous research project.
