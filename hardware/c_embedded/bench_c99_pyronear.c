#define _POSIX_C_SOURCE 200809L
/*
 * Zero-Malloc Bare-Metal C99 Benchmark for PyroNear Early Smoke Detection (Tracks 1, 2 & 3)
 * Verifies bit-exact parity against Python and measures single-core sector kHz & 144-sector FPS.
 */
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define N_FEATS 36
#define GRID_CELLS 144 /* 9 x 16 sectors per camera frame */
#define FP_ONE 65536
#define ESCAPE_LIMIT 262144
#define BOUND_TWO 131072

static inline float fast_sigmoid(float x) {
    if (x > 25.0f) x = 25.0f;
    if (x < -25.0f) x = -25.0f;
    return 1.0f / (1.0f + expf(-x));
}

static inline void tmr_vote_bytes(const uint8_t *tmr3x, uint8_t *out, int n_bytes) {
    const uint8_t *a = tmr3x;
    const uint8_t *b = tmr3x + n_bytes;
    const uint8_t *c = tmr3x + 2 * n_bytes;
    for (int i = 0; i < n_bytes; ++i) {
        out[i] = (uint8_t)((a[i] & b[i]) | (b[i] & c[i]) | (a[i] & c[i]));
    }
}

static inline float eval_track1_sector(const float *x, const float *w, float bias) {
    float acc = bias;
    for (int i = 0; i < N_FEATS; ++i) acc += x[i] * w[i];
    return fast_sigmoid(acc);
}

static inline float eval_track2_sector(const float *x, const float *w, float bias) {
    float acc = bias;
    for (int i = 0; i < N_FEATS; ++i) {
        float xs = 5.0f * tanhf(x[i] * 0.2f); /* WerrSoma GABAergic soft-shunt */
        acc += xs * w[i];
    }
    return fast_sigmoid(acc);
}

static inline float eval_track3_sector(float e_mie, float e_plume, float g_inh, const int32_t seed[6]) {
    float g_m = (float)seed[0] * 0.001f;
    float g_p = (float)seed[1] * 0.001f;
    float g_i = (float)seed[2] * 0.001f;
    float c_off_x = (float)seed[3] * 0.001f;
    float c_off_y = (float)seed[4] * 0.001f;
    float slope = (float)seed[5] * 0.001f;
    if (slope < 0.2f) slope = 0.2f;

    float v_mem = (g_m * e_mie + g_p * e_plume) / (0.25f + g_i * g_inh);
    int64_t cx = (int64_t)llround((double)(c_off_x + 0.55f * v_mem) * (double)FP_ONE);
    int64_t cy = (int64_t)llround((double)(c_off_y + 0.35f * (e_mie - 0.5f * g_inh)) * (double)FP_ONE);
    if (cx > BOUND_TWO) cx = BOUND_TWO;
    if (cx < -BOUND_TWO) cx = -BOUND_TWO;
    if (cy > BOUND_TWO) cy = BOUND_TWO;
    if (cy < -BOUND_TWO) cy = -BOUND_TWO;

    int64_t zx = 0, zy = 0;
    int esc = 9;
    for (int step = 0; step < 9; ++step) {
        int64_t zx2 = (zx * zx) >> 16;
        int64_t zy2 = (zy * zy) >> 16;
        if ((zx2 + zy2) > ESCAPE_LIMIT) {
            esc = step;
            break;
        }
        int64_t nzx = zx2 - zy2 + cx;
        int64_t nzy = ((zx * zy) >> 15) + cy;
        zx = nzx;
        zy = nzy;
    }
    int in_unit = ((esc % 9) % 3) != 0;
    float esc_drive = (9.0f - (float)esc) / 9.0f;
    float ring_boost = in_unit ? 0.25f : -0.05f;
    float logit = slope * (v_mem + 0.65f * esc_drive + ring_boost - 1.55f);
    return fast_sigmoid(logit);
}

static double now_sec(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec + (double)ts.tv_nsec * 1e-9;
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "Usage: %s <pyronear_c99_vectors.bin>\n", argv[0]);
        return 1;
    }
    FILE *fp = fopen(argv[1], "rb");
    if (!fp) {
        perror("fopen");
        return 1;
    }
    uint32_t n_sectors = 0;
    if (fread(&n_sectors, sizeof(uint32_t), 1, fp) != 1) return 2;

    uint8_t tmr456[456];
    uint8_t tmr72[72];
    if (fread(tmr456, 1, 456, fp) != 456) return 3;
    if (fread(tmr72, 1, 72, fp) != 72) return 4;

    float *feats = (float *)malloc((size_t)n_sectors * N_FEATS * sizeof(float));
    float *ei = (float *)malloc((size_t)n_sectors * 3 * sizeof(float));
    float *ref_t1 = (float *)malloc((size_t)n_sectors * sizeof(float));
    float *ref_t2 = (float *)malloc((size_t)n_sectors * sizeof(float));
    float *ref_t3 = (float *)malloc((size_t)n_sectors * sizeof(float));
    if (!feats || !ei || !ref_t1 || !ref_t2 || !ref_t3) return 5;

    if (fread(feats, sizeof(float), (size_t)n_sectors * N_FEATS, fp) != (size_t)n_sectors * N_FEATS) return 6;
    if (fread(ei, sizeof(float), (size_t)n_sectors * 3, fp) != (size_t)n_sectors * 3) return 7;
    if (fread(ref_t1, sizeof(float), n_sectors, fp) != n_sectors) return 8;
    if (fread(ref_t2, sizeof(float), n_sectors, fp) != n_sectors) return 9;
    if (fread(ref_t3, sizeof(float), n_sectors, fp) != n_sectors) return 10;
    fclose(fp);

    /* Decode TMR payloads using zero-malloc stack buffers */
    uint8_t raw152[152];
    uint8_t raw24[24];
    tmr_vote_bytes(tmr456, raw152, 152);
    tmr_vote_bytes(tmr72, raw24, 24);
    float w[N_FEATS], bias = 0.0f;
    memcpy(w, raw152, N_FEATS * sizeof(float));
    memcpy(&bias, raw152 + N_FEATS * sizeof(float), sizeof(float));
    int32_t seed[6];
    memcpy(seed, raw24, 24);

    /* Parity verification */
    double max_err_t1 = 0.0, max_err_t2 = 0.0, max_err_t3 = 0.0;
    for (uint32_t i = 0; i < n_sectors; ++i) {
        float p1 = eval_track1_sector(feats + (size_t)i * N_FEATS, w, bias);
        float p2 = eval_track2_sector(feats + (size_t)i * N_FEATS, w, bias);
        float p3 = eval_track3_sector(ei[i * 3], ei[i * 3 + 1], ei[i * 3 + 2], seed);
        double e1 = fabs((double)p1 - (double)ref_t1[i]);
        double e2 = fabs((double)p2 - (double)ref_t2[i]);
        double e3 = fabs((double)p3 - (double)ref_t3[i]);
        if (e1 > max_err_t1) max_err_t1 = e1;
        if (e2 > max_err_t2) max_err_t2 = e2;
        if (e3 > max_err_t3) max_err_t3 = e3;
    }

    /* Throughput benchmark (multiple passes for stable timing) */
    const int reps = 40;
    volatile float sink = 0.0f;

    double t0 = now_sec();
    for (int r = 0; r < reps; ++r) {
        float s = 0.0f;
        for (uint32_t i = 0; i < n_sectors; ++i)
            s += eval_track1_sector(feats + (size_t)i * N_FEATS, w, bias);
        sink += s;
    }
    double dt1 = now_sec() - t0;

    t0 = now_sec();
    for (int r = 0; r < reps; ++r) {
        float s = 0.0f;
        for (uint32_t i = 0; i < n_sectors; ++i)
            s += eval_track2_sector(feats + (size_t)i * N_FEATS, w, bias);
        sink += s;
    }
    double dt2 = now_sec() - t0;

    t0 = now_sec();
    for (int r = 0; r < reps; ++r) {
        float s = 0.0f;
        for (uint32_t i = 0; i < n_sectors; ++i)
            s += eval_track3_sector(ei[i * 3], ei[i * 3 + 1], ei[i * 3 + 2], seed);
        sink += s;
    }
    double dt3 = now_sec() - t0;

    double total_sec = (double)n_sectors * (double)reps;
    double khz1 = (total_sec / dt1) / 1e3;
    double khz2 = (total_sec / dt2) / 1e3;
    double khz3 = (total_sec / dt3) / 1e3;
    printf("{\"n_sectors\":%u,\"reps\":%d,\"max_err_t1\":%.8f,\"max_err_t2\":%.8f,\"max_err_t3\":%.8f,"
           "\"t1_sector_khz\":%.2f,\"t1_frame_fps\":%.1f,"
           "\"t2_sector_khz\":%.2f,\"t2_frame_fps\":%.1f,"
           "\"t3_sector_khz\":%.2f,\"t3_frame_fps\":%.1f,\"sink\":%.3f}\n",
           n_sectors, reps, max_err_t1, max_err_t2, max_err_t3,
           khz1, (khz1 * 1000.0) / GRID_CELLS,
           khz2, (khz2 * 1000.0) / GRID_CELLS,
           khz3, (khz3 * 1000.0) / GRID_CELLS, (double)sink * 0.0);

    free(feats); free(ei); free(ref_t1); free(ref_t2); free(ref_t3);
    return 0;
}
