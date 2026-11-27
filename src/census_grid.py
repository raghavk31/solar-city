"""Census grid over the main mosaic, for a full visual census by a human.

Grid
- UTM zone 44N (EPSG:32644), square core cells of 40 x 40 m, edges on multiples of 40 m.
- Grid origin: the top-left corner of the valid footprint's bounding box, rounded outwards
  to multiples of 40 m. Row 0 is the northernmost row, col 0 the westernmost column.
  cell_id = c_r{row:03d}_c{col:03d}.
- Candidate cells: every cell whose core touches the valid footprint polygon
  (data/site/footprint.geojson, both pieces) buffered by 1 m, since that polygon was traced
  from a 1/16 resolution mask.

Tiles
- Each tile covers the core plus 4 m on every side (48 x 48 m), rendered north up in UTM at
  0.06 m per pixel (800 x 800 px) from the full-resolution mosaic with average resampling.
  The internal mask is carried as an alpha band; a pixel is valid if more than half of it is.
- Invalid pixels are mid grey (128, 128, 128).
- The core boundary is drawn as a 1 px yellow (#eab308) square on the outermost pixels whose
  centres lie inside the core (pixels 67 and 732; the core edge falls at 66.67 and 733.33 px).
  Nothing else is dimmed or annotated.
- valid_frac = share of core pixels (centres inside the core) that are valid. Cells with
  valid_frac < 0.05 are skipped: no PNG and no row in the grid files.

Outputs (data/census/, not for git): tiles/<cell_id>.png, grid.csv, grid.geojson.
Fully deterministic; nothing random.

Run from the repo root:
  .venv/Scripts/python.exe src/census_grid.py      (or prepare_site.py --steps census)
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "vijayawada"
SITE = ROOT / "data" / "site"
CENSUS = ROOT / "data" / "census"
TILES = CENSUS / "tiles"
MAIN_TIF = RAW / "vjwd_floods_main.tif"
UTM = "EPSG:32644"

CELL_M = 40.0
MARGIN_M = 4.0
IMG_PX = 800
PX_M = (CELL_M + 2 * MARGIN_M) / IMG_PX   # 0.06
MIN_VALID = 0.05
GREY = 128
CORE_RGB = (0xEA, 0xB3, 0x08)

# pixel indices whose centres lie inside the core
CORE_I0 = math.ceil(MARGIN_M / PX_M - 0.5)                  # 67
CORE_I1 = math.floor((MARGIN_M + CELL_M) / PX_M - 0.5)      # 732


def footprint_utm():
    import geopandas as gpd
    fp = gpd.read_file(SITE / "footprint.geojson").to_crs(UTM)
    return fp.geometry.union_all()


def candidate_cells(fp):
    from shapely.geometry import box
    from shapely.prepared import prep
    minx, miny, maxx, maxy = fp.bounds
    x0 = math.floor(minx / CELL_M) * CELL_M
    y_top = math.ceil(maxy / CELL_M) * CELL_M
    ncol = math.ceil((maxx - x0) / CELL_M)
    nrow = math.ceil((y_top - miny) / CELL_M)
    pfp = prep(fp.buffer(1.0))
    cells = []
    for r in range(nrow):
        for c in range(ncol):
            cx0 = x0 + c * CELL_M
            cy1 = y_top - r * CELL_M
            if pfp.intersects(box(cx0, cy1 - CELL_M, cx0 + CELL_M, cy1)):
                cells.append((r, c, cx0, cy1 - CELL_M, cx0 + CELL_M, cy1))
    return cells, (x0, y_top, nrow, ncol)


def render(src, img_minx, img_maxy):
    from rasterio.warp import reproject, Resampling, transform_bounds
    from rasterio.windows import from_bounds, Window
    from rasterio.transform import from_origin
    side = IMG_PX * PX_M
    tf = from_origin(img_minx, img_maxy, PX_M, PX_M)
    sb = transform_bounds(UTM, src.crs, img_minx, img_maxy - side, img_minx + side, img_maxy,
                          densify_pts=5)
    w = from_bounds(*sb, transform=src.transform)
    c0, r0 = math.floor(w.col_off) - 2, math.floor(w.row_off) - 2
    c1 = math.ceil(w.col_off + w.width) + 2
    r1 = math.ceil(w.row_off + w.height) + 2
    c0, r0 = max(c0, 0), max(r0, 0)
    c1, r1 = min(c1, src.width), min(r1, src.height)
    out = np.zeros((4, IMG_PX, IMG_PX), dtype="uint8")
    if c1 > c0 and r1 > r0:
        win = Window(c0, r0, c1 - c0, r1 - r0)
        data = src.read(window=win)
        alpha = src.read_masks(1, window=win)
        if alpha.any():
            reproject(np.concatenate([data, alpha[None]]), out,
                      src_transform=src.window_transform(win), src_crs=src.crs,
                      dst_transform=tf, dst_crs=UTM, resampling=Resampling.average,
                      src_alpha=4, dst_alpha=4)
    valid = out[3] > 127
    rgb = np.moveaxis(out[:3], 0, -1).copy()
    rgb[~valid] = GREY
    return rgb, valid


def main():
    import pandas as pd
    import rasterio
    from PIL import Image, ImageDraw
    from shapely.geometry import box, mapping
    from pyproj import Transformer
    import json

    TILES.mkdir(parents=True, exist_ok=True)
    fp = footprint_utm()
    cells, (x0, y_top, nrow, ncol) = candidate_cells(fp)
    print(f"grid origin (top-left) E {x0:.0f} N {y_top:.0f}; {nrow} rows x {ncol} cols; "
          f"{len(cells)} candidate cells touch the footprint")
    rows, feats = [], []
    to_wgs = Transformer.from_crs(UTM, "EPSG:4326", always_xy=True)
    skipped = 0
    with rasterio.open(MAIN_TIF) as src:
        for k, (r, c, minx, miny, maxx, maxy) in enumerate(cells):
            img_minx, img_maxy = minx - MARGIN_M, maxy + MARGIN_M
            rgb, valid = render(src, img_minx, img_maxy)
            vf = float(valid[CORE_I0:CORE_I1 + 1, CORE_I0:CORE_I1 + 1].mean())
            if vf < MIN_VALID:
                skipped += 1
                continue
            cid = f"c_r{r:03d}_c{c:03d}"
            img = Image.fromarray(rgb, "RGB")
            ImageDraw.Draw(img).rectangle([CORE_I0, CORE_I0, CORE_I1, CORE_I1],
                                          outline=CORE_RGB, width=1)
            img.save(TILES / f"{cid}.png")
            rows.append({"cell_id": cid, "row": r, "col": c,
                         "core_minx": f"{minx:.0f}", "core_miny": f"{miny:.0f}",
                         "core_maxx": f"{maxx:.0f}", "core_maxy": f"{maxy:.0f}",
                         "img_minx": f"{img_minx:.0f}", "img_maxy": f"{img_maxy:.0f}",
                         "px_m": f"{PX_M:.2f}", "img_px": IMG_PX,
                         "valid_frac": f"{vf:.4f}",
                         "crop_path": f"data/census/tiles/{cid}.png"})
            ring = [to_wgs.transform(x, y) for x, y in box(minx, miny, maxx, maxy).exterior.coords]
            feats.append({"type": "Feature",
                          "properties": {"cell_id": cid, "row": r, "col": c,
                                         "valid_frac": round(vf, 4)},
                          "geometry": {"type": "Polygon",
                                       "coordinates": [[[round(a, 7), round(b, 7)] for a, b in ring]]}})
            if k % 100 == 0:
                print(f"  {k}/{len(cells)}", flush=True)
    df = pd.DataFrame(rows).sort_values(["row", "col"])
    df.to_csv(CENSUS / "grid.csv", index=False)
    feats.sort(key=lambda f: (f["properties"]["row"], f["properties"]["col"]))
    (CENSUS / "grid.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": feats}))
    vf = df["valid_frac"].astype(float)
    print(f"cells written: {len(df)}; skipped (<{MIN_VALID:.0%} valid core): {skipped}")
    print(f"fully valid cores: {(vf >= 0.9999).sum()}; partial: {(vf < 0.9999).sum()}")
    print(f"sum of valid core area: {(vf * CELL_M ** 2).sum() / 1e6:.4f} sq km")


if __name__ == "__main__":
    main()
