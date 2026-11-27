"""Align Overture footprints to the main drone mosaic with a smooth, block-wise shift field.

Why: the main mosaic (VJWD_FLOODS) is offset from the Overture footprints by 0 to 5 m,
varying across the site (see src/estimate_offset.py and reports/agent_data_pipeline.md).
The footprints agree with the independent Vayukah mosaic, so the error is in the main
mosaic's georeferencing. For labelling crops we want the outline on the roof as it
appears in the main mosaic, so we move the outlines, not the image.

Method
1. Edge image: Sobel gradient magnitude of the 0.3 m UTM copy (vjwd_0p30m.tif), with
   the mosaic edge masked out.
2. The valid footprint has two large pieces (main piece and north-west strip). Each is
   handled on its own: buildings are assigned to the piece that contains their centroid.
3. Each piece is cut into a regular grid of blocks (main 4 x 4, north-west strip 2 x 1).
   For each block with at least MIN_BLOCK buildings, the best rigid shift of the
   outlines is found by FFT cross-correlation (+-15 m, 0.3 m steps). If the best score
   is less than MIN_GAIN above the zero-shift score, the block gets zero shift.
   Blocks with too few buildings get the piece-wide estimate.
4. The shift at any point is bilinear interpolation between block centres, clamped at
   the edges of the grid. Each building is moved rigidly by the shift at its centroid.
5. Check: per block, the edge score under the shifted outlines is compared with the
   score at zero shift. Any block that gets worse is set to zero shift and the field is
   recomputed. If a block whose node is already zero is still worse (shift leaking in
   from neighbouring nodes), its buildings are forced to zero shift. Repeat until no
   block is worse.

Outputs
- data/site/buildings_aligned.geojson: same rows and ids as buildings.geojson, shifted
  geometry, plus shift_e_m, shift_n_m, piece.
- data/site/alignment_blocks.csv: per block shift and before/after scores.
- data/site/sample_original_coords.csv: tile_id, building_id, lon, lat as first sampled.
- data/labels/sample.csv: same rows and columns, lon/lat replaced by aligned centroids.

buildings.geojson is not modified.

Run from the repo root (after prepare_site.py steps inspect, downsample, buildings, sample):
  .venv/Scripts/python.exe src/align_footprints.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from estimate_offset import edge_strength, outline_raster, best_shift, to_en, RES  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "vijayawada"
SITE = ROOT / "data" / "site"
LABELS = ROOT / "data" / "labels"
UTM = "EPSG:32644"

GRIDS = {"main": (4, 4), "northwest": (2, 1)}
MIN_BLOCK = 80          # buildings needed for a block's own estimate
MIN_AREA_FOR_FIT = 20   # sq m; tiny outlines add noise to the edge fit
MIN_GAIN = 0.03         # best score must beat zero-shift score by 3 percent


def load_edges():
    import rasterio
    with rasterio.open(RAW / "vjwd_0p30m.tif") as src:
        rgb = src.read().astype("float32")
        mask = src.read_masks(1) > 0
        tf = src.transform
    G, m = edge_strength(rgb, mask)
    return G, m, tf


def pieces():
    import geopandas as gpd
    fp = gpd.read_file(SITE / "footprint.geojson").to_crs(UTM).explode(index_parts=False)
    fp = fp.assign(a=fp.area).sort_values("a", ascending=False)
    big = fp.geometry.iloc[:2].tolist()
    # the north-west strip is the one with the larger northing centroid
    big.sort(key=lambda g: g.centroid.y)
    return {"main": big[0], "northwest": big[1]}


def assign_piece(gdf, pcs):
    c = gdf.geometry.centroid
    d = np.vstack([c.distance(pcs[k]).values for k in ("main", "northwest")])
    return np.where(d.argmin(axis=0) == 0, "main", "northwest")


def score(gdf, G, tf):
    B = outline_raster(gdf, G.shape, tf)
    return float((B * G).sum() / max(B.sum(), 1))


def fit_blocks(fit, G, tf, piece, nx, ny):
    """Per-block best shift for buildings of one piece. Returns node grid and records."""
    sub = fit[fit["piece"] == piece]
    cx, cy = sub.geometry.centroid.x.values, sub.geometry.centroid.y.values
    xe = np.linspace(cx.min(), cx.max() + 1e-6, nx + 1)
    ye = np.linspace(cy.min(), cy.max() + 1e-6, ny + 1)
    B = outline_raster(sub, G.shape, tf)
    dr, dc, best, zero, _ = best_shift(B, G)
    pe, pn = to_en(dr, dc)
    if best < zero * (1 + MIN_GAIN):
        pe, pn = 0.0, 0.0
    nodes_e = np.zeros((ny, nx))
    nodes_n = np.zeros((ny, nx))
    recs = []
    for j in range(ny):
        for i in range(nx):
            sel = (cx >= xe[i]) & (cx < xe[i + 1]) & (cy >= ye[j]) & (cy < ye[j + 1])
            rec = {"piece": piece, "block": f"{piece}_x{i}y{j}", "i": i, "j": j,
                   "x0": xe[i], "x1": xe[i + 1], "y0": ye[j], "y1": ye[j + 1],
                   "centre_e": (xe[i] + xe[i + 1]) / 2, "centre_n": (ye[j] + ye[j + 1]) / 2,
                   "n_fit": int(sel.sum())}
            if sel.sum() >= MIN_BLOCK:
                Bs = outline_raster(sub[sel], G.shape, tf)
                dr, dc, best, zero, _ = best_shift(Bs, G)
                e, n = to_en(dr, dc)
                rec.update(block_best_e=e, block_best_n=n, block_best_score=best)
                if best < zero * (1 + MIN_GAIN):
                    e, n, rec["source"] = 0.0, 0.0, "block, no clear peak -> 0"
                else:
                    rec["source"] = "block"
            else:
                e, n, rec["source"] = pe, pn, "piece-wide (too few buildings)"
            nodes_e[j, i], nodes_n[j, i] = e, n
            recs.append(rec)
    centres_x = (xe[:-1] + xe[1:]) / 2
    centres_y = (ye[:-1] + ye[1:]) / 2
    return {"cx": centres_x, "cy": centres_y, "e": nodes_e, "n": nodes_n,
            "piece_e": pe, "piece_n": pn}, recs


def interp_axis(v, centres):
    """Index and weight for clamped linear interpolation along one axis."""
    if len(centres) == 1:
        return np.zeros_like(v, dtype=int), np.zeros_like(v, dtype=int), np.zeros_like(v)
    v = np.clip(v, centres[0], centres[-1])
    i0 = np.clip(np.searchsorted(centres, v, side="right") - 1, 0, len(centres) - 2)
    t = (v - centres[i0]) / (centres[i0 + 1] - centres[i0])
    return i0, i0 + 1, t


def field_at(grid, x, y):
    i0, i1, tx = interp_axis(np.asarray(x, float), grid["cx"])
    j0, j1, ty = interp_axis(np.asarray(y, float), grid["cy"])
    out = []
    for a in (grid["e"], grid["n"]):
        v = (a[j0, i0] * (1 - tx) * (1 - ty) + a[j0, i1] * tx * (1 - ty)
             + a[j1, i0] * (1 - tx) * ty + a[j1, i1] * tx * ty)
        out.append(v)
    return out


def apply_field(gdf, grids, zero_boxes=()):
    """Shift each building by the field at its centroid. Buildings whose centroid falls
    in one of zero_boxes (piece, x0, x1, y0, y1) get no shift."""
    from shapely.affinity import translate
    se = np.zeros(len(gdf))
    sn = np.zeros(len(gdf))
    c = gdf.geometry.centroid
    for piece, grid in grids.items():
        m = (gdf["piece"] == piece).values
        e, n = field_at(grid, c.x.values[m], c.y.values[m])
        se[m], sn[m] = e, n
    for piece, x0, x1, y0, y1 in zero_boxes:
        z = ((gdf["piece"] == piece).values & (c.x.values >= x0) & (c.x.values < x1)
             & (c.y.values >= y0) & (c.y.values < y1))
        se[z], sn[z] = 0.0, 0.0
    se, sn = np.round(se, 2), np.round(sn, 2)
    geoms = [translate(g, xoff=a, yoff=b) for g, a, b in zip(gdf.geometry, se, sn)]
    out = gdf.copy()
    out["geometry"] = geoms
    out["shift_e_m"], out["shift_n_m"] = se, sn
    return out


def main():
    import geopandas as gpd
    import pandas as pd

    G, m, tf = load_edges()
    b = gpd.read_file(SITE / "buildings.geojson").to_crs(UTM)
    pcs = pieces()
    b["piece"] = assign_piece(b, pcs)
    fit = b[(b["inside_valid"] == 1) & (b["area_m2"] >= MIN_AREA_FOR_FIT)].copy()

    grids, recs = {}, []
    for piece, (nx, ny) in GRIDS.items():
        grids[piece], r = fit_blocks(fit, G, tf, piece, nx, ny)
        recs += r
        print(piece, "piece-wide shift", grids[piece]["piece_e"], grids[piece]["piece_n"])

    # check per block, zero out blocks that get worse, repeat. First the block's node is
    # set to zero; if the block is still worse (shift bleeding in from neighbouring nodes
    # through the interpolation), its buildings are forced to zero shift.
    zero_boxes = []
    for it in range(8):
        shifted = apply_field(fit, grids, zero_boxes)
        worse = []
        for rec in recs:
            sel = ((fit["piece"] == rec["piece"]).values
                   & (fit.geometry.centroid.x.values >= rec["x0"]) & (fit.geometry.centroid.x.values < rec["x1"])
                   & (fit.geometry.centroid.y.values >= rec["y0"]) & (fit.geometry.centroid.y.values < rec["y1"]))
            rec["n_check"] = int(sel.sum())
            if sel.sum() == 0:
                rec["score_before"] = rec["score_after"] = np.nan
                continue
            rec["score_before"] = score(fit[sel], G, tf)
            rec["score_after"] = score(shifted[sel], G, tf)
            g = grids[rec["piece"]]
            rec["node_e"], rec["node_n"] = g["e"][rec["j"], rec["i"]], g["n"][rec["j"], rec["i"]]
            if rec["score_after"] < rec["score_before"]:
                worse.append(rec)
        print(f"check pass {it}: {len(worse)} block(s) worse")
        if not worse:
            break
        for rec in worse:
            g = grids[rec["piece"]]
            if g["e"][rec["j"], rec["i"]] or g["n"][rec["j"], rec["i"]]:
                g["e"][rec["j"], rec["i"]] = g["n"][rec["j"], rec["i"]] = 0.0
                rec["source"] += "; node set to 0 after check"
            else:
                zero_boxes.append((rec["piece"], rec["x0"], rec["x1"], rec["y0"], rec["y1"]))
                rec["source"] += "; buildings forced to 0 after check"

    blocks = pd.DataFrame(recs)
    blocks["gain_pct"] = 100 * (blocks["score_after"] / blocks["score_before"] - 1)
    cols = ["block", "n_fit", "n_check", "centre_e", "centre_n", "block_best_e", "block_best_n",
            "node_e", "node_n", "source", "score_before", "score_after", "gain_pct"]
    blocks[cols].round(2).to_csv(SITE / "alignment_blocks.csv", index=False)
    with pd.option_context("display.width", 200, "display.max_columns", 20):
        print(blocks[cols].round(2).to_string(index=False))
    tot_before = score(fit, G, tf)
    tot_after = score(apply_field(fit, grids, zero_boxes), G, tf)
    print(f"all fit buildings: score {tot_before:.2f} -> {tot_after:.2f}")

    # apply to every building and write
    aligned = apply_field(b, grids, zero_boxes)
    print(aligned[["shift_e_m", "shift_n_m"]].describe().round(2))
    aligned.to_crs("EPSG:4326").to_file(SITE / "buildings_aligned.geojson", driver="GeoJSON")

    # sample: keep ids, replace lon/lat
    samp = pd.read_csv(LABELS / "sample.csv", dtype=str)
    orig = b.set_index("id").loc[samp["building_id"]]
    oc = gpd.GeoSeries(orig.geometry.centroid, crs=UTM).to_crs("EPSG:4326")
    pd.DataFrame({"tile_id": samp["tile_id"], "building_id": samp["building_id"],
                  "lon": [f"{v:.6f}" for v in oc.x], "lat": [f"{v:.6f}" for v in oc.y]}) \
        .to_csv(SITE / "sample_original_coords.csv", index=False)
    al = aligned.set_index("id").loc[samp["building_id"]]
    ac = gpd.GeoSeries(al.geometry.centroid, crs=UTM).to_crs("EPSG:4326")
    samp["lon"] = [f"{v:.6f}" for v in ac.x]
    samp["lat"] = [f"{v:.6f}" for v in ac.y]
    samp.to_csv(LABELS / "sample.csv", index=False)
    print("sample.csv lon/lat updated; shifts of sampled buildings:")
    print(al[["shift_e_m", "shift_n_m"]].describe().round(2))


if __name__ == "__main__":
    main()
