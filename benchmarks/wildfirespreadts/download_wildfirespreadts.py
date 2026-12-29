#!/usr/bin/env python3
"""Zero-429 Contiguous-Span HTTP-Range Extractor for official WildfireSpreadTS (Zenodo 8006177, CC BY 4.0).

Reads the ZIP central directory once (1 request), then fetches 3 diverse contiguous ~450 MB spans
per year (early, mid, late wildfire season across 2018, 2019, 2020, 2021 = 12 HTTP requests TOTAL,
zero Zenodo 429 rate-limit risk!). Extracts consecutive 3-day spatiotemporal triplets `(t-1, t) -> t+1`
at native 375 m resolution (128x128 crop centered on the active fire front):
  - Train:      2018 + 2019 (strictly past seasons)
  - Val:        2020
  - Blind Test: 2021 (completely unseen future wildfire season!)
"""

from __future__ import annotations

import collections
import io
import json
import struct
import time
import urllib.request
import zlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import remotezip
import tifffile

ZENODO_URL = "https://zenodo.org/api/records/8006177/files/WildfireSpreadTS.zip/content"
OUT_DIR = Path("/data/space_edge_physics_lab/data/wildfirespreadts")
CROP_SIZE = 128
MIN_FIRE_PX = 8
SPAN_BYTES = 450_000_000      # 450 MB per contiguous span x 3 spans/yr x 4 yrs = ~5.4 GB total, 12 HTTP reqs!
SPANS_PER_YEAR = 3
MAX_TRIPLETS_PER_FIRE = 10


def _crop_or_pad_center(arr_hwc: np.ndarray, cy: int, cx: int, size: int = CROP_SIZE) -> np.ndarray:
    H, W, C = arr_hwc.shape
    half = size // 2
    y0, x0 = cy - half, cx - half
    y1, x1 = y0 + size, x0 + size
    out = np.full((size, size, C), np.nan, dtype=np.float32)

    sy0, sx0 = max(0, y0), max(0, x0)
    sy1, sx1 = min(H, y1), min(W, x1)
    dy0, dx0 = sy0 - y0, sx0 - x0
    dy1, dx1 = dy0 + (sy1 - sy0), dx0 + (sx1 - sx0)
    if sy1 > sy0 and sx1 > sx0:
        out[dy0:dy1, dx0:dx1, :] = arr_hwc[sy0:sy1, sx0:sx1, :]
    return out


def _fetch_range_bytes(url: str, start: int, end_inclusive: int) -> bytes:
    """Download one contiguous HTTP byte range with retry and clean streaming."""
    for attempt in range(4):
        try:
            req = urllib.request.Request(
                url,
                headers={
                    "Range": f"bytes={start}-{end_inclusive}",
                    "User-Agent": "space-edge-physics-lab/1.0 (academic research)",
                },
            )
            with urllib.request.urlopen(req, timeout=300) as resp:
                chunks = []
                while True:
                    buf = resp.read(4 * 1024 * 1024)
                    if not buf:
                        break
                    chunks.append(buf)
                return b"".join(chunks)
        except Exception as e:
            print(f"    [RETRY {attempt+1}/4] range {start}-{end_inclusive} err: {e}", flush=True)
            time.sleep(5.0 * (attempt + 1))
    raise RuntimeError(f"Failed range {start}-{end_inclusive}")


def _extract_entry_from_buffer(buf: bytes, base_offset: int, zinfo) -> bytes | None:
    """Parse local ZIP header inside downloaded contiguous buffer and inflate entry bytes."""
    rel = zinfo.header_offset - base_offset
    if rel < 0 or rel + 30 > len(buf):
        return None
    if buf[rel : rel + 4] != b"PK\x03\x04":
        return None
    fname_len, extra_len = struct.unpack_from("<HH", buf, rel + 26)
    data_start = rel + 30 + fname_len + extra_len
    data_end = data_start + zinfo.compress_size
    if data_end > len(buf):
        return None
    comp_data = buf[data_start:data_end]
    if zinfo.compress_type == 0:
        return comp_data
    elif zinfo.compress_type == 8:
        return zlib.decompress(comp_data, -15)
    return None


def _build_triplets_for_fire(year: str, fire_id: str, frames: List[Tuple[str, np.ndarray]]) -> List[dict]:
    frames.sort(key=lambda t: t[0])
    samples: List[dict] = []
    for i in range(1, len(frames) - 1):
        d_prev, f_prev = frames[i - 1]
        d_curr, f_curr = frames[i]
        d_next, f_next = frames[i + 1]
        try:
            dt1 = (datetime.strptime(d_curr, "%Y-%m-%d") - datetime.strptime(d_prev, "%Y-%m-%d")).days
            dt2 = (datetime.strptime(d_next, "%Y-%m-%d") - datetime.strptime(d_curr, "%Y-%m-%d")).days
        except ValueError:
            continue
        if dt1 != 1 or dt2 != 1:
            continue
        if f_prev.shape != f_curr.shape or f_curr.shape != f_next.shape:
            continue

        af_curr = np.isfinite(f_curr[:, :, 22]) & (f_curr[:, :, 22] > 0)
        af_next = np.isfinite(f_next[:, :, 22]) & (f_next[:, :, 22] > 0)
        if int(af_curr.sum()) < MIN_FIRE_PX or int(af_next.sum()) < MIN_FIRE_PX:
            continue
        if int((af_next & (~af_curr)).sum()) < 3:
            continue

        ys, xs = np.where(af_curr)
        cy = int(round(float(np.mean(ys))))
        cx = int(round(float(np.mean(xs))))

        c_prev = _crop_or_pad_center(f_prev, cy, cx, CROP_SIZE)
        c_curr = _crop_or_pad_center(f_curr, cy, cx, CROP_SIZE)
        c_next = _crop_or_pad_center(f_next, cy, cx, CROP_SIZE)

        y_next = (np.isfinite(c_next[:, :, 22]) & (c_next[:, :, 22] > 0)).astype(np.uint8)
        fire_t = (np.isfinite(c_curr[:, :, 22]) & (c_curr[:, :, 22] > 0)).astype(np.uint8)
        fire_tm1 = (np.isfinite(c_prev[:, :, 22]) & (c_prev[:, :, 22] > 0)).astype(np.uint8)
        if int(y_next.sum()) < MIN_FIRE_PX or int((y_next & (1 - fire_t)).sum()) < 3:
            continue

        x_seq = np.stack([
            np.transpose(c_prev, (2, 0, 1)),
            np.transpose(c_curr, (2, 0, 1)),
        ], axis=0).astype(np.float32)

        samples.append({
            "year": int(year),
            "fire_id": fire_id,
            "date_t": d_curr,
            "date_next": d_next,
            "x_seq": x_seq,
            "fire_tm1": fire_tm1,
            "fire_t": fire_t,
            "y_next": y_next,
        })
        if len(samples) >= MAX_TRIPLETS_PER_FIRE:
            break
    return samples


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    print("[WSTS] Reading official Zenodo 8006177 central directory (1 request) ...", flush=True)

    with remotezip.RemoteZip(ZENODO_URL) as zf:
        infos = [it for it in zf.infolist() if it.filename.endswith(".tif")]
    infos.sort(key=lambda it: it.header_offset)

    by_yr: Dict[str, list] = collections.defaultdict(list)
    for it in infos:
        yr = it.filename.split("/")[0]
        if yr in ("2018", "2019", "2020", "2021"):
            by_yr[yr].append(it)

    by_split: Dict[str, List[dict]] = {"train": [], "val": [], "test": []}
    fires_kept: Dict[str, set] = {"train": set(), "val": set(), "test": set()}

    for yr in ("2018", "2019", "2020", "2021"):
        lst = by_yr[yr]
        n = len(lst)
        # Pick 3 evenly spaced start indices (early, mid, late season) inside this year
        anchors = [0, n // 3, (2 * n) // 3]
        sp = "train" if yr in ("2018", "2019") else ("val" if yr == "2020" else "test")
        seen_fnames = set()

        for si, a_idx in enumerate(anchors[:SPANS_PER_YEAR]):
            base_off = lst[a_idx].header_offset
            span_items = []
            max_end = base_off
            for it in lst[a_idx:]:
                est_end = it.header_offset + 512 + it.compress_size
                if (est_end - base_off) > SPAN_BYTES and len(span_items) > 0:
                    break
                if it.filename not in seen_fnames:
                    span_items.append(it)
                    seen_fnames.add(it.filename)
                if est_end > max_end:
                    max_end = est_end

            t_dl = time.perf_counter()
            mb = (max_end - base_off) / 1e6
            print(f"  [DL] Year {yr} span {si+1}/{SPANS_PER_YEAR}: {len(span_items)} GeoTIFFs ({mb:.1f} MB) ...", flush=True)
            buf = _fetch_range_bytes(ZENODO_URL, base_off, max_end)
            dl_s = time.perf_counter() - t_dl

            # Group decoded frames by fire_id
            fire_frames: Dict[str, List[Tuple[str, np.ndarray]]] = collections.defaultdict(list)
            for it in span_items:
                raw_tif = _extract_entry_from_buffer(buf, base_off, it)
                if raw_tif is None:
                    continue
                try:
                    with tifffile.TiffFile(io.BytesIO(raw_tif)) as tf:
                        arr = tf.asarray().astype(np.float32)
                    if arr.ndim == 3 and arr.shape[-1] == 23:
                        parts = it.filename.split("/")
                        fire_frames[parts[1]].append((Path(parts[-1]).stem, arr))
                except Exception:
                    continue
            del buf

            added = 0
            for fid, frms in fire_frames.items():
                samps = _build_triplets_for_fire(yr, fid, frms)
                if samps:
                    by_split[sp].extend(samps)
                    fires_kept[sp].add(f"{yr}/{fid}")
                    added += len(samps)
            print(
                f"       decoded {len(fire_frames)} fires in {dl_s:.1f}s ({mb/max(dl_s,0.1):.1f} MB/s) -> +{added} valid (t-1,t->t+1) triplets | "
                f"split '{sp}' total={len(by_split[sp])} ({len(fires_kept[sp])} fires)",
                flush=True,
            )
            time.sleep(1.5)  # polite pause between the 12 total requests

    manifest = {
        "dataset": "WildfireSpreadTS (Official Zenodo 8006177, CC BY 4.0)",
        "downloaded_utc": datetime.now(timezone.utc).isoformat(),
        "crop_size": CROP_SIZE,
        "resolution_m": 375,
        "split_protocol": "Strict temporal zero-leakage year split: train=2018+2019, val=2020, blind_test=2021",
        "splits": {},
    }

    for sp in ("train", "val", "test"):
        samps = sorted(by_split[sp], key=lambda d: (d["year"], d["fire_id"], d["date_t"]))
        if not samps:
            raise RuntimeError(f"Split {sp} has 0 valid triplets!")
        X_seq = np.stack([s["x_seq"] for s in samps], axis=0)
        F_tm1 = np.stack([s["fire_tm1"] for s in samps], axis=0)
        F_t   = np.stack([s["fire_t"] for s in samps], axis=0)
        Y_nxt = np.stack([s["y_next"] for s in samps], axis=0)
        meta  = [(s["year"], s["fire_id"], s["date_t"], s["date_next"]) for s in samps]

        out_npz = OUT_DIR / f"wsts_{sp}_128.npz"
        np.savez_compressed(
            out_npz,
            x_seq=X_seq,
            fire_tm1=F_tm1,
            fire_t=F_t,
            y_next=Y_nxt,
            meta=np.array(meta, dtype=object),
        )
        manifest["splits"][sp] = {
            "n_triplets": len(samps),
            "n_fires": len(fires_kept[sp]),
            "total_active_px_t": int(F_t.sum()),
            "total_active_px_next": int(Y_nxt.sum()),
            "total_newly_burned_px": int((Y_nxt & (1 - F_t)).sum()),
            "npz_path": str(out_npz),
            "npz_size_mb": round(out_npz.stat().st_size / 1e6, 2),
        }
        print(f"[SAVED] {out_npz} -> {manifest['splits'][sp]}", flush=True)

    (OUT_DIR / "wsts_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"\n[WSTS READY] Completed in {time.perf_counter()-t0:.1f}s!", flush=True)


if __name__ == "__main__":
    main()
