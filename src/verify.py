"""Human check of model detections that match no census click (Phase 4 precision, Phase 5 taxonomy).

Run only after the census is finished.

  # 1. collect unmatched detections from every run, merge ones that are the same object
  #    across runs, and cut a crop for each
  .venv/Scripts/python.exe src/verify.py prep

  # 2. the owner checks them in tools/label/verify.html and exports
  #    data/labels/verify_items_<name>_<date>.csv

  # 3. expand the item checks back to each run, for evaluate.py --verify
  .venv/Scripts/python.exe src/verify.py apply data/labels/verify_items_*.csv

Each run lists its unmatched objects at that run's reference threshold (the lowest threshold
the sweep will use). Objects from different runs whose centres are within MERGE_M metres
become one item, so the owner judges each physical thing once.
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import evaluate as ev  # noqa: E402

OUT = ROOT / "data" / "verify"
MO = ROOT / "data" / "model_outputs"
MERGE_M = 3.0
CROP_M = 24.0
CROP_PX = 400          # 0.06 m per pixel, same as the census tiles

# name -> probability raster, post-processing, reference threshold for the check.
# Chosen 2026-11-27 so the check stays a few hundred items (3,052 at 0.1). Sweeps start here;
# below it, precision would include unchecked detections.
RUNS = {
    "nrel_0p5725":        (MO / "nrel_0p5725/merged_thr0.35/prob.tif", None, 0.2),
    "nrel_0p30":          (MO / "nrel_0p30/merged_thr0.35/prob.tif", None, 0.35),
    "roofpedia_0p30_raw": (MO / "roofpedia_0p30/merged_thr0.5_raw/prob.tif", None, 0.3),
    "roofpedia_0p30_post": (MO / "roofpedia_0p30/merged_thr0.5_post/prob.tif", "roofpedia", 0.3),
    "roofpedia_0p5725_raw": (MO / "roofpedia_0p5725/merged_thr0.5_raw/prob.tif", None, 0.3),
    "roofpedia_0p5725_post": (MO / "roofpedia_0p5725/merged_thr0.5_post/prob.tif", "roofpedia", 0.3),
}


def collect(census_glob):
    cands = []
    for name, (prob, post, ref) in RUNS.items():
        if not Path(prob).exists():
            print(f"skip {name}: {prob} missing")
            continue
        a = argparse.Namespace(prob=str(prob), post=post, min_px=1, census=[census_glob],
                               grid=str(ROOT / "data/census/grid.csv"), buffer=ev.DEFAULT_BUFFER_M,
                               thr=ref, out=str(OUT / "runs" / f"{name}_candidates.csv"))
        ev.cmd_candidates(a)
        with open(a.out, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                cands.append({"run": name, "ref_id": int(r["ref_id"]), "e": float(r["easting"]),
                              "n": float(r["northing"]), "area": float(r["area_m2"])})
    return cands


def merge(cands):
    """Greedy clustering: each candidate joins the first item whose centre is within MERGE_M."""
    items = []
    for c in sorted(cands, key=lambda c: -c["area"]):
        for it in items:
            if math.hypot(it["e"] - c["e"], it["n"] - c["n"]) <= MERGE_M:
                it["members"].append(c)
                it["area"] = max(it["area"], c["area"])
                break
        else:
            items.append({"e": c["e"], "n": c["n"], "area": c["area"], "members": [c]})
    items.sort(key=lambda it: (-it["n"], it["e"]))   # north to south, then west to east
    return items


def cmd_prep(args):
    import rasterio
    from PIL import Image, ImageDraw
    sys.path.insert(0, str(ROOT / "src"))
    import census_grid as cg
    cands = collect(args.census)
    items = merge(cands)
    (OUT / "crops").mkdir(parents=True, exist_ok=True)
    rows = []
    with rasterio.open(cg.MAIN_TIF) as src:
        for k, it in enumerate(items, 1):
            iid = f"v_{k:04d}"
            # render a 48 m census-style image centred on the item, keep the middle 24 m
            rgb, _ = cg.render(src, it["e"] - 24.0, it["n"] + 24.0)
            off = (cg.IMG_PX - CROP_PX) // 2
            im = Image.fromarray(rgb[off:off + CROP_PX, off:off + CROP_PX])
            d = ImageDraw.Draw(im)
            rad = max(2.0, math.sqrt(it["area"] / math.pi) + 1.5) / cg.PX_M
            cx = cy = CROP_PX / 2
            d.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], outline=(234, 179, 8), width=2)
            path = OUT / "crops" / f"{iid}.png"
            im.save(path)
            Image.fromarray(rgb[off:off + CROP_PX, off:off + CROP_PX]).save(OUT / "crops" / f"{iid}_raw.png")
            rows.append({"tile_id": iid, "easting": round(it["e"], 2), "northing": round(it["n"], 2),
                         "area_m2": round(it["area"], 2), "n_runs": len({m["run"] for m in it["members"]}),
                         "members": ";".join(f'{m["run"]}:{m["ref_id"]}' for m in it["members"]),
                         "crop_path": path.relative_to(ROOT).as_posix()})
    with open(OUT / "items.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["tile_id"])
        w.writeheader()
        w.writerows(rows)
    (OUT / "runs.json").write_text(json.dumps({k: [str(v[0]), v[1], v[2]] for k, v in RUNS.items()}, indent=1))
    print(f"{len(cands)} unmatched detections across runs -> {len(rows)} items; data/verify/items.csv")


def cmd_apply(args):
    with open(OUT / "items.csv", encoding="utf-8", newline="") as f:
        items = {r["tile_id"]: r for r in csv.DictReader(f)}
    labels = {}
    for p in sorted({p for pat in args.files for p in glob.glob(pat)}):
        with open(p, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                old = labels.get(r["tile_id"])
                if old is None or r["timestamp"] >= old["timestamp"]:
                    labels[r["tile_id"]] = r
    per_run = {}
    for iid, r in labels.items():
        it = items.get(iid)
        if it is None:
            continue
        for m in it["members"].split(";"):
            run, rid = m.rsplit(":", 1)
            per_run.setdefault(run, []).append({"ref_id": rid, "category": r["label"], "item_id": iid})
    for run, rows in per_run.items():
        out = ROOT / "data" / "labels" / f"verify_{run}.csv"
        with open(out, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["ref_id", "category", "item_id"])
            w.writeheader()
            w.writerows(rows)
        print(f"wrote {out} ({len(rows)})")
    print(f"{len(labels)} of {len(items)} items checked")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prep")
    p.add_argument("--census", default=str(ROOT / "data/labels/census_*.csv"))
    a = sub.add_parser("apply")
    a.add_argument("files", nargs="+")
    args = ap.parse_args(argv)
    {"prep": cmd_prep, "apply": cmd_apply}[args.cmd](args)


if __name__ == "__main__":
    main()
