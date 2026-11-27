"""Build the data files for the Phase 6 results page (site/data/*.json).

Every number the page shows is read from the evaluation outputs here; the page itself
does no arithmetic beyond formatting. Run from the repo root:

  .venv/Scripts/python.exe src/build_site.py

Inputs
  reports/eval/*_sweep.csv          threshold sweeps per run (src/evaluate.py)
  reports/eval/heldout.csv          held-out threshold check (src/heldout.py)
  reports/eval/recall_by_tag.csv    recall per false-negative tag
  data/labels/census_*.csv          the owner's census marks (UTM 44N)
  data/census/grid.csv, grid.geojson  the 40 m census cells
  data/labels/verify_items_*.csv + data/verify/items.csv  checked unmatched detections
  data/model_outputs/*/merged*/detections_wgs84.geojson   detections at default thresholds

Privacy: nothing below writes the position of a single array or detection. The map gets
counts per 40 m cell only.

Per-cell found / missed / false alarm counts are recomputed with the same functions that
made the sweeps (evaluate.py), at each run's default threshold, and the totals are checked
against the sweep CSV row. The script stops if they disagree.
"""
from __future__ import annotations

import csv
import glob
import json
import math
import sys
from collections import Counter
from datetime import date
from pathlib import Path

import numpy as np
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import evaluate as ev  # noqa: E402
import verify as vf  # noqa: E402

OUT = ROOT / "site" / "data"
EVAL = ROOT / "reports" / "eval"
CELL = 40.0

# Page set-up that is not a measurement.
SHOW_GALLERY = True       # uploader permission logged in DECISIONS.md, 27 Nov 2026
IMG = ROOT / "site" / "img"
IMG_PX = 400              # crops are 400 px (24 m at 0.06 m/px); kept at that size
JPEG_Q = 80
GALLERY_RUN = "nrel_0p30"  # highest recall at default threshold; used for found / missed arrays
# fixed selection rule: first N by id within each group
FP_LIMITS = {"water_heater": 1, "dark_surface": 6, "sheet_roof": 6, "tarpaulin": None,
             "vegetation_ground": 3, "pv": 8}
WH_LIMIT = 6
WH_CIRCLE_M = 3.0
ARRAY_LIMITS = [("small", False, 8), ("typical", False, 4), ("typical", True, 4),
                ("edge_or_blur", None, 3)]
IMAGERY_CREDIT = ('Imagery "VJWD_FLOODS" by Bhuvan deep work, via OpenAerialMap, CC BY 4.0; '
                  'cropped and resampled by the Solar City project.')
# reports/PHASE1_research.md 1.3, with the Vayukah mosaic dropped (only VJWD_FLOODS was used,
# as that section instructs) and the resampling note made to match what was done.
IMAGERY_ATTRIBUTION = ('Imagery: "VJWD_FLOODS" (uploaded by OAM user "Bhuvan deep work", provider '
                       'listed as "Bhuvan"), via OpenAerialMap. © Open Imagery Network contributors. '
                       'Licensed CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). Resampled '
                       'to 0.06 m, 0.30 m and 0.57 m and cropped by the Solar City project.')

# Run metadata: label, pixel size, default threshold, folder of the default-threshold output.
RUNS = [
    # key, label, model, pixel, role, default thr, detections folder
    ("nrel_0p5725", "NREL, 0.57 m", "NREL Panel-Segmentation", "0.57 m", "primary", 0.35,
     "nrel_0p5725/merged_thr0.35"),
    ("nrel_0p30", "NREL, 0.30 m", "NREL Panel-Segmentation", "0.30 m", "secondary", 0.35,
     "nrel_0p30/merged_thr0.35"),
    ("roofpedia_0p30_raw", "Roofpedia raw, 0.30 m", "Roofpedia", "0.30 m", "primary", 0.5,
     "roofpedia_0p30/merged_thr0.5_raw"),
    ("roofpedia_0p30_post", "Roofpedia clean-up, 0.30 m", "Roofpedia, after clean-up", "0.30 m",
     "primary", 0.5, "roofpedia_0p30/merged_thr0.5_post"),
    ("roofpedia_0p5725_raw", "Roofpedia raw, 0.57 m", "Roofpedia", "0.57 m", "secondary", 0.5,
     "roofpedia_0p5725/merged_thr0.5_raw"),
    ("roofpedia_0p5725_post", "Roofpedia clean-up, 0.57 m", "Roofpedia, after clean-up", "0.57 m",
     "secondary", 0.5, "roofpedia_0p5725/merged_thr0.5_post"),
]

# Official figure: APCPDCL PM Surya Ghar report, quoted in reports/PHASE1_research.md 2.2 and
# reports/PHASE4_results.md. Not in any data file, so it is stated here with its source.
OFFICIAL = {
    "installations": 688,
    "section": "Ajit Singh Nagar section (SEC-AJITSINGHNAGAR)",
    "as_on": "27 Nov 2026",
    "source": "APCPDCL, PM Surya Ghar report, https://apcpdcl.in/PMSURYAGHAR/pmsgHome",
    "caveat": ("The section boundary is unpublished, the overlap with the imagery is only "
               "partial, and the official figure is cumulative to today, after the imagery "
               "date. These numbers cannot be compared directly."),
}

CATEGORY_LABELS = {
    "dark_surface": "Dark roof, shadow or wet surface",
    "sheet_roof": "Metal or sheet roof",
    "tarpaulin": "Tarpaulin",
    "vegetation_ground": "Vegetation or ground",
    "water_heater": "Solar water heater",
    "pv": "PV the census missed",
    "unsure": "Unsure",
}
CATEGORY_ORDER = ["water_heater", "dark_surface", "sheet_roof", "tarpaulin",
                  "vegetation_ground", "pv", "unsure"]
TAG_LABELS = {"typical": "Typical", "small": "Small (about 4 panels or fewer)",
              "edge_or_blur": "At the image edge or blurred", "sheet_roof": "On a sheet roof"}
TAG_ORDER = ["typical", "small", "edge_or_blur", "sheet_roof"]


def num(x):
    """CSV text -> float, or None for nan / empty."""
    if x is None or x == "" or x.lower() == "nan":
        return None
    v = float(x)
    return None if math.isnan(v) else v


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def sweep_rows(key):
    rows = []
    for r in read_csv(EVAL / f"{key}_sweep.csv"):
        rows.append({
            "threshold": float(r["threshold"]),
            "n_gt_pv": int(r["n_gt_pv"]), "tp_marks": int(r["tp_marks"]),
            "recall": num(r["recall"]), "precision": num(r["precision"]), "f1": num(r["f1"]),
            "n_obj": int(r["n_obj"]), "tp_obj": int(r["tp_obj"]),
            "fp_water_heater": int(r["fp_water_heater"]),
            "fp_other_checked": int(r["fp_other_checked"]),
            "unverified": int(r["unverified"]), "excluded_unsure": int(r["excluded_unsure"]),
            "census_miss": int(r["census_miss"]),
            "fp_by_category": json.loads(r["fp_by_category"]) if r.get("fp_by_category") else {},
        })
    return rows


def cell_index(grid):
    """(floor(e/40), floor(n/40)) -> cell_id, from the cell cores."""
    idx = {}
    for cid, g in grid.items():
        idx[(round(float(g["core_minx"]) / CELL), round(float(g["core_miny"]) / CELL))] = cid
    return idx


def cell_of(idx, e, n):
    return idx.get((math.floor(e / CELL), math.floor(n / CELL)))


def per_cell_run(key, thr, grid, cen, idx, expect, inst_cell):
    """Recompute the default-threshold score for one run, keeping each installation's and
    each detection's cell. inst_cell: installation id -> cell of its first click."""
    prob, post, ref = vf.RUNS[key]
    ras = ev.load_raster(prob)
    postf = ev.get_post(post)
    dom = ev.domain_mask(ras, grid, cen.done_cells)
    marks_in = [m for m in cen.marks if ev.mark_in_domain(ras, grid, cen.done_cells, m)]
    verify = ev.load_verify([ROOT / f"data/labels/verify_{key}.csv"])
    ref_lab, _ = ev.objects(ras, ref, dom, postf)
    lab, keep = ev.objects(ras, thr, dom, postf)
    ver = ev.inherit_verify(lab, keep, ref_lab, verify)
    s = ev.score(ras, lab, keep, marks_in, ev.DEFAULT_BUFFER_M, ver)
    for k in ("n_obj", "tp_marks", "tp_obj", "fp_water_heater", "fp_other_checked",
              "excluded_unsure", "census_miss", "unverified"):
        if s[k] != expect[k]:
            raise SystemExit(f"{key}: recomputed {k}={s[k]} but sweep CSV says {expect[k]}")

    hits = ev.match_marks(ras, lab, keep, marks_in, ev.DEFAULT_BUFFER_M)
    hit_oids = {m["oid"] for m, h in zip(marks_in, hits) if h > 0}
    # an installation is found if any of its clicks is hit; it sits in its first click's cell
    pv_oids = {m["oid"] for m in marks_in if m["object"] == "pv"}
    found, missed, fa = Counter(), Counter(), Counter()
    for o in pv_oids:
        (found if o in hit_oids else missed)[inst_cell[o]] += 1

    # classify objects exactly as evaluate.score does, then place each in a cell by the
    # centre of its pixels inside the scoring domain
    kinds = {oid: set() for oid in keep}
    for m, h in zip(marks_in, hits):
        if h > 0:
            kinds[h].add(m["object"])
    in_dom = np.where(dom, lab, 0)
    centres = ndimage.center_of_mass(np.ones_like(lab, dtype=np.uint8), in_dom, keep) if keep else []
    n_fa = 0
    for oid, (r, c) in zip(keep, centres):
        k = kinds[oid]
        if "pv" in k:
            continue
        if "water_heater" in k:
            is_fa = True
        elif "unsure" in k:
            is_fa = False
        else:
            cat = ver.get(oid)
            is_fa = cat is not None and cat not in ("pv", "unsure")
        if not is_fa:
            continue
        e = ras.x0 + (c + 0.5) * ras.px
        n = ras.y0 - (r + 0.5) * ras.px
        cid = cell_of(idx, e, n)
        if cid is None:
            raise SystemExit(f"{key}: object {oid} centre falls outside the grid")
        fa[cid] += 1
        n_fa += 1
    assert n_fa == expect["fp_water_heater"] + expect["fp_other_checked"]
    assert sum(found.values()) == expect["tp_marks"]
    assert sum(found.values()) + sum(missed.values()) == expect["n_gt_pv"]
    return found, missed, fa, hit_oids


PV_FIRST_TILE = {}   # installation id -> arrays tile_id of its first click
PV_FIRST_CELL = {}   # installation id -> cell of that click


def installation_tags():
    """Installation id -> its clicks' tags, clicks in tile_id order (as src/arrays.py).
    Also fills PV_FIRST_TILE and PV_FIRST_CELL (first click = lowest tile_id)."""
    items = sorted(read_csv(ROOT / "data/arrays/items.csv"), key=lambda a: a["tile_id"])
    tags = {}
    for r in read_csv(sorted(glob.glob(str(ROOT / "data/labels/arrays_*.csv")))[-1]):
        old = tags.get(r["tile_id"])
        if old is None or r["timestamp"] >= old["timestamp"]:
            tags[r["tile_id"]] = r
    marks = [{"object": "pv", "easting": float(i["easting"]), "northing": float(i["northing"]),
              "cell_id": i["cell_id"], "tile_id": i["tile_id"]} for i in items]
    ev.attach_objects(marks)
    out = {}
    for m in marks:
        if "oid" not in m:
            raise SystemExit(f"array click {m['tile_id']} has no installation id")
        out.setdefault(m["oid"], []).append(tags[m["tile_id"]]["label"])
        PV_FIRST_TILE.setdefault(m["oid"], m["tile_id"])
        PV_FIRST_CELL.setdefault(m["oid"], m["cell_id"])
    return out


def save_jpeg(im, name):
    from PIL import Image
    im = im.convert("RGB")
    if max(im.size) > IMG_PX:
        im.thumbnail((IMG_PX, IMG_PX), Image.LANCZOS)
    im.save(IMG / name, "JPEG", quality=JPEG_Q, optimize=True, progressive=True)
    return f"img/{name}"


def build_gallery(item_labels, items, item_counts, run_labels, hit_oids, cen, first, by_tag_csv):
    """Copy a fixed selection of existing crops to site/img as JPEG, and render a few
    water-heater crops. Captions carry no coordinates."""
    from PIL import Image, ImageDraw
    IMG.mkdir(parents=True, exist_ok=True)
    for old in IMG.glob("*.jpg"):
        old.unlink()
    groups = []

    # 1. checked detections that matched no census array: false positives, then census misses
    by_cat = {}
    for it in sorted(items, key=lambda i: i["tile_id"]):
        by_cat.setdefault(item_labels[it["tile_id"]], []).append(it)
    for cat in ["water_heater", "dark_surface", "sheet_roof", "tarpaulin", "vegetation_ground", "pv"]:
        lim = FP_LIMITS[cat]
        sel = by_cat.get(cat, [])[:lim] if lim else by_cat.get(cat, [])
        out = []
        for it in sel:
            runs = [r for r in run_labels if r in {m.split(":")[0] for m in it["members"].split(";") if m}]
            src = save_jpeg(Image.open(ROOT / "data/verify/crops" / f"{it['tile_id']}.png"),
                            f"fp_{it['tile_id']}.jpg")
            out.append({"src": src, "caption": "Flagged by " + ", ".join(run_labels[r] for r in runs) + ".",
                        "alt": "Rooftop crop with a circle on a detection checked as: "
                               + CATEGORY_LABELS[cat].lower()})
        groups.append({"section": "fp" if cat != "pv" else "census_miss", "key": cat,
                       "title": CATEGORY_LABELS[cat], "total": item_counts.get(cat, 0),
                       "shown": len(out), "items": out})

    # 2. census water heaters that no run detected at its default threshold
    import rasterio
    import census_grid as cg
    # one per water heater object (its first click), in census_objects.csv order
    whs = [o for o in first if first[o]["object"] == "water_heater"]
    hit_any = set().union(*hit_oids.values())
    ignored = [first[o] for o in whs if o not in hit_any]
    out = []
    with rasterio.open(cg.MAIN_TIF) as src:
        for k, m in enumerate(ignored[:WH_LIMIT], 1):
            rgb, _ = cg.render(src, m["easting"] - 24.0, m["northing"] + 24.0)
            off = (cg.IMG_PX - IMG_PX) // 2
            im = Image.fromarray(rgb[off:off + IMG_PX, off:off + IMG_PX])
            d = ImageDraw.Draw(im)
            r, c = WH_CIRCLE_M / cg.PX_M, IMG_PX / 2
            d.ellipse([c - r, c - r, c + r, c + r], outline=(234, 179, 8), width=2)
            out.append({"src": save_jpeg(im, f"wh_{k:02d}.jpg"),
                        "caption": "Not detected by any run at its default threshold.",
                        "alt": "Rooftop crop with a circle on a solar water heater from the census"})
    groups.append({"section": "wh", "key": "water_heater_ignored",
                   "title": "Solar water heaters the models ignored", "total": len(whs),
                   "ignored": len(ignored), "shown": len(out), "items": out})

    # 3. census installations, found or missed by the gallery run at its default threshold;
    # one crop per installation (its first click), tag as in src/arrays.py
    arr = []
    for o, t_list in installation_tags().items():
        t = max(t_list, key=lambda x: (t_list.count(x), -t_list.index(x)))
        arr.append({"oid": o, "tile_id": PV_FIRST_TILE[o], "tag": t, "found": o in hit_oids[GALLERY_RUN]})
    arr.sort(key=lambda a: a["tile_id"])
    found_n = sum(a["found"] for a in arr)
    for tag in TAG_ORDER:   # must agree with reports/eval/recall_by_tag.csv
        got = (sum(a["tag"] == tag for a in arr), sum(a["tag"] == tag and a["found"] for a in arr))
        if got != by_tag_csv[tag]:
            raise SystemExit(f"gallery tag {tag}: {got} but recall_by_tag.csv says {by_tag_csv[tag]}")
    for tag, want_found, lim in ARRAY_LIMITS:
        pool = [a for a in arr if a["tag"] == tag and (want_found is None or a["found"] == want_found)]
        out = []
        for a in pool[:lim]:
            state = "found" if a["found"] else "missed"
            out.append({"src": save_jpeg(Image.open(ROOT / "data/arrays/crops" / f"{a['tile_id']}.png"),
                                         f"arr_{a['tile_id']}.jpg"),
                        "caption": f"{run_labels[GALLERY_RUN]}: {state}.",
                        "alt": f"Rooftop crop with a circle on a census PV installation ({TAG_LABELS[tag].lower()}), "
                               f"{state} by the model"})
        suffix = {None: "", False: ", missed", True: ", found"}[want_found]
        groups.append({"section": "arrays", "key": f"{tag}_{want_found}",
                       "title": TAG_LABELS[tag] + suffix, "total": len(pool),
                       "shown": len(out), "items": out})
    total_bytes = sum(p.stat().st_size for p in IMG.glob("*.jpg"))
    print(f"gallery: {sum(g['shown'] for g in groups)} images, {total_bytes / 1e6:.2f} MB; "
          f"{GALLERY_RUN} found {found_n} of {len(arr)} installations; "
          f"{len(ignored)} of {len(whs)} water heaters hit by no run")
    return {"run": GALLERY_RUN, "run_label": run_labels[GALLERY_RUN], "credit": IMAGERY_CREDIT,
            "installations_found": found_n, "installations_total": len(arr),
            "groups": groups, "bytes": total_bytes}


def detections_per_cell(folder, idx):
    """Count default-threshold detections per cell from the published polygons (centroid)."""
    import geopandas as gpd
    path = ROOT / "data/model_outputs" / folder / "detections_wgs84.geojson"
    g = gpd.read_file(path)
    out, outside = Counter(), 0
    if len(g):
        pts = g.to_crs(32644).geometry.centroid
        for p in pts:
            cid = cell_of(idx, p.x, p.y)
            if cid is None:
                outside += 1
            else:
                out[cid] += 1
    return out, len(g), outside


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    grid = ev.load_grid()
    idx = cell_index(grid)
    census_paths = sorted(glob.glob(str(ROOT / "data/labels/census_*.csv")))
    cen = ev.load_census(census_paths)
    if not ev.attach_objects(cen.marks):
        raise SystemExit("data/labels/census_objects.csv is missing")
    no_id = [m for m in cen.marks if "oid" not in m]
    if no_id:
        raise SystemExit(f"{len(no_id)} census clicks have no installation id")
    clicks = Counter(m["object"] for m in cen.marks)
    objs = Counter({m["oid"]: m["object"] for m in cen.marks}.values())
    # first click of every object in census_objects.csv row order (used for water heaters)
    order = {}
    for r in read_csv(ROOT / "data/labels/census_objects.csv"):
        order.setdefault(r["object_id"], len(order))
    first = {}
    for m in sorted(cen.marks, key=lambda m: order[m["oid"]]):
        first.setdefault(m["oid"], m)
    installation_tags()   # fills PV_FIRST_TILE / PV_FIRST_CELL

    # ---------------- runs, sweeps, held-out, tags
    sweeps, runs = {}, []
    tags = read_csv(EVAL / "recall_by_tag.csv")
    held = read_csv(EVAL / "heldout.csv")
    meta = json.loads((EVAL / "nrel_0p30_sweep.json").read_text())
    for key, label, model, px, role, thr, folder in RUNS:
        rows = sweep_rows(key)
        sweeps[key] = [{"threshold": r["threshold"], "precision": r["precision"],
                        "recall": r["recall"], "f1": r["f1"], "detections": r["n_obj"]} for r in rows]
        d = next(r for r in rows if abs(r["threshold"] - thr) < 1e-9)
        best = max((r for r in rows if r["f1"] is not None), key=lambda r: r["f1"])
        t = {r["tag"]: {"arrays": int(r["arrays"]), "found": int(r["found"]), "recall": float(r["recall"])}
             for r in tags if r["run"] == key}
        blur_found = t["edge_or_blur"]["found"]
        blur_n = t["edge_or_blur"]["arrays"]
        h = [{"tune_half": int(r["tune_half"]), "test_half": int(r["test_half"]),
              "threshold": float(r["threshold"]), "test_precision": num(r["test_precision"]),
              "test_recall": num(r["test_recall"]), "test_f1": num(r["test_f1"]),
              "test_arrays": int(r["test_arrays"]), "test_found": int(r["test_found"]),
              "test_detections": int(r["test_detections"])} for r in held if r["run"] == key]
        runs.append({
            "key": key, "label": label, "model": model, "pixel": px, "role": role,
            "threshold": thr,
            "default": {k: d[k] for k in ("precision", "recall", "f1", "n_obj", "tp_marks", "n_gt_pv",
                                          "tp_obj", "census_miss", "excluded_unsure",
                                          "fp_water_heater", "fp_other_checked", "unverified")},
            "fp_by_category": d["fp_by_category"],
            "found_excl_blur": d["tp_marks"] - blur_found,
            "arrays_excl_blur": d["n_gt_pv"] - blur_n,
            "best_sweep": {"threshold": best["threshold"], "f1": best["f1"],
                           "precision": best["precision"], "recall": best["recall"]},
            "max_recall": max(r["recall"] for r in rows),
            "max_wh_any_threshold": max(r["fp_by_category"].get("water_heater", 0) for r in rows),
            "by_tag": t,
            "heldout": h,
        })

    # ---------------- per-cell counts for the map
    cells = {cid: {"pv": 0} for cid in grid}
    for o, cid in PV_FIRST_CELL.items():
        cells[cid]["pv"] += 1
    assert sum(c["pv"] for c in cells.values()) == objs["pv"]
    det_checks, hit_oids = {}, {}
    for (key, label, model, px, role, thr, folder), run in zip(RUNS, runs):
        exp = next(r for r in sweep_rows(key) if abs(r["threshold"] - thr) < 1e-9)
        found, missed, fa, hit_oids[key] = per_cell_run(key, thr, grid, cen, idx, exp, PV_FIRST_CELL)
        dets, n_geo, outside = detections_per_cell(folder, idx)
        det_checks[key] = {"geojson_features": n_geo, "outside_grid": outside, "scored_n_obj": exp["n_obj"]}
        for cid in cells:
            cells[cid][key] = [found[cid], missed[cid], fa[cid], dets[cid]]
        print(f"{key}: found {sum(found.values())}, missed {sum(missed.values())}, "
              f"false alarms {sum(fa.values())}, detections in geojson {n_geo} "
              f"(scored {exp['n_obj']}, outside grid {outside})")

    gj = json.loads((ROOT / "data/census/grid.geojson").read_text())
    feats = []
    for f in gj["features"]:
        cid = f["properties"]["cell_id"]
        c = cells[cid]
        props = {"id": cid, "pv": c["pv"]}
        for key, *_ in RUNS:
            props[key] = c[key]
        feats.append({"type": "Feature", "properties": props, "geometry": f["geometry"]})
    (OUT / "cells.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": feats},
                                                  separators=(",", ":")))

    # ---------------- checked detections (item level, all runs merged)
    labels = {r["tile_id"]: r["label"] for r in read_csv(sorted(glob.glob(
        str(ROOT / "data/labels/verify_items_*.csv")))[-1])}
    items = read_csv(ROOT / "data/verify/items.csv")
    missing = [i["tile_id"] for i in items if i["tile_id"] not in labels]
    if missing:
        raise SystemExit(f"{len(missing)} check items have no label")
    item_counts = Counter(labels[i["tile_id"]] for i in items)

    gallery = None
    if SHOW_GALLERY:
        by_tag_csv = {r["tag"]: (int(r["arrays"]), int(r["found"])) for r in tags if r["run"] == GALLERY_RUN}
        gallery = build_gallery(labels, items, item_counts, {r[0]: r[1] for r in RUNS}, hit_oids, cen,
                                first, by_tag_csv)
        (OUT / "gallery.json").write_text(json.dumps(gallery, indent=1))

    # ---------------- headline
    tag_arrays = {r["tag"]: int(r["arrays"]) for r in tags if r["run"] == RUNS[0][0]}
    best_run = max(runs, key=lambda r: r["default"]["f1"] or -1)
    nonzero = [r["test_f1"] for run in runs for r in run["heldout"] if r["test_f1"]]
    summary = {
        "census": {
            "pv": objs["pv"], "water_heater": objs["water_heater"], "unsure": objs["unsure"],
            "pv_clicks": clicks["pv"], "water_heater_clicks": clicks["water_heater"],
            "unsure_clicks": clicks["unsure"],
            "cells": len(grid), "cells_done": len(cen.done_cells),
            "area_km2": round(meta["domain_km2"], 2),
            "blur": tag_arrays["edge_or_blur"], "pv_excl_blur": objs["pv"] - tag_arrays["edge_or_blur"],
            "census_missed_min": item_counts["pv"],
            "tags": [{"tag": k, "label": TAG_LABELS[k], "arrays": tag_arrays[k]} for k in TAG_ORDER],
        },
        "best_run": best_run["key"],
        "heldout_f1_min": min(nonzero), "heldout_f1_max": max(nonzero),

        "max_wh_any_run_any_threshold": max(r["max_wh_any_threshold"] for r in runs),
        "max_census_wh_hit_any_threshold": max(
            max(int(r["fp_water_heater"]) for r in read_csv(EVAL / f"{k[0]}_sweep.csv")) for k in RUNS),
        "census_wh_hit_default": sum(r["default"]["fp_water_heater"] for r in runs),
        "checked": {
            "total": len(items),
            "categories": [{"key": k, "label": CATEGORY_LABELS[k], "count": item_counts.get(k, 0)}
                           for k in CATEGORY_ORDER],
        },
        "official": OFFICIAL,
        "imagery_attribution": IMAGERY_ATTRIBUTION,
        "built": date.today().strftime("%d %b %Y").lstrip("0"),
        "show_gallery": SHOW_GALLERY,
        "buffer_m": meta["buffer_m"],
        "detections_check": det_checks,
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1))
    (OUT / "runs.json").write_text(json.dumps({"runs": runs, "tag_order": TAG_ORDER,
                                               "tag_labels": TAG_LABELS,
                                               "category_labels": CATEGORY_LABELS}, indent=1))
    (OUT / "sweeps.json").write_text(json.dumps(sweeps, indent=1))
    print("wrote", ", ".join(p.name for p in sorted(OUT.glob("*.json*"))))


if __name__ == "__main__":
    main()
