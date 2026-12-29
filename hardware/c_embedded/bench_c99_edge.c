#define _POSIX_C_SOURCE 200809L
/*
 * bench_c99_edge.c
 * Native C99 Benchmark, Bit-Exact Python Parity Audit & 100k-Trial Monte Carlo SEU Verifier.
 */

#include "werr_space_edge_core.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

static uint64_t xorshift64(uint64_t *st) {
    uint64_t x = *st;
    x ^= x << 13;
    x ^= x >> 7;
    x ^= x << 17;
    *st = x;
    return x;
}

static double now_ns(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec * 1e9 + (double)ts.tv_nsec;
}

int main(int argc, char **argv) {
    /* 1. Verify exact Lean 4 Q16.16 vectors */
    werr_boundary_res_t r1 = werr_q16_escape_quad(65536, 65536, 9);
    werr_boundary_res_t r2 = werr_q16_escape_quad(0, 16384, 9);
    int lean_ok = (r1.escape_step == 2 && r1.in_unit_group == 1 &&
                   r2.escape_step == 9 && r2.in_unit_group == 0);

    /* 2. Exhaustive 192/192 CRC-16 + 576/576 72B TMR single-bit SEU check */
    uint8_t pkt[24], tmr[72], dec[24];
    werr_encode_packet_24b(1766966400u, 0.25f, 0.72f, 0.67f, 0.88f, 4u, 224u, pkt);
    int crc_caught = 0;
    for (int bi = 0; bi < 24; ++bi) {
        for (int bit = 0; bit < 8; ++bit) {
            uint8_t cpy[24];
            memcpy(cpy, pkt, 24);
            cpy[bi] ^= (uint8_t)(1u << bit);
            if (!werr_verify_packet_24b(cpy)) crc_caught++;
        }
    }

    werr_tmr72_encode(pkt, tmr);
    int tmr_rec = 0;
    for (int bi = 0; bi < 72; ++bi) {
        for (int bit = 0; bit < 8; ++bit) {
            uint8_t cpy[72];
            memcpy(cpy, tmr, 72);
            cpy[bi] ^= (uint8_t)(1u << bit);
            werr_tmr72_decode(cpy, dec);
            if (memcmp(dec, pkt, 24) == 0) tmr_rec++;
        }
    }

    /* 3. 100,000-trial Monte Carlo multi-bit (1, 2, 3 random bit flips) TMR survival */
    uint64_t rng = 202612291337ULL;
    const int MC = 100000;
    int surv[4] = {0, 0, 0, 0};
    for (int k = 1; k <= 3; ++k) {
        int ok = 0;
        for (int tr = 0; tr < MC; ++tr) {
            uint8_t cpy[72];
            memcpy(cpy, tmr, 72);
            for (int f = 0; f < k; ++f) {
                uint32_t pos = (uint32_t)(xorshift64(&rng) % 576u);
                cpy[pos / 8u] ^= (uint8_t)(1u << (pos % 8u));
            }
            werr_tmr72_decode(cpy, dec);
            if (memcmp(dec, pkt, 24) == 0) ok++;
        }
        surv[k] = ok;
    }

    /* 4. Real exported test-window C99 <-> Python parity & native latency audit (optional argv[1]) */
    double max_abs_diff = -1.0;
    double mean_us_per_win = -1.0;
    double q16_ns_per_call = 0.0;
    int n_checked = 0;

    /* Pure Q16.16 core throughput (1,000,000 calls) */
    volatile int32_t sink = 0;
    double t0 = now_ns();
    for (int i = 0; i < 1000000; ++i) {
        werr_boundary_res_t br = werr_q16_escape_quad((i * 131) % 131072 - 65536, (i * 71) % 65536 - 32768, 9);
        sink += br.escape_step;
    }
    q16_ns_per_call = (now_ns() - t0) / 1000000.0;

    if (argc >= 2) {
        /* Binary file format: int32 N, C, W, n_groups, gyro_gid, accel_gid, innov_gid;
         * int32 grp_ids[C]; uint8 tmr_72b[72]; float32 wins[N*C*W]; float32 py_scores[N] */
        FILE *fp = fopen(argv[1], "rb");
        if (fp) {
            int32_t meta[7];
            if (fread(meta, sizeof(int32_t), 7, fp) == 7) {
                int N = meta[0], C = meta[1], W = meta[2], ng = meta[3], gg = meta[4], ag = meta[5], ig = meta[6];
                int32_t grp_ids[64];
                uint8_t seed_tmr[72];
                size_t r_ok = 0;
                r_ok += fread(grp_ids, sizeof(int32_t), (size_t)C, fp);
                r_ok += fread(seed_tmr, 1, 72, fp);
                float *wins = (float *)malloc((size_t)N * C * W * sizeof(float));
                float *py_sc = (float *)malloc((size_t)N * sizeof(float));
                r_ok += fread(wins, sizeof(float), (size_t)N * C * W, fp);
                r_ok += fread(py_sc, sizeof(float), (size_t)N, fp);
                (void)r_ok;

                max_abs_diff = 0.0;
                uint8_t out_pkt[24];
                double ts0 = now_ns();
                for (int i = 0; i < N; ++i) {
                    float c_sc = werr_track3_uav_v2_infer_c99(
                        wins + (size_t)i * C * W, C, W, grp_ids, ng, gg, ag, ig, seed_tmr, out_pkt
                    );
                    double d = fabs((double)c_sc - (double)py_sc[i]);
                    if (d > max_abs_diff) max_abs_diff = d;
                }
                mean_us_per_win = ((now_ns() - ts0) / 1000.0) / (double)N;
                n_checked = N;
                free(wins);
                free(py_sc);
            }
            fclose(fp);
        }
    }

    printf(
        "{\n"
        "  \"lean4_q16_parity\": %s,\n"
        "  \"crc16_single_bit_caught\": %d,\n"
        "  \"tmr72_single_bit_recovered\": %d,\n"
        "  \"mc_100k_tmr_1bit_survival\": %.6f,\n"
        "  \"mc_100k_tmr_2bit_survival\": %.6f,\n"
        "  \"mc_100k_tmr_3bit_survival\": %.6f,\n"
        "  \"q16_core_ns_per_eval\": %.2f,\n"
        "  \"c99_windows_checked\": %d,\n"
        "  \"c99_vs_python_max_abs_diff\": %.8f,\n"
        "  \"c99_uav_v2_mean_us_per_window\": %.3f,\n"
        "  \"c99_uav_v2_max_realtime_khz\": %.2f\n"
        "}\n",
        lean_ok ? "true" : "false",
        crc_caught,
        tmr_rec,
        (double)surv[1] / (double)MC,
        (double)surv[2] / (double)MC,
        (double)surv[3] / (double)MC,
        q16_ns_per_call,
        n_checked,
        max_abs_diff,
        mean_us_per_win,
        (mean_us_per_win > 0.0) ? (1000.0 / mean_us_per_win) : 0.0
    );
    (void)sink;
    return lean_ok && (crc_caught == 192) && (tmr_rec == 576) ? 0 : 1;
}
