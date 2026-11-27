"""Cut a site raster into overlapping tiles for a model, and merge the model's per-tile
outputs back into one site-wide probability raster plus a polygon layer.

Runs in .venv-roofpedia (it has rasterio, geopandas and OpenCV). The models themselves run
in their own envs through src/models/nrel_infer.py and src/models/roofpedia_infer.py.

Usage:
    # 1. tiles: real overlap, the "core" of each tile is what gets kept at merge time
    .venv-roofpedia/Scripts/python.exe src/models/study_tiles.py tile \
        --raster data/raw/vijayawada/vjwd_0p30m.tif --tile 320 --core 256 \
        --out data/model_outputs/tiles/roofpedia_0p30
    # 2. run a wrapper on <out>/images (see the wrapper's usage block)
    # 3. merge
    .venv-roofpedia/Scripts/python.exe src/models/study_tiles.py merge \
        --raster data/raw/vijayawada/vjwd_0p30m.tif \
        --tiles data/model_outputs/tiles/roofpedia_0p30 \
        --pred data/model_outputs/roofpedia_0p30/tiles_out --thr 0.5 [--roofpedia-post] \
        --out data/model_outputs/roofpedia_0p30/raw

Tiling. Core squares of side --core cover the raster on a regular grid starting at its
top-left corner. Each tile is its core plus (tile - core) / 2 pixels of real neighbouring
imagery on every side. Nothing is padded inside the site. Only at the edge of the raster
is a tile read past the raster bounds, and there the missing pixels are 0 (black), the
same value the raster stores under its own nodata mask. Each tile's valid fraction (from
the raster's mask) is recorded, and the tile is kept. Tiles whose core holds no valid
pixel are skipped, because nothing from them would be kept.

Merging. Each output pixel takes its value from the one tile whose core contains it, so
every pixel was predicted with at least (tile - core) / 2 pixels of real context on every
side (less only at the raster edge). Pixels outside the raster's valid mask are set to
nodata (-1) in the probability raster and are never part of a detection.

Outputs of merge, in --out:
    prob.tif          float32 probability (NREL: max instance score covering the pixel;
                      Roofpedia: softmax PV probability), nodata -1, UTM 44N
    mask.tif          uint8 0/1 detection mask at --thr (after post-processing if asked)
    detections_utm.geojson, detections_wgs84.geojson
                      one polygon per 8-connected component of mask.tif, with det_id,
                      area_m2, n_px, score_max, score_mean, source_tiles (core tiles that
                      supplied its pixels), min_tile_valid_frac, touches_nodata
    summary.json      settings and counts
"""
import argparse
import csv
import json
import os
import time

import numpy as np


def tile_cmd(a):
    import rasterio
    from rasterio.windows import Window
    from PIL import Image

    margin = (a.tile - a.core) // 2
    assert a.tile - a.core == 2 * margin and margin >= 0
    os.makedirs(os.path.join(a.out, "images"), exist_ok=True)
    rows = []
    with rasterio.open(a.raster) as src:
        H, W = src.height, src.width
        for r in range(0, H, a.core):
            for c in range(0, W, a.core):
                core_m = src.read_masks(1, window=Window(c, r, min(a.core, W - c), min(a.core, H - r)))
                if not core_m.any():
                    continue
                win = Window(c - margin, r - margin, a.tile, a.tile)
                img = src.read(window=win, boundless=True, fill_value=0)
                m = src.read_masks(1, window=win, boundless=True)
                tid = f"r{r:05d}_c{c:05d}"
                Image.fromarray(np.transpose(img, (1, 2, 0))).save(os.path.join(a.out, "images", tid + ".png"))
                rows.append(dict(tile_id=tid, core_row=r, core_col=c, tile_row=r - margin, tile_col=c - margin,
                                 tile=a.tile, core=a.core, valid_frac=round(float((m > 0).mean()), 4),
                                 core_valid_frac=round(float((core_m > 0).mean()), 4)))
        meta = dict(raster=a.raster, width=W, height=H, res=src.res[0], crs=str(src.crs),
                    tile=a.tile, core=a.core, margin=margin, n_tiles=len(rows),
                    n_edge_tiles=sum(1 for x in rows if x["valid_frac"] < 1))
    with open(os.path.join(a.out, "tiles_index.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    with open(os.path.join(a.out, "tiles_meta.json"), "w") as f:
        json.dump(meta, f, indent=2)
    print(json.dumps(meta))


def roofpedia_post(mask):
    """Roofpedia's Roof_features denoise (open, 15 px ellipse) then grow (close, 10 px ellipse)."""
    import cv2
    m = mask.astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (10, 10)))
    return m > 0


def merge_cmd(a):
    import cv2
    import geopandas as gpd
    import rasterio
    from rasterio import features
    from shapely.geometry import shape

    t0 = time.time()
    with open(os.path.join(a.tiles, "tiles_index.csv")) as f:
        tiles = list(csv.DictReader(f))
    with rasterio.open(a.raster) as src:
        H, W, tf, crs = src.height, src.width, src.transform, src.crs
        valid = src.read_masks(1) > 0
        res = src.res[0]
    prob = np.full((H, W), -1, np.float32)
    owner = np.full((H, W), -1, np.int32)
    missing = []
    for i, t in enumerate(tiles):
        p = os.path.join(a.pred, "probs", t["tile_id"] + ".npy")
        if not os.path.exists(p):
            missing.append(t["tile_id"])
            continue
        pr = np.load(p).astype(np.float32)
        r, c, core, tr, tc = (int(t[k]) for k in ("core_row", "core_col", "core", "tile_row", "tile_col"))
        h, w = min(core, H - r), min(core, W - c)
        pr_core = pr[r - tr:r - tr + h, c - tc:c - tc + w]
        prob[r:r + h, c:c + w] = pr_core
        owner[r:r + h, c:c + w] = i
    if missing:
        raise SystemExit(f"{len(missing)} tiles have no prediction, e.g. {missing[:3]}")
    prob[~valid] = -1
    mask = (prob >= a.thr) & valid
    raw_px = int(mask.sum())
    if a.roofpedia_post:
        mask = roofpedia_post(mask) & valid

    os.makedirs(a.out, exist_ok=True)
    prof = dict(driver="GTiff", width=W, height=H, count=1, crs=crs, transform=tf, tiled=True,
                blockxsize=512, blockysize=512, compress="deflate")
    with rasterio.open(os.path.join(a.out, "prob.tif"), "w", dtype="float32", nodata=-1, predictor=3, **prof) as d:
        d.write(prob, 1)
    with rasterio.open(os.path.join(a.out, "mask.tif"), "w", dtype="uint8", nodata=255, **prof) as d:
        d.write(np.where(valid, mask.astype(np.uint8), 255), 1)

    n, lab = cv2.connectedComponents(mask.astype(np.uint8), connectivity=8)
    lab = lab.astype(np.int32)
    flat_lab = lab.ravel()
    sel = flat_lab > 0
    counts = np.bincount(flat_lab[sel], minlength=n)
    psum = np.bincount(flat_lab[sel], weights=prob.ravel()[sel], minlength=n)
    pmax = np.zeros(n, np.float32)
    np.maximum.at(pmax, flat_lab[sel], prob.ravel()[sel])
    # source tiles and edge flags per component
    own = owner.ravel()[sel]
    pairs = np.unique(np.stack([flat_lab[sel], own], 1), axis=0)
    src_tiles = {}
    for lid, ti in pairs:
        src_tiles.setdefault(int(lid), []).append(int(ti))
    nodata_border = cv2.dilate((~valid).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    touches = np.bincount(flat_lab[sel], weights=nodata_border.ravel()[sel].astype(np.float64), minlength=n) > 0

    geoms = {}
    for geom, val in features.shapes(lab, mask=lab > 0, transform=tf, connectivity=8):
        geoms.setdefault(int(val), []).append(shape(geom))
    from shapely.ops import unary_union
    recs = []
    for lid in range(1, n):
        g = unary_union(geoms[lid]) if len(geoms[lid]) > 1 else geoms[lid][0]
        tids = [tiles[i]["tile_id"] for i in src_tiles[lid]]
        recs.append(dict(det_id=f"{a.name}_{lid:05d}", area_m2=round(g.area, 2), n_px=int(counts[lid]),
                         score_max=round(float(pmax[lid]), 4),
                         score_mean=round(float(psum[lid] / counts[lid]), 4),
                         source_tiles=";".join(tids),
                         min_tile_valid_frac=min(float(tiles[i]["valid_frac"]) for i in src_tiles[lid]),
                         touches_nodata=int(touches[lid]), geometry=g))
    cols = ["det_id", "area_m2", "n_px", "score_max", "score_mean", "source_tiles",
            "min_tile_valid_frac", "touches_nodata", "geometry"]
    gdf = gpd.GeoDataFrame(recs, columns=cols, geometry="geometry", crs=crs) if recs else \
        gpd.GeoDataFrame({c: [] for c in cols}, geometry="geometry", crs=crs)
    gdf.to_file(os.path.join(a.out, "detections_utm.geojson"), driver="GeoJSON")
    gdf.to_crs(4326).to_file(os.path.join(a.out, "detections_wgs84.geojson"), driver="GeoJSON")

    areas = gdf["area_m2"].to_numpy() if len(gdf) else np.array([0.0])
    summ = dict(name=a.name, raster=a.raster, res_m=res, thr=a.thr, roofpedia_post=a.roofpedia_post,
                n_tiles=len(tiles), valid_px=int(valid.sum()), valid_km2=round(valid.sum() * res * res / 1e6, 4),
                raw_mask_px=raw_px, mask_px=int(mask.sum()), mask_m2=round(mask.sum() * res * res, 1),
                n_detections=len(gdf), n_touching_nodata=int(gdf["touches_nodata"].sum()) if len(gdf) else 0,
                area_m2_median=round(float(np.median(areas)), 2), area_m2_max=round(float(areas.max()), 2),
                n_area_lt_5m2=int((areas < 5).sum()) if len(gdf) else 0,
                prob_valid_quantiles={q: round(float(np.quantile(prob[valid], q)), 4) for q in (0.5, 0.99, 0.999)},
                seconds=round(time.time() - t0, 1))
    with open(os.path.join(a.out, "summary.json"), "w") as f:
        json.dump(summ, f, indent=2)
    print(json.dumps(summ))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("tile")
    t.add_argument("--raster", required=True)
    t.add_argument("--tile", type=int, required=True)
    t.add_argument("--core", type=int, required=True)
    t.add_argument("--out", required=True)
    m = sub.add_parser("merge")
    m.add_argument("--raster", required=True)
    m.add_argument("--tiles", required=True)
    m.add_argument("--pred", required=True)
    m.add_argument("--thr", type=float, required=True)
    m.add_argument("--name", required=True)
    m.add_argument("--roofpedia-post", action="store_true")
    m.add_argument("--out", required=True)
    a = ap.parse_args()
    tile_cmd(a) if a.cmd == "tile" else merge_cmd(a)


if __name__ == "__main__":
    main()
