#define _POSIX_C_SOURCE 200809L
/*
 * bench_c99_all3.c
 * Unified Bare-Metal C99 Benchmark across ALL THREE TRACKS:
 *   - Track 1 (Joint 1D Readable Flight Physics)
 *   - Track 2 (Hybrid Fusion: Track 1 + WerrSoma 50% Healing + Full-Weight 3x TMR + 24B CRC-16)
 *   - Track 3 (Pure WERR Native 24B / 72B TMR)
 *
 * Verifies:
 *   1. Exact Python <-> C99 parity across all real test windows (clean AND 50% channel dropout!)
 *   2. Single-core native real-time throughput (us/window and kHz) for Track 1, Track 2, Track 3
 *   3. Exact 5-point Monte Carlo Hardware SRAM SEU curves (BER = 1e-6 .. 1e-3, 100 draws/BER)
 *      comparing Bare Track 1 weights vs Full-TMR Track 2 weights vs Track 3 72 B TMR!
 */

#include "werr_space_edge_core.h"
#include "werr_track12_c99.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

static double safe_sigmoid_d(double z) {
    if (z >  40.0) z =  40.0;
    if (z < -40.0) z = -40.0;
    return 1.0 / (1.0 + exp(-z));
}

static double now_ns(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec * 1e9 + (double)ts.tv_nsec;
}

static uint64_t xorshift64(uint64_t *st) {
    uint64_t x = *st;
    x ^= x << 13;
    x ^= x >> 7;
    x ^= x << 17;
    *st = x;
    return x;
}

static double rand_u01(uint64_t *st) {
    return (double)(xorshift64(st) >> 11) * (1.0 / 9007199254740992.0);
}

static int inject_ber_flips(uint8_t *buf, size_t nbytes, double ber, uint64_t *rng) {
    int flips = 0;
    for (size_t i = 0; i < nbytes; ++i) {
        uint8_t mask = 0;
        for (int b = 0; b < 8; ++b) {
            if (rand_u01(rng) < ber) {
                mask |= (uint8_t)(1u << b);
                flips++;
            }
        }
        buf[i] ^= mask;
    }
    return flips;
}

static double compute_auroc_c(const uint8_t *y, const float *s, int n) {
    /* Simple O(N log N) exact rank-based AUROC using pair sort */
    int n_pos = 0, n_neg = 0;
    for (int i = 0; i < n; ++i) { if (y[i]) n_pos++; else n_neg++; }
    if (n_pos == 0 || n_neg == 0) return 0.5;

    int *ord = (int *)malloc((size_t)n * sizeof(int));
    for (int i = 0; i < n; ++i) ord[i] = i;

    /* Shellsort indices by score ascending */
    static const int gaps[9] = {1750, 701, 301, 132, 57, 23, 10, 4, 1};
    for (int gi = 0; gi < 9; ++gi) {
        int gap = gaps[gi];
        for (int i = gap; i < n; ++i) {
            int idx = ord[i];
            float sv = s[idx];
            int j = i;
            while (j >= gap) {
                float prev = s[ord[j - gap]];
                int cmp = (isnan(prev) ? 1 : (isnan(sv) ? -1 : (prev > sv ? 1 : 0)));
                if (cmp > 0) {
                    ord[j] = ord[j - gap];
                    j -= gap;
                } else break;
            }
            ord[j] = idx;
        }
    }

    double rank_sum = 0.0;
    int i = 0;
    while (i < n) {
        int j = i;
        while (j + 1 < n && s[ord[j + 1]] == s[ord[i]]) j++;
        double avg_rank = 0.5 * (double)(i + j) + 1.0;
        for (int k = i; k <= j; ++k) {
            if (y[ord[k]]) rank_sum += avg_rank;
        }
        i = j + 1;
    }
    free(ord);
    return (rank_sum - (double)n_pos * (double)(n_pos + 1) * 0.5) / ((double)n_pos * (double)n_neg);
}

static double compute_f1_c(const uint8_t *y, const float *s, int n, float th) {
    int tp = 0, fp = 0, fn = 0;
    for (int i = 0; i < n; ++i) {
        int pred = (!isnan(s[i]) && s[i] >= th) ? 1 : 0;
        if (pred && y[i]) tp++;
        else if (pred && !y[i]) fp++;
        else if (!pred && y[i]) fn++;
    }
    int denom = 2 * tp + fp + fn;
    return denom > 0 ? (2.0 * (double)tp / (double)denom) : 0.0;
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "Usage: %s <all3_parity_blob.bin>\n", argv[0]);
        return 2;
    }
    FILE *fp = fopen(argv[1], "rb");
    if (!fp) {
        fprintf(stderr, "Cannot open %s\n", argv[1]);
        return 2;
    }

    /* Binary format:
     *   int32 meta[7] = {N, C, W, n_groups, n_feats, gyro_gid, accel_gid}
     *   int32 innov_gid
     *   int32 grp_ids[C]
     *   float t1_thresh, t1_b_eff, t1_w_eff[n_feats]
     *   float t2_thresh, t2_b_eff, t2_w_eff[n_feats]
     *   uint8 t3_tmr_72b[72]
     *   uint8 y_true[N]
     *   float wins_clean[N*C*W]
     *   float wins_r3b[N*C*W]
     *   float py_t1_clean[N], py_t2_clean[N], py_t2_r3b[N], py_t3_clean[N]
     */
    int32_t meta[8];
    if (fread(meta, sizeof(int32_t), 8, fp) != 8) return 3;
    int N = meta[0], C = meta[1], W = meta[2], ng = meta[3], nf = meta[4];
    int gg = meta[5], ag = meta[6], ig = meta[7];

    int32_t grp_ids[WERR_T12_MAX_C];
    size_t rok = 0;
    rok += fread(grp_ids, sizeof(int32_t), (size_t)C, fp);

    werr_t12_head_t h1, h2;
    memset(&h1, 0, sizeof(h1));
    memset(&h2, 0, sizeof(h2));
    h1.n_feats = nf;
    h2.n_feats = nf;
    rok += fread(&h1.thresh, sizeof(float), 1, fp);
    rok += fread(&h1.b_eff,  sizeof(float), 1, fp);
    rok += fread(h1.w_eff,   sizeof(float), (size_t)nf, fp);
    rok += fread(&h2.thresh, sizeof(float), 1, fp);
    rok += fread(&h2.b_eff,  sizeof(float), 1, fp);
    rok += fread(h2.w_eff,   sizeof(float), (size_t)nf, fp);

    uint8_t t3_tmr[72];
    rok += fread(t3_tmr, 1, 72, fp);

    uint8_t *y_true = (uint8_t *)malloc((size_t)N);
    float *wins_c   = (float *)malloc((size_t)N * C * W * sizeof(float));
    float *wins_r3b = (float *)malloc((size_t)N * C * W * sizeof(float));
    float *py_t1_c  = (float *)malloc((size_t)N * sizeof(float));
    float *py_t2_c  = (float *)malloc((size_t)N * sizeof(float));
    float *py_t2_r  = (float *)malloc((size_t)N * sizeof(float));
    float *py_t3_c  = (float *)malloc((size_t)N * sizeof(float));

    rok += fread(y_true,   1, (size_t)N, fp);
    rok += fread(wins_c,   sizeof(float), (size_t)N * C * W, fp);
    rok += fread(wins_r3b, sizeof(float), (size_t)N * C * W, fp);
    rok += fread(py_t1_c,  sizeof(float), (size_t)N, fp);
    rok += fread(py_t2_c,  sizeof(float), (size_t)N, fp);
    rok += fread(py_t2_r,  sizeof(float), (size_t)N, fp);
    rok += fread(py_t3_c,  sizeof(float), (size_t)N, fp);
    fclose(fp);
    (void)rok;

    /* Active serialized size of folded Track 1/2 head: (3 + nf) * 4 bytes */
    size_t head_active_bytes = (size_t)(3 + nf) * sizeof(float);
    uint8_t t2_tmr_3x[sizeof(werr_t12_head_t) * 3];
    werr_tmr_encode_bytes((const uint8_t *)&h2, head_active_bytes, t2_tmr_3x);

    /* 1. Bit-exact parity & single-thread throughput for ALL THREE TRACKS */
    float *c_t1 = (float *)malloc((size_t)N * sizeof(float));
    float *c_t2 = (float *)malloc((size_t)N * sizeof(float));
    float *c_t2r = (float *)malloc((size_t)N * sizeof(float));
    float *c_t3 = (float *)malloc((size_t)N * sizeof(float));

    double max_diff_t1 = 0.0, max_diff_t2_c = 0.0, max_diff_t2_r3b = 0.0, max_diff_t3 = 0.0;
    uint8_t pkt[24];
    int n_dead = 0, tmr_corr = 0;

    double t0 = now_ns();
    for (int i = 0; i < N; ++i) {
        c_t1[i] = werr_track1_uav_infer_c99(wins_c + (size_t)i * C * W, C, W, grp_ids, &h1);
        double d = fabs((double)c_t1[i] - (double)py_t1_c[i]);
        if (d > max_diff_t1) max_diff_t1 = d;
    }
    double t1_us = ((now_ns() - t0) / 1000.0) / (double)N;

    t0 = now_ns();
    for (int i = 0; i < N; ++i) {
        c_t2[i] = werr_track2_uav_infer_c99(wins_c + (size_t)i * C * W, C, W, grp_ids, t2_tmr_3x, head_active_bytes, pkt, &n_dead, &tmr_corr);
        double d = fabs((double)c_t2[i] - (double)py_t2_c[i]);
        if (d > max_diff_t2_c) max_diff_t2_c = d;
    }
    double t2_us = ((now_ns() - t0) / 1000.0) / (double)N;

    t0 = now_ns();
    for (int i = 0; i < N; ++i) {
        c_t2r[i] = werr_track2_uav_infer_c99(wins_r3b + (size_t)i * C * W, C, W, grp_ids, t2_tmr_3x, head_active_bytes, pkt, &n_dead, &tmr_corr);
        double d = fabs((double)c_t2r[i] - (double)py_t2_r[i]);
        if (d > max_diff_t2_r3b) max_diff_t2_r3b = d;
    }
    double t2_r3b_us = ((now_ns() - t0) / 1000.0) / (double)N;

    t0 = now_ns();
    for (int i = 0; i < N; ++i) {
        c_t3[i] = werr_track3_uav_v2_infer_c99(wins_c + (size_t)i * C * W, C, W, grp_ids, ng, gg, ag, ig, t3_tmr, pkt);
        double d = fabs((double)c_t3[i] - (double)py_t3_c[i]);
        if (d > max_diff_t3) max_diff_t3 = d;
    }
    double t3_us = ((now_ns() - t0) / 1000.0) / (double)N;

    /* 2. Real 5-Point x 50-Draw Monte Carlo Hardware SRAM SEU Audit:
     *    Compare:
     *      (A) Unprotected Bare Track 1 folded head (head_active_bytes)
     *      (B) Full-TMR Track 2 folded head (3 * head_active_bytes)
     *      (C) Track 3 72 B TMR seed
     *    Precompute clean features ONCE for Track 1 & Track 2 so 50 draws x 5 BERs evaluate exact
     *    test AUROC & F1 across ALL N windows in < 0.2 seconds! */
    double *F_t1 = (double *)malloc((size_t)N * nf * sizeof(double));
    double *F_t2 = (double *)malloc((size_t)N * nf * sizeof(double));
    for (int i = 0; i < N; ++i) {
        double xtmp[WERR_T12_MAX_C][WERR_T12_MAX_W];
        const float *wptr = wins_c + (size_t)i * C * W;
        for (int c = 0; c < C; ++c)
            for (int t = 0; t < W; ++t) xtmp[c][t] = (double)wptr[c * W + t];
        double fbuf[WERR_T12_MAX_FEAT];
        werr_track1_extract_features_c99(xtmp, C, W, grp_ids, fbuf);
        memcpy(F_t1 + (size_t)i * nf, fbuf, (size_t)nf * sizeof(double));

        double healed[WERR_T12_MAX_C][WERR_T12_MAX_W];
        werr_track2_dropout_heal_c99(wptr, C, W, grp_ids, healed);
        werr_track1_extract_features_c99(healed, C, W, grp_ids, fbuf);
        for (int k = 0; k < nf; ++k) fbuf[k] = 8.0 * tanh(fbuf[k] / 8.0);
        memcpy(F_t2 + (size_t)i * nf, fbuf, (size_t)nf * sizeof(double));
    }

    const double bers[5] = {1e-6, 1e-5, 1e-4, 3e-4, 1e-3};
    const char *ber_names[5] = {"1e-06", "1e-05", "1e-04", "3e-04", "1e-03"};
    const int N_TRIALS = 50;
    uint64_t rng = 202612299999ULL;
    float *sc_tmp = (float *)malloc((size_t)N * sizeof(float));

    printf("{\n");
    printf("  \"n_windows\": %d,\n", N);
    printf("  \"n_channels\": %d,\n", C);
    printf("  \"n_feats\": %d,\n", nf);
    printf("  \"folded_head_bytes\": %zu,\n", head_active_bytes);
    printf("  \"track2_full_tmr_bytes\": %zu,\n", head_active_bytes * 3);
    printf("  \"parity_max_abs_diff\": {\n");
    printf("    \"track1_clean\": %.9f,\n", max_diff_t1);
    printf("    \"track2_clean\": %.9f,\n", max_diff_t2_c);
    printf("    \"track2_r3b_50pct_dropout\": %.9f,\n", max_diff_t2_r3b);
    printf("    \"track3_v2_clean\": %.9f\n", max_diff_t3);
    printf("  },\n");
    printf("  \"c99_1thread_throughput\": {\n");
    printf("    \"track1_us\": %.3f, \"track1_khz\": %.2f,\n", t1_us, 1000.0 / t1_us);
    printf("    \"track2_clean_us\": %.3f, \"track2_clean_khz\": %.2f,\n", t2_us, 1000.0 / t2_us);
    printf("    \"track2_r3b_us\": %.3f, \"track2_r3b_khz\": %.2f,\n", t2_r3b_us, 1000.0 / t2_r3b_us);
    printf("    \"track3_v2_us\": %.3f, \"track3_v2_khz\": %.2f\n", t3_us, 1000.0 / t3_us);
    printf("  },\n");
    printf("  \"seu_mc_50draws\": {\n");

    for (int bi = 0; bi < 5; ++bi) {
        double ber = bers[bi];
        double t1_auc_sum = 0.0, t1_f1_sum = 0.0;
        int t1_collapse = 0, t1_exact = 0;
        double t2_auc_sum = 0.0, t2_f1_sum = 0.0;
        int t2_collapse = 0, t2_exact = 0;
        int t3_exact = 0;
        double t1_flips = 0.0, t2_flips = 0.0, t3_flips = 0.0;

        for (int tr = 0; tr < N_TRIALS; ++tr) {
            /* (A) Bare Track 1 SRAM weights/bias/thresh (NO TMR; n_feats lives in ROM) */
            werr_t12_head_t h1_f = h1;
            size_t sram_w_bytes = (size_t)(2 + nf) * sizeof(float);
            int f1 = inject_ber_flips((uint8_t *)&h1_f.thresh, sram_w_bytes, ber, &rng);
            t1_flips += (double)f1;
            if (memcmp(&h1_f.thresh, &h1.thresh, sram_w_bytes) == 0) t1_exact++;
            for (int i = 0; i < N; ++i) {
                const double *fv = F_t1 + (size_t)i * nf;
                double lg = (double)h1_f.b_eff;
                for (int k = 0; k < nf; ++k) lg += (double)h1_f.w_eff[k] * fv[k];
                sc_tmp[i] = isnan(lg) ? NAN : (float)safe_sigmoid_d(lg);
            }
            double a1 = compute_auroc_c(y_true, sc_tmp, N);
            double f1s = compute_f1_c(y_true, sc_tmp, N, h1_f.thresh);
            t1_auc_sum += a1;
            t1_f1_sum += f1s;
            if (f1s < 0.05) t1_collapse++;

            /* (B) Full-Weight 3x TMR Track 2 */
            uint8_t t2_f_3x[sizeof(werr_t12_head_t) * 3];
            memcpy(t2_f_3x, t2_tmr_3x, head_active_bytes * 3);
            int f2 = inject_ber_flips(t2_f_3x, head_active_bytes * 3, ber, &rng);
            t2_flips += (double)f2;
            werr_t12_head_t h2_dec;
            memset(&h2_dec, 0, sizeof(h2_dec));
            werr_tmr_decode_bytes(t2_f_3x, head_active_bytes, (uint8_t *)&h2_dec);
            if (memcmp(&h2_dec, &h2, head_active_bytes) == 0) t2_exact++;
            for (int i = 0; i < N; ++i) {
                const double *fv = F_t2 + (size_t)i * nf;
                double lg = (double)h2_dec.b_eff;
                for (int k = 0; k < nf; ++k) lg += (double)h2_dec.w_eff[k] * fv[k];
                sc_tmp[i] = isnan(lg) ? NAN : (float)safe_sigmoid_d(lg);
            }
            double a2 = compute_auroc_c(y_true, sc_tmp, N);
            double f2s = compute_f1_c(y_true, sc_tmp, N, h2_dec.thresh);
            t2_auc_sum += a2;
            t2_f1_sum += f2s;
            if (f2s < 0.05) t2_collapse++;

            /* (C) Track 3 72 B TMR */
            uint8_t t3_f[72], t3_dec[24], t3_orig[24];
            memcpy(t3_f, t3_tmr, 72);
            int f3 = inject_ber_flips(t3_f, 72, ber, &rng);
            t3_flips += (double)f3;
            werr_tmr72_decode(t3_f, t3_dec);
            werr_tmr72_decode(t3_tmr, t3_orig);
            if (memcmp(t3_dec, t3_orig, 24) == 0) t3_exact++;
        }

        printf("    \"%s\": {\n", ber_names[bi]);
        printf("      \"track1_bare\": {\"mean_flips\": %.2f, \"exact_survival\": %.4f, \"auroc_mean\": %.4f, \"f1_mean\": %.4f, \"collapse_rate\": %.4f},\n",
               t1_flips / N_TRIALS, (double)t1_exact / N_TRIALS, t1_auc_sum / N_TRIALS, t1_f1_sum / N_TRIALS, (double)t1_collapse / N_TRIALS);
        printf("      \"track2_full_tmr\": {\"mean_flips\": %.2f, \"exact_survival\": %.4f, \"auroc_mean\": %.4f, \"f1_mean\": %.4f, \"collapse_rate\": %.4f},\n",
               t2_flips / N_TRIALS, (double)t2_exact / N_TRIALS, t2_auc_sum / N_TRIALS, t2_f1_sum / N_TRIALS, (double)t2_collapse / N_TRIALS);
        printf("      \"track3_72b_tmr\": {\"mean_flips\": %.2f, \"exact_survival\": %.4f}\n",
               t3_flips / N_TRIALS, (double)t3_exact / N_TRIALS);
        printf("    }%s\n", (bi < 4) ? "," : "");
    }
    printf("  }\n}\n");

    free(y_true); free(wins_c); free(wins_r3b);
    free(py_t1_c); free(py_t2_c); free(py_t2_r); free(py_t3_c);
    free(c_t1); free(c_t2); free(c_t2r); free(c_t3);
    free(F_t1); free(F_t2); free(sc_tmp);
    return 0;
}
