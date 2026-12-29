"""OroraTech-Style Compact CubeSat Depthwise-Separable Edge CNN (`EdgeFireNet`) with INT8 & SEU Audit.

Matches real CubeSat edge NPU / Jetson wildfire segmentation architectures (depthwise-separable
MobileNet-UNet, ~59.6K params, ~238 KB FP32 / ~59.6 KB INT8 SRAM). Trains strictly on official
`Sen2Fire` `train.txt` (scene1 + scene2) using fire-balanced 256x256 crops and global batch
BCE+Dice loss (eliminating empty-tile collapse on 89.5% background patches), calibrates
thresholds strictly on `val.txt` (scene3) at native 512x512, and evaluates blind on `test.txt`
(scene4) at native 512x512 under FP32, INT8-sim, and LEO SRAM SEU bit-flip fault injection.
"""

from __future__ import annotations

import copy
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from scipy.ndimage import uniform_filter


class DSConvBNReLU(nn.Module):
    """Depthwise-separable 3x3 + 1x1 block (standard CubeSat / MobileNet edge NPU primitive)."""

    def __init__(self, c_in: int, c_out: int, stride: int = 1):
        super().__init__()
        self.block = nn.Sequential(
            nn.Conv2d(c_in, c_in, kernel_size=3, stride=stride, padding=1, groups=c_in, bias=False),
            nn.BatchNorm2d(c_in),
            nn.ReLU(inplace=True),
            nn.Conv2d(c_in, c_out, kernel_size=1, stride=1, padding=0, bias=False),
            nn.BatchNorm2d(c_out),
            nn.ReLU(inplace=True),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.block(x)


class EdgeFireNet(nn.Module):
    """Compact CubeSat-budget MobileNet-UNet (~59.6K params, ~238 KB FP32 / ~59.6 KB INT8 SRAM)."""

    def __init__(self, in_channels: int = 13):
        super().__init__()
        self.stem = nn.Sequential(
            nn.Conv2d(in_channels, 24, kernel_size=3, stride=2, padding=1, bias=False),
            nn.BatchNorm2d(24),
            nn.ReLU(inplace=True),
            DSConvBNReLU(24, 24, stride=1),
        )
        self.enc2 = nn.Sequential(DSConvBNReLU(24, 48, stride=2), DSConvBNReLU(48, 48, stride=1))
        self.enc3 = nn.Sequential(DSConvBNReLU(48, 80, stride=2), DSConvBNReLU(80, 80, stride=1))
        self.enc4 = nn.Sequential(DSConvBNReLU(80, 96, stride=2), DSConvBNReLU(96, 96, stride=1))
        self.dec3 = DSConvBNReLU(96 + 80, 64, stride=1)
        self.dec2 = DSConvBNReLU(64 + 48, 32, stride=1)
        self.dec1 = DSConvBNReLU(32 + 24, 24, stride=1)
        self.head = nn.Conv2d(24, 1, kernel_size=1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        e1 = self.stem(x)                                              # (B, 24, H/2, W/2)
        e2 = self.enc2(e1)                                             # (B, 48, H/4, W/4)
        e3 = self.enc3(e2)                                             # (B, 80, H/8, W/8)
        e4 = self.enc4(e3)                                             # (B, 96, H/16, W/16)
        u3 = F.interpolate(e4, size=e3.shape[-2:], mode="bilinear", align_corners=False)
        d3 = self.dec3(torch.cat([u3, e3], dim=1))
        u2 = F.interpolate(d3, size=e2.shape[-2:], mode="bilinear", align_corners=False)
        d2 = self.dec2(torch.cat([u2, e2], dim=1))
        u1 = F.interpolate(d2, size=e1.shape[-2:], mode="bilinear", align_corners=False)
        d1 = self.dec1(torch.cat([u1, e1], dim=1))
        logits_half = self.head(d1)
        return F.interpolate(logits_half, size=x.shape[-2:], mode="bilinear", align_corners=False)


def count_model_bytes(model: nn.Module) -> Dict[str, int]:
    n_params = sum(p.numel() for p in model.parameters())
    return {
        "num_parameters": int(n_params),
        "fp32_sram_bytes": int(n_params * 4),
        "int8_sram_bytes": int(n_params),
    }


def quantize_model_int8_sim(model: nn.Module) -> nn.Module:
    """Symmetric per-tensor INT8 weight quantization simulation (OroraTech TensorRT/NPU edge path)."""
    q_model = copy.deepcopy(model).eval()
    with torch.no_grad():
        for name, p in q_model.named_parameters():
            if "weight" in name and p.ndim >= 2:
                max_abs = float(p.abs().max().item())
                if max_abs > 0.0:
                    scale = max_abs / 127.0
                    q = torch.clamp(torch.round(p / scale), -127, 127)
                    p.copy_(q * scale)
    return q_model


def inject_sram_seu_bitflips(
    model: nn.Module,
    ber: float = 1e-4,
    seed: int = 20261229,
) -> Tuple[nn.Module, int]:
    """Inject genuine LEO radiation Single-Event Upset (SEU) bit-flips into FP32 weight SRAM."""
    rng = np.random.default_rng(seed)
    faulty = copy.deepcopy(model).eval()
    total_flips = 0
    with torch.no_grad():
        for p in faulty.parameters():
            arr = p.detach().cpu().numpy().astype(np.float32, copy=True)
            u32 = arr.view(np.uint32).ravel()
            n_bits = u32.size * 32
            n_flips = int(rng.binomial(n_bits, ber))
            if n_flips > 0:
                bit_positions = rng.choice(n_bits, size=n_flips, replace=False)
                for bp in bit_positions:
                    word_i = int(bp // 32)
                    bit_i = int(bp % 32)
                    u32[word_i] ^= np.uint32(1 << bit_i)
                total_flips += n_flips
            corrupted = u32.view(np.float32).reshape(arr.shape)
            corrupted = np.nan_to_num(corrupted, nan=0.0, posinf=1e6, neginf=-1e6)
            p.copy_(torch.from_numpy(corrupted))
    return faulty, total_flips


def _global_batch_bce_dice_loss(
    logits: torch.Tensor, targets: torch.Tensor, pos_weight: float = 4.0
) -> torch.Tensor:
    """Batch-level weighted BCE + batch-global Soft Dice (immune to empty-patch Dice collapse)."""
    bce = F.binary_cross_entropy_with_logits(
        logits,
        targets,
        pos_weight=torch.tensor([pos_weight], device=logits.device, dtype=logits.dtype),
    )
    probs = torch.sigmoid(logits)
    inter = (probs * targets).sum()
    denom = probs.sum() + targets.sum() + 1.0
    dice = 1.0 - (2.0 * inter + 1.0) / denom
    return 0.45 * bce + 0.55 * dice


@dataclass
class EdgeCNNBundle:
    model_fp32: EdgeFireNet
    model_int8: EdgeFireNet
    band_mean: np.ndarray
    band_std: np.ndarray
    pix_thresh: float
    patch_thresh: float
    train_seconds: float
    mem_stats: Dict[str, int]

    def _norm(self, patch_13: np.ndarray) -> torch.Tensor:
        x = (patch_13 - self.band_mean[:, None, None]) / self.band_std[:, None, None]
        return torch.from_numpy(x.astype(np.float32, copy=False)).unsqueeze(0)

    def predict_patch(
        self,
        patch_13: np.ndarray,
        model: nn.Module | None = None,
    ) -> Tuple[float, np.ndarray]:
        m = self.model_fp32 if model is None else model
        with torch.no_grad():
            logits = m(self._norm(patch_13))
            prob = torch.sigmoid(logits)[0, 0].cpu().numpy().astype(np.float32)
        prob = np.nan_to_num(prob, nan=0.0, posinf=1.0, neginf=0.0)
        sm = uniform_filter(prob, size=3, mode="nearest")
        patch_score = float(0.55 * np.percentile(sm, 99.85) + 0.45 * np.max(sm))
        return patch_score, prob


def _sample_balanced_crop_batch(
    X_tr: np.ndarray,
    Y_tr: np.ndarray,
    fire_idx: np.ndarray,
    bg_idx: np.ndarray,
    batch_size: int,
    crop_size: int,
    rng: np.random.Generator,
) -> Tuple[np.ndarray, np.ndarray]:
    """Sample 50% fire-containing patches and 50% background patches with random 256x256 crops + flips."""
    half = batch_size // 2
    chosen_f = rng.choice(fire_idx, size=half, replace=True)
    chosen_b = rng.choice(bg_idx, size=batch_size - half, replace=True)
    chosen = np.concatenate([chosen_f, chosen_b])
    rng.shuffle(chosen)

    xb = np.empty((batch_size, X_tr.shape[1], crop_size, crop_size), dtype=np.float32)
    yb = np.empty((batch_size, 1, crop_size, crop_size), dtype=np.float32)
    H, W = X_tr.shape[2], X_tr.shape[3]
    max_y, max_x = H - crop_size, W - crop_size

    for bi, idx in enumerate(chosen):
        y_full = Y_tr[idx, 0]
        if np.any(y_full > 0.5) and rng.random() < 0.80:
            # Fire-centered jittered crop so active fire front appears cleanly in crop
            ys, xs = np.where(y_full > 0.5)
            pick = int(rng.integers(0, len(ys)))
            cy, cx = int(ys[pick]), int(xs[pick])
            y0 = int(np.clip(cy - crop_size // 2 + int(rng.integers(-64, 65)), 0, max_y))
            x0 = int(np.clip(cx - crop_size // 2 + int(rng.integers(-64, 65)), 0, max_x))
        else:
            y0 = int(rng.integers(0, max_y + 1))
            x0 = int(rng.integers(0, max_x + 1))

        xc = X_tr[idx, :, y0 : y0 + crop_size, x0 : x0 + crop_size]
        yc = Y_tr[idx, :, y0 : y0 + crop_size, x0 : x0 + crop_size]
        if rng.random() < 0.5:
            xc = xc[:, :, ::-1]
            yc = yc[:, :, ::-1]
        if rng.random() < 0.5:
            xc = xc[:, ::-1, :]
            yc = yc[:, ::-1, :]
        xb[bi] = xc
        yb[bi] = yc

    return xb, yb


def train_edge_cnn_baseline(
    train_paths: List[str],
    val_patches: List[np.ndarray],
    val_masks: List[np.ndarray],
    load_fn,
    epochs: int = 16,
    steps_per_epoch: int = 40,
    batch_size: int = 16,
    crop_size: int = 256,
    lr: float = 3e-3,
    seed: int = 20261229,
) -> EdgeCNNBundle:
    """Train strong MobileNet-UNet EdgeFireNet on train.txt (fire-balanced 256x256 crops),
    calibrate thresholds on native 512x512 val.txt (scene3).
    """
    torch.manual_seed(seed)
    np.random.seed(seed)
    t0 = time.perf_counter()

    print(f"[EdgeCNN] Parallel-loading {len(train_paths)} train patches into RAM ...", flush=True)
    with ThreadPoolExecutor(max_workers=20) as ex:
        loaded_tr = list(ex.map(load_fn, train_paths))

    sum_c = np.zeros(13, dtype=np.float64)
    sq_c = np.zeros(13, dtype=np.float64)
    n_px = 0
    for x, _ in loaded_tr:
        xs = x[:, ::4, ::4].astype(np.float64)
        sum_c += xs.sum(axis=(1, 2))
        sq_c += (xs * xs).sum(axis=(1, 2))
        n_px += xs.shape[1] * xs.shape[2]
    band_mean = (sum_c / n_px).astype(np.float32)
    band_std = np.sqrt(np.maximum(sq_c / n_px - band_mean.astype(np.float64) ** 2, 1e-6)).astype(np.float32)

    X_tr = np.empty((len(loaded_tr), 13, 512, 512), dtype=np.float32)
    Y_tr = np.empty((len(loaded_tr), 1, 512, 512), dtype=np.float32)
    fire_flags = np.zeros(len(loaded_tr), dtype=bool)
    for i, (x, y) in enumerate(loaded_tr):
        X_tr[i] = (x - band_mean[:, None, None]) / band_std[:, None, None]
        ym = (y > 0)
        Y_tr[i, 0] = ym.astype(np.float32)
        fire_flags[i] = bool(np.any(ym))
    del loaded_tr

    fire_idx = np.where(fire_flags)[0]
    bg_idx = np.where(~fire_flags)[0]
    print(
        f"[EdgeCNN] Train fire patches: {len(fire_idx)}, bg patches: {len(bg_idx)} | "
        f"load_s={time.perf_counter()-t0:.1f}s",
        flush=True,
    )

    X_val = np.empty((len(val_patches), 13, 512, 512), dtype=np.float32)
    Y_val = np.empty((len(val_patches), 512, 512), dtype=np.uint8)
    for i, (x, y) in enumerate(zip(val_patches, val_masks)):
        X_val[i] = (x - band_mean[:, None, None]) / band_std[:, None, None]
        Y_val[i] = (y > 0).astype(np.uint8)

    model = EdgeFireNet(in_channels=13)
    print(f"[EdgeCNN] Model footprint: {count_model_bytes(model)}", flush=True)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)

    rng = np.random.default_rng(seed)
    best_val_f1 = -1.0
    best_state = copy.deepcopy(model.state_dict())

    for ep in range(1, epochs + 1):
        ep_t0 = time.perf_counter()
        model.train()
        loss_sum = 0.0
        for _ in range(steps_per_epoch):
            xb_np, yb_np = _sample_balanced_crop_batch(X_tr, Y_tr, fire_idx, bg_idx, batch_size, crop_size, rng)
            opt.zero_grad(set_to_none=True)
            logits = model(torch.from_numpy(xb_np))
            loss = _global_batch_bce_dice_loss(logits, torch.from_numpy(yb_np), pos_weight=4.0)
            loss.backward()
            opt.step()
            loss_sum += float(loss.item())
        sched.step()

        # Validate every 2 epochs (and final epoch) at native 512x512
        if ep % 2 == 0 or ep == epochs:
            model.eval()
            tp = fp = fn = 0
            with torch.no_grad():
                for s in range(0, len(val_patches), 16):
                    xb = torch.from_numpy(X_val[s : s + 16])
                    pr = (torch.sigmoid(model(xb))[:, 0].numpy() >= 0.5)
                    yt = Y_val[s : s + 16] > 0
                    tp += int(np.sum(pr & yt))
                    fp += int(np.sum(pr & (~yt)))
                    fn += int(np.sum((~pr) & yt))
            val_f1 = (2.0 * tp) / max(2 * tp + fp + fn, 1)
            if val_f1 > best_val_f1:
                best_val_f1 = val_f1
                best_state = copy.deepcopy(model.state_dict())
            print(
                f"[EdgeCNN] Epoch {ep:02d}/{epochs} | loss={loss_sum/steps_per_epoch:.4f} | "
                f"val_pix_F1@0.5={val_f1:.4f} (best={best_val_f1:.4f}) | {time.perf_counter()-ep_t0:.1f}s",
                flush=True,
            )
        else:
            print(
                f"[EdgeCNN] Epoch {ep:02d}/{epochs} | loss={loss_sum/steps_per_epoch:.4f} | {time.perf_counter()-ep_t0:.1f}s",
                flush=True,
            )

    model.load_state_dict(best_state)
    model.eval()

    # Calibrate exact native 512x512 pixel & patch thresholds strictly on val.txt (scene3)
    val_pix_p = []
    val_pix_t = []
    val_patch_s = []
    val_patch_y = (Y_val.sum(axis=(1, 2)) > 0)
    with torch.no_grad():
        for s in range(0, len(val_patches), 16):
            e = min(len(val_patches), s + 16)
            xb = torch.from_numpy(X_val[s:e])
            prs = torch.sigmoid(model(xb))[:, 0].numpy().astype(np.float32)
            for j in range(e - s):
                pr = prs[j]
                sm = uniform_filter(pr, size=3, mode="nearest")
                val_patch_s.append(float(0.55 * np.percentile(sm, 99.85) + 0.45 * np.max(sm)))
                val_pix_p.append(pr[::2, ::2].ravel())
                val_pix_t.append(Y_val[s + j, ::2, ::2].ravel() > 0)

    p_flat = np.concatenate(val_pix_p)
    t_flat = np.concatenate(val_pix_t)
    best_pf1, best_pth = -1.0, 0.5
    for th in np.linspace(0.20, 0.92, 19):
        pr = p_flat >= th
        tp = int(np.sum(pr & t_flat))
        fp = int(np.sum(pr & (~t_flat)))
        fn = int(np.sum((~pr) & t_flat))
        f1 = (2.0 * tp) / max(2 * tp + fp + fn, 1)
        if f1 > best_pf1:
            best_pf1 = f1
            best_pth = float(th)

    ps_arr = np.array(val_patch_s, dtype=np.float64)
    best_tf1, best_tth = -1.0, 0.5
    for th in np.linspace(0.15, 0.95, 17):
        pr = ps_arr >= th
        tp = int(np.sum(pr & val_patch_y))
        fp = int(np.sum(pr & (~val_patch_y)))
        fn = int(np.sum((~pr) & val_patch_y))
        f1 = (2.0 * tp) / max(2 * tp + fp + fn, 1)
        if f1 > best_tf1:
            best_tf1 = f1
            best_tth = float(th)

    print(
        f"[EdgeCNN] Calibrated on val (scene3): best_val_pix_F1={best_pf1:.4f} (@{best_pth:.2f}), "
        f"best_val_patch_F1={best_tf1:.4f} (@{best_tth:.2f})",
        flush=True,
    )

    del X_tr, Y_tr, X_val, Y_val
    model_int8 = quantize_model_int8_sim(model)
    return EdgeCNNBundle(
        model_fp32=model,
        model_int8=model_int8,
        band_mean=band_mean,
        band_std=band_std,
        pix_thresh=best_pth,
        patch_thresh=best_tth,
        train_seconds=time.perf_counter() - t0,
        mem_stats=count_model_bytes(model),
    )
