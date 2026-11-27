"""Shared helpers for the model wrappers in src/models/.

Only numpy, pillow, opencv and matplotlib, so it imports in every model env.
Nothing here touches model weights.
"""
import csv
import json
import os
import platform
import sys
import time

import cv2
import numpy as np
from PIL import Image

IMG_EXT = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp")


def list_tiles(tiles_dir):
    """Return sorted (tile_id, path) pairs. tile_id is the file name without extension."""
    out = []
    for f in sorted(os.listdir(tiles_dir)):
        if f.lower().endswith(IMG_EXT) and not f.lower().endswith(("_label.bmp", "_mask.png")):
            out.append((os.path.splitext(f)[0], os.path.join(tiles_dir, f)))
    if not out:
        raise SystemExit(f"no image tiles found in {tiles_dir}")
    return out


def read_rgb(path):
    """Read a tile as uint8 RGB, H x W x 3."""
    return np.array(Image.open(path).convert("RGB"))


def resample(img, src_gsd, dst_gsd, interp=None):
    """Resample an image from src_gsd to dst_gsd (metres per pixel).

    Downsampling uses area averaging (closest to a coarser sensor); upsampling uses bilinear.
    Returns the image and the scale factor actually applied (new_size / old_size).
    """
    if abs(src_gsd - dst_gsd) < 1e-9:
        return img, 1.0
    f = src_gsd / dst_gsd
    h, w = img.shape[:2]
    nw, nh = max(1, round(w * f)), max(1, round(h * f))
    if interp is None:
        interp = cv2.INTER_AREA if f < 1 else cv2.INTER_LINEAR
    return cv2.resize(img, (nw, nh), interpolation=interp), nw / w


def back_to_tile(arr, h, w, nearest=False):
    """Resize a 2D model-resolution array back to the input tile's h x w."""
    if arr.shape[:2] == (h, w):
        return arr
    interp = cv2.INTER_NEAREST if nearest else cv2.INTER_LINEAR
    return cv2.resize(arr.astype(np.float32), (w, h), interpolation=interp)


def save_outputs(out_dir, tile_id, prob, mask):
    """prob: float 0..1 at input-tile resolution -> probs/<id>.npy (float16).
    mask: bool -> masks/<id>.png (0/255)."""
    os.makedirs(os.path.join(out_dir, "probs"), exist_ok=True)
    os.makedirs(os.path.join(out_dir, "masks"), exist_ok=True)
    np.save(os.path.join(out_dir, "probs", tile_id + ".npy"), prob.astype(np.float16))
    Image.fromarray((mask.astype(np.uint8) * 255)).save(os.path.join(out_dir, "masks", tile_id + ".png"))


def write_csv(path, rows, fields):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow(r)


def write_meta(out_dir, meta):
    meta = dict(meta)
    meta["python"] = sys.version.split()[0]
    meta["platform"] = platform.platform()
    meta["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    with open(os.path.join(out_dir, "run_meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, default=str)


def components(mask, min_px=1):
    """Connected components of a bool mask -> list of dicts (det_id, area_px, bbox)."""
    n, lab, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
    out = []
    for i in range(1, n):
        x, y, w, h, a = stats[i]
        if a >= min_px:
            out.append(dict(label_img_id=i, area_px=int(a), x0=int(x), y0=int(y), x1=int(x + w), y1=int(y + h)))
    return out, lab


def save_viz(path, img, prob, mask, title, gt=None, model_view=None):
    """Side by side: input tile, probability map, mask outline over input, optional GT."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    panels = [("input", img, None)]
    if model_view is not None:
        panels.append(("what the model saw", model_view, None))
    panels.append(("probability / score", prob, "magma"))
    ov = img.copy()
    edge = cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8)) > 0
    ov[mask] = (0.55 * ov[mask] + 0.45 * np.array([255, 0, 255])).astype(np.uint8)
    ov[edge] = [255, 0, 255]
    panels.append(("predicted mask", ov, None))
    if gt is not None:
        g = img.copy()
        g[gt] = (0.55 * g[gt] + 0.45 * np.array([0, 255, 0])).astype(np.uint8)
        panels.append(("ground truth (Jiang 2021)", g, None))
    fig, axs = plt.subplots(1, len(panels), figsize=(3.2 * len(panels), 3.6))
    for ax, (t, a, cmap) in zip(axs, panels):
        if cmap:
            ax.imshow(a, cmap=cmap, vmin=0, vmax=1, interpolation="nearest")
        else:
            ax.imshow(a, interpolation="nearest")
        ax.set_title(t, fontsize=9)
        ax.axis("off")
    fig.suptitle(title, fontsize=9)
    fig.tight_layout()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=110)
    plt.close(fig)


def load_gt(gt_dir, tile_id, h, w):
    if not gt_dir:
        return None
    p = os.path.join(gt_dir, tile_id + ".png")
    if not os.path.exists(p):
        return None
    g = np.array(Image.open(p).convert("L")) > 0
    return back_to_tile(g.astype(np.float32), h, w, nearest=True) > 0.5
