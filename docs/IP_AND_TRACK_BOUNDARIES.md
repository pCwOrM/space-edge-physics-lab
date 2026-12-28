# Three-Track IP, Attribution & Engineering Boundaries

## 1. Track Attribution Matrix

| Track | Directory | Core Contributors & Origin | Allowed Contents |
| :--- | :--- | :--- | :--- |
| **Track 1** | `track1_joint_readable_physics/` | Kamer Ali Yuksel, Volkan Dagli, Daghan Dagli (`readable-physics-wm-bridge`) | Weight-free readable 2D/spectral operators, `Patch P6` exposure-invariant RMS, `Lag-1` cross-band/temporal noise shield, resolution-shortcut audit (CAMELS protocol), Core Lean 4.21.0 checks. |
| **Track 2** | `track2_hybrid_fusion/` | Joint Track 1 + `[NASA Space Apps 2026: OrbitalSAR Reflex, AegisSat]` + `[WerrSoma / SomaOrbit]` | Explicit fusion of Track 1 operators with `24-byte <IffffBBH CRC-16` binary alert framing and public Zenodo v2.0.0 (`DOI: 10.5281/zenodo.25570131`) `WerrSoma-Core` deterministic reflex interface (`72-byte` TMR SEU lock, `50%` channel dropout). |
| **Track 3** | `track3_werr_native/` | Volkan Dagli, Daghan Dagli, Bekirhan Dagli, Zerrin Dagli (`WerrSoma` + `NASA Space Apps 2026`) | 100% independent Constant-Storage ($O(1)$ / `24-Byte`) Procedural Neural Synthesis (`Q16.16`, Complex Quadratic Boundary Dynamics $\partial\mathcal{M}$, $\mathbb{Z}/9\mathbb{Z}$ Modular Residue Ring, refractory/GABA homeostasis) + `24-byte CRC-16` orbital alert protocol. Zero code dependency on Track 1. |

## 2. Patent & Confidentiality Guardrails (`TR 2026/016633`)

- All `WerrSoma` code placed in Track 2 or Track 3 is strictly restricted to the **publicly released Zenodo v2.0.0 algorithmic core** (`DOI: 10.5281/zenodo.25570131`).
- Confidential hardware electrode/fabrication details of `TR 2026/016633` and post-September-2026 derivative patent candidates (anti-brownout actuator lock, ternary + $O(1)$ hybrid silicon core) are **never committed** to this repository; they remain exclusively inside the sealed local private vault.

## 3. Canonical Terminology (`WERR-STD-2026-REV4.1`)

All documentation and code comments use canonical terminology:
- **Constant-Storage ($O(1)$ / 24-Byte) Procedural Neural Synthesis** / **Sabit-Depolamalı ($O(1)$ / 24-Bayt) Prosedürel Sentez**
- **Complex Quadratic Boundary Dynamics ($\partial\mathcal{M}$)** / **Karmaşık Kuadratik Sınır Dinamikleri**
- **$\mathbb{Z}/9\mathbb{Z}$ Modular Residue Ring** / **$\mathbb{Z}/9\mathbb{Z}$ Modüler Kalan Halkası**
- **Sun Language** / **Sun-Lang** (English) · **Güneş Dili** / **Güneş-Lang** (Turkish)
- Core name: **`WerrSoma-Core`** (never globally conflicted names).
