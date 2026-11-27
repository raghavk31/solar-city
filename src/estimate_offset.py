"""Estimate the offset between Overture building footprints and the drone mosaics.

Method: render both mosaics to UTM 44N at 0.3 m, compute image edge strength
(Sobel gradient magnitude of the grey image), rasterize the footprint outlines
(1 px lines), and find the shift of the outlines that maximises the edge
strength under them (FFT cross-correlation over a +-15 m search window).
Done for the whole valid area and for sub-blocks, to see whether the offset is
a constant shift or varies across the site.

This only measures; it does not move anything. Output: data/site/offset_estimate.json

Run from the repo root:
  .venv/Scripts/python.exe src/estimate_offset.py
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "vijayawada"
SITE = ROOT / "data" / "site"
UTM = "EPSG:32644"
RES = 0.3
SEARCH_M = 15.0


def render_utm(path, bounds):
    import rasterio
    from rasterio.vrt import WarpedVRT
    from rasterio.enums import Resampling
    from rasterio.transform import from_origin
    l, b, r, t = bounds
    w, h = int(round((r - l) / RES)), int(round((t - b) / RES))
    tf = from_origin(l, t, RES, RES)
    with rasterio.open(path) as src, WarpedVRT(src, crs=UTM, transform=tf, width=w, height=h,
                                                 resampling=Resampling.average) as vrt:
        rgb = vrt.read().astype("float32")
        mask = vrt.read_masks(1) > 0
    return rgb, mask, tf


def edge_strength(rgb, mask):
    grey = rgb.mean(axis=0)
    gx = np.zeros_like(grey)
    gy = np.zeros_like(grey)
    # Sobel
    p = np.pad(grey, 1, mode="edge")
    gx = (p[:-2, 2:] + 2 * p[1:-1, 2:] + p[2:, 2:]) - (p[:-2, :-2] + 2 * p[1:-1, :-2] + p[2:, :-2])
    gy = (p[2:, :-2] + 2 * p[2:, 1:-1] + p[2:, 2:]) - (p[:-2, :-2] + 2 * p[:-2, 1:-1] + p[:-2, 2:])
    g = np.hypot(gx, gy)
    # erode mask a little so the mosaic edge is not counted as a building edge
    m = mask.copy()
    for _ in range(5):
        m[1:, :] &= m[:-1, :]; m[:-1, :] &= m[1:, :]
        m[:, 1:] &= m[:, :-1]; m[:, :-1] &= m[:, 1:]
    g[~m] = 0
    return g, m


def outline_raster(gdf, shape, tf):
    from rasterio import features
    lines = gdf.geometry.boundary
    return features.rasterize(((g, 1) for g in lines), out_shape=shape, transform=tf,
                              dtype="uint8", all_touched=False).astype("float32")


def best_shift(B, G):
    """Shift (drow, dcol) of B that maximises sum(B shifted * G)."""
    s = int(round(SEARCH_M / RES))
    H, W = G.shape
    fb = np.fft.rfft2(B, s=(H + 2 * s, W + 2 * s))
    fg = np.fft.rfft2(G, s=(H + 2 * s, W + 2 * s))
    corr = np.fft.irfft2(np.conj(fb) * fg, s=(H + 2 * s, W + 2 * s))
    # corr[k] = sum_x B(x) G(x + k), k wrapped
    win = np.concatenate([corr[-s:], corr[: s + 1]], axis=0)
    win = np.concatenate([win[:, -s:], win[:, : s + 1]], axis=1)
    norm = B.sum()
    win = win / max(norm, 1)
    i, j = np.unravel_index(np.argmax(win), win.shape)
    drow, dcol = i - s, j - s
    zero = win[s, s]
    return drow, dcol, float(win[i, j]), float(zero), float(np.median(win))


def to_en(drow, dcol):
    # moving the outline by +drow rows (south) and +dcol cols (east)
    return dcol * RES, -drow * RES


def run(path, label, gdf, blocks=3):
    import shapely
    xs = gdf.total_bounds
    pad = SEARCH_M + 5
    bounds = (np.floor(xs[0] - pad), np.floor(xs[1] - pad), np.ceil(xs[2] + pad), np.ceil(xs[3] + pad))
    rgb, mask, tf = render_utm(path, bounds)
    G, m = edge_strength(rgb, mask)
    # keep buildings whose outline lies fully in valid imagery for this raster
    from rasterio.transform import rowcol
    keep = []
    for geom in gdf.geometry:
        x0, y0, x1, y1 = geom.bounds
        r0, c0 = rowcol(tf, x0 - SEARCH_M, y1 + SEARCH_M)
        r1, c1 = rowcol(tf, x1 + SEARCH_M, y0 - SEARCH_M)
        ok = (0 <= r0 and r1 < m.shape[0] and 0 <= c0 and c1 < m.shape[1]
              and m[r0:r1 + 1, c0:c1 + 1].mean() > 0.98)
        keep.append(ok)
    sub = gdf[np.array(keep)]
    out = {"raster": str(Path(path).relative_to(ROOT)).replace("\\", "/"),
           "n_buildings": int(len(sub))}
    B = outline_raster(sub, G.shape, tf)
    dr, dc, best, zero, med = best_shift(B, G)
    e, n = to_en(dr, dc)
    out["global"] = {"shift_east_m": round(e, 2), "shift_north_m": round(n, 2),
                     "shift_len_m": round(float(np.hypot(e, n)), 2),
                     "score_best": round(best, 2), "score_no_shift": round(zero, 2),
                     "score_median": round(med, 2)}
    print(label, "global", out["global"], "n =", len(sub))
    # sub-blocks
    cx = sub.geometry.centroid
    xe = np.linspace(cx.x.min(), cx.x.max() + 1e-6, blocks + 1)
    ye = np.linspace(cx.y.min(), cx.y.max() + 1e-6, blocks + 1)
    out["blocks"] = []
    for i in range(blocks):
        for j in range(blocks):
            sel = sub[(cx.x >= xe[i]) & (cx.x < xe[i + 1]) & (cx.y >= ye[j]) & (cx.y < ye[j + 1])]
            if len(sel) < 30:
                continue
            Bs = outline_raster(sel, G.shape, tf)
            dr, dc, best, zero, med = best_shift(Bs, G)
            e, n = to_en(dr, dc)
            rec = {"block": f"x{i}y{j}", "n": int(len(sel)),
                   "centre_e": round(float((xe[i] + xe[i + 1]) / 2), 1),
                   "centre_n": round(float((ye[j] + ye[j + 1]) / 2), 1),
                   "shift_east_m": round(e, 2), "shift_north_m": round(n, 2),
                   "shift_len_m": round(float(np.hypot(e, n)), 2),
                   "score_best": round(best, 2), "score_no_shift": round(zero, 2)}
            out["blocks"].append(rec)
            print(" ", rec)
    return out


def main():
    import geopandas as gpd
    b = gpd.read_file(SITE / "buildings.geojson")
    b = b[(b["inside_valid"] == 1) & (b["area_m2"] >= 20)].to_crs(UTM)
    res = {"method": __doc__.strip().split("\n\n")[1], "resolution_m": RES,
           "search_m": SEARCH_M,
           "note": "shift = how far the Overture outlines would have to move (east, north) "
                   "to sit on the strongest image edges. Not applied anywhere."}
    res["main"] = run(RAW / "vjwd_floods_main.tif", "main", b)
    sec = gpd.read_file(SITE / "footprint_secondary.geojson").to_crs(UTM).geometry.iloc[0]
    b2 = b[b.within(sec.buffer(-1))]
    res["secondary"] = run(RAW / "vayukah_2024-09-06.tif", "secondary", b2, blocks=2)
    (SITE / "offset_estimate.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
