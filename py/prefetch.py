"""Prefetch GSI elevation tiles over Japan at one zoom (sea tiles answer 404 and are remembered)."""
import sys
from concurrent.futures import ThreadPoolExecutor
from dem import tile, lonlat_to_px
z = int(sys.argv[1])
x0, y1 = lonlat_to_px(122.9, 24.0, z); x1, y0 = lonlat_to_px(146.0, 45.6, z)
jobs = [(z, x, y) for x in range(int(x0 // 256), int(x1 // 256) + 1) for y in range(int(y0 // 256), int(y1 // 256) + 1)]
print(len(jobs), "tiles", flush=True)
with ThreadPoolExecutor(4) as ex:
    for k, _ in enumerate(ex.map(lambda a: tile(*a), jobs)):
        if k % 2000 == 0:
            print(k, flush=True)
print("DONE", flush=True)
