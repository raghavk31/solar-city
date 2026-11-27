"""Phase 4 evaluation: score model detections against the human census.

Plain-language summary
----------------------
A model gives a probability for every pixel. Pick a threshold, keep the pixels above it,
and join touching pixels into objects ("detections"). The human census is a set of clicks,
one per real PV array (and separate clicks for water heaters and unsure things).

- Recall: of the PV arrays the human clicked, how many fall on (or within a small buffer
  of) some detection?
- Precision: of the detections, how many sit on a PV click? Detections that sit on no click
  at all are checked afterwards by the human (verify step), because the census can miss
  things. Until checked, they count as false positives, and the report says how many are
  unchecked.

Only cells the labeller marked "done" count, so unvisited ground is never scored.

Everything is in the mosaic's own UTM 44N frame (EPSG:32644): census clicks, model rasters.

Commands
--------
  # threshold sweep for one model run
  python src/evaluate.py sweep --prob data/model_outputs/nrel_0p5725/merged_thr0.35/prob.tif \
      --census data/labels/census_raghav_*.csv --out reports/eval/nrel_0p5725_sweep.csv

  # detections that need a human check (unmatched objects at a low reference threshold)
  python src/evaluate.py candidates --prob ... --census ... --thr 0.1 \
      --out data/verify/nrel_0p5725/candidates.csv

  # per-roof scores on the random rooftop sample
  python src/evaluate.py roofs --prob ... --thr 0.35 --labels data/labels/labels_raghav_2026-11-27.csv

Add --post roofpedia to apply Roofpedia's own clean-up step after thresholding.
Add --verify data/labels/verify_*.csv --ref-thr 0.1 to use the human checks.
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
PV_LIKE = {"pv"}                      # census objects that count as real PV
DEFAULT_BUFFER_M = 1.5                # a click within this distance of a detection counts as hit
DEFAULT_THRESHOLDS = [round(x, 2) for x in np.arange(0.05, 0.96, 0.05)]


# ---------------------------------------------------------------- data classes
@dataclass
class Raster:
    prob: np.ndarray          # float32, H x W
    valid: np.ndarray         # bool, H x W (False where the model had no input)
    x0: float                 # easting of the top-left corner
    y0: float                 # northing of the top-left corner
    px: float                 # pixel size, metres

    def to_px(self, e, n):
        """UTM -> (row, col) as floats."""
        return (self.y0 - np.asarray(n)) / self.px, (np.asarray(e) - self.x0) / self.px


@dataclass
class Census:
    marks: list               # dicts: object, easting, northing, cell_id
    done_cells: set           # cell_ids marked finished


# ---------------------------------------------------------------- loading
def load_raster(path) -> Raster:
    import rasterio
    with rasterio.open(path) as r:
        if r.crs is None or r.crs.to_epsg() != 32644:
            raise ValueError(f"{path}: expected EPSG:32644, got {r.crs}")
        t = r.transform
        if abs(t.b) > 1e-9 or abs(t.d) > 1e-9 or abs(abs(t.a) - abs(t.e)) > 1e-9:
            raise ValueError(f"{path}: rotated or non-square pixels are not supported")
        a = r.read(1).astype(np.float32)
        nd = r.nodata
    valid = np.isfinite(a) & (a >= 0) if nd is None else (a != nd) & np.isfinite(a)
    a[~valid] = 0.0
    return Raster(a, valid, t.c, t.f, t.a)


def load_census(paths) -> Census:
    """Read one or more census CSV exports (record=mark / record=cell). Later files win for
    cell status; marks are de-duplicated on (cell, object, position)."""
    marks, cells, seen = [], {}, set()
    for p in paths:
        with open(p, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                if r.get("record") == "mark":
                    key = (r["cell_id"], r["object"], r["easting"], r["northing"])
                    if key in seen:
                        continue
                    seen.add(key)
                    marks.append({"cell_id": r["cell_id"], "object": r["object"],
                                  "easting": float(r["easting"]), "northing": float(r["northing"])})
                elif r.get("record") == "cell":
                    old = cells.get(r["cell_id"])
                    if old is None or r.get("timestamp", "") >= old[1]:
                        cells[r["cell_id"]] = (r.get("status") == "done", r.get("timestamp", ""))
    done = {c for c, (d, _) in cells.items() if d}
    return Census(marks, done)


def load_grid(path=ROOT / "data/census/grid.csv"):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return {r["cell_id"]: r for r in csv.DictReader(f)}


def mark_key(m):
    return f'{m["cell_id"]}|{m["object"]}|{m["easting"]:.2f}|{m["northing"]:.2f}'


def attach_objects(marks, path=ROOT / "data/labels/census_objects.csv"):
    """Give each census click its installation id from census_objects.csv, if that exists."""
    path = Path(path)
    if not path.exists():
        return False
    with open(path, encoding="utf-8-sig", newline="") as f:
        ids = {mark_key({**r, "easting": float(r["easting"]), "northing": float(r["northing"])}): r["object_id"]
               for r in csv.DictReader(f)}
    for m in marks:
        oid = ids.get(mark_key(m))
        if oid:
            m["oid"] = oid
    return True


def load_verify(paths):
    """Human checks of candidate detections: ref_id -> category (pv, water_heater, unsure, ...)."""
    out = {}
    for p in paths:
        with open(p, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                out[int(r["ref_id"])] = r["category"]
    return out


# ---------------------------------------------------------------- core steps
def domain_mask(ras: Raster, grid: dict, done_cells: set) -> np.ndarray:
    """Pixels whose centre lies in the core of a finished census cell, and where the model had input."""
    m = np.zeros(ras.prob.shape, bool)
    H, W = m.shape
    for cid in done_cells:
        g = grid.get(cid)
        if g is None:
            continue
        r0, c0 = ras.to_px(float(g["core_minx"]), float(g["core_maxy"]))
        r1, c1 = ras.to_px(float(g["core_maxx"]), float(g["core_miny"]))
        # pixel centre (i + 0.5) inside [r0, r1): i from ceil(r0 - 0.5) to ceil(r1 - 0.5) - 1
        i0, i1 = max(0, int(np.ceil(r0 - 0.5))), min(H, int(np.ceil(r1 - 0.5)))
        j0, j1 = max(0, int(np.ceil(c0 - 0.5))), min(W, int(np.ceil(c1 - 0.5)))
        if i1 > i0 and j1 > j0:
            m[i0:i1, j0:j1] = True
    return m & ras.valid


def mark_in_domain(ras: Raster, grid: dict, done_cells: set, m) -> bool:
    """A mark counts if its cell is done and it lies inside that cell's core."""
    if m["cell_id"] not in done_cells:
        return False
    g = grid.get(m["cell_id"])
    if g is None:
        return False
    return (float(g["core_minx"]) <= m["easting"] < float(g["core_maxx"])
            and float(g["core_miny"]) <= m["northing"] < float(g["core_maxy"]))


def objects(ras: Raster, thr: float, domain: np.ndarray, post=None, min_px: int = 1):
    """Threshold, optional clean-up, then 8-connected objects. Objects are cut to the domain
    only after labelling, so an array on a cell edge stays one object."""
    mask = (ras.prob >= thr) & ras.valid
    if post is not None:
        mask = post(mask) & ras.valid
    lab, n = ndimage.label(mask, structure=np.ones((3, 3), int))
    if n == 0:
        return lab, []
    # keep objects that touch the domain at all
    touched = np.unique(lab[domain & (lab > 0)])
    sizes = ndimage.sum_labels(np.ones_like(lab), lab, index=np.arange(1, n + 1))
    keep = [int(i) for i in touched if sizes[i - 1] >= min_px]
    return lab, keep


def match_marks(ras: Raster, lab: np.ndarray, keep: list, marks: list, buffer_m: float):
    """For each mark, the object id it hits (0 = none). A mark hits an object if it lies on
    one, or if the nearest object pixel is within buffer_m."""
    keepset = set(keep)
    obj = np.where(np.isin(lab, keep), lab, 0)
    if not marks:
        return []
    dist, (ii, jj) = ndimage.distance_transform_edt(obj == 0, return_indices=True)
    rows, cols = ras.to_px([m["easting"] for m in marks], [m["northing"] for m in marks])
    out = []
    H, W = lab.shape
    for r, c in zip(rows, cols):
        i, j = int(np.floor(r)), int(np.floor(c))
        if not (0 <= i < H and 0 <= j < W):
            out.append(0)
            continue
        # nearest object pixel (by pixel centre), then the exact distance from the click
        # to that pixel's square, so a buffer smaller than one pixel still works
        oi, oj = ii[i, j], jj[i, j]
        dr = max(oi - r, 0.0, r - (oi + 1))
        dc = max(oj - c, 0.0, c - (oj + 1))
        if np.hypot(dr, dc) * ras.px <= buffer_m:
            oid = int(obj[oi, oj])
            out.append(oid if oid in keepset else 0)
        else:
            out.append(0)
    return out


def inherit_verify(lab, keep, ref_lab, verify):
    """Map each object to the human check of the reference-threshold object it lies in
    (the reference object holding most of its pixels). Higher thresholds give sub-objects
    of lower-threshold objects, so the check carries over."""
    out = {}
    if not verify:
        return out
    for oid in keep:
        refs = ref_lab[lab == oid]
        refs = refs[refs > 0]
        if refs.size:
            rid = int(np.bincount(refs).argmax())
            if rid in verify:
                out[oid] = verify[rid]
    return out


def score(ras, lab, keep, marks_in, buffer_m, verified=None):
    """All counts for one threshold."""
    verified = verified or {}
    hits = match_marks(ras, lab, keep, marks_in, buffer_m)
    # Recall is per installation: clicks sharing an "oid" (from census_objects.csv) are one
    # installation, found if any of its clicks is hit. Without oids, each click is its own.
    pv_idx = [k for k, m in enumerate(marks_in) if m["object"] in PV_LIKE]
    oids = {}
    for k in pv_idx:
        o = marks_in[k].get("oid", f"click_{k}")
        oids[o] = oids.get(o, False) or hits[k] > 0
    n_gt = len(oids)
    tp_marks = sum(oids.values())

    obj_kinds = {oid: set() for oid in keep}
    for m, h in zip(marks_in, hits):
        if h > 0:
            obj_kinds[h].add(m["object"])
    tp = fp_wh = excl_unsure = fp_other = census_miss = unverified = 0
    fp_by_cat = {}
    for oid, kinds in obj_kinds.items():
        if "pv" in kinds:
            tp += 1
        elif "water_heater" in kinds:
            fp_wh += 1
            fp_by_cat["water_heater"] = fp_by_cat.get("water_heater", 0) + 1
        elif "unsure" in kinds:
            excl_unsure += 1
        else:
            cat = verified.get(oid)
            if cat is None:
                unverified += 1
            elif cat == "pv":
                tp += 1
                census_miss += 1
            elif cat == "unsure":
                excl_unsure += 1
            else:
                fp_other += 1
                fp_by_cat[cat] = fp_by_cat.get(cat, 0) + 1
    n_obj = len(keep)
    scored = n_obj - excl_unsure
    precision = tp / scored if scored else float("nan")             # unverified counted as FP
    checked = scored - unverified
    precision_checked = tp / checked if checked else float("nan")   # unverified left out
    recall = tp_marks / n_gt if n_gt else float("nan")
    # precision is undefined with no detections (left as nan); F1 is then 0, since nothing was found
    if precision == precision and recall == recall:
        f1 = 2 * precision * recall / (precision + recall) if precision + recall > 0 else 0.0
    elif scored == 0 and recall == recall:
        f1 = 0.0
    else:
        f1 = float("nan")
    return {"n_gt_pv": n_gt, "tp_marks": tp_marks, "recall": recall,
            "n_obj": n_obj, "tp_obj": tp, "fp_water_heater": fp_wh, "fp_other_checked": fp_other,
            "unverified": unverified, "excluded_unsure": excl_unsure, "census_miss": census_miss,
            "precision": precision, "precision_checked_only": precision_checked, "f1": f1,
            "fp_by_category": json.dumps(fp_by_cat, sort_keys=True)}


def get_post(name):
    if not name:
        return None
    if name == "roofpedia":
        sys.path.insert(0, str(ROOT / "src/models"))
        from study_tiles import roofpedia_post
        return roofpedia_post
    raise ValueError(name)


def setup(args):
    ras = load_raster(args.prob)
    paths = sorted({p for pat in args.census for p in glob.glob(pat)})
    if not paths:
        raise SystemExit("no census CSV found: " + " ".join(args.census))
    cen = load_census(paths)
    attach_objects(cen.marks)
    grid = load_grid(args.grid)
    dom = domain_mask(ras, grid, cen.done_cells)
    marks_in = [m for m in cen.marks if mark_in_domain(ras, grid, cen.done_cells, m)]
    return ras, cen, grid, dom, marks_in, paths


# ---------------------------------------------------------------- commands
def cmd_sweep(args):
    ras, cen, grid, dom, marks_in, paths = setup(args)
    post = get_post(args.post)
    verify = load_verify(args.verify) if args.verify else {}
    ref_lab = None
    if verify:
        ref_lab, _ = objects(ras, args.ref_thr, dom, post)
    rows = []
    for t in args.thresholds:
        lab, keep = objects(ras, t, dom, post, args.min_px)
        ver = inherit_verify(lab, keep, ref_lab, verify) if verify else {}
        s = score(ras, lab, keep, marks_in, args.buffer, ver)
        rows.append({"threshold": t, **s})
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    meta = {"prob": str(args.prob), "census": paths, "done_cells": len(cen.done_cells),
            "domain_km2": float(dom.sum() * ras.px ** 2 / 1e6), "marks_in_domain": len(marks_in),
            "buffer_m": args.buffer, "post": args.post, "min_px": args.min_px,
            "verify": args.verify or [], "ref_thr": args.ref_thr if verify else None}
    out.with_suffix(".json").write_text(json.dumps(meta, indent=1))
    print(f"wrote {out} ({len(rows)} thresholds)")


def cmd_candidates(args):
    """Objects at the reference threshold that match no census mark: these need a human check."""
    ras, cen, grid, dom, marks_in, _ = setup(args)
    post = get_post(args.post)
    lab, keep = objects(ras, args.thr, dom, post, args.min_px)
    hits = match_marks(ras, lab, keep, marks_in, args.buffer)
    hit = set(h for h in hits if h > 0)
    rows = []
    idx = ndimage.find_objects(lab)
    for oid in keep:
        if oid in hit:
            continue
        sl = idx[oid - 1]
        sub = lab[sl] == oid
        rr, cc = np.nonzero(sub)
        r, c = rr.mean() + sl[0].start + 0.5, cc.mean() + sl[1].start + 0.5
        rows.append({"ref_id": oid, "easting": round(ras.x0 + c * ras.px, 2),
                     "northing": round(ras.y0 - r * ras.px, 2),
                     "area_m2": round(sub.sum() * ras.px ** 2, 2),
                     "score_max": round(float(ras.prob[sl][sub].max()), 4)})
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["ref_id", "easting", "northing", "area_m2", "score_max"])
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {out}: {len(rows)} unmatched objects at threshold {args.thr} (of {len(keep)})")


def cmd_roofs(args):
    """Per-roof confusion on the random rooftop sample: a roof is 'detected' if any object
    pixel falls inside its aligned footprint."""
    import geopandas as gpd
    from rasterio import features
    from affine import Affine
    ras = load_raster(args.prob)
    post = get_post(args.post)
    mask = (ras.prob >= args.thr) & ras.valid
    if post is not None:
        mask = post(mask) & ras.valid
    with open(args.labels, encoding="utf-8-sig", newline="") as f:
        labels = {r["tile_id"]: r["label"] for r in csv.DictReader(f)}
    with open(ROOT / "data/labels/sample.csv", encoding="utf-8-sig", newline="") as f:
        sample = {r["tile_id"]: r["building_id"] for r in csv.DictReader(f)}
    b = gpd.read_file(ROOT / "data/site/buildings_aligned.geojson").to_crs(32644).set_index("id")
    tr = Affine(ras.px, 0, ras.x0, 0, -ras.px, ras.y0)
    pos, neg = {"pv", "both"}, {"no_pv", "water_heater"}
    cm = {"tp": 0, "fn": 0, "fp": 0, "tn": 0, "fp_water_heater": 0, "excluded": 0}
    for tid, lab in labels.items():
        bid = sample.get(tid)
        if bid is None or bid not in b.index or lab not in pos | neg:
            cm["excluded"] += 1
            continue
        fp = features.rasterize([(b.loc[bid, "geometry"], 1)], out_shape=mask.shape, transform=tr,
                                all_touched=True).astype(bool)
        det = bool((mask & fp).any())
        truth = lab in pos
        key = ("tp" if det else "fn") if truth else ("fp" if det else "tn")
        cm[key] += 1
        if key == "fp" and lab == "water_heater":
            cm["fp_water_heater"] += 1
    print(json.dumps(cm))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("sweep", "candidates", "roofs"):
        p = sub.add_parser(name)
        p.add_argument("--prob", required=True)
        p.add_argument("--post", choices=["roofpedia"], default=None)
        p.add_argument("--min-px", type=int, default=1)
        if name != "roofs":
            p.add_argument("--census", nargs="+", default=[str(ROOT / "data/labels/census_*.csv")])
            p.add_argument("--grid", default=str(ROOT / "data/census/grid.csv"))
            p.add_argument("--buffer", type=float, default=DEFAULT_BUFFER_M)
            p.add_argument("--out", required=True)
    s = sub.choices["sweep"]
    s.add_argument("--thresholds", type=float, nargs="+", default=DEFAULT_THRESHOLDS)
    s.add_argument("--verify", nargs="*", default=None)
    s.add_argument("--ref-thr", type=float, default=0.1)
    sub.choices["candidates"].add_argument("--thr", type=float, default=0.1)
    r = sub.choices["roofs"]
    r.add_argument("--thr", type=float, required=True)
    r.add_argument("--labels", required=True)
    a = ap.parse_args(argv)
    {"sweep": cmd_sweep, "candidates": cmd_candidates, "roofs": cmd_roofs}[a.cmd](a)


if __name__ == "__main__":
    main()
