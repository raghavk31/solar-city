"""Prepare the Vijayawada (Singh Nagar) study site.

Steps, run in order (or pick some with --steps):

  inspect     report CRS, pixel size, bands, mask handling of both mosaics;
              write the valid-data footprint of the main mosaic to
              data/site/footprint.geojson and the secondary's to
              data/site/footprint_secondary.geojson
  downsample  write data/raw/vijayawada/vjwd_0p30m.tif (UTM 44N, 0.30 m,
              average resampling from full resolution)
  buildings   fetch Overture Maps buildings over the mosaic bbox with DuckDB,
              write data/site/buildings.geojson
  sample      stratified sample of 300 + 100 reserve buildings (seed 42),
              write data/labels/sample.csv
  align       block-wise shift of footprints onto the main mosaic
              (src/align_footprints.py), writes data/site/buildings_aligned.geojson,
              updates lon/lat in data/labels/sample.csv
  census      40 m census grid and 48 m tiles at 0.06 m (src/census_grid.py),
              writes data/census/
  crops       labelling crops (centred on the aligned footprints if present) from the full-resolution mosaic,
              write data/crops/vjwd/<tile_id>.png and <tile_id>_raw.png

Nothing here assigns a PV / no-PV label. Labels come from a human.

Run from the repo root:
  .venv/Scripts/python.exe src/prepare_site.py
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
RAW = ROOT / "data" / "raw" / "vijayawada"
SITE = ROOT / "data" / "site"
LABELS = ROOT / "data" / "labels"
CROPS = ROOT / "data" / "crops" / "vjwd"

MAIN_TIF = RAW / "vjwd_floods_main.tif"
SECONDARY_TIF = RAW / "vayukah_2024-09-06.tif"
DOWNSAMPLED_TIF = RAW / "vjwd_0p30m.tif"
OVERTURE_CACHE = RAW / "overture_buildings_bbox.parquet"

MAIN_URL = ("https://oin-hotosm-temp.s3.us-east-1.amazonaws.com/"
            "68087d96cd738b2388b1e478/0/68087d96cd738b2388b1e479.tif")
SECONDARY_URL = ("https://oin-hotosm-temp.s3.us-east-1.amazonaws.com/"
                 "66de82e8cd0baa0001b61fe7/0/66de82e8cd0baa0001b61fe8.tif")
META_URL = "https://api.openaerialmap.org/meta?bbox=80.55,16.45,80.75,16.60&limit=100"

OVERTURE_RELEASE = "2026-11-18.0"
UTM = "EPSG:32644"  # WGS 84 / UTM zone 44N, covers 78E to 84E

SEED = 42
N_MAIN = 300
N_RESERVE = 100
MIN_AREA_M2 = 4.0
FOOTPRINT_OVERVIEW = 16      # read the mask at 1/16 resolution (about 0.46 m)
EDGE_BUFFER_M = 0.5          # erode the valid area by about one mask pixel
CROP_MARGIN_M = 4.0
CROP_MAX_PX = 512
OUTLINE_RGB = (255, 0, 255)  # magenta


# --------------------------------------------------------------------------
# helpers

def utm_transformer(src_crs, inverse=False):
    from pyproj import Transformer
    if inverse:
        return Transformer.from_crs(UTM, src_crs, always_xy=True)
    return Transformer.from_crs(src_crs, UTM, always_xy=True)


def valid_footprint(path: Path, overview: int):
    """Polygon (in the raster CRS) of pixels where the internal mask is valid,
    read at a reduced resolution."""
    import rasterio
    from rasterio import features
    from shapely.geometry import shape
    from shapely.ops import unary_union

    with rasterio.open(path) as src:
        h = math.ceil(src.height / overview)
        w = math.ceil(src.width / overview)
        mask = src.read_masks(1, out_shape=(h, w))
        transform = src.transform * src.transform.scale(src.width / w, src.height / h)
        polys = [shape(g) for g, v in features.shapes(
            (mask > 0).astype("uint8"), mask=mask > 0, transform=transform) if v == 1]
        crs = src.crs
    return unary_union(polys), crs, (mask > 0).mean()


def to_utm(geom, src_crs):
    from shapely.ops import transform as shp_transform
    t = utm_transformer(src_crs)
    return shp_transform(t.transform, geom)


def write_geojson(geom_wgs84, path: Path, props: dict):
    from shapely.geometry import mapping
    fc = {"type": "FeatureCollection",
          "features": [{"type": "Feature", "properties": props,
                        "geometry": mapping(geom_wgs84)}]}
    path.write_text(json.dumps(fc))


def load_footprint_utm():
    from shapely.geometry import shape
    fc = json.loads((SITE / "footprint.geojson").read_text())
    return to_utm(shape(fc["features"][0]["geometry"]), "EPSG:4326")


# --------------------------------------------------------------------------
# step 1: inspect + footprint

def step_inspect():
    import rasterio
    from shapely.ops import transform as shp_transform
    SITE.mkdir(parents=True, exist_ok=True)
    out = {}
    for name, path, ovr, dest in [
        ("main", MAIN_TIF, FOOTPRINT_OVERVIEW, SITE / "footprint.geojson"),
        ("secondary", SECONDARY_TIF, 8, SITE / "footprint_secondary.geojson"),
    ]:
        with rasterio.open(path) as src:
            info = {
                "file": str(path.relative_to(ROOT)).replace("\\", "/"),
                "crs": str(src.crs),
                "width": src.width, "height": src.height,
                "res_native": list(src.res),
                "bands": src.count, "dtype": src.dtypes[0],
                "nodata_value": src.nodata,
                "mask_flags": [str(f) for f in src.mask_flag_enums[0]],
                "compression": str(src.compression),
                "bounds": list(src.bounds),
                "overviews": src.overviews(1),
            }
            # pixel size in metres at the raster centre
            cx = (src.bounds.left + src.bounds.right) / 2
            cy = (src.bounds.bottom + src.bounds.top) / 2
            t = utm_transformer(src.crs)
            x0, y0 = t.transform(cx, cy)
            x1, _ = t.transform(cx + src.res[0], cy)
            _, y1 = t.transform(cx, cy + src.res[1])
            info["pixel_m_x"] = abs(x1 - x0)
            info["pixel_m_y"] = abs(y1 - y0)
            src_crs = src.crs
        geom, crs, frac = valid_footprint(path, ovr)
        geom = geom.buffer(0)
        g_utm = to_utm(geom, crs)
        to_wgs = utm_transformer("EPSG:4326", inverse=True)
        g_wgs = shp_transform(to_wgs.transform, g_utm.simplify(0.25))
        info["footprint_overview_factor"] = ovr
        info["valid_fraction_of_raster"] = float(frac)
        info["valid_area_km2"] = g_utm.area / 1e6
        info["footprint_parts"] = len(getattr(g_utm, "geoms", [g_utm]))
        info["footprint_holes"] = sum(len(p.interiors) for p in getattr(g_utm, "geoms", [g_utm]))
        write_geojson(g_wgs, dest, {"source": info["file"], "valid_area_km2": info["valid_area_km2"],
                                    "note": f"valid-mask polygon read at 1/{ovr} resolution"})
        out[name] = (info, g_utm)
        print(json.dumps(info, indent=1))
    inter = out["main"][1].intersection(out["secondary"][1])
    overlap = {"overlap_km2": inter.area / 1e6,
               "share_of_secondary": inter.area / out["secondary"][1].area,
               "share_of_main": inter.area / out["main"][1].area}
    print(json.dumps(overlap, indent=1))
    summary = {k: v[0] for k, v in out.items()}
    summary["overlap"] = overlap
    (SITE / "imagery_summary.json").write_text(json.dumps(summary, indent=1))


# --------------------------------------------------------------------------
# step 2: downsample to 0.30 m

def step_downsample(res=0.30, tile=512):
    import rasterio
    from rasterio.warp import reproject, Resampling, transform_bounds
    from rasterio.windows import from_bounds, Window
    from rasterio.transform import from_origin

    with rasterio.open(MAIN_TIF) as src:
        l, b, r, t = transform_bounds(src.crs, UTM, *src.bounds, densify_pts=21)
        l, b = math.floor(l / res) * res, math.floor(b / res) * res
        r, t = math.ceil(r / res) * res, math.ceil(t / res) * res
        W, H = round((r - l) / res), round((t - b) / res)
        dst_tf = from_origin(l, t, res, res)
        profile = dict(driver="GTiff", width=W, height=H, count=3, dtype="uint8",
                       crs=UTM, transform=dst_tf, tiled=True, blockxsize=512,
                       blockysize=512, compress="deflate", predictor=2,
                       photometric="RGB", BIGTIFF="IF_SAFER")
        with rasterio.Env(GDAL_TIFF_INTERNAL_MASK=True), \
                rasterio.open(DOWNSAMPLED_TIF, "w", **profile) as dst:
            for row in range(0, H, tile):
                for col in range(0, W, tile):
                    h, w = min(tile, H - row), min(tile, W - col)
                    tf = dst_tf * dst_tf.translation(col, row)
                    tb = (tf.c, tf.f - h * res, tf.c + w * res, tf.f)
                    # source window covering this tile plus a small pad
                    sb = transform_bounds(UTM, src.crs, *tb, densify_pts=5)
                    win = padded_window(from_bounds(*sb, transform=src.transform))
                    win = win.intersection(Window(0, 0, src.width, src.height)) \
                        if _overlaps(win, src) else None
                    out = np.zeros((4, h, w), dtype="uint8")
                    if win is not None:
                        data = src.read(window=win)
                        alpha = src.read_masks(1, window=win)
                        if alpha.any():
                            stack = np.concatenate([data, alpha[None]], axis=0)
                            reproject(stack, out, src_transform=src.window_transform(win),
                                      src_crs=src.crs, dst_transform=tf, dst_crs=UTM,
                                      resampling=Resampling.average,
                                      src_alpha=4, dst_alpha=4)
                    dw = Window(col, row, w, h)
                    dst.write(out[:3], window=dw)
                    dst.write_mask(np.where(out[3] > 127, 255, 0).astype("uint8"), window=dw)
                print(f"  rows {row}/{H}", flush=True)
        print(f"wrote {DOWNSAMPLED_TIF} {W}x{H} at {res} m")
    with rasterio.open(DOWNSAMPLED_TIF, "r+") as d:
        d.build_overviews([2, 4, 8, 16], Resampling.average)


def padded_window(win, pad=2):
    """Integer window enclosing `win`, grown by `pad` pixels on each side."""
    from rasterio.windows import Window
    c0 = math.floor(win.col_off) - pad
    r0 = math.floor(win.row_off) - pad
    c1 = math.ceil(win.col_off + win.width) + pad
    r1 = math.ceil(win.row_off + win.height) + pad
    return Window(c0, r0, c1 - c0, r1 - r0)


def _overlaps(win, src):
    return (win.col_off < src.width and win.row_off < src.height
            and win.col_off + win.width > 0 and win.row_off + win.height > 0)


# --------------------------------------------------------------------------
# step 3: buildings

def step_buildings():
    import duckdb
    import geopandas as gpd
    import pandas as pd
    from shapely import wkb

    fp_utm = load_footprint_utm()
    if not OVERTURE_CACHE.exists():
        import rasterio
        with rasterio.open(MAIN_TIF) as src:
            xmin, ymin, xmax, ymax = src.bounds
        con = duckdb.connect()
        con.sql("INSTALL httpfs; LOAD httpfs; INSTALL spatial; LOAD spatial; "
                "SET s3_region='us-west-2';")
        q = f"""
        COPY (
          SELECT id, sources, subtype, class, height, num_floors,
                 ST_AsWKB(geometry) AS geom_wkb
          FROM read_parquet('s3://overturemaps-us-west-2/release/{OVERTURE_RELEASE}/theme=buildings/type=building/*',
                            hive_partitioning=1)
          WHERE bbox.xmin < {xmax} AND bbox.xmax > {xmin}
            AND bbox.ymin < {ymax} AND bbox.ymax > {ymin}
        ) TO '{OVERTURE_CACHE.as_posix()}' (FORMAT parquet)"""
        con.sql(q)
    df = pd.read_parquet(OVERTURE_CACHE)
    print(f"Overture {OVERTURE_RELEASE}: {len(df)} buildings intersecting the mosaic bbox")

    def first(src, key):
        if src is None or len(src) == 0:
            return None
        return src[0].get(key)

    df["source"] = df["sources"].apply(lambda s: first(s, "dataset"))
    df["source_record_id"] = df["sources"].apply(lambda s: first(s, "record_id"))
    df["source_license"] = df["sources"].apply(lambda s: first(s, "license"))
    df["confidence"] = df["sources"].apply(lambda s: first(s, "confidence"))
    df["n_sources"] = df["sources"].apply(lambda s: 0 if s is None else len(s))
    geoms = [wkb.loads(bytes(g)) for g in df["geom_wkb"]]
    gdf = gpd.GeoDataFrame(df.drop(columns=["sources", "geom_wkb"]),
                           geometry=geoms, crs="EPSG:4326")
    g_utm = gdf.to_crs(UTM)
    gdf["area_m2"] = g_utm.area.round(2)
    inner = fp_utm.buffer(-EDGE_BUFFER_M)
    gdf["inside_valid"] = g_utm.within(inner).astype(int)
    gdf["intersects_valid"] = g_utm.intersects(fp_utm).astype(int)
    gdf = gdf[gdf["intersects_valid"] == 1].copy()
    gdf = gdf.rename(columns={"id": "overture_id"})
    gdf = gdf.sort_values("overture_id").reset_index(drop=True)
    gdf.insert(0, "id", [f"b{i:05d}" for i in range(1, len(gdf) + 1)])
    cols = ["id", "overture_id", "area_m2", "source", "source_record_id", "source_license",
            "confidence", "n_sources", "subtype", "class", "height", "num_floors",
            "inside_valid", "geometry"]
    gdf = gdf[cols]
    gdf["release"] = OVERTURE_RELEASE
    out = SITE / "buildings.geojson"
    gdf.to_file(out, driver="GeoJSON")
    print(f"intersecting valid area: {len(gdf)}; wholly inside (valid area eroded "
          f"{EDGE_BUFFER_M} m): {int(gdf['inside_valid'].sum())}")
    print(gdf.groupby("source").size())
    print(gdf.groupby("source_license", dropna=False).size())
    print(gdf["confidence"].describe())
    print(gdf.loc[gdf.inside_valid == 1, "area_m2"].describe())


# --------------------------------------------------------------------------
# step 4: sample

def step_sample():
    import geopandas as gpd
    import pandas as pd

    gdf = gpd.read_file(SITE / "buildings.geojson")
    elig = gdf[(gdf["inside_valid"] == 1) & (gdf["area_m2"] >= MIN_AREA_M2)].copy()
    elig = elig.sort_values("id").reset_index(drop=True)
    q1, q2 = np.quantile(elig["area_m2"], [1 / 3, 2 / 3])
    elig["stratum"] = np.where(elig["area_m2"] <= q1, "small",
                               np.where(elig["area_m2"] <= q2, "medium", "large"))
    print(f"eligible buildings: {len(elig)}; tercile cut points {q1:.2f} and {q2:.2f} m2")
    print(elig.groupby("stratum")["area_m2"].describe())

    rng = np.random.default_rng(SEED)
    per_main = {"small": 100, "medium": 100, "large": 100}
    per_res = {"small": 34, "medium": 33, "large": 33}
    main_parts, res_parts = [], []
    for s in ["small", "medium", "large"]:
        pool = elig[elig["stratum"] == s]
        idx = rng.permutation(len(pool))
        take = pool.iloc[idx[: per_main[s] + per_res[s]]]
        main_parts.append(take.iloc[: per_main[s]])
        res_parts.append(take.iloc[per_main[s]:])
    main = pd.concat(main_parts)
    res = pd.concat(res_parts)
    main = main.iloc[rng.permutation(len(main))].assign(reserve=0)
    res = res.iloc[rng.permutation(len(res))].assign(reserve=1)
    samp = pd.concat([main, res]).reset_index(drop=True)
    samp["tile_id"] = [f"vjwd_{i:04d}" for i in range(1, len(samp) + 1)]
    cent = gpd.GeoSeries(samp.geometry, crs="EPSG:4326").to_crs(UTM).centroid.to_crs("EPSG:4326")
    samp["lon"] = cent.x.round(6)
    samp["lat"] = cent.y.round(6)
    samp["crop_path"] = [f"data/crops/vjwd/{t}.png" for t in samp["tile_id"]]
    out = samp[["tile_id", "id", "lon", "lat", "area_m2", "stratum", "reserve", "crop_path"]] \
        .rename(columns={"id": "building_id"})
    LABELS.mkdir(parents=True, exist_ok=True)
    out.to_csv(LABELS / "sample.csv", index=False, float_format="%.6f")
    # rewrite area with 2 decimals (float_format applies to all floats)
    out["area_m2"] = out["area_m2"].map(lambda v: f"{v:.2f}")
    out["lon"] = out["lon"].map(lambda v: f"{v:.6f}")
    out["lat"] = out["lat"].map(lambda v: f"{v:.6f}")
    out.to_csv(LABELS / "sample.csv", index=False)
    print(out.groupby(["reserve", "stratum"]).size())


# --------------------------------------------------------------------------
# step 5: crops

def step_crops():
    import geopandas as gpd
    import pandas as pd
    import rasterio
    from rasterio.warp import reproject, Resampling, transform_bounds
    from rasterio.windows import from_bounds, Window
    from rasterio.transform import from_origin
    from PIL import Image, ImageDraw

    CROPS.mkdir(parents=True, exist_ok=True)
    samp = pd.read_csv(LABELS / "sample.csv")
    aligned = SITE / "buildings_aligned.geojson"
    src_file = aligned if aligned.exists() else SITE / "buildings.geojson"
    print(f"crops centred on {src_file.name}")
    b = gpd.read_file(src_file).set_index("id").to_crs(UTM)
    qc = []
    with rasterio.open(MAIN_TIF) as src:
        native = 0.0285  # approx native pixel size in metres
        for r in samp.itertuples():
            geom = b.loc[r.building_id, "geometry"]
            minx, miny, maxx, maxy = geom.bounds
            cx, cy = (minx + maxx) / 2, (miny + maxy) / 2
            side = max(maxx - minx, maxy - miny) + 2 * CROP_MARGIN_M
            npx = min(CROP_MAX_PX, math.ceil(side / native))
            res = side / npx
            l, t = cx - side / 2, cy + side / 2
            tf = from_origin(l, t, res, res)
            sb = transform_bounds(UTM, src.crs, l, t - side, l + side, t, densify_pts=5)
            win = padded_window(from_bounds(*sb, transform=src.transform))
            win = win.intersection(Window(0, 0, src.width, src.height))
            data = src.read(window=win)
            alpha = src.read_masks(1, window=win)
            out = np.zeros((4, npx, npx), dtype="uint8")
            reproject(np.concatenate([data, alpha[None]]), out,
                      src_transform=src.window_transform(win), src_crs=src.crs,
                      dst_transform=tf, dst_crs=UTM, resampling=Resampling.average,
                      src_alpha=4, dst_alpha=4)
            valid = out[3] > 127
            rgb = np.moveaxis(out[:3], 0, -1).copy()
            rgb[~valid] = 0
            img = Image.fromarray(rgb, "RGB")
            img.save(CROPS / f"{r.tile_id}_raw.png")
            draw = ImageDraw.Draw(img)
            polys = getattr(geom, "geoms", [geom])
            for p in polys:
                pts = [((x - l) / res, (t - y) / res) for x, y in p.exterior.coords]
                draw.line(pts, fill=OUTLINE_RGB, width=1)
            img.save(CROPS / f"{r.tile_id}.png")
            qc.append({"tile_id": r.tile_id, "building_id": r.building_id,
                       "crop_side_m": round(side, 2), "crop_px": npx,
                       "crop_m_per_px": round(res, 4),
                       "nodata_fraction": round(1 - valid.mean(), 4)})
    qcdf = pd.DataFrame(qc)
    qcdf.to_csv(CROPS / "crops_index.csv", index=False)
    print(qcdf.describe())
    print("crops with any nodata:", int((qcdf.nodata_fraction > 0).sum()))


def step_align():
    """Block-wise shift of footprints onto the main mosaic; see src/align_footprints.py."""
    import align_footprints
    align_footprints.main()


def step_census():
    """Census grid of 40 m cells and 48 m tiles; see src/census_grid.py."""
    import census_grid
    census_grid.main()


STEPS = {"inspect": step_inspect, "downsample": step_downsample,
         "buildings": step_buildings, "sample": step_sample, "align": step_align,
         "crops": step_crops, "census": step_census}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--steps", default=",".join(STEPS),
                    help="comma-separated subset of: " + ", ".join(STEPS))
    args = ap.parse_args()
    for s in args.steps.split(","):
        print(f"== {s}")
        STEPS[s.strip()]()


if __name__ == "__main__":
    main()
