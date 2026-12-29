/*
 * werr_space_edge_core.h
 * Bare-Metal Zero-Malloc Pure C99 Core for Space-Edge & UAV Reflex
 *
 * Explicit Attribution:
 *   - [WerrSoma / SomaOrbit] (Public Zenodo v2.0.0 interface ONLY, DOI 10.5281/zenodo.25570131):
 *       Q16.16 Complex Quadratic Boundary Dynamics (dM), Z/9Z Modular Residue Ring,
 *       72-byte Triple Modular Redundancy (TMR) bitwise majority vote.
 *   - [NASA Space Apps 2026: OrbitalSAR Reflex]:
 *       24-byte <IffffBBH CRC-16 SEU-verified binary orbital/UAV alert packet.
 *
 * Hardware Target: STM32F4 / Cortex-M4, ISERA TURQ NPU host MCU, CubeSat OBC.
 * Zero heap allocation (zero malloc), zero external dependencies beyond stdint/stddef.
 */

#ifndef WERR_SPACE_EDGE_CORE_H
#define WERR_SPACE_EDGE_CORE_H

#include <stddef.h>
#include <stdint.h>

#define WERR_FP_ONE        65536
#define WERR_ESCAPE_LIMIT  262144   /* 4.0 in Q16.16 */
#define WERR_BOUND_TWO     131072   /* 2.0 in Q16.16 */
#define WERR_PACKET_BYTES  24
#define WERR_TMR_BYTES     72

typedef struct {
    int32_t cx_base_q16;
    int32_t cy_base_q16;
    int32_t w_innov_q16;
    int32_t w_kin_q16;
    int32_t g_inh_q16;
    int32_t thresh_q16;
} werr_seed_24b_t;

typedef struct {
    int32_t escape_step;
    int32_t zmod9;
    int32_t in_unit_group;   /* 1 if in U(Z/9Z) = {1,2,4,5,7,8}; 0 if in I_3 = {0,3,6} */
} werr_boundary_res_t;

/* Exact Q16.16 Complex Quadratic Boundary Dynamics (1:1 bit-exact with Lean 4 WerrSomaV2) */
werr_boundary_res_t werr_q16_escape_quad(int32_t cx_q16, int32_t cy_q16, int32_t max_iter);

/* 72-byte TMR bitwise majority-vote encoder and decoder */
void werr_tmr72_encode(const uint8_t seed_24b[WERR_PACKET_BYTES], uint8_t out_72b[WERR_TMR_BYTES]);
int  werr_tmr72_decode(const uint8_t tmr_72b[WERR_TMR_BYTES], uint8_t out_24b[WERR_PACKET_BYTES]);

/* IEEE 802.3 CRC-32 low-16 bits (bit-identical to Python zlib.crc32(body) & 0xFFFF) */
uint16_t werr_crc16_ieee(const uint8_t *data, size_t len);

/* 24-byte <IffffBBH orbital/UAV alert packet encoder & CRC-16 verifier */
void werr_encode_packet_24b(
    uint32_t timestamp_s,
    float f0,
    float f1,
    float f2,
    float confidence,
    uint8_t alert_code,
    uint8_t severity_u8,
    uint8_t out_pkt[WERR_PACKET_BYTES]
);
int werr_verify_packet_24b(const uint8_t pkt[WERR_PACKET_BYTES]);

/* Zero-malloc pure C99 Track 3 v2 per-group UAV sensory + Q16.16 inference */
float werr_track3_uav_v2_infer_c99(
    const float *win,         /* row-major (C, W) */
    int C,
    int W,
    const int *grp_ids,       /* length C, group index in [0..n_groups-1]; last group = innov, group 1 = accel */
    int n_groups,
    int accel_grp_id,
    int innov_grp_id,
    const uint8_t tmr_seed_72b[WERR_TMR_BYTES],
    uint8_t out_pkt_24b[WERR_PACKET_BYTES]
);

#endif /* WERR_SPACE_EDGE_CORE_H */
