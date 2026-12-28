#!/usr/bin/env python3
"""Download, verify MD5, unpack, and inspect the official Sen2Fire dataset (Zenodo 10881058)."""

import hashlib
import json
import os
import subprocess
import sys
import urllib.request
import zipfile
from collections import Counter
from pathlib import Path

import numpy as np

ZENODO_API = "https://zenodo.org/api/records/10881058"
DATA_DIR = Path("/data/space_edge_physics_lab/data/sen2fire")
RESULTS_DIR = Path("/data/space_edge_physics_lab/results")


def md5_file(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def download_file(url: str, dest: Path, expected_md5: str | None) -> None:
    if dest.exists() and expected_md5:
        got = md5_file(dest)
        if got == expected_md5:
            print(f"[SKIP] {dest.name} already verified (md5={got})", flush=True)
            return
    print(f"[DL] Fetching {dest.name} from {url} ...", flush=True)
    cmd = ["curl", "-fL", "--retry", "5", "--retry-delay", "5", "-C", "-", "-o", str(dest), url]
    subprocess.run(cmd, check=True)
    if expected_md5:
        got = md5_file(dest)
        print(f"[MD5] {dest.name}: got={got}, expected={expected_md5}", flush=True)
        if got != expected_md5:
            raise RuntimeError(f"MD5 mismatch for {dest.name}: {got} != {expected_md5}")


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    print(f"[API] Querying {ZENODO_API} ...", flush=True)
    req = urllib.request.Request(ZENODO_API, headers={"User-Agent": "space-edge-physics-lab/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        meta = json.loads(resp.read().decode("utf-8"))

    files = meta.get("files", [])
    print(f"[API] Found {len(files)} files in Zenodo record 10881058:", flush=True)
    for f in files:
        print(f"  - {f['key']} ({f['size'] / (1024**2):.2f} MB) md5={f.get('checksum')}", flush=True)

    for f in files:
        key = f["key"]
        url = f["links"]["self"]
        chk = f.get("checksum", "")
        expected_md5 = chk.split(":", 1)[1] if chk.startswith("md5:") else None
        dest = DATA_DIR / key
        download_file(url, dest, expected_md5)

    # Extract Baseline_code.zip
    base_zip = DATA_DIR / "Baseline_code.zip"
    base_dir = DATA_DIR / "baseline_code"
    if base_zip.exists() and not base_dir.exists():
        print(f"[UNZIP] Extracting {base_zip.name} ...", flush=True)
        with zipfile.ZipFile(base_zip, "r") as zf:
            zf.extractall(base_dir)

    # Extract Sen2Fire.zip
    data_zip = DATA_DIR / "Sen2Fire.zip"
    extract_dir = DATA_DIR / "extracted"
    if data_zip.exists():
        npz_existing = list(extract_dir.rglob("*.npz")) if extract_dir.exists() else []
        if len(npz_existing) < 2000:
            print(f"[UNZIP] Extracting {data_zip.name} to {extract_dir} ...", flush=True)
            extract_dir.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(data_zip, "r") as zf:
                zf.extractall(extract_dir)
        else:
            print(f"[SKIP] Already extracted {len(npz_existing)} .npz files", flush=True)

    # Inspect dataset structure
    npz_files = sorted(extract_dir.rglob("*.npz"))
    print(f"[INSPECT] Total .npz patches: {len(npz_files)}", flush=True)
    scene_counts = Counter()
    for p in npz_files:
        rel = p.relative_to(extract_dir)
        # capture parent folder path
        scene_counts[str(rel.parent)] += 1

    print("[INSPECT] Folder distribution:", flush=True)
    for folder, cnt in sorted(scene_counts.items()):
        print(f"  {folder}: {cnt}", flush=True)

    # Inspect baseline code files
    base_files = [str(p.relative_to(base_dir)) for p in sorted(base_dir.rglob("*")) if p.is_file()] if base_dir.exists() else []
    print(f"[INSPECT] Baseline code files ({len(base_files)}):", flush=True)
    for bf in base_files[:50]:
        print(f"  {bf}", flush=True)

    # Sample inspection of first 5 npz files + fire statistics across ALL patches
    sample_info = []
    scene_stats = {}
    for idx, p in enumerate(npz_files):
        rel_parent = str(p.relative_to(extract_dir).parent)
        with np.load(p) as d:
            if idx < 5:
                sample_info.append({
                    "file": str(p.relative_to(extract_dir)),
                    "keys": {k: {"shape": list(d[k].shape), "dtype": str(d[k].dtype), "min": float(np.nanmin(d[k])), "max": float(np.nanmax(d[k]))} for k in d.files}
                })
            # find label key
            lbl_key = "label" if "label" in d.files else [k for k in d.files if "label" in k.lower() or "mask" in k.lower()][-1]
            lbl = d[lbl_key]
            fire_px = int((lbl > 0).sum())
            st = scene_stats.setdefault(rel_parent, {"patches": 0, "fire_patches": 0, "total_fire_pixels": 0, "total_pixels": 0})
            st["patches"] += 1
            if fire_px > 0:
                st["fire_patches"] += 1
            st["total_fire_pixels"] += fire_px
            st["total_pixels"] += int(lbl.size)

    manifest = {
        "zenodo_record": "10881058",
        "total_npz": len(npz_files),
        "scene_counts": dict(scene_counts),
        "scene_stats": scene_stats,
        "sample_info": sample_info,
        "baseline_code_files": base_files,
    }
    out_path = RESULTS_DIR / "sen2fire_manifest.json"
    out_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"[DONE] Manifest written to {out_path}", flush=True)
    print(json.dumps(scene_stats, indent=2), flush=True)


if __name__ == "__main__":
    main()
