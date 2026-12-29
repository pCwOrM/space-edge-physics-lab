"""Baseline: Compact OroraTech-Class Spatiotemporal 2D+Time Edge U-Net (`EdgeFireSpreadUNet`).

Depthwise-separable multi-scale spatiotemporal U-Net (~62K params, ~248 KB FP32 / ~62 KB INT8-sim)
ingesting stacked (t-1, t) 23-channel satellite + meteorological + terrain frames (`46` channels)
to predict next-day 128x128 active wildfire spread probability maps.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Tuple

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F


class _DSConv2d(nn.Module):
    def __init__(self, c_in: int, c_out: int) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Conv2d(c_in, c_in, 3, padding=1, groups=c_in, bias=False),
            nn.BatchNorm2d(c_in),
            nn.ReLU(inplace=True),
            nn.Conv2d(c_in, c_out, 1, bias=False),
            nn.BatchNorm2d(c_out),
            nn.ReLU(inplace=True),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


class EdgeFireSpreadUNet(nn.Module):
    """Compact ~62K-param depthwise-separable spatiotemporal U-Net for CubeSat edge deployment."""

    def __init__(self, in_ch: int = 46, base: int = 32) -> None:
        super().__init__()
        self.stem = nn.Sequential(
            nn.Conv2d(in_ch, base, 3, padding=1, bias=False),
            nn.BatchNorm2d(base),
            nn.ReLU(inplace=True),
        )
        self.enc1 = _DSConv2d(base, base * 2)
        self.enc2 = _DSConv2d(base * 2, base * 4)
        self.bot = _DSConv2d(base * 4, base * 4)
        self.dec2 = _DSConv2d(base * 4 + base * 2, base * 2)
        self.dec1 = _DSConv2d(base * 2 + base, base)
        self.head = nn.Conv2d(base, 1, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        s0 = self.stem(x)                                        # (B, 32, H, W)
        s1 = self.enc1(F.max_pool2d(s0, 2))                      # (B, 64, H/2, W/2)
        s2 = self.enc2(F.max_pool2d(s1, 2))                      # (B, 128, H/4, W/4)
        b = self.bot(s2)
        u2 = F.interpolate(b, size=s1.shape[-2:], mode="bilinear", align_corners=False)
        d2 = self.dec2(torch.cat([u2, s1], dim=1))
        u1 = F.interpolate(d2, size=s0.shape[-2:], mode="bilinear", align_corners=False)
        d1 = self.dec1(torch.cat([u1, s0], dim=1))
        return self.head(d1).squeeze(1)


@dataclass
class EdgeWSTSBundle:
    model_fp32: EdgeFireSpreadUNet
    model_int8_sim: EdgeFireSpreadUNet
    ch_mean: np.ndarray     # (46,)
    ch_std: np.ndarray      # (46,)
    thresh: float
    n_params: int

    @property
    def fp32_bytes(self) -> int:
        return self.n_params * 4

    @property
    def int8_bytes(self) -> int:
        return self.n_params

    def prep_input(self, x_seq: np.ndarray, fire_tm1: np.ndarray, fire_t: np.ndarray) -> np.ndarray:
        """Stack (N, 2, 23, H, W) with clean binary fire masks into (N, 46, H, W) standardized tensor.
        Uses NeurIPS-2023 WildfireSpreadTS mean-imputation (NaN -> 0.0 AFTER standardization).
        """
        N, _, C, H, W = x_seq.shape
        x = x_seq.astype(np.float32).copy()
        x[:, 0, 22] = fire_tm1.astype(np.float32)
        x[:, 1, 22] = fire_t.astype(np.float32)
        x46 = x.reshape(N, 2 * C, H, W)
        x_norm = (x46 - self.ch_mean[None, :, None, None]) / self.ch_std[None, :, None, None]
        x_norm = np.nan_to_num(x_norm, nan=0.0, posinf=0.0, neginf=0.0)
        return np.clip(x_norm, -10.0, 10.0).astype(np.float32)

    @torch.no_grad()
    def predict_batch(
        self,
        x_seq: np.ndarray,
        fire_tm1: np.ndarray,
        fire_t: np.ndarray,
        model: EdgeFireSpreadUNet,
        batch_size: int = 32,
    ) -> np.ndarray:
        model.eval()
        x46 = self.prep_input(x_seq, fire_tm1, fire_t)
        outs = []
        for i in range(0, len(x46), batch_size):
            xb = torch.from_numpy(x46[i : i + batch_size])
            probs = torch.sigmoid(model(xb)).numpy()
            outs.append(np.nan_to_num(probs, nan=0.0, posinf=1.0, neginf=0.0))
        return np.concatenate(outs, axis=0).astype(np.float32)


def _quantize_int8_sim(m: EdgeFireSpreadUNet) -> EdgeFireSpreadUNet:
    q = copy.deepcopy(m)
    with torch.no_grad():
        for p in q.parameters():
            mx = float(p.abs().max())
            if mx > 1e-8:
                scale = mx / 127.0
                p.copy_(torch.round(p / scale).clamp(-127, 127) * scale)
    return q


def inject_unet_sram_seu(model: EdgeFireSpreadUNet, ber: float, seed: int) -> Tuple[EdgeFireSpreadUNet, int]:
    """Inject hardware SRAM bit-flips directly into IEEE-754 FP32 parameter bits."""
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


def _fast_val_ap(y_true: np.ndarray, y_score: np.ndarray) -> float:
    yt = (y_true > 0).ravel()
    ys = np.nan_to_num(y_score.astype(np.float64).ravel(), nan=0.0, posinf=1.0, neginf=0.0)
    n_pos = int(np.sum(yt))
    if n_pos == 0 or n_pos == len(yt):
        return 0.0
    order = np.argsort(-ys, kind="mergesort")
    yt_s = yt[order]
    tp = np.cumsum(yt_s)
    prec = tp / np.arange(1, len(yt_s) + 1, dtype=np.float64)
    return float(np.sum(prec[yt_s]) / float(n_pos))


def train_edge_wsts_unet(
    X_tr_seq: np.ndarray,
    F_tr_tm1: np.ndarray,
    F_tr_t: np.ndarray,
    Y_tr: np.ndarray,
    X_va_seq: np.ndarray,
    F_va_tm1: np.ndarray,
    F_va_t: np.ndarray,
    Y_va: np.ndarray,
    epochs: int = 40,
    batch_size: int = 16,
    lr: float = 3.0e-3,
    seed: int = 20261230,
) -> EdgeWSTSBundle:
    """Train strong NeurIPS-2023-style EdgeFireSpreadUNet strictly on 2018+2019, checkpointing on 2020 Val AP."""
    torch.manual_seed(seed)
    np.random.seed(seed)

    # Train-only NaN-safe per-channel mean/std across 46 channels (standard WildfireSpreadTS preprocessing)
    N_tr, _, C, H, W = X_tr_seq.shape
    x_tr_raw = X_tr_seq.astype(np.float32).copy()
    x_tr_raw[:, 0, 22] = F_tr_tm1.astype(np.float32)
    x_tr_raw[:, 1, 22] = F_tr_t.astype(np.float32)
    x_tr46 = x_tr_raw.reshape(N_tr, 2 * C, H, W)
    ch_mean = np.nan_to_num(np.nanmean(x_tr46, axis=(0, 2, 3)), nan=0.0).astype(np.float32)
    ch_std = (np.nan_to_num(np.nanstd(x_tr46, axis=(0, 2, 3)), nan=1.0) + 1e-5).astype(np.float32)

    x_tr_n = np.clip(
        np.nan_to_num((x_tr46 - ch_mean[None, :, None, None]) / ch_std[None, :, None, None], nan=0.0),
        -10.0,
        10.0,
    ).astype(np.float32)
    y_tr_f = (Y_tr > 0).astype(np.float32)

    model = EdgeFireSpreadUNet(in_ch=46, base=32)
    # Initialize output bias to empirical fire prior logit (~-4.2) to avoid early-epoch collapse
    with torch.no_grad():
        pos_prior = max(float(y_tr_f.mean()), 1e-4)
        model.head.bias.fill_(float(np.log(pos_prior / (1.0 - pos_prior))))

    n_params = sum(p.numel() for p in model.parameters())
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs, eta_min=1e-4)

    pos_w = torch.tensor([3.5], dtype=torch.float32)
    bce = nn.BCEWithLogitsLoss(pos_weight=pos_w)

    # Pre-standardize 2020 validation inputs for clean best-Val-AP checkpointing
    tmp_bundle = EdgeWSTSBundle(model, model, ch_mean, ch_std, 0.5, n_params)
    x_va_n = tmp_bundle.prep_input(X_va_seq, F_va_tm1, F_va_t)

    best_val_ap = -1.0
    best_state = copy.deepcopy(model.state_dict())
    rng = np.random.default_rng(seed)

    for ep in range(epochs):
        model.train()
        perm = rng.permutation(N_tr)
        for i in range(0, N_tr, batch_size):
            idx = perm[i : i + batch_size]
            xb = torch.from_numpy(x_tr_n[idx])
            yb = torch.from_numpy(y_tr_f[idx])
            opt.zero_grad()
            logits = model(xb)
            probs = torch.sigmoid(logits)
            inter = (probs * yb).sum()
            dice_loss = 1.0 - (2.0 * inter + 1.0) / (probs.sum() + yb.sum() + 1.0)
            loss = bce(logits, yb) + 0.5 * dice_loss
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 2.0)
            opt.step()
        sched.step()

        # Check 2020 validation AP every 4 epochs and on final epoch
        if (ep + 1) % 4 == 0 or (ep + 1) == epochs:
            model.eval()
            with torch.no_grad():
                va_probs = []
                for j in range(0, len(x_va_n), 32):
                    va_probs.append(torch.sigmoid(model(torch.from_numpy(x_va_n[j : j + 32]))).numpy())
                va_p = np.concatenate(va_probs, axis=0)
            vap = _fast_val_ap(Y_va, va_p)
            if vap > best_val_ap:
                best_val_ap = vap
                best_state = copy.deepcopy(model.state_dict())

    model.load_state_dict(best_state)
    bundle = EdgeWSTSBundle(
        model_fp32=model,
        model_int8_sim=_quantize_int8_sim(model),
        ch_mean=ch_mean,
        ch_std=ch_std,
        thresh=0.5,
        n_params=n_params,
    )
    # Calibrate operating threshold strictly on 2020 validation fires
    pv = bundle.predict_batch(X_va_seq, F_va_tm1, F_va_t, bundle.model_fp32).ravel()
    yv = (Y_va > 0).ravel()
    best_f1, best_th = -1.0, 0.5
    for th in np.linspace(0.15, 0.85, 15):
        pred = pv >= th
        tp = int(np.sum(pred & yv))
        fp = int(np.sum(pred & (~yv)))
        fn = int(np.sum((~pred) & yv))
        f1 = (2.0 * tp) / max(2 * tp + fp + fn, 1)
        if f1 > best_f1:
            best_f1, best_th = f1, float(th)
    bundle.thresh = best_th
    return bundle
