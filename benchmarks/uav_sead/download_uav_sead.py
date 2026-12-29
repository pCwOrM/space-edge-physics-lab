#!/usr/bin/env python3
"""Download categorized UAV-SEAD CSV flight logs (arXiv:2602.13900, CC BY 4.0) and inspect schema."""

from __future__ import annotations

import csv
import json
import urllib.parse
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

REPO = "aykutkabaoglu/UAV-SEAD_State_Estimation_Anomaly_Dataset"
BASE_URL = f"https://huggingface.co/datasets/{REPO}/resolve/main"
OUT_DIR = Path("/data/space_edge_physics_lab/data/uav/uav_sead")
RESULTS_DIR = Path("/data/space_edge_physics_lab/results")


def download_one(flight_key: str) -> tuple[str, bool, int, list[str]]:
    rel = f"csv_files_annotated/{flight_key}.csv"
    dest = OUT_DIR / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists() or dest.stat().st_size == 0:
        url = f"{BASE_URL}/{urllib.parse.quote(rel)}"
        req = urllib.request.Request(url, headers={"User-Agent": "space-edge-physics-lab/1.0"})
        for attempt in range(4):
            try:
                data = urllib.request.urlopen(req, timeout=45).read()
                dest.write_bytes(data)
                break
            except Exception:
                if attempt == 3:
                    return flight_key, False, 0, []
    try:
        with dest.open("r", encoding="utf-8", errors="replace") as f:
            hdr = f.readline().strip().split(",")
            n_rows = sum(1 for _ in f)
        return flight_key, True, n_rows, hdr
    except Exception:
        return flight_key, False, 0, []


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    mapping_path = Path("/data/space_edge_physics_lab/data/uav/uav_sead_mapping.json")
    if not mapping_path.exists():
        req = urllib.request.Request(f"{BASE_URL}/mapping.json", headers={"User-Agent": "space-edge-physics-lab/1.0"})
        mapping_path.write_bytes(urllib.request.urlopen(req, timeout=30).read())
    mapping = json.loads(mapping_path.read_text(encoding="utf-8"))

    # Select all categorized flights (Normal or explicit anomaly classes; exclude pure Uncategorized)
    selected = []
    for k, v in sorted(mapping.items()):
        classes = {a.get("class", "UNKNOWN") for a in v.get("annotations", [])}
        if classes == {"Uncategorized"} or not classes:
            continue
        selected.append(k)

    print(f"[UAV-SEAD] Downloading {len(selected)} categorized CSV flights with 16 threads ...", flush=True)
    col_counter = Counter()
    ok_flights = {}
    failed = []
    done = 0

    with ThreadPoolExecutor(max_workers=16) as ex:
        futs = {ex.submit(download_one, fk): fk for fk in selected}
        for fut in as_completed(futs):
            fk, ok, n_rows, hdr = fut.result()
            done += 1
            if ok and n_rows >= 20:
                ok_flights[fk] = {"n_rows": n_rows, "n_cols": len(hdr)}
                for c in hdr:
                    col_counter[c] += 1
            else:
                failed.append(fk)
            if done % 150 == 0 or done == len(selected):
                print(f"  Progress: {done}/{len(selected)} (ok={len(ok_flights)}, fail={len(failed)})", flush=True)

    n_ok = len(ok_flights)
    print(f"\n[UAV-SEAD] Complete: {n_ok} valid flights, {len(failed)} failed/short.", flush=True)
    # Find columns present in >= 90% of all flights
    high_cov = [(c, cnt, round(cnt / max(n_ok, 1), 4)) for c, cnt in col_counter.most_common(120) if cnt >= 0.85 * n_ok]
    print(f"Columns with >=85% flight coverage ({len(high_cov)}):")
    for c, cnt, frac in high_cov[:80]:
        print(f"  {c:50s} {cnt:4d}/{n_ok} ({frac*100:.1f}%)")

    manifest = {
        "dataset": "UAV-SEAD (arXiv:2602.13900)",
        "hf_repo": REPO,
        "license": "CC BY 4.0",
        "selected_categorized_flights": len(selected),
        "valid_flights": n_ok,
        "failed_or_short": len(failed),
        "high_coverage_columns_ge85pct": [{"col": c, "count": cnt, "frac": frac} for c, cnt, frac in high_cov],
    }
    out_json = RESULTS_DIR / "uav_sead_manifest.json"
    out_json.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"[SEALED] Manifest written to {out_json}", flush=True)


if __name__ == "__main__":
    main()
