/*
 * werr_space_edge_core.c
 * Bare-Metal Zero-Malloc Pure C99 Implementation of WerrSoma-Core Q16.16, 72B TMR & 24B CRC-16.
 * Strictly uses public Zenodo v2.0.0 interface (DOI: 10.5281/zenodo.25570131).
 */

#include "werr_space_edge_core.h"
#include <math.h>
#include <string.h>

static inline int32_t clamp_q16(int32_t v) {
    if (v < -WERR_BOUND_TWO) return -WERR_BOUND_TWO;
    if (v >  WERR_BOUND_TWO) return  WERR_BOUND_TWO;
    return v;
}

werr_boundary_res_t werr_q16_escape_quad(int32_t cx_q16, int32_t cy_q16, int32_t max_iter) {
    int64_t cx = (int64_t)clamp_q16(cx_q16);
    int64_t cy = (int64_t)clamp_q16(cy_q16);
    int64_t zx = 0;
    int64_t zy = 0;
    int32_t esc = max_iter;

    for (int32_t step = 0; step < max_iter; ++step) {
        int64_t zx2 = (zx * zx) >> 16;
        int64_t zy2 = (zy * zy) >> 16;
        if (zx2 + zy2 > (int64_t)WERR_ESCAPE_LIMIT) {
            esc = step;
            break;
        }
        int64_t nzx = zx2 - zy2 + cx;
        int64_t nzy = ((zx * zy) >> 15) + cy;
        zx = nzx;
        zy = nzy;
    }

    werr_boundary_res_t r;
    r.escape_step = esc;
    r.zmod9 = esc % 9;
    r.in_unit_group = ((r.zmod9 % 3) != 0) ? 1 : 0;
    return r;
}

void werr_tmr72_encode(const uint8_t seed_24b[WERR_PACKET_BYTES], uint8_t out_72b[WERR_TMR_BYTES]) {
    memcpy(out_72b + 0,  seed_24b, WERR_PACKET_BYTES);
    memcpy(out_72b + 24, seed_24b, WERR_PACKET_BYTES);
    memcpy(out_72b + 48, seed_24b, WERR_PACKET_BYTES);
}

int werr_tmr72_decode(const uint8_t tmr_72b[WERR_TMR_BYTES], uint8_t out_24b[WERR_PACKET_BYTES]) {
    int corrections = 0;
    for (int i = 0; i < WERR_PACKET_BYTES; ++i) {
        uint8_t a = tmr_72b[i];
        uint8_t b = tmr_72b[i + 24];
        uint8_t c = tmr_72b[i + 48];
        if ((a != b) || (b != c)) {
            corrections += 1;
        }
        out_24b[i] = (uint8_t)((a & b) | (b & c) | (a & c));
    }
    return corrections;
}

uint16_t werr_crc16_ieee(const uint8_t *data, size_t len) {
    uint32_t crc = 0xFFFFFFFFu;
    for (size_t i = 0; i < len; ++i) {
        crc ^= (uint32_t)data[i];
        for (int b = 0; b < 8; ++b) {
            if (crc & 1u) {
                crc = (crc >> 1) ^ 0xEDB88320u;
            } else {
                crc >>= 1;
            }
        }
    }
    crc ^= 0xFFFFFFFFu;
    return (uint16_t)(crc & 0xFFFFu);
}

void werr_encode_packet_24b(
    uint32_t timestamp_s,
    float f0,
    float f1,
    float f2,
    float confidence,
    uint8_t alert_code,
    uint8_t severity_u8,
    uint8_t out_pkt[WERR_PACKET_BYTES]
) {
    memcpy(out_pkt + 0,  &timestamp_s, 4);
    memcpy(out_pkt + 4,  &f0, 4);
    memcpy(out_pkt + 8,  &f1, 4);
    memcpy(out_pkt + 12, &f2, 4);
    memcpy(out_pkt + 16, &confidence, 4);
    out_pkt[20] = alert_code;
    out_pkt[21] = severity_u8;
    uint16_t crc16 = werr_crc16_ieee(out_pkt, 22);
    out_pkt[22] = (uint8_t)(crc16 & 0xFFu);
    out_pkt[23] = (uint8_t)((crc16 >> 8) & 0xFFu);
}

int werr_verify_packet_24b(const uint8_t pkt[WERR_PACKET_BYTES]) {
    uint16_t exp = werr_crc16_ieee(pkt, 22);
    uint16_t got = (uint16_t)pkt[22] | ((uint16_t)pkt[23] << 8);
    return (exp == got) ? 1 : 0;
}

static inline double med3_d(double a, double b, double c) {
    double mn = (a < b) ? ((a < c) ? a : c) : ((b < c) ? b : c);
    double mx = (a > b) ? ((a > c) ? a : c) : ((b > c) ? b : c);
    return a + b + c - mn - mx;
}

/* Stack-only fixed bounds (zero malloc; supports up to 32 channels x 128 timesteps) */
#define MAX_C 32
#define MAX_W 128
#define MAX_G 8

float werr_track3_uav_v2_infer_c99(
    const float *win,
    int C,
    int W,
    const int *grp_ids,
    int n_groups,
    int gyro_grp_id,
    int accel_grp_id,
    int innov_grp_id,
    const uint8_t tmr_seed_72b[WERR_TMR_BYTES],
    uint8_t out_pkt_24b[WERR_PACKET_BYTES]
) {
    uint8_t seed_raw[WERR_PACKET_BYTES];
    werr_tmr72_decode(tmr_seed_72b, seed_raw);
    werr_seed_24b_t seed;
    memcpy(&seed, seed_raw, sizeof(seed));

    if (C > MAX_C) C = MAX_C;
    if (W > MAX_W) W = MAX_W;
    if (n_groups > MAX_G) n_groups = MAX_G;

    double x_med[MAX_C][MAX_W];
    double rms[MAX_C];
    int alive[MAX_C];
    int n_dead = 0;

    for (int c = 0; c < C; ++c) {
        const float *row = win + c * W;
        double sum_sq = 0.0;
        for (int t = 0; t < W; ++t) {
            double p = (t == 0) ? (double)row[0] : (double)row[t - 1];
            double cur = (double)row[t];
            double n = (t == W - 1) ? (double)row[W - 1] : (double)row[t + 1];
            double m = med3_d(p, cur, n);
            x_med[c][t] = m;
            sum_sq += m * m;
        }
        rms[c] = sqrt(sum_sq / (double)W);
        if (rms[c] >= 1e-6) {
            alive[c] = 1;
        } else {
            alive[c] = 0;
            n_dead++;
        }
    }

    const double eps = 1e-6;
    int half = W / 2;
    double g_rough_sum = 0.0, g_burst_sum = 0.0, g_crest_sum = 0.0, g_drift_sum = 0.0, g_smooth_sum = 0.0;
    double g_rough_max = 0.0, g_smooth_min = 1e9;
    double grp_rms_mean[MAX_G];
    double grp_rms_max[MAX_G];
    double grp_crest_val[MAX_G];
    double grp_drift_val[MAX_G];
    int grp_has[MAX_G];
    int active_groups = 0;

    for (int g = 0; g < n_groups; ++g) {
        int cnt = 0;
        double r_sum = 0.0, r_max = 0.0, dxp_sum = 0.0, tb_sum = 0.0, cf_sum = 0.0, hd_sum = 0.0, ac_sum = 0.0;
        for (int c = 0; c < C; ++c) {
            if (grp_ids[c] != g || !alive[c]) continue;
            cnt++;
            double rc = rms[c] + eps;
            r_sum += rms[c];
            if (rms[c] > r_max) r_max = rms[c];

            double xn[MAX_W];
            double mean_xn = 0.0, max_abs = 0.0;
            double e1_sq = 0.0, e2_sq = 0.0;
            for (int t = 0; t < W; ++t) {
                double v = x_med[c][t] / rc;
                xn[t] = v;
                mean_xn += v;
                double av = fabs(v);
                if (av > max_abs) max_abs = av;
                if (t < half) e1_sq += x_med[c][t] * x_med[c][t];
                else          e2_sq += x_med[c][t] * x_med[c][t];
            }
            mean_xn /= (double)W;
            if (max_abs > 2.2) tb_sum += 1.0;
            if (max_abs > 1.2) cf_sum += (max_abs - 1.2);

            double e1 = sqrt(e1_sq / (double)half) + eps;
            double e2 = sqrt(e2_sq / (double)(W - half)) + eps;
            hd_sum += fabs(log(e2 / e1));

            double dx_prev = xn[1] - xn[0];
            double dp_acc = 0.0;
            for (int t = 1; t < W - 1; ++t) {
                double dx_cur = xn[t + 1] - xn[t];
                double prod = dx_prev * dx_cur;
                if (prod > 0.0) dp_acc += sqrt(prod);
                dx_prev = dx_cur;
            }
            dxp_sum += dp_acc / (double)(W - 2);

            double vz = 0.0, l1 = 0.0;
            for (int t = 0; t < W; ++t) {
                double d = xn[t] - mean_xn;
                vz += d * d;
                if (t < W - 1) {
                    l1 += d * (xn[t + 1] - mean_xn);
                }
            }
            double ac = (l1 / (double)(W - 1)) / (vz / (double)W + eps);
            if (ac < 0.0) ac = 0.0;
            if (ac > 1.0) ac = 1.0;
            ac_sum += ac;
        }
        if (cnt > 0) {
            grp_has[g] = 1;
            grp_rms_mean[g] = r_sum / (double)cnt;
            grp_rms_max[g] = r_max;
            double gr = dxp_sum / (double)cnt;
            double gb = tb_sum / (double)cnt;
            double gc = cf_sum / (double)cnt;
            double gd = hd_sum / (double)cnt;
            double gs = ac_sum / (double)cnt;
            grp_crest_val[g] = gc;
            grp_drift_val[g] = gd;
            g_rough_sum += gr;
            g_burst_sum += gb;
            g_crest_sum += gc;
            g_drift_sum += gd;
            g_smooth_sum += gs;
            if (gr > g_rough_max) g_rough_max = gr;
            if (gs < g_smooth_min) g_smooth_min = gs;
            active_groups++;
        } else {
            grp_has[g] = 0;
            grp_rms_mean[g] = 0.0;
            grp_rms_max[g] = 0.0;
            grp_crest_val[g] = 0.0;
            grp_drift_val[g] = 0.0;
        }
    }

    double e_innov = 0.0, e_kin = 0.0, g_inh = 1.0;
    if (active_groups > 0) {
        double m_rough = g_rough_sum / (double)active_groups;
        double m_burst = g_burst_sum / (double)active_groups;
        double m_crest = g_crest_sum / (double)active_groups;
        double m_drift = g_drift_sum / (double)active_groups;
        double m_smooth = g_smooth_sum / (double)active_groups;

        double ga_ag = 0.0;
        if (gyro_grp_id >= 0 && gyro_grp_id < n_groups && accel_grp_id >= 0 && accel_grp_id < n_groups &&
            grp_has[gyro_grp_id] && grp_has[accel_grp_id]) {
            ga_ag = log1p(grp_rms_mean[gyro_grp_id] / (grp_rms_mean[accel_grp_id] + eps));
        }

        if (innov_grp_id >= 0 && innov_grp_id < n_groups && grp_has[innov_grp_id]) {
            if (accel_grp_id >= 0 && accel_grp_id < n_groups && grp_has[accel_grp_id]) {
                double ratio = grp_rms_max[innov_grp_id] / (grp_rms_mean[accel_grp_id] + eps);
                e_innov = 0.65 * log1p(ratio) + 0.35 * (grp_crest_val[innov_grp_id] + grp_drift_val[innov_grp_id]);
            } else {
                e_innov = grp_crest_val[innov_grp_id] + grp_drift_val[innov_grp_id];
            }
        } else {
            e_innov = 0.65 * ga_ag + 0.35 * (m_crest + m_drift);
        }
        e_kin = 1.4 * m_rough + 0.8 * m_burst + 1.0 * m_drift + 0.4 * g_rough_max + 0.6 * ga_ag;
        g_inh = 0.45 + 0.85 * m_smooth + 0.35 * g_smooth_min;
    }

    double w_i = (double)seed.w_innov_q16 / (double)WERR_FP_ONE;
    double w_k = (double)seed.w_kin_q16   / (double)WERR_FP_ONE;
    double g_i = (double)seed.g_inh_q16   / (double)WERR_FP_ONE;
    double g_exc = w_i * e_innov + w_k * e_kin;
    if (g_exc < 0.0) g_exc = 0.0;
    double v_mem = g_exc / (0.30 + g_exc + g_i * g_inh);

    int32_t cx_q = seed.cx_base_q16 + (int32_t)llround(v_mem * (double)WERR_FP_ONE * 1.90);
    int32_t cy_q = seed.cy_base_q16 + (int32_t)llround((e_innov - e_kin) * (double)WERR_FP_ONE * 0.25);
    werr_boundary_res_t bres = werr_q16_escape_quad(cx_q, cy_q, 9);

    double boundary_e = (9.0 - (double)bres.escape_step) / 9.0;
    double score = 0.70 * v_mem + 0.30 * boundary_e * (bres.in_unit_group ? 1.0 : 0.85);
    if (score < 0.0) score = 0.0;
    if (score > 1.0) score = 1.0;

    double th = (double)seed.thresh_q16 / (double)WERR_FP_ONE;
    int is_alert = (score >= th) ? 1 : 0;
    uint8_t code = is_alert ? ((n_dead > 0) ? 6u : 4u) : 0u;
    uint8_t sev  = is_alert ? (uint8_t)(score * 255.0 + 0.5) : 0u;
    if (is_alert && sev == 0) sev = 1;

    if (out_pkt_24b != NULL) {
        werr_encode_packet_24b(
            1766966400u,
            (float)n_dead / (float)C,
            (float)v_mem,
            (float)boundary_e,
            (float)score,
            code,
            sev,
            out_pkt_24b
        );
    }
    return (float)score;
}
