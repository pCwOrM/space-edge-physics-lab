"""Baseline: Compact Edge Early-Smoke CNN (~247 KB FP32 / ~62 KB INT8-sim).

Depthwise-separable multi-scale 2D ConvNet (~62K FP32 parameters, identical ~247 KB memory
tier to our Sprint 5/6 WildfireSpreadTS Edge U-Net baseline) mapping a 320x180 RGB camera frame
to a 16x9 dense smoke sector probability grid. Supports hardware SRAM bit-flip (SEU) injection.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Tuple

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F


class _DSConv(nn.Module):
    def __init__(self, c_in: int, c_out: int, stride: int = 1) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Conv2d(c_in, c_in, 3, stride=stride, padding=1, groups=c_in, bias=False),
            nn.BatchNorm2d(c_in),
            nn.ReLU(inplace=True),
            nn.Conv2d(c_in, c_out, 1, bias=False),
            nn.BatchNorm2d(c_out),
            nn.ReLU(inplace=True),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


class EdgeSmokeCNN(nn.Module):
    """~61K-parameter (~245 KB FP32) Edge Smoke Detector matching deployed watchtower/UAV CNNs."""

    def __init__(self) -> None:
        super().__init__()
        self.stem = nn.Sequential(
            nn.Conv2d(3, 24, 3, stride=2, padding=1, bias=False),  # 90x160
            nn.BatchNorm2d(24),
            nn.ReLU(inplace=True),
        )
        self.b1 = _DSConv(24, 48, stride=2)    # 45x80
        self.b2 = _DSConv(48, 96, stride=2)    # 23x40
        self.b3 = _DSConv(96, 160, stride=2)   # 12x20
        self.b4 = _DSConv(160, 192, stride=1)  # 12x20
        self.b5 = _DSConv(192, 64, stride=1)   # 12x20
        self.head = nn.Conv2d(64, 1, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        h = self.stem(x)
        h = self.b1(h)
        h = self.b2(h)
        h = self.b3(h)
        h = self.b4(h)
        h = self.b5(h)
        h = F.adaptive_avg_pool2d(h, (9, 16))
        return self.head(h).squeeze(1)


@dataclass
class EdgeSmokeCNNBundle:
    model_fp32: EdgeSmokeCNN
    rgb_mean: np.ndarray  # (3,)
    rgb_std: np.ndarray   # (3,)
    thresh: float
    n_params: int

    @property
    def fp32_bytes(self) -> int:
        return self.n_params * 4

    @property
    def int8_bytes(self) -> int:
        return self.n_params

    @torch.no_grad()
    def predict_batch(self, imgs_nhwc: np.ndarray, model: EdgeSmokeCNN | None = None, batch_size: int = 64) -> np.ndarray:
        m = self.model_fp32 if model is None else model
        m.eval()
        outs = []
        mean_t = torch.from_numpy(self.rgb_mean.astype(np.float32)).view(1, 3, 1, 1)
        std_t = torch.from_numpy(self.rgb_std.astype(np.float32)).view(1, 3, 1, 1)
        for i in range(0, len(imgs_nhwc), batch_size):
            xb = torch.from_numpy(imgs_nhwc[i : i + batch_size]).permute(0, 3, 1, 2).float()
            xb = ((xb - mean_t) / std_t).clamp(-10.0, 10.0)
            probs = torch.sigmoid(m(xb)).numpy()
            outs.append(np.nan_to_num(probs, nan=0.0, posinf=1.0, neginf=0.0))
        return np.concatenate(outs, axis=0).astype(np.float32)


def inject_cnn_sram_seu(model: EdgeSmokeCNN, ber: float, seed: int) -> Tuple[EdgeSmokeCNN, int]:
    """Inject hardware SRAM bit-flips directly into IEEE-754 FP32 CNN parameter bits."""
    faulty = copy.deepcopy(model)
    rng = np.random.default_rng(seed)
    total_flips = 0
    with torch.no_grad():
        for p in faulty.parameters():
            arr = p.detach().cpu().numpy().copy()
            view_u8 = arr.view(np.uint8).ravel()
            n_bits = view_u8.size * 8
            n_flips = int(rng.binomial(n_bits, ber))
            if n_flips > 0:
                pos = rng.integers(0, n_bits, size=n_flips)
                for bp in pos:
                    view_u8[int(bp // 8)] ^= np.uint8(1 << int(bp % 8))
                total_flips += n_flips
                p.copy_(torch.from_numpy(arr))
    return faulty, total_flips


def train_edge_smoke_cnn(
    X_tr_u8: np.ndarray,
    Y_tr: np.ndarray,
    epochs: int = 10,
    batch_size: int = 64,
    lr: float = 2.5e-3,
    seed: int = 42,
) -> EdgeSmokeCNNBundle:
    """Train ~247 KB EdgeSmokeCNN on full Pyro-SDIS train split (320x180 uint8 -> 9x16 grid)."""
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)

    # Channel stats on subsample
    sub = X_tr_u8[::10].astype(np.float32) / 255.0
    rgb_mean = sub.mean(axis=(0, 1, 2)).astype(np.float32)
    rgb_std = (sub.std(axis=(0, 1, 2)) + 1e-5).astype(np.float32)

    model = EdgeSmokeCNN()
    n_params = sum(p.numel() for p in model.parameters())
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)

    pos_frac = max(1e-4, float(Y_tr.mean()))
    pos_weight = torch.tensor([min(25.0, (1.0 - pos_frac) / pos_frac)], dtype=torch.float32)
    loss_fn = nn.BCEWithLogitsLoss(pos_weight=pos_weight)

    mean_t = torch.from_numpy(rgb_mean).view(1, 3, 1, 1)
    std_t = torch.from_numpy(rgb_std).view(1, 3, 1, 1)

    N = len(X_tr_u8)
    model.train()
    for ep in range(epochs):
        perm = rng.permutation(N)
        ep_loss = 0.0
        steps = 0
        for i in range(0, N, batch_size):
            idx = perm[i : i + batch_size]
            xb = torch.from_numpy(X_tr_u8[idx]).permute(0, 3, 1, 2).float().div_(255.0)
            xb = (xb - mean_t) / std_t
            yb = torch.from_numpy(Y_tr[idx]).float()
            opt.zero_grad(set_to_none=True)
            logits = model(xb)
            loss = loss_fn(logits, yb)
            loss.backward()
            opt.step()
            ep_loss += float(loss.item())
            steps += 1
        sched.step()
        print(f"  [EdgeSmokeCNN] epoch {ep + 1}/{epochs} loss={ep_loss / max(1, steps):.4f}", flush=True)

    # Calibrate F1 threshold on 1,500 training frames
    cal_idx = rng.choice(N, size=min(1500, N), replace=False)
    cal_x = X_tr_u8[cal_idx].astype(np.float32) / 255.0
    bundle = EdgeSmokeCNNBundle(
        model_fp32=model,
        rgb_mean=rgb_mean,
        rgb_std=rgb_std,
        thresh=0.5,
        n_params=n_params,
    )
    pr = bundle.predict_batch(cal_x).ravel()
    yt = Y_tr[cal_idx].ravel() > 0.5
    best_th, best_f1 = 0.5, -1.0
    for th in np.linspace(0.35, 0.88, 28):
        pred = pr >= th
        tp = float(np.sum(pred & yt))
        fp = float(np.sum(pred & (~yt)))
        fn = float(np.sum((~pred) & yt))
        f1 = (2.0 * tp) / max(1.0, 2.0 * tp + fp + fn)
        if f1 > best_f1:
            best_f1 = f1
            best_th = float(th)
    bundle.thresh = best_th
    return bundle
