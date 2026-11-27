"""Choose each run's threshold on one half of the site and report on the other half.

The halves are a checkerboard of 160 m blocks (4 x 4 census cells), so neighbouring
roofs mostly land in the same half and the two halves still cover every kind of area.
Each half takes a turn as the tuning half. Arrays tagged edge_or_blur are excluded from
recall, as in the headline numbers.

  .venv/Scripts/python.exe src/heldout.py   -> reports/eval/heldout.csv
"""
from __future__ import annotations

import csv
import glob
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import evaluate as ev  # noqa: E402
import verify as vf  # noqa: E402

BLOCK = 4


def half_of(g):
    return (int(g["row"]) // BLOCK + int(g["col"]) // BLOCK) % 2


def main():
    grid = ev.load_grid()
    cen = ev.load_census(sorted(glob.glob(str(ROOT / "data/labels/census_*.csv"))))
    ev.attach_objects(cen.marks)          # recall per installation
    with open(ROOT / "data/arrays/items.csv", encoding="utf-8") as f:
        items = list(csv.DictReader(f))
    with open(sorted(glob.glob(str(ROOT / "data/labels/arrays_*.csv")))[-1], encoding="utf-8-sig") as f:
        tag = {r["tile_id"]: r["label"] for r in csv.DictReader(f)}
    blur = {(round(float(i["easting"]), 2), round(float(i["northing"]), 2))
            for i in items if tag.get(i["tile_id"]) in ("edge_or_blur", "not_pv")}
    marks = [m for m in cen.marks
             if not (m["object"] == "pv" and (round(m["easting"], 2), round(m["northing"], 2)) in blur)]
    halves = [{c for c, g in grid.items() if c in cen.done_cells and half_of(g) == h} for h in (0, 1)]
    rows = []
    for name, (prob, post, ref) in vf.RUNS.items():
        ras = ev.load_raster(prob)
        postf = ev.get_post(post)
        verify = ev.load_verify([ROOT / f"data/labels/verify_{name}.csv"])
        thr = [round(t, 2) for t in np.arange(ref, 0.951, 0.05)]
        res = {}
        for h in (0, 1):
            dom = ev.domain_mask(ras, grid, halves[h])
            mk = [m for m in marks if ev.mark_in_domain(ras, grid, halves[h], m)]
            ref_lab, _ = ev.objects(ras, ref, dom, postf)
            for t in thr:
                lab, keep = ev.objects(ras, t, dom, postf)
                res[(h, t)] = ev.score(ras, lab, keep, mk, ev.DEFAULT_BUFFER_M,
                                       ev.inherit_verify(lab, keep, ref_lab, verify))
        for tune, test in ((0, 1), (1, 0)):
            f1 = {t: (res[(tune, t)]["f1"] if res[(tune, t)]["f1"] == res[(tune, t)]["f1"] else -1) for t in thr}
            best = max(thr, key=lambda t: (f1[t], -t))
            s = res[(test, best)]
            rows.append({"run": name, "tune_half": tune, "test_half": test, "threshold": best,
                         "tune_f1": round(f1[best], 3), "test_precision": round(s["precision"], 3)
                         if s["precision"] == s["precision"] else "", "test_recall": round(s["recall"], 3),
                         "test_f1": round(s["f1"], 3), "test_arrays": s["n_gt_pv"], "test_found": s["tp_marks"],
                         "test_detections": s["n_obj"]})
            print(rows[-1])
    out = ROOT / "reports/eval/heldout.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print("wrote", out, "| cells per half:", [len(h) for h in halves])


if __name__ == "__main__":
    main()
