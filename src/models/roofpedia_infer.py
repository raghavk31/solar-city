"""Run Roofpedia's pretrained solar-roof U-Net (ResNet-50 encoder) on a folder of RGB tiles.

Usage (from the repo root, with the Roofpedia env's own python):
    .venv-roofpedia/Scripts/python.exe src/models/roofpedia_infer.py \
        --tiles path/to/tiles --gsd 0.3 --out outputs/roofpedia/run1

    Options worth knowing:
      --gsd          pixel size of the input tiles in metres (required)
      --model-gsd    pixel size the tiles are resampled to before inference (default 0.3).
                     Roofpedia was trained on slippy-map tiles at zoom 19, which is
                     0.2986 * cos(latitude) m/px: about 0.23 m in New York, 0.29 m in
                     Vijayawada. Pass --model-gsd equal to --gsd to skip resampling.
      --thr          probability threshold for the mask (default 0.5; Roofpedia itself takes
                     the argmax of a 2-class softmax, which is the same thing)
      --no-post      skip Roofpedia's own post-processing (morphological open with a
                     15 px ellipse, then close with a 10 px ellipse, at model resolution).
                     Both raw and post-processed areas are always written to tiles.csv;
                     this flag only chooses which one goes into masks/.
      --border       reflect (default), black, or none. "none" feeds each tile whole with
                     nothing added; use it when tiles were cut with real overlap (for
                     example 320 px tiles at a 256 px stride) and keep only the centre
                     when merging, as src/models/study_tiles.py does
      --viz N        save N side-by-side figures (add --gt-dir for ground-truth overlays)
      --device       cuda or cpu (default: cuda if available)

How a tile is fed (mirrors Roofpedia's src/predict.py and BufferedSlippyMapDirectory):
    RGB, scaled to 0..1, ImageNet mean/std normalisation, cut into 256 x 256 blocks at
    model resolution, each block given a 32 px border (from the same tile where it exists,
    otherwise the tile mirrored outwards), so the network sees 320 x 320 and the centre
    256 x 256 of the softmax is kept. Roofpedia itself fills the border from neighbouring
    slippy-map tiles, and with black where a neighbour is missing. Black borders produced
    clear edge false positives in testing (see reports/agent_models.md), so mirroring is
    the default; --border black reproduces Roofpedia's missing-neighbour behaviour.
    Tiles from a contiguous mosaic are best cut with overlap upstream, or passed as larger
    tiles, so the border holds real context.

Outputs in --out:
    probs/<tile_id>.npy   float16 PV probability (softmax class 1) at input-tile size
    masks/<tile_id>.png   0/255 mask (post-processed unless --no-post)
    tiles.csv             tile_id, width, height, gsd_in, gsd_model, max_prob,
                          detected_area_px (mask written), raw_area_px, post_area_px,
                          detected_area_m2, n_detections, flagged
    detections.csv        connected components of the written mask: tile_id, det_id,
                          area_px, area_m2, x0, y0, x1, y1, max_prob, mean_prob
    run_meta.json         versions, weights, settings

Weights are loaded with strict key matching. Nothing is trained or updated. The ImageNet
backbone download is skipped (pretrained=False) because the checkpoint overwrites every
weight anyway.
"""
import argparse
import os
import sys
import time

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

EXT = os.environ.get("SOLAR_EXTERNAL", r"D:\work\solar-city\external")
RP_DIR = os.path.join(EXT, "roofpedia")
CKPT = os.path.join(RP_DIR, "checkpoint", "solar_demo.pth")
BLOCK, BUF = 256, 32
MEAN = np.array([0.485, 0.456, 0.406], np.float32)
STD = np.array([0.229, 0.224, 0.225], np.float32)


def load_model(dev):
    import torch
    sys.path.insert(0, RP_DIR)
    from src.unet import UNet  # Roofpedia's own architecture file, unchanged

    net = UNet(2, pretrained=False)
    ck = torch.load(CKPT, map_location="cpu")
    sd = {k[len("module."):] if k.startswith("module.") else k: v for k, v in ck["state_dict"].items()}
    net.load_state_dict(sd, strict=True)
    return net.to(dev).eval()


def predict_tile(net, img, dev, border="reflect"):
    """img: uint8 RGB at model resolution -> PV probability, same h x w."""
    import torch

    h, w = img.shape[:2]
    if border == "none":  # tile already carries real context; feed it whole, nothing added
        assert h % 32 == 0 and w % 32 == 0, "--border none needs tile sides that are multiples of 32"
        x = (img.astype(np.float32) / 255.0 - MEAN) / STD
        with torch.no_grad():
            t = torch.from_numpy(x.transpose(2, 0, 1)[None].copy()).to(dev)
            return torch.softmax(net(t), dim=1)[0, 1].cpu().numpy()
    nby, nbx = -(-h // BLOCK), -(-w // BLOCK)
    pads = ((BUF, BUF + nby * BLOCK - h), (BUF, BUF + nbx * BLOCK - w), (0, 0))
    if border == "black":  # Roofpedia's behaviour when a neighbour tile is missing
        canvas = np.pad(img, pads, mode="constant", constant_values=0)
    else:  # mirror the tile into the border (Roofpedia's own "Todo" in src/tiles.py)
        canvas = np.pad(img, pads, mode="symmetric")
    x = (canvas.astype(np.float32) / 255.0 - MEAN) / STD
    crops, pos = [], []
    for by in range(nby):
        for bx in range(nbx):
            y0, x0 = by * BLOCK, bx * BLOCK
            crops.append(x[y0:y0 + BLOCK + 2 * BUF, x0:x0 + BLOCK + 2 * BUF].transpose(2, 0, 1))
            pos.append((y0, x0))
    prob = np.zeros((nby * BLOCK, nbx * BLOCK), np.float32)
    with torch.no_grad():
        for i in range(0, len(crops), 8):
            t = torch.from_numpy(np.stack(crops[i:i + 8])).to(dev)
            p = torch.softmax(net(t), dim=1)[:, 1].cpu().numpy()
            for (y0, x0), pi in zip(pos[i:i + 8], p):
                prob[y0:y0 + BLOCK, x0:x0 + BLOCK] = pi[BUF:BUF + BLOCK, BUF:BUF + BLOCK]
    return prob[:h, :w]


def roofpedia_post(mask):
    """Roofpedia's Roof_features: denoise (open, 15 px ellipse) then grow (close, 10 px ellipse)."""
    m = mask.astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (10, 10)))
    return m > 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tiles", required=True)
    ap.add_argument("--gsd", type=float, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--model-gsd", type=float, default=0.3)
    ap.add_argument("--thr", type=float, default=0.5)
    ap.add_argument("--no-post", action="store_true")
    ap.add_argument("--border", default="reflect", choices=["reflect", "black", "none"])
    ap.add_argument("--viz", type=int, default=0)
    ap.add_argument("--viz-dir", default=None)
    ap.add_argument("--gt-dir", default=None)
    ap.add_argument("--device", default=None)
    a = ap.parse_args()

    import torch
    import torchvision

    dev = torch.device(a.device or ("cuda" if torch.cuda.is_available() else "cpu"))
    net = load_model(dev)
    os.makedirs(a.out, exist_ok=True)
    viz_dir = a.viz_dir or os.path.join(a.out, "viz")
    tile_rows, det_rows = [], []
    t0 = time.time()
    for k, (tid, path) in enumerate(common.list_tiles(a.tiles)):
        img = common.read_rgb(path)
        h, w = img.shape[:2]
        m_img, f = common.resample(img, a.gsd, a.model_gsd)
        prob_m = predict_tile(net, m_img, dev, a.border)
        raw_m = prob_m >= a.thr
        post_m = roofpedia_post(raw_m)
        prob = np.clip(common.back_to_tile(prob_m, h, w), 0, 1)
        raw = common.back_to_tile(raw_m.astype(np.float32), h, w, nearest=True) > 0.5
        post = common.back_to_tile(post_m.astype(np.float32), h, w, nearest=True) > 0.5
        mask = raw if a.no_post else post
        common.save_outputs(a.out, tid, prob, mask)
        comps, lab = common.components(mask)
        for i, c in enumerate(comps):
            sel = lab == c["label_img_id"]
            det_rows.append(dict(tile_id=tid, det_id=i, area_px=c["area_px"],
                                 area_m2=round(c["area_px"] * a.gsd ** 2, 2),
                                 x0=c["x0"], y0=c["y0"], x1=c["x1"], y1=c["y1"],
                                 max_prob=round(float(prob[sel].max()), 4),
                                 mean_prob=round(float(prob[sel].mean()), 4)))
        tile_rows.append(dict(tile_id=tid, width=w, height=h, gsd_in=a.gsd, gsd_model=a.model_gsd,
                              max_prob=round(float(prob.max()), 4), detected_area_px=int(mask.sum()),
                              raw_area_px=int(raw.sum()), post_area_px=int(post.sum()),
                              detected_area_m2=round(float(mask.sum()) * a.gsd ** 2, 2),
                              n_detections=len(comps), flagged=int(len(comps) > 0)))
        if k < a.viz:
            gt = common.load_gt(a.gt_dir, tid, h, w)
            title = (f"Roofpedia solar | {tid} | in {a.gsd} m -> model {a.model_gsd} m | thr {a.thr}"
                     f" | {'raw' if a.no_post else 'post-processed'} mask")
            common.save_viz(os.path.join(viz_dir, f"roofpedia_{tid}.png"), img, prob, mask, title, gt=gt,
                            model_view=m_img if m_img.shape != img.shape else None)
        print(f"{tid}: max={prob.max():.3f} raw_px={int(raw.sum())} post_px={int(post.sum())}", flush=True)

    common.write_csv(os.path.join(a.out, "tiles.csv"), tile_rows, list(tile_rows[0].keys()))
    det_fields = ["tile_id", "det_id", "area_px", "area_m2", "x0", "y0", "x1", "y1", "max_prob", "mean_prob"]
    common.write_csv(os.path.join(a.out, "detections.csv"), det_rows, det_fields)
    common.write_meta(a.out, dict(model="Roofpedia solar_demo.pth (UNet, ResNet-50 encoder)", weights=CKPT,
                                  torch=torch.__version__, torchvision=torchvision.__version__, device=str(dev),
                                  args=vars(a), n_tiles=len(tile_rows), seconds=round(time.time() - t0, 1)))
    print(f"done: {len(tile_rows)} tiles, {len(det_rows)} components, {time.time() - t0:.1f} s -> {a.out}")


if __name__ == "__main__":
    main()
