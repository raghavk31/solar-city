"""Level 5 repeated over several training seeds, so the comparison between arms rests on more
than one run each.

What changes between seeds: the starting weights of the one-logit head, the order in which
patches are drawn, and the random rotations and flips. What stays fixed: the split, the patch
sets (built with seed 0, as in the notebook), the steps, learning rates and the rule for
choosing the threshold (on the validation blocks only, over evaluate.DEFAULT_THRESHOLDS; the
extended range of level5_checks.py is recorded beside it). The fine-tuned arm of seed s starts
from the PV01 model of seed s. Seed 0 repeats the notebook and must give its numbers.

  # 1. train every arm for each seed and save the test-half probability maps (GPU, ~12 min/seed)
  .venv/Scripts/python.exe src/level5_seeds.py train --seeds 0 1 2 3 4
       -> notebooks/learn/artifacts/level5/seeds/  (maps and thresholds, not in git)

  # 2. collect the new detections no one has checked yet, for the owner's check
  .venv/Scripts/python.exe src/level5_seeds.py prep
       -> data/verify/level5seeds_items.csv, data/verify/crops_level5seeds/
       owner: tools/label/verify.html?set=level5seeds

  # 3. score every seed with all checks so far
  .venv/Scripts/python.exe src/level5_seeds.py score
       -> reports/level5/seeds_all.csv, reports/level5/seeds_summary.csv

  # 4. how much of the gap between arms survives resampling the test blocks
  .venv/Scripts/python.exe src/level5_seeds.py bootstrap
       -> reports/level5/seeds_bootstrap.csv

No labels are written here, and the checks are used only in step 3, never in training or in
choosing a threshold (those use only the training half's census and Phase 4 checks).
"""
from __future__ import annotations

import argparse
import copy
import csv
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import evaluate as ev  # noqa: E402
import level5_data as L  # noqa: E402

ART = ROOT / "notebooks/learn/artifacts/level5/seeds"
OUT = ROOT / "reports/level5"
ITEMS = ROOT / "data/verify/level5seeds_items.csv"
CROPS = ROOT / "data/verify/crops_level5seeds"
FOLDS = {"A": 0, "B": 1}
ARMS = ["PV01 only", "Vijayawada only", "PV01 then Vijayawada"]
SLUG = {a: a.replace(" ", "_") for a in ARMS}
MERGE_M = 3.0
CROP_PX = 400


def ext_thresholds():
    return sorted(set(ev.DEFAULT_THRESHOLDS + [round(x, 3) for x in np.arange(0.96, 0.9951, 0.005)]
                      + [0.998, 0.999]))


# ---------------------------------------------------------------- 1. train
def cmd_train(args):
    import torch
    import level5_train as T
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False
    ART.mkdir(parents=True, exist_ok=True)
    site = L.load_site()
    lab = L.load_labels(site)                      # no Level 5 checks: same inputs as the notebook
    roles = {f: L.make_split(site, lab, h) for f, h in FOLDS.items()}
    rpx = {f: L.role_raster(site, roles[f]) for f in FOLDS}
    cells = {f: {r: {c for c, x in roles[f].items() if x == r} for r in ("val", "test")} for f in FOLDS}
    P, V = {}, {}
    for f in FOLDS:
        P[f] = L.build_patches(site, lab, roles[f], "train", n_jitter=8, n_random=6000, seed=0)
        V[f] = L.build_patches(site, lab, roles[f], "val", n_jitter=4, n_random=2000, seed=1)
    X01, y01, v01, _ = L.pv01_patches(seed=0)
    pv01_val = {"pos": (X01[v01 & (y01 == 1)], 1), "neg": (X01[v01 & (y01 == 0)], 0)}
    selectors = {f: T.val_f1_selector(site, lab, roles[f], rpx[f]) for f in FOLDS}
    ext = ext_thresholds()

    for seed in args.seeds:
        t0 = time.time()
        done = ART / f"seed{seed}.json"
        if done.exists() and not args.force:
            print(f"seed {seed}: already done, skipping")
            continue
        np.random.seed(seed)
        torch.manual_seed(seed)
        m01, _ = T.train(T.PatchNet(), X01[~v01 & (y01 == 1)], X01[~v01 & (y01 == 0)], pv01_val,
                         steps=1000, pos_share=0.5, seed=seed, log=None)
        meta = {"seed": seed, "runs": {}}
        for f in FOLDS:
            vg = {"pos": (V[f]["pos"], 1), "hard": (V[f]["hard"], 0), "rand": (V[f]["rand"], 0)}
            for arm in ARMS:
                if arm == ARMS[0]:
                    m = m01
                else:
                    torch.manual_seed(seed)
                    net = T.PatchNet() if arm == ARMS[1] else copy.deepcopy(m01)
                    lr = 3e-4 if arm == ARMS[1] else 1e-4
                    m, _ = T.train(net, P[f]["pos"], P[f]["rand"], vg, hard=P[f]["hard"], steps=800,
                                   lr=lr, select=selectors[f], seed=seed, log=None)
                rv, _ = T.prob_raster(m, site, rpx[f] == L.ROLE_CODE["val"], blank=rpx[f] == L.ROLE_CODE["test"])
                ref_v = T.checked_reference(rv, lab.checks)
                t_old = T.pick_threshold(T.sweep(rv, site, cells[f]["val"], lab.score_marks, ref_v))
                t_ext = T.pick_threshold(T.sweep(rv, site, cells[f]["val"], lab.score_marks, ref_v, ext))
                rt, _ = T.prob_raster(m, site, rpx[f] == L.ROLE_CODE["test"])
                key = f"{f}_{SLUG[arm]}"
                np.savez_compressed(ART / f"seed{seed}_{key}.npz", prob=rt.prob.astype(np.float32),
                                    valid=rt.valid, x0=rt.x0, y0=rt.y0, px=rt.px)
                meta["runs"][key] = {"fold": f, "arm": arm, "old range": t_old, "extended range": t_ext}
                if arm != ARMS[0]:
                    del m
        meta["minutes"] = round((time.time() - t0) / 60, 1)
        done.write_text(json.dumps(meta, indent=1))
        print(f"seed {seed}: {meta['minutes']} min", flush=True)


def load_runs():
    out = []
    for p in sorted(ART.glob("seed*.json")):
        meta = json.loads(p.read_text())
        for key, r in meta["runs"].items():
            z = np.load(ART / f"seed{meta['seed']}_{key}.npz")
            ras = ev.Raster(prob=z["prob"], valid=z["valid"], x0=float(z["x0"]), y0=float(z["y0"]),
                            px=float(z["px"]))
            out.append({**r, "seed": meta["seed"], "raster": ras})
    return out


def setup():
    site = L.load_site()
    lab = L.load_labels(site, include_level5=True)
    roles = {f: L.make_split(site, lab, h) for f, h in FOLDS.items()}
    test = {f: {c for c, x in roles[f].items() if x == "test"} for f in FOLDS}
    return site, lab, test


# ---------------------------------------------------------------- 2. prep the owner's check
def cmd_prep(args):
    import rasterio
    from PIL import Image, ImageDraw
    import census_grid as cg
    import level5_train as T
    site, lab, test = setup()
    taken = set()
    if ITEMS.exists():                       # keep earlier items (and their ids) if prep is re-run
        with open(ITEMS, encoding="utf-8") as f:
            old = list(csv.DictReader(f))
        taken = {r["tile_id"] for r in old}
    cands = []
    for run in load_runs():
        ras, f = run["raster"], run["fold"]
        t = min(run["old range"], run["extended range"])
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
                          "src": f"s{run['seed']}:{f}:{run['arm']}"})
    cands.sort(key=lambda c: -c["p"])
    items = []
    for c in cands:
        for it in items:
            if math.hypot(c["e"] - it["e"], c["n"] - it["n"]) <= MERGE_M:
                it["members"].append(c)
                break
        else:
            items.append({**c, "members": [c]})
    if taken:
        print(f"note: {ITEMS.name} already has {len(taken)} items; they are replaced by this list")
    CROPS.mkdir(parents=True, exist_ok=True)
    rows = []
    with rasterio.open(cg.MAIN_TIF) as src:
        for k, it in enumerate(items, 1):
            iid = f"l5s_{k:04d}"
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
        w = csv.DictWriter(f, fieldnames=["tile_id", "easting", "northing", "area_m2", "n_runs",
                                          "members", "crop_path"])
        w.writeheader()
        w.writerows(rows)
    print(f"{len(cands)} unchecked new detections across seeds, arms and folds -> {len(rows)} items")


# ---------------------------------------------------------------- 3. score
def combine(ss):
    tp = sum(s["tp_obj"] for s in ss); sc = sum(s["n_obj"] - s["excluded_unsure"] for s in ss)
    fo = sum(s["tp_marks"] for s in ss); n = sum(s["n_gt_pv"] for s in ss)
    p = tp / sc if sc else float("nan"); r = fo / n
    f1 = 2 * p * r / (p + r) if p == p and p + r > 0 else 0.0
    return p, fo, n, r, f1, sum(s["unverified"] for s in ss)


def cmd_score(args):
    import level5_train as T
    site, lab, test = setup()
    n5 = sum(1 for k in lab.checks if k["item"].startswith("l5"))
    print(f"{len(lab.checks)} checked items, {n5} from the Level 5 rounds")
    per, rows = {}, []
    for run in load_runs():
        ras, f = run["raster"], run["fold"]
        ref = T.checked_reference(ras, lab.checks)
        for rng in ("old range", "extended range"):
            s = T.score_at(ras, site, test[f], lab.score_marks, ref, run[rng])
            per[run["seed"], run["arm"], rng, f] = s
            rows.append({"seed": run["seed"], "arm": run["arm"], "range": rng, "fold": f,
                         "threshold": run[rng], "precision": round(s["precision"], 3),
                         "found": s["tp_marks"], "installations": s["n_gt_pv"],
                         "recall": round(s["recall"], 3), "f1": round(s["f1"], 3),
                         "new_unchecked": s["unverified"],
                         "small_found": s["by_tag"].get("small", (0, 0))[1],
                         "small": s["by_tag"].get("small", (0, 0))[0],
                         "fp_by_category": s["fp_by_category"]})
    seeds = sorted({k[0] for k in per})
    comb = {}
    for seed in seeds:
        for arm in ARMS:
            for rng in ("old range", "extended range"):
                ss = [per[seed, arm, rng, f] for f in FOLDS]
                p, fo, n, r, f1, unc = combine(ss)
                comb[seed, arm, rng] = f1
                rows.append({"seed": seed, "arm": arm, "range": rng, "fold": "combined",
                             "precision": round(p, 3), "found": fo, "installations": n,
                             "recall": round(r, 3), "f1": round(f1, 3), "new_unchecked": unc,
                             "small_found": sum(s["by_tag"].get("small", (0, 0))[1] for s in ss),
                             "small": sum(s["by_tag"].get("small", (0, 0))[0] for s in ss)})
    with open(OUT / "seeds_all.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        w.writeheader()
        w.writerows(rows)

    summ = []
    for rng in ("old range", "extended range"):
        for arm in ARMS:
            c = [r for r in rows if r["fold"] == "combined" and r["arm"] == arm and r["range"] == rng]
            f1 = np.array([r["f1"] for r in c]); pr = np.array([r["precision"] for r in c])
            rc = np.array([r["recall"] for r in c])
            wins = sum(comb[s, ARMS[2], rng] > comb[s, arm, rng] for s in seeds) if arm != ARMS[2] else ""
            summ.append({"range": rng, "arm": arm, "seeds": len(c),
                         "f1_mean": round(f1.mean(), 3), "f1_sd": round(f1.std(ddof=1), 3) if len(c) > 1 else "",
                         "f1_min": round(f1.min(), 3), "f1_max": round(f1.max(), 3),
                         "precision_mean": round(pr.mean(), 3), "recall_mean": round(rc.mean(), 3),
                         "found_mean": round(np.mean([r["found"] for r in c]), 1),
                         "small_found_mean": round(np.mean([r["small_found"] for r in c]), 1),
                         "unchecked_total": sum(r["new_unchecked"] for r in c),
                         "fine_tuned_beats_this_arm": wins})
    with open(OUT / "seeds_summary.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(summ[0]))
        w.writeheader()
        w.writerows(summ)
    for s in summ:
        print(f"{s['range']:15s} {s['arm']:22s} n={s['seeds']}  F1 {s['f1_mean']:.3f} +- {s['f1_sd']}  "
              f"[{s['f1_min']:.3f}, {s['f1_max']:.3f}]  P {s['precision_mean']:.3f}  "
              f"found {s['found_mean']}  small {s['small_found_mean']}  unchecked {s['unchecked_total']}  "
              f"fine-tuned better in {s['fine_tuned_beats_this_arm']}")


# ---------------------------------------------------------------- 4. block bootstrap
def cmd_bootstrap(args):
    """Seeds measure training noise. The other uncertainty is the test set itself: 60
    installations in about 60 blocks of 160 m. Here each run is scored block by block (old-range
    thresholds, all checks), then whole blocks are resampled with replacement, keeping the two
    halves' blocks in their folds, and F1 is recomputed from the summed counts. Each resample uses
    the same blocks for every arm and seed, so arm differences are paired. An object that crosses
    a block edge counts in both blocks; the summed block counts are printed against the
    whole-half counts so the size of that effect is visible."""
    import level5_train as T
    site, lab, test = setup()
    runs = load_runs()
    seeds = sorted({r["seed"] for r in runs})
    blocks = {f: {} for f in FOLDS}
    for f in FOLDS:
        for c in test[f]:
            blocks[f].setdefault(L.block_of(site.grid[c]), set()).add(c)
    keys = ("tp_obj", "scored", "tp_marks", "n_gt_pv")
    cnt = {}                          # (seed, arm, fold) -> array blocks x 4
    whole = {}
    for run in runs:
        ras, f = run["raster"], run["fold"]
        ref = T.checked_reference(ras, lab.checks)
        t = run["old range"]
        rows = []
        for b in sorted(blocks[f]):
            s = T.score_at(ras, site, blocks[f][b], lab.score_marks, ref, t)
            rows.append([s["tp_obj"], s["n_obj"] - s["excluded_unsure"], s["tp_marks"], s["n_gt_pv"]])
        cnt[run["seed"], run["arm"], f] = np.array(rows, float)
        s = T.score_at(ras, site, test[f], lab.score_marks, ref, t)
        whole[run["seed"], run["arm"], f] = [s["tp_obj"], s["n_obj"] - s["excluded_unsure"], s["tp_marks"], s["n_gt_pv"]]
    diff = np.array([cnt[k].sum(0) - np.array(whole[k]) for k in cnt])
    print("block sums minus whole-half counts (tp_obj, scored, found, installations): "
          f"mean {diff.mean(0).round(2).tolist()}, max {diff.max(0).tolist()}")

    rng = np.random.default_rng(0)
    nb = {f: len(blocks[f]) for f in FOLDS}
    B = args.n
    f1 = {arm: np.zeros(B) for arm in ARMS}
    for i in range(B):
        idx = {f: rng.integers(0, nb[f], nb[f]) for f in FOLDS}
        for arm in ARMS:
            vals = []
            for seed in seeds:
                tot = sum(cnt[seed, arm, f][idx[f]].sum(0) for f in FOLDS)
                p = tot[0] / tot[1] if tot[1] else 0.0
                r = tot[2] / tot[3] if tot[3] else 0.0
                vals.append(2 * p * r / (p + r) if p + r else 0.0)
            f1[arm][i] = np.mean(vals)                    # mean over seeds, as the headline
    out = []
    for arm in ARMS:
        lo, hi = np.percentile(f1[arm], [2.5, 97.5])
        out.append({"what": f"F1 {arm} (mean over {len(seeds)} seeds)", "low": round(lo, 3),
                    "median": round(float(np.median(f1[arm])), 3), "high": round(hi, 3), "share_above_0": ""})
    for arm in ARMS[:2]:
        d = f1[ARMS[2]] - f1[arm]
        lo, hi = np.percentile(d, [2.5, 97.5])
        out.append({"what": f"fine-tuned minus {arm}", "low": round(lo, 3), "median": round(float(np.median(d)), 3),
                    "high": round(hi, 3), "share_above_0": round(float((d > 0).mean()), 3)})
    with open(OUT / "seeds_bootstrap.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    print(f"{B} block resamples, {nb['A']} + {nb['B']} test blocks")
    for o in out:
        print(f"  {o['what']:45s} 95% interval [{o['low']:.3f}, {o['high']:.3f}]  median {o['median']:.3f}"
              + (f"  above 0 in {o['share_above_0']:.0%}" if o["share_above_0"] != "" else ""))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("train")
    t.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2, 3, 4])
    t.add_argument("--force", action="store_true")
    sub.add_parser("prep")
    sub.add_parser("score")
    b = sub.add_parser("bootstrap")
    b.add_argument("--n", type=int, default=2000)
    a = ap.parse_args(argv)
    {"train": cmd_train, "prep": cmd_prep, "score": cmd_score, "bootstrap": cmd_bootstrap}[a.cmd](a)


if __name__ == "__main__":
    main()
