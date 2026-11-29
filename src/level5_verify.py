"""Owner's check of the Level 5 models' new detections, then a re-score with those checks.

The trained models flag things that match no census click and no item checked in Phase 4.
Until someone looks at them they count as false positives, so trained-model precision is a
lower bound. This script makes them checkable in the existing tool and re-scores afterwards.

  # 1. collect the new detections of all three arms in both folds (test halves only), merge
  #    ones within MERGE_M of each other, cut a crop for each
  .venv/Scripts/python.exe src/level5_verify.py prep
       -> data/verify/level5_items.csv, data/verify/crops_level5/

  # 2. the owner checks them:
  #    python -m http.server, then http://localhost:8000/tools/label/verify.html?set=level5
  #    and exports data/labels/verify_items_level5_<name>_<date>.csv

  # 3. re-score the test halves with the new checks included
  .venv/Scripts/python.exe src/level5_verify.py rescore
       -> reports/level5/results_checked.csv

Detections are taken at the lower of the two thresholds chosen for each model and fold
(original and extended sweep, reports/level5/check_thresholds.csv). Objects at a higher
threshold lie inside objects at a lower one, so both choices are covered.
Only the owner writes labels; this script writes none.
"""
from __future__ import annotations

import argparse
import csv
import glob
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import evaluate as ev  # noqa: E402
import level5_data as L  # noqa: E402

OUT = ROOT / "data/verify"
ITEMS = OUT / "level5_items.csv"
CROPS = OUT / "crops_level5"
MERGE_M = 3.0
CROP_PX = 400                     # 24 m at 0.06 m, as src/verify.py
FOLDS = {"A": 0, "B": 1}
ARMS = ["PV01 only", "Vijayawada only", "PV01 then Vijayawada"]


def thresholds():
    """(fold, arm) -> {'old range': t, 'extended range': t} from check_thresholds.csv."""
    out = {}
    with open(ROOT / "reports/level5/check_thresholds.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["fold"] in FOLDS:
                out.setdefault((r["fold"], r["arm"]), {})[r["range"]] = float(r["threshold"])
    return out


def setup(include_level5=False):
    import level5_checks as C
    import level5_train as T
    site = L.load_site()
    lab = L.load_labels(site, include_level5)
    roles = {f: L.make_split(site, lab, h) for f, h in FOLDS.items()}
    rpx = {f: L.role_raster(site, roles[f]) for f in FOLDS}
    test = {f: {c for c, x in roles[f].items() if x == "test"} for f in FOLDS}
    rasters = {}
    for f in FOLDS:
        for arm in ARMS:
            m = C.load_model(f, arm)
            rasters[f, arm], _ = T.prob_raster(m, site, rpx[f] == L.ROLE_CODE["test"])
            del m
    return site, lab, test, rasters


def cmd_prep(args):
    import rasterio
    from PIL import Image, ImageDraw
    import census_grid as cg
    import level5_train as T
    site, lab, test, rasters = setup()
    thr = thresholds()
    cands = []
    for (f, arm), ras in rasters.items():
        t = min(thr[f, arm].values())
        dom = ev.domain_mask(ras, site.grid, test[f])
        labm, keep = ev.objects(ras, t, dom)
        mk = T.region_marks(ras, site, test[f], lab.score_marks)
        hits = set(h for h in ev.match_marks(ras, labm, keep, mk, ev.DEFAULT_BUFFER_M) if h)
        ref = T.checked_reference(ras, lab.checks)
        ver = ev.inherit_verify(labm, keep, ref[0], ref[1])
        for oid in keep:
            if oid in hits or oid in ver:
                continue
            rr, cc = np.nonzero(labm == oid)
            cands.append({"e": ras.x0 + (cc.mean() + 0.5) * ras.px, "n": ras.y0 - (rr.mean() + 0.5) * ras.px,
                          "area": len(rr) * ras.px ** 2, "p": float(ras.prob[rr, cc].max()),
                          "src": f"{f}:{arm}"})
    # merge: greedy, highest probability first
    cands.sort(key=lambda c: -c["p"])
    items = []
    for c in cands:
        for it in items:
            if math.hypot(c["e"] - it["e"], c["n"] - it["n"]) <= MERGE_M:
                it["members"].append(c)
                break
        else:
            items.append({**c, "members": [c]})
    CROPS.mkdir(parents=True, exist_ok=True)
    rows = []
    with rasterio.open(cg.MAIN_TIF) as src:
        for k, it in enumerate(items, 1):
            iid = f"l5_{k:04d}"
            rgb, _ = cg.render(src, it["e"] - 24.0, it["n"] + 24.0)
            off = (cg.IMG_PX - CROP_PX) // 2
            raw = rgb[off:off + CROP_PX, off:off + CROP_PX]
            im = Image.fromarray(raw)
            d = ImageDraw.Draw(im)
            rad = max(2.0, math.sqrt(it["area"] / math.pi) + 1.5) / cg.PX_M
            cx = cy = CROP_PX / 2
            d.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], outline=(234, 179, 8), width=2)
            path = CROPS / f"{iid}.png"
            im.save(path)
            Image.fromarray(raw).save(CROPS / f"{iid}_raw.png")
            rows.append({"tile_id": iid, "easting": round(it["e"], 2), "northing": round(it["n"], 2),
                         "area_m2": round(it["area"], 2), "n_runs": len({m["src"] for m in it["members"]}),
                         "members": ";".join(sorted({m["src"] for m in it["members"]})),
                         "crop_path": path.relative_to(ROOT).as_posix()})
    with open(ITEMS, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"{len(cands)} new detections across models and folds -> {len(rows)} items; "
          f"{ITEMS.relative_to(ROOT)}")


def cmd_rescore(args):
    """Score the test halves again; load_labels now includes the level5 checks."""
    import level5_train as T
    site, lab, test, rasters = setup(include_level5=True)
    n5 = sum(1 for k in lab.checks if k["item"].startswith("l5_"))
    print(f"{len(lab.checks)} checked items, {n5} of them from the Level 5 round")
    thr = thresholds()
    rows, per = [], {}
    for (f, arm), ras in rasters.items():
        ref = T.checked_reference(ras, lab.checks)
        for which, t in thr[f, arm].items():
            s = T.score_at(ras, site, test[f], lab.score_marks, ref, t)
            per[arm, which, f] = s
            rows.append({"arm": arm, "range": which, "fold": f, "threshold": t,
                         "precision": round(s["precision"], 3), "recall": round(s["recall"], 3),
                         "f1": round(s["f1"], 3), "new_unchecked": s["unverified"]})
    for arm in ARMS:
        for which in ("old range", "extended range"):
            ss = [per[arm, which, f] for f in FOLDS]
            tp = sum(s["tp_obj"] for s in ss); sc = sum(s["n_obj"] - s["excluded_unsure"] for s in ss)
            fo = sum(s["tp_marks"] for s in ss); n = sum(s["n_gt_pv"] for s in ss)
            p, r = tp / sc, fo / n
            rows.append({"arm": arm, "range": which, "fold": "combined", "precision": round(p, 3),
                         "recall": round(r, 3), "f1": round(2 * p * r / (p + r), 3),
                         "new_unchecked": sum(s["unverified"] for s in ss)})
            print(f"{arm:22s} {which:15s} P {p:.3f}  R {fo}/{n}  F1 {2 * p * r / (p + r):.3f}  "
                  f"unchecked {rows[-1]['new_unchecked']}")
    out = ROOT / "reports/level5/results_checked.csv"
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        w.writeheader()
        w.writerows(rows)
    print("wrote", out.relative_to(ROOT))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("prep")
    sub.add_parser("rescore")
    a = ap.parse_args(argv)
    {"prep": cmd_prep, "rescore": cmd_rescore}[a.cmd](a)


if __name__ == "__main__":
    main()
