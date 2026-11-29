"""Level 5 model, training loop, sliding-window inference and scoring helpers.

Kept short on purpose. The training loop is the same shape as Levels 1 and 2 (forward,
loss, backward, step), with two additions: every batch is half PV and half not-PV
(the class-imbalance fix), and the model is checked on validation patches every
few dozen steps, keeping the copy with the lowest validation loss (early stopping).
"""
from __future__ import annotations

import copy
import math
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
import torchvision

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import evaluate as ev  # noqa: E402
import level5_data as L  # noqa: E402

IMAGENET_MEAN = [0.485, 0.456, 0.406]
IMAGENET_STD = [0.229, 0.224, 0.225]
INPUT_PX = 96            # 32 px patches are enlarged 3x before ResNet18 sees them
STRIDE = 8               # sliding window step, pixels (2.4 m)
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"


# ---------------------------------------------------------------- model
class GlobalMean(nn.Module):
    def forward(self, x):
        return x.mean(dim=(2, 3), keepdim=True)


class PatchNet(nn.Module):
    """ImageNet ResNet18 with a one-logit head. Takes uint8 patches N x 32 x 32 x 3."""

    def __init__(self):
        super().__init__()
        self.backbone = torchvision.models.resnet18(weights="IMAGENET1K_V1")
        self.backbone.fc = nn.Linear(512, 1)
        # average over the image with a plain mean: same result as ResNet's own pooling layer,
        # but its backward pass is deterministic on the GPU, so reruns give the same numbers
        self.backbone.avgpool = GlobalMean()
        self.register_buffer("mean", torch.tensor(IMAGENET_MEAN).view(1, 3, 1, 1))
        self.register_buffer("std", torch.tensor(IMAGENET_STD).view(1, 3, 1, 1))

    def forward(self, x):                      # x: uint8, N x H x W x 3
        x = x.permute(0, 3, 1, 2).float() / 255.0
        x = F.interpolate(x, size=(INPUT_PX, INPUT_PX), mode="bilinear", align_corners=False)
        x = ((x - self.mean) / self.std).contiguous()    # plain memory layout: much faster on this GPU
        return self.backbone(x).squeeze(1)


def flip_rotate(xb):
    """One of the 8 rotate/flip versions per patch, chosen at random (as in Level 2)."""
    k = torch.randint(0, 4, (len(xb),), device=xb.device)
    flip = torch.rand(len(xb), device=xb.device) < 0.5
    out = xb.clone()
    for kk in range(4):
        for f in (False, True):
            sel = (k == kk) & (flip == f)
            if sel.any():
                t = torch.rot90(xb[sel], kk, dims=(1, 2))
                out[sel] = torch.flip(t, dims=(2,)) if f else t
    return out


# ---------------------------------------------------------------- scoring patches
@torch.no_grad()
def predict(model, X, bs=1024):
    model.eval()
    out = []
    for i in range(0, len(X), bs):
        xb = torch.as_tensor(X[i:i + bs]).to(DEVICE)
        with torch.autocast(DEVICE, enabled=DEVICE == "cuda"):
            out.append(torch.sigmoid(model(xb).float()).cpu())
    return torch.cat(out).numpy() if out else np.zeros(0, np.float32)


def average_precision(y, p):
    """Area under the precision-recall curve over patches (no threshold needed)."""
    order = np.argsort(-p)
    y = np.asarray(y)[order]
    tp = np.cumsum(y)
    prec = tp / np.arange(1, len(y) + 1)
    return float((prec * y).sum() / max(1, y.sum()))


# ---------------------------------------------------------------- training
def val_scores(model, val_groups):
    """Validation loss with each group counting equally (PV, hard negatives, random negatives),
    so 2,000 easy random patches cannot drown out a few dozen PV ones. Also the patch AP."""
    losses, ys, ps = [], [], []
    for X, label in val_groups.values():
        if len(X) == 0:
            continue
        p = np.clip(predict(model, X), 1e-6, 1 - 1e-6)
        losses.append(float(-np.mean(np.log(p) if label == 1 else np.log(1 - p))))
        ys.append(np.full(len(X), label))
        ps.append(p)
    return float(np.mean(losses)), average_precision(np.concatenate(ys), np.concatenate(ps))


def train(model, pos, neg, val_groups, steps=600, lr=3e-4, bs=128, hard=None, hard_share=0.25,
          pos_share=0.25, eval_every=100, select=None, seed=0, log=print):
    """Each batch is pos_share positives and the rest negatives, of which hard_share are hard
    negatives (if any). With pos_share=0.5 the batches are balanced. Positives are drawn with replacement, so each one is seen many times, each time
    in a random rotation/flip. val_groups: {name: (uint8 patches, label)}.

    Every eval_every steps the model is checked. If select is given (a function model ->
    number, higher is better) the copy with the best select score is kept, ties going to the
    lower validation loss; otherwise the copy with the lowest validation loss is kept.
    Returns that copy and a history."""
    g = torch.Generator().manual_seed(seed)
    torch.manual_seed(seed)
    model = model.to(DEVICE)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, steps)
    scaler = torch.amp.GradScaler(enabled=DEVICE == "cuda")
    pos_t, neg_t = torch.as_tensor(pos), torch.as_tensor(neg)
    hard_t = torch.as_tensor(hard) if hard is not None and len(hard) else None
    n_pos = int(round(bs * pos_share))
    n_hard = int(round((bs - n_pos) * hard_share)) if hard_t is not None else 0
    n_rand = bs - n_pos - n_hard
    y = torch.cat([torch.ones(n_pos), torch.zeros(bs - n_pos)]).to(DEVICE)
    hist = {"step": [], "train_loss": [], "val_loss": [], "val_ap": [], "val_select": []}
    best, best_key, run_loss, t0 = None, None, 0.0, time.time()
    for step in range(1, steps + 1):
        model.train()
        parts = [pos_t[torch.randint(len(pos_t), (n_pos,), generator=g)],
                 neg_t[torch.randint(len(neg_t), (n_rand,), generator=g)]]
        if n_hard:
            parts.append(hard_t[torch.randint(len(hard_t), (n_hard,), generator=g)])
        xb = flip_rotate(torch.cat(parts).to(DEVICE))
        with torch.autocast(DEVICE, enabled=DEVICE == "cuda"):
            loss = F.binary_cross_entropy_with_logits(model(xb).float(), y)
        opt.zero_grad()
        scaler.scale(loss).backward()
        scaler.step(opt)
        scaler.update()
        sched.step()
        run_loss += loss.item()
        if step % eval_every == 0:
            vl, ap = val_scores(model, val_groups)
            hist["step"].append(step)
            hist["train_loss"].append(run_loss / eval_every)
            hist["val_loss"].append(vl)
            hist["val_ap"].append(ap)
            sel = float(select(model)) if select is not None else -vl
            hist["val_select"].append(sel)
            run_loss = 0.0
            key = (sel, -vl)
            if best_key is None or key > best_key:
                best_key, best = key, copy.deepcopy(model.state_dict())
                hist["best_step"] = step
    model.load_state_dict(best)
    k = hist["step"].index(hist["best_step"])
    hist.update(best_val_loss=hist["val_loss"][k], best_val_select=hist["val_select"][k],
                seconds=time.time() - t0)
    if log:
        what = "validation F1" if select is not None else "minus validation loss"
        log(f"  {steps} steps in {hist['seconds']:.0f} s; kept step {hist['best_step']} "
            f"({what} {hist['best_val_select']:.3f}, validation loss {hist['best_val_loss']:.3f})")
    return model, hist


# ---------------------------------------------------------------- sliding window
@torch.no_grad()
def prob_raster(model, site, where, blank=None, bs=2048):
    """Slide the classifier over the site with a STRIDE-pixel step and return an evaluate.Raster.

    Each 32 px window is centred on an 8 x 8 px block (2.4 m), and its probability is given to
    that block. So the raster has 2.4 m pixels, starts at the same top-left corner as the 0.3 m
    mosaic, and is in UTM 44N, which is all evaluate.Raster needs.

    where: H x W bool, the 0.3 m pixels to cover (windows are run only where needed).
    blank: H x W bool, pixels to hide (set to 0, like the mosaic border) before any window
           sees them. Used to keep test-half pixels out of the validation run.
    """
    model.eval()
    H, W = site.valid.shape
    nbi, nbj = math.ceil(H / STRIDE), math.ceil(W / STRIDE)
    ctx = (L.PATCH - STRIDE) // 2                                  # 12 px of context each side
    img = site.rgb.copy()
    if blank is not None:
        img[blank] = 0
    pad = np.zeros((nbi * STRIDE + 2 * ctx, nbj * STRIDE + 2 * ctx, 3), np.uint8)
    pad[ctx:ctx + H, ctx:ctx + W] = img
    vpad = np.zeros((nbi * STRIDE, nbj * STRIDE), bool)
    vpad[:H, :W] = site.valid & (~blank if blank is not None else True)
    wpad = np.zeros_like(vpad)
    wpad[:H, :W] = where
    vblk = vpad.reshape(nbi, STRIDE, nbj, STRIDE).mean(axis=(1, 3))
    need = (wpad & vpad).reshape(nbi, STRIDE, nbj, STRIDE).any(axis=(1, 3))
    bi, bj = np.nonzero(need)
    img_t = torch.as_tensor(pad).to(DEVICE)
    ar = torch.arange(L.PATCH, device=DEVICE)
    prob = np.zeros((nbi, nbj), np.float32)
    for i in range(0, len(bi), bs):
        r = torch.as_tensor(bi[i:i + bs] * STRIDE, device=DEVICE)
        c = torch.as_tensor(bj[i:i + bs] * STRIDE, device=DEVICE)
        rows = (r[:, None] + ar)[:, :, None]                       # N x 32 x 1
        cols = (c[:, None] + ar)[:, None, :]                       # N x 1 x 32
        xb = img_t[rows, cols]                                     # N x 32 x 32 x 3
        with torch.autocast(DEVICE, enabled=DEVICE == "cuda"):
            p = torch.sigmoid(model(xb).float())
        prob[bi[i:i + bs], bj[i:i + bs]] = p.cpu().numpy()
    return ev.Raster(prob=prob, valid=vblk >= 0.5, x0=site.x0, y0=site.y0, px=site.px * STRIDE), len(bi)


# ---------------------------------------------------------------- scoring
def checked_reference(ras, checks):
    """Reference objects for evaluate.inherit_verify, made from the owner's checked items:
    a disc per item (radius from its area, at least 1.5 m). Returns (ref_lab, verify)."""
    H, W = ras.prob.shape
    ref = np.zeros((H, W), np.int32)
    verify = {}
    yy, xx = np.mgrid[0:H, 0:W]
    ce = ras.x0 + (xx + 0.5) * ras.px
    cn = ras.y0 - (yy + 0.5) * ras.px
    for k, it in enumerate(checks, 1):
        rad = max(1.5, math.sqrt(it["area_m2"] / math.pi))
        r, c = ras.to_px(it["easting"], it["northing"])
        i0, i1 = max(0, int(r - rad / ras.px) - 1), min(H, int(r + rad / ras.px) + 2)
        j0, j1 = max(0, int(c - rad / ras.px) - 1), min(W, int(c + rad / ras.px) + 2)
        sub = np.hypot(ce[i0:i1, j0:j1] - it["easting"], cn[i0:i1, j0:j1] - it["northing"]) <= rad
        ref[i0:i1, j0:j1][sub] = k
        if 0 <= int(r) < H and 0 <= int(c) < W:
            ref[int(r), int(c)] = k                                   # never smaller than one pixel
        verify[k] = it["label"]
    return ref, verify


def region_marks(ras, site, cells, marks):
    return [m for m in marks if ev.mark_in_domain(ras, site.grid, cells, m)]


def score_at(ras, site, cells, marks, ref, thr):
    """evaluate.objects + inherit_verify + score for one threshold, plus recall by tag."""
    dom = ev.domain_mask(ras, site.grid, cells)
    mk = region_marks(ras, site, cells, marks)
    lab, keep = ev.objects(ras, thr, dom)
    s = ev.score(ras, lab, keep, mk, ev.DEFAULT_BUFFER_M, ev.inherit_verify(lab, keep, ref[0], ref[1]))
    s["by_tag"] = recall_by_tag(ras, lab, keep, mk)
    s["threshold"] = thr
    return s


def sweep(ras, site, cells, marks, ref, thresholds=ev.DEFAULT_THRESHOLDS):
    dom = ev.domain_mask(ras, site.grid, cells)
    mk = region_marks(ras, site, cells, marks)
    rows = []
    for t in thresholds:
        lab, keep = ev.objects(ras, t, dom)
        s = ev.score(ras, lab, keep, mk, ev.DEFAULT_BUFFER_M, ev.inherit_verify(lab, keep, ref[0], ref[1]))
        rows.append({"threshold": t, **s})
    return rows


def val_f1_selector(site, labels, roles, roles_px):
    """A select function for train(): run the model over the validation blocks (test-half
    pixels hidden) and return the best object-level F1 over the threshold sweep."""
    cells = {c for c, r in roles.items() if r == "val"}

    def select(model):
        ras, _ = prob_raster(model, site, roles_px == L.ROLE_CODE["val"], blank=roles_px == L.ROLE_CODE["test"])
        rows = sweep(ras, site, cells, labels.score_marks, checked_reference(ras, labels.checks))
        return max(r["f1"] if r["f1"] == r["f1"] else 0.0 for r in rows)
    return select


def pick_threshold(rows):
    """Best F1; ties go to the lower threshold (as src/heldout.py)."""
    f = [(r["f1"] if r["f1"] == r["f1"] else -1, -r["threshold"]) for r in rows]
    return rows[int(max(range(len(rows)), key=lambda i: f[i]))]["threshold"]


def recall_by_tag(ras, lab, keep, marks_in):
    """Installations found per owner tag (typical, small, ...)."""
    hits = ev.match_marks(ras, lab, keep, marks_in, ev.DEFAULT_BUFFER_M)
    inst = {}
    for m, h in zip(marks_in, hits):
        if m["object"] != "pv":
            continue
        o = m.get("oid")
        tag, found = inst.get(o, (m.get("inst_tag"), False))
        inst[o] = (tag, found or h > 0)
    out = {}
    for tag, found in inst.values():
        n, k = out.get(tag, (0, 0))
        out[tag] = (n + 1, k + int(found))
    return out


# ---------------------------------------------------------------- the frozen zero-shot runs
def zero_shot_heldout(site, labels, roles_by_fold, runs):
    """Re-score the frozen zero-shot runs on the same test halves, at the thresholds that
    src/heldout.py chose (read from reports/eval/heldout.csv, which is not modified), to get
    the counts behind each row plus recall by tag and false positives by category.

    roles_by_fold: {fold name: roles dict}; runs: names from src/verify.py RUNS."""
    import csv
    import verify as vf
    with open(ROOT / "reports/eval/heldout.csv", encoding="utf-8") as f:
        frozen = list(csv.DictReader(f))
    out = []
    for name in runs:
        prob, post, ref_thr = vf.RUNS[name]
        ras = ev.load_raster(prob)
        postf = ev.get_post(post)
        verify = ev.load_verify([ROOT / f"data/labels/verify_{name}.csv"])
        for fold, roles in roles_by_fold.items():
            cells = {c for c, r in roles.items() if r == "test"}
            test_half = next(L.half_of(site.grid[c]) for c in cells)
            row = next(r for r in frozen if r["run"] == name and int(r["test_half"]) == test_half)
            thr = float(row["threshold"])
            dom = ev.domain_mask(ras, site.grid, cells)
            mk = region_marks(ras, site, cells, labels.score_marks)
            ref_lab, _ = ev.objects(ras, ref_thr, dom, postf)
            lab, keep = ev.objects(ras, thr, dom, postf)
            s = ev.score(ras, lab, keep, mk, ev.DEFAULT_BUFFER_M, ev.inherit_verify(lab, keep, ref_lab, verify))
            s["by_tag"] = recall_by_tag(ras, lab, keep, mk)
            s.update(run=name, fold=fold, threshold=thr, frozen_test_f1=float(row["test_f1"]))
            out.append(s)
    return out
