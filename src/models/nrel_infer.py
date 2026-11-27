"""Run NREL Panel-Segmentation (v1.0.0, RTMDet-Ins via MMDetection) on a folder of RGB tiles.

Usage (from the repo root, with the NREL env's own python):
    .venv-nrel/Scripts/python.exe src/models/nrel_infer.py \
        --tiles path/to/tiles --gsd 0.3 --out outputs/nrel/run1

    Options worth knowing:
      --gsd            pixel size of the input tiles in metres (required)
      --model-gsd      pixel size the tiles are resampled to before inference (default 0.5,
                       roughly Google Static Maps zoom 18, which NREL says the models use)
      --model          panel_detection (default, 5 mounting classes) or sol_searcher (1 class)
      --score-thr      score for the binary mask and the per-tile flag (default 0.35, the
                       value used in NREL's example notebook). Every instance with score
                       >= 0.05 (the model's own test_cfg) is still written to detections.csv,
                       so a threshold sweep needs no re-run.
      --stock-resize   use NREL's shipped test pipeline as is (keep-ratio resize to 640 px,
                       which upsamples small tiles). Default: pad to 640 px with grey 114
                       and do not rescale, so ground scale stays at --model-gsd.
      --channel-order  bgr (default, matches training: mmcv loads images as BGR and the
                       data preprocessor has bgr_to_rgb=False) or rgb (what NREL's example
                       notebook passes)
      --viz N          save N side-by-side figures to <out>/viz (add --gt-dir for overlays)
      --device         cuda:0 or cpu (default: cuda if available)

Outputs in --out:
    probs/<tile_id>.npy   float16, per-pixel max instance score (0..1) at input-tile size
    masks/<tile_id>.png   0/255 mask: pixels covered by an instance with score >= --score-thr
    tiles.csv             tile_id, width, height, gsd_in, gsd_model, max_prob,
                          detected_area_px, detected_area_m2, n_detections, flagged
    detections.csv        one row per instance (score >= 0.05): tile_id, det_id, class_id,
                          class_name, score, x0, y0, x1, y1 (input-tile pixels), mask_area_px
    run_meta.json         versions, weights path and sha256 prefix, all settings

The model is used exactly as published: weights are loaded with strict key matching and
nothing is trained or updated.
"""
import argparse
import hashlib
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

EXT = os.environ.get("SOLAR_EXTERNAL", r"D:\work\solar-city\external")
WEIGHTS_DIR = os.path.join(EXT, "nrel_panel_segmentation")
PAD = 640
PAD_VAL = 114


def sha256_prefix(path, n=1 << 24):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        h.update(f.read(n))
    return h.hexdigest()[:16] + " (first 16 MB)"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tiles", required=True)
    ap.add_argument("--gsd", type=float, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default="panel_detection", choices=["panel_detection", "sol_searcher"])
    ap.add_argument("--model-gsd", type=float, default=0.5)
    ap.add_argument("--score-thr", type=float, default=0.35)
    ap.add_argument("--stock-resize", action="store_true")
    ap.add_argument("--channel-order", default="bgr", choices=["bgr", "rgb"])
    ap.add_argument("--viz", type=int, default=0)
    ap.add_argument("--viz-dir", default=None)
    ap.add_argument("--gt-dir", default=None)
    ap.add_argument("--device", default=None)
    a = ap.parse_args()

    import torch
    import mmcv
    import mmdet
    import mmengine
    from mmengine import Config
    from mmdet.apis import init_detector, inference_detector

    dev = a.device or ("cuda:0" if torch.cuda.is_available() else "cpu")
    cfg_path = os.path.join(WEIGHTS_DIR, f"{a.model}_config.py")
    ck_path = os.path.join(WEIGHTS_DIR, f"{a.model}_model.pth")
    cfg = Config.fromfile(cfg_path)
    classes = list(cfg.metainfo["classes"])
    model = init_detector(cfg, device=dev)
    ck = torch.load(ck_path, map_location="cpu", weights_only=False)
    model.load_state_dict(ck["state_dict"], strict=True)  # as in NREL's notebook (not the EMA copy)
    model.eval()

    os.makedirs(a.out, exist_ok=True)
    viz_dir = a.viz_dir or os.path.join(a.out, "viz")
    tile_rows, det_rows = [], []
    t0 = time.time()
    for k, (tid, path) in enumerate(common.list_tiles(a.tiles)):
        img = common.read_rgb(path)
        h, w = img.shape[:2]
        m_img, f = common.resample(img, a.gsd, a.model_gsd)
        mh, mw = m_img.shape[:2]

        # Split into <=640 px windows at model resolution (most tiles fit in one).
        step = PAD - 64
        ys = list(range(0, max(mh - PAD, 0) + 1, step)) or [0]
        xs = list(range(0, max(mw - PAD, 0) + 1, step)) or [0]
        if ys[-1] + PAD < mh:
            ys.append(mh - PAD)
        if xs[-1] + PAD < mw:
            xs.append(mw - PAD)
        prob_m = np.zeros((mh, mw), np.float32)
        dets = []
        view = None
        for y0 in ys:
            for x0 in xs:
                win = m_img[y0:y0 + PAD, x0:x0 + PAD]
                wh, ww = win.shape[:2]
                if a.stock_resize:
                    inp = win
                else:
                    inp = np.full((PAD, PAD, 3), PAD_VAL, np.uint8)
                    inp[:wh, :ww] = win
                if view is None:
                    view = inp
                feed = inp[..., ::-1].copy() if a.channel_order == "bgr" else inp
                with torch.no_grad():
                    res = inference_detector(model, feed)
                p = res.pred_instances
                scores = p.scores.cpu().numpy()
                labels = p.labels.cpu().numpy()
                boxes = p.bboxes.cpu().numpy()
                masks = p.masks.cpu().numpy() if len(scores) else np.zeros((0, *inp.shape[:2]), bool)
                for s, l, b, m in zip(scores, labels, boxes, masks):
                    m = m[:wh, :ww]
                    region = prob_m[y0:y0 + wh, x0:x0 + ww]
                    np.maximum(region, np.where(m, s, 0), out=region)
                    dets.append((float(s), int(l), b + [x0, y0, x0, y0], m, y0, x0))

        prob = np.clip(common.back_to_tile(prob_m, h, w), 0, 1)
        mask = prob >= a.score_thr
        common.save_outputs(a.out, tid, prob, mask)
        for i, (s, l, b, m, y0, x0) in enumerate(sorted(dets, key=lambda d: -d[0])):
            full = np.zeros((mh, mw), np.float32)
            full[y0:y0 + m.shape[0], x0:x0 + m.shape[1]] = m
            area = int((common.back_to_tile(full, h, w, nearest=True) > 0.5).sum())
            det_rows.append(dict(tile_id=tid, det_id=i, class_id=l, class_name=classes[l], score=round(s, 4),
                                 x0=round(b[0] / f, 1), y0=round(b[1] / f, 1), x1=round(b[2] / f, 1),
                                 y1=round(b[3] / f, 1), mask_area_px=area))
        n_kept = sum(1 for d in dets if d[0] >= a.score_thr)
        tile_rows.append(dict(tile_id=tid, width=w, height=h, gsd_in=a.gsd, gsd_model=a.model_gsd,
                              max_prob=round(float(prob.max()), 4), detected_area_px=int(mask.sum()),
                              detected_area_m2=round(float(mask.sum()) * a.gsd ** 2, 2),
                              n_detections=n_kept, flagged=int(n_kept > 0)))
        if k < a.viz:
            gt = common.load_gt(a.gt_dir, tid, h, w)
            common.save_viz(os.path.join(viz_dir, f"nrel_{tid}.png"), img, prob, mask,
                            f"NREL {a.model} | {tid} | in {a.gsd} m -> model {a.model_gsd} m | thr {a.score_thr}",
                            gt=gt, model_view=view)
        print(f"{tid}: max={prob.max():.3f} kept={n_kept} area_px={int(mask.sum())}", flush=True)

    common.write_csv(os.path.join(a.out, "tiles.csv"), tile_rows, list(tile_rows[0].keys()))
    det_fields = ["tile_id", "det_id", "class_id", "class_name", "score", "x0", "y0", "x1", "y1", "mask_area_px"]
    common.write_csv(os.path.join(a.out, "detections.csv"), det_rows, det_fields)
    common.write_meta(a.out, dict(model=f"NREL Panel-Segmentation {a.model}", weights=ck_path,
                                  weights_sha256=sha256_prefix(ck_path), config=cfg_path, classes=classes,
                                  torch=torch.__version__, mmcv=mmcv.__version__, mmdet=mmdet.__version__,
                                  mmengine=mmengine.__version__, device=dev, args=vars(a),
                                  n_tiles=len(tile_rows), seconds=round(time.time() - t0, 1)))
    print(f"done: {len(tile_rows)} tiles, {len(det_rows)} instances, {time.time() - t0:.1f} s -> {a.out}")


if __name__ == "__main__":
    main()
