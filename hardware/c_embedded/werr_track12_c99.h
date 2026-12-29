/*
 * werr_track12_c99.h
 * Bare-Metal Zero-Malloc Pure C99 Implementations of:
 *   - Track 1: [Readable-Physics / EPC-GF180-V1] 1D Readable Flight Physics (Lag-1 + Patch P6)
 *   - Track 2: Hybrid Fusion (Track 1 + [WerrSoma] 50% Channel Dropout Healing + GABA Shunt
 *              + Full-Weight 3x TMR Radiation Lock + [OrbitalSAR Reflex] 24-byte CRC-16 Packet)
 *
 * Hardware Target: STM32F4 / Cortex-M4, ISERA TURQ NPU host MCU, CubeSat OBC.
 * Zero heap allocation (zero malloc), zero static mutable state (0 B .data / 0 B .bss).
 */

#ifndef WERR_TRACK12_C99_H
#define WERR_TRACK12_C99_H

#include "werr_space_edge_core.h"
#include <stddef.h>
#include <stdint.h>

#define WERR_T12_MAX_C     32
#define WERR_T12_MAX_W     128
#define WERR_T12_MAX_FEAT  96   /* 2*32 + 32 = 96 */

/* Exact folded linear head: w_eff[i] = w[i]/sd[i], b_eff = b - sum(w[i]*mu[i]/sd[i]) */
typedef struct {
    int32_t n_feats;
    float   thresh;
    float   b_eff;
    float   w_eff[WERR_T12_MAX_FEAT];
} werr_t12_head_t;

/* Arbitrary-length bitwise 3x TMR encode/decode (protects EVERY byte of Track 2 weights & config!) */
void werr_tmr_encode_bytes(const uint8_t *src, size_t nbytes, uint8_t *dst_3x);
int  werr_tmr_decode_bytes(const uint8_t *src_3x, size_t nbytes, uint8_t *dst);

/* [WerrSoma] Autonomous 50% sensor-channel dropout healing (stack-only, zero malloc) */
int werr_track2_dropout_heal_c99(
    const float *win_in,
    int C,
    int W,
    const int *grp_ids,
    double out_healed[WERR_T12_MAX_C][WERR_T12_MAX_W]
);

/* [Readable-Physics] Extract exact 2*C + 32 scale-invariant Lag-1 + Patch P6 flight features */
int werr_track1_extract_features_c99(
    double x[WERR_T12_MAX_C][WERR_T12_MAX_W],
    int C,
    int W,
    const int *grp_ids,  /* canonical order: 0=gyro, 1=accel, 2=vel, 3=est_acc, 4=ctrl, 5=innov */
    double out_feats[WERR_T12_MAX_FEAT]
);

/* Track 1 bare-metal C99 inference (0 B operator weights + folded linear head) */
float werr_track1_uav_infer_c99(
    const float *win,
    int C,
    int W,
    const int *grp_ids,
    const werr_t12_head_t *head
);

/* Track 2 Hybrid bare-metal C99 inference (dropout healing + Track 1 + GABA shunt + full 3x TMR + 24B CRC-16) */
float werr_track2_uav_infer_c99(
    const float *win,
    int C,
    int W,
    const int *grp_ids,
    const uint8_t *tmr_head_3x, /* length = 3 * sizeof(werr_t12_head_t) OR 3 * active_bytes */
    size_t head_nbytes,
    uint8_t out_pkt_24b[WERR_PACKET_BYTES],
    int *out_n_dead,
    int *out_tmr_corrections
);

#endif /* WERR_TRACK12_C99_H */
