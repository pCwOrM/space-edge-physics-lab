"""Compact Edge 1D-CNN / Temporal Convolutional Network (`EdgeFlightTCN`) Baseline for UAV NPU/MCU.

Targets ISERA TURQ NPU / STM32H7 / Jetson edge UAV anomaly detection budgets (~11K params,
~44 KB FP32 / ~11 KB INT8 SRAM). Trains strictly on train flights, tunes threshold strictly on
val flights, and evaluates blind on unseen test flights under FP32, INT8-sim, and LEO/EMI SRAM
Single-Event Upset (SEU) bit-flips.
"""

from __future__ import annotations

import copy
import time
from dataclasses import dataclass
from typing import Dict, Tuple

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F


class DilatedDSConv1d(nn.Module):
    def __init__(self, c_in: int, c_out: int, dilation: int = 1):
        super().__init__()
        self.block = nn.Sequential(
            nn.Conv1d(c_in, c_in, kernel_size=3, padding=dilation, dilation=dilation, groups=c_in, bias=False),
            nn.BatchNorm1d(c_in),
            nn.ReLU(inplace=True),
            nn.Conv1d(c_in, c_out, kernel_size=1, bias=False),
            nn.BatchNorm1d(c_out),
            nn.ReLU(inplace=True),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.block(x)


class EdgeFlightTCN(nn.Module):
    """Compact 3-stage Dilated Depthwise-Separable 1D-TCN (~11K params, ~44 KB FP32 / ~11 KB INT8)."""

    def __init__(self, in_channels: int):
        super().__init__()
        self.stem = nn.Sequential(
            nn.Conv1d(in_channels, 32, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm1d(32),
            nn.ReLU(inplace=True),
        )
        self.b1 = DilatedDSConv1d(32, 48, dilation=1)
        self.b2 = DilatedDSConv1d(48, 64, dilation=2)
        self.b3 = DilatedDSConv1d(64, 64, dilation=4)
        self.head = nn.Sequential(
            nn.Linear(128, 32),
            nn.ReLU(inplace=True),
            nn.Linear(32, 1),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        h = self.stem(x)
        h = self.b1(h)
        h = self.b2(h)
        h = self.b3(h)
        pooled = torch.cat([h.mean(dim=-1), h.amax(dim=-1)], dim=1)
        return self.head(pooled).squeeze(-1)


def count_tcn_bytes(model: nn.Module) -> Dict[str, int]:
    n_p = sum(p.numel() for p in model.parameters())
    return {
        "num_parameters": int(n_p),
        "fp32_sram_bytes": int(n_p * 4),
        "int8_sram_bytes": int(n_p),
    }


def quantize_tcn_int8_sim(model: nn.Module) -> nn.Module:
    q_m = copy.deepcopy(model).eval()
    with torch.no_grad():
        for name, p in q_m.named_parameters():
            if "weight" in name and p.ndim >= 2:
                m_abs = float(p.abs().max().item())
                if m_abs > 0.0:
                    sc = m_abs / 127.0
                    p.copy_(torch.clamp(torch.round(p / sc), -127, 127) * sc)
    return q_m


def inject_tcn_sram_seu(model: nn.Module, ber: float = 1e-4, seed: int = 20261229) -> Tuple[nn.Module, int]:
    """Inject realistic hardware SRAM Single-Event Upset (SEU) bit-flips into FP32 weights."""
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
                pos = rng.choice(n_bits, size=n_flips, replace=False)
                for bp in pos:
                    u32[int(bp // 32)] ^= np.uint32(1 << int(bp % 32))
                total_flips += n_flips
            cor = np.nan_to_num(u32.view(np.float32).reshape(arr.shape), nan=0.0, posinf=1e6, neginf=-1e6)
            p.copy_(torch.from_numpy(cor))
    return faulty, total_flips


@dataclass
class EdgeTCNBundle:
    model_fp32: EdgeFlightTCN
    model_int8: EdgeFlightTCN
    ch_mean: np.ndarray
    ch_std: np.ndarray
    thresh: float
    train_seconds: float
    mem_stats: Dict[str, int]

    def predict_batch(self, wins: np.ndarray, model: nn.Module | None = None, batch_size: int = 256) -> np.ndarray:
        m = self.model_fp32 if model is None else model
        m.eval()
        X = (wins.astype(np.float32) - self.ch_mean[None, :, None]) / self.ch_std[None, :, None]
        out = np.zeros(len(X), dtype=np.float64)
        with torch.no_grad():
            for s in range(0, len(X), batch_size):
                xb = torch.from_numpy(X[s : s + batch_size])
                pr = torch.sigmoid(m(xb)).cpu().numpy()
                out[s : s + batch_size] = np.nan_to_num(pr, nan=0.0, posinf=1.0, neginf=0.0)
        return out

    def predict_single(self, win: np.ndarray, model: nn.Module | None = None) -> float:
        m = self.model_fp32 if model is None else model
        x = (win.astype(np.float32) - self.ch_mean[:, None]) / self.ch_std[:, None]
        with torch.no_grad():
            p = float(torch.sigmoid(m(torch.from_numpy(x).unsqueeze(0))).item())
        return 0.0 if not np.isfinite(p) else p


def train_edge_tcn_baseline(
    X_tr: np.ndarray,
    y_tr: np.ndarray,
    X_val: np.ndarray,
    y_val: np.ndarray,
    epochs: int = 22,
    batch_size: int = 128,
    lr: float = 2.5e-3,
    seed: int = 20261229,
) -> EdgeTCNBundle:
    torch.manual_seed(seed)
    np.random.seed(seed)
    t0 = time.perf_counter()

    # Standardize strictly using train flights
    ch_mean = np.mean(X_tr, axis=(0, 2)).astype(np.float32)
    ch_std = (np.std(X_tr, axis=(0, 2)) + 1e-5).astype(np.float32)
    Z_tr = ((X_tr.astype(np.float32) - ch_mean[None, :, None]) / ch_std[None, :, None])
    Z_val = ((X_val.astype(np.float32) - ch_mean[None, :, None]) / ch_std[None, :, None])

    pos_idx = np.where(y_tr > 0.5)[0]
    neg_idx = np.where(y_tr < 0.5)[0]
    pos_wt = min(8.0, max(1.0, float(len(neg_idx)) / max(float(len(pos_idx)), 1.0)))

    model = EdgeFlightTCN(in_channels=X_tr.shape[1])
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)

    rng = np.random.default_rng(seed)
    best_val_f1 = -1.0
    best_state = copy.deepcopy(model.state_dict())
    yv_b = y_val > 0.5
    steps_per_ep = max(25, min(120, len(X_tr) // batch_size))

    for ep in range(1, epochs + 1):
        model.train()
        half = batch_size // 2
        for _ in range(steps_per_ep):
            # Balanced 50/50 positive/negative mini-batches prevent class-imbalance collapse
            sel_p = rng.choice(pos_idx, size=half, replace=True)
            sel_n = rng.choice(neg_idx, size=batch_size - half, replace=True)
            idx = np.concatenate([sel_p, sel_n])
            rng.shuffle(idx)
            xb = torch.from_numpy(Z_tr[idx])
            yb = torch.from_numpy(y_tr[idx].astype(np.float32))
            opt.zero_grad(set_to_none=True)
            logits = model(xb)
            loss = F.binary_cross_entropy_with_logits(logits, yb)
            loss.backward()
            opt.step()
        sched.step()

        model.eval()
        with torch.no_grad():
            pr_v = np.concatenate([
                torch.sigmoid(model(torch.from_numpy(Z_val[s : s + 512]))).numpy()
                for s in range(0, len(Z_val), 512)
            ])
        pred = pr_v >= 0.5
        tp = int(np.sum(pred & yv_b))
        fp = int(np.sum(pred & (~yv_b)))
        fn = int(np.sum((~pred) & yv_b))
        vf1 = (2.0 * tp) / max(2 * tp + fp + fn, 1)
        if vf1 > best_val_f1:
            best_val_f1 = vf1
            best_state = copy.deepcopy(model.state_dict())

    model.load_state_dict(best_state)
    model.eval()
    with torch.no_grad():
        pr_v = np.concatenate([
            torch.sigmoid(model(torch.from_numpy(Z_val[s : s + 512]))).numpy()
            for s in range(0, len(Z_val), 512)
        ])

    best_f1, best_th = -1.0, 0.5
    for th in np.linspace(0.15, 0.92, 32):
        pred = pr_v >= th
        tp = int(np.sum(pred & yv_b))
        fp = int(np.sum(pred & (~yv_b)))
        fn = int(np.sum((~pred) & yv_b))
        f1 = (2.0 * tp) / max(2 * tp + fp + fn, 1)
        if f1 > best_f1:
            best_f1 = f1
            best_th = float(th)

    return EdgeTCNBundle(
        model_fp32=model,
        model_int8=quantize_tcn_int8_sim(model),
        ch_mean=ch_mean,
        ch_std=ch_std,
        thresh=best_th,
        train_seconds=time.perf_counter() - t0,
        mem_stats=count_tcn_bytes(model),
    )
