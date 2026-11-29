"""Two robustness checks on the Level 5 results (reports/level5/results.md).

Check 1 - threshold range. Five of six thresholds chosen on the validation blocks sat at 0.90
or 0.95, the top of evaluate.DEFAULT_THRESHOLDS. Here the validation sweep is extended to
0.999 and the threshold is chosen again, still on the validation blocks only, then the test
half is scored at it. (The kept model copy during training was chosen with the old range;
the models are not retrained.)

Check 2 - pixel size. The trained models' probability map has 2.4 m pixels, the zero-shot
maps 0.3 m. A coarse object can reach a click within the 1.5 m buffer more easily. Here each
0.3 m zero-shot map is coarsened to 2.4 m blocks (block value = the highest probability in the
8 x 8 block, the generous choice) and scored with the trained models' scoring path
(checked_reference for the checked items). The threshold is chosen as src/heldout.py does: on
the other half of the site, over thresholds from the run's reference threshold to 0.95 (below
that, the coarsened maps merge into a few site-sized blobs). The 0.3 m map is scored the same way as a baseline, so the only
difference between the two rows is the pixel size.

  .venv/Scripts/python.exe src/level5_checks.py  -> reports/level5/check_thresholds.csv,
                                                     reports/level5/check_pixel_size.csv
No coordinates are printed.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import evaluate as ev  # noqa: E402
import level5_data as L  # noqa: E402
import level5_train as T  # noqa: E402
import verify as vf  # noqa: E402

ART = ROOT / "notebooks/learn/artifacts/level5"
OUT = ROOT / "reports/level5"
FOLDS = {"A": 0, "B": 1}
ARMS = ["PV01 only", "Vijayawada only", "PV01 then Vijayawada"]
EXT = sorted(set(ev.DEFAULT_THRESHOLDS + [round(x, 3) for x in np.arange(0.96, 0.9951, 0.005)] + [0.998, 0.999]))
ZS = {"nrel_0p30": "zero-shot NREL 0.30 m", "roofpedia_0p30_raw": "zero-shot Roofpedia raw 0.30 m"}


def load_model(fold, arm):
    p = ART / ("pv01.pt" if arm == ARMS[0] else f"fold{fold}_{arm.replace(' ', '_')}.pt")
    m = T.PatchNet().to(T.DEVICE)
    m.load_state_dict(torch.load(p, map_location=T.DEVICE))
    return m.eval()


def counts(s):
    return {"tp": s["tp_obj"], "scored": s["n_obj"] - s["excluded_unsure"], "found": s["tp_marks"],
            "n": s["n_gt_pv"], "new": s["unverified"]}


def prf(items):
    tp = sum(c["tp"] for c in items); sc = sum(c["scored"] for c in items)
    fo = sum(c["found"] for c in items); n = sum(c["n"] for c in items)
    p = tp / sc if sc else float("nan"); r = fo / n
    f1 = 2 * p * r / (p + r) if p == p and p + r > 0 else 0.0
    return round(p, 3), fo, n, round(r, 3), round(f1, 3), sum(c["new"] for c in items)


def coarsen(ras, k=8):
    H, W = ras.prob.shape
    h, w = -(-H // k), -(-W // k)
    pr = np.zeros((h * k, w * k), np.float32); pr[:H, :W] = np.where(ras.valid, ras.prob, 0)
    va = np.zeros((h * k, w * k), bool); va[:H, :W] = ras.valid
    return ev.Raster(prob=pr.reshape(h, k, w, k).max(axis=(1, 3)),
                     valid=va.reshape(h, k, w, k).mean(axis=(1, 3)) >= 0.5,
                     x0=ras.x0, y0=ras.y0, px=ras.px * k)


def main():
    site = L.load_site()
    lab = L.load_labels(site)
    roles = {f: L.make_split(site, lab, h) for f, h in FOLDS.items()}
    rpx = {f: L.role_raster(site, roles[f]) for f in FOLDS}
    cells = {f: {r: {c for c, x in roles[f].items() if x == r} for r in ("val", "test")} for f in FOLDS}

    # ---- check 1
    rows1, per = [], {}
    for f in FOLDS:
        for arm in ARMS:
            m = load_model(f, arm)
            rv, _ = T.prob_raster(m, site, rpx[f] == L.ROLE_CODE["val"], blank=rpx[f] == L.ROLE_CODE["test"])
            ref_v = T.checked_reference(rv, lab.checks)
            sw = T.sweep(rv, site, cells[f]["val"], lab.score_marks, ref_v, EXT)
            old = T.pick_threshold([r for r in sw if r["threshold"] in ev.DEFAULT_THRESHOLDS])
            new = T.pick_threshold(sw)
            vf1 = {r["threshold"]: r["f1"] for r in sw}
            rt, _ = T.prob_raster(m, site, rpx[f] == L.ROLE_CODE["test"])
            ref_t = T.checked_reference(rt, lab.checks)
            for which, t in (("old range", old), ("extended range", new)):
                s = T.score_at(rt, site, cells[f]["test"], lab.score_marks, ref_t, t)
                per[arm, f, which] = counts(s)
                rows1.append({"arm": arm, "fold": f, "range": which, "threshold": t,
                              "val_f1": round(vf1[t], 3), "test_f1": round(s["f1"], 3)})
            print(f"fold {f} {arm:22s} threshold {old} -> {new}")
            del m; torch.cuda.empty_cache()
    for arm in ARMS:
        for which in ("old range", "extended range"):
            p, fo, n, r, f1, nw = prf([per[arm, f, which] for f in FOLDS])
            rows1.append({"arm": arm, "fold": "combined", "range": which, "precision": p,
                          "found": f"{fo}/{n}", "recall": r, "test_f1": f1, "new": nw})
    write(OUT / "check_thresholds.csv", rows1)

    # ---- check 2
    halves = {h: {c for c, g in site.grid.items() if c in site.done and L.half_of(g) == h} for h in (0, 1)}
    rows2 = []
    for name, label in ZS.items():
        base = ev.load_raster(vf.RUNS[name][0])
        assert abs(base.px - 0.3) < 1e-6
        thr = [round(t, 2) for t in np.arange(vf.RUNS[name][2], 0.951, 0.05)]     # as src/heldout.py
        for res, ras in (("0.3 m", base), ("2.4 m", coarsen(base))):
            ref = T.checked_reference(ras, lab.checks)
            sweeps = {h: T.sweep(ras, site, halves[h], lab.score_marks, ref, thr) for h in (0, 1)}
            items = []
            for tune, test in ((0, 1), (1, 0)):
                t = T.pick_threshold(sweeps[tune])
                s = T.score_at(ras, site, halves[test], lab.score_marks, ref, t)
                items.append(counts(s))
                dom = ev.domain_mask(ras, site.grid, halves[test])
                labm, keep = ev.objects(ras, t, dom)
                area = [float((labm == k).sum()) * ras.px ** 2 for k in keep]
                rows2.append({"model": label, "pixel": res, "test_half": test, "threshold": t,
                              "test_f1": round(s["f1"], 3), "objects": len(keep),
                              "median_m2": round(float(np.median(area)), 1) if area else None,
                              "max_m2": round(max(area)) if area else None})
            p, fo, n, r, f1, nw = prf(items)
            rows2.append({"model": label, "pixel": res, "test_half": "combined", "precision": p,
                          "found": f"{fo}/{n}", "recall": r, "test_f1": f1, "new": nw})
            print(f"{label:32s} {res}: P {p}  R {fo}/{n}  F1 {f1}")
    write(OUT / "check_pixel_size.csv", rows2)


def write(path, rows):
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, keys); w.writeheader(); w.writerows(rows)
    print("wrote", path.relative_to(ROOT))


if __name__ == "__main__":
    main()
