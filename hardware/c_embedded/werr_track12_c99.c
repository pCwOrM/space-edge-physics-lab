/*
 * werr_track12_c99.c
 * Bare-Metal Zero-Malloc Pure C99 Implementation of Track 1 (Joint Readable Flight Physics)
 * and Track 2 (Hybrid Fusion with WerrSoma 50% Channel Healing + Full-Weight 3x TMR + 24B CRC-16).
 */

#include "werr_track12_c99.h"
#include <math.h>
#include <string.h>

void werr_tmr_encode_bytes(const uint8_t *src, size_t nbytes, uint8_t *dst_3x) {
    memcpy(dst_3x,              src, nbytes);
    memcpy(dst_3x + nbytes,     src, nbytes);
    memcpy(dst_3x + 2 * nbytes, src, nbytes);
}

int werr_tmr_decode_bytes(const uint8_t *src_3x, size_t nbytes, uint8_t *dst) {
    int corr = 0;
    const uint8_t *a = src_3x;
    const uint8_t *b = src_3x + nbytes;
    const uint8_t *c = src_3x + 2 * nbytes;
    for (size_t i = 0; i < nbytes; ++i) {
        if ((a[i] != b[i]) || (b[i] != c[i])) {
            corr++;
        }
        dst[i] = (uint8_t)((a[i] & b[i]) | (b[i] & c[i]) | (a[i] & c[i]));
    }
    return corr;
}

/* Stack-only in-place Shellsort (Ciura gaps, zero recursion, zero malloc) */
static void sort_doubles_inplace(double *arr, int n) {
    static const int gaps[8] = {701, 301, 132, 57, 23, 10, 4, 1};
    for (int gi = 0; gi < 8; ++gi) {
        int gap = gaps[gi];
        for (int i = gap; i < n; ++i) {
            double tmp = arr[i];
            int j = i;
            while (j >= gap && arr[j - gap] > tmp) {
                arr[j] = arr[j - gap];
                j -= gap;
            }
            arr[j] = tmp;
        }
    }
}

/* Exact NumPy linear-interpolation percentile match */
static double percentile_sorted(const double *sorted, int n, double pct) {
    if (n <= 0) return 0.0;
    if (n == 1) return sorted[0];
    double pos = (pct / 100.0) * (double)(n - 1);
    int lo = (int)floor(pos);
    int hi = (int)ceil(pos);
    if (lo < 0) lo = 0;
    if (hi >= n) hi = n - 1;
    double frac = pos - (double)lo;
    return sorted[lo] * (1.0 - frac) + sorted[hi] * frac;
}

static double safe_corr_d(const double *a, const double *b, int n, double eps) {
    if (n <= 0) return 0.0;
    double ma = 0.0, mb = 0.0;
    for (int i = 0; i < n; ++i) { ma += a[i]; mb += b[i]; }
    ma /= (double)n;
    mb /= (double)n;
    double sa2 = 0.0, sb2 = 0.0, sab = 0.0;
    for (int i = 0; i < n; ++i) {
        double da = a[i] - ma;
        double db = b[i] - mb;
        sa2 += da * da;
        sb2 += db * db;
        sab += da * db;
    }
    return sab / (sqrt(sa2 * sb2) + eps);
}

static double safe_sigmoid_d(double z) {
    if (z >  40.0) z =  40.0;
    if (z < -40.0) z = -40.0;
    return 1.0 / (1.0 + exp(-z));
}

int werr_track2_dropout_heal_c99(
    const float *win_in,
    int C,
    int W,
    const int *grp_ids,
    double out_healed[WERR_T12_MAX_C][WERR_T12_MAX_W]
) {
    if (C > WERR_T12_MAX_C) C = WERR_T12_MAX_C;
    if (W > WERR_T12_MAX_W) W = WERR_T12_MAX_W;

    double rms[WERR_T12_MAX_C];
    int alive[WERR_T12_MAX_C];
    int n_dead = 0;
    int n_alive = 0;
    double alive_rms[WERR_T12_MAX_C];

    for (int c = 0; c < C; ++c) {
        const float *row = win_in + c * W;
        double s2 = 0.0;
        for (int t = 0; t < W; ++t) {
            double v = (double)row[t];
            out_healed[c][t] = v;
            s2 += v * v;
        }
        rms[c] = sqrt(s2 / (double)W);
        if (rms[c] >= 1e-6) {
            alive[c] = 1;
            alive_rms[n_alive++] = rms[c];
        } else {
            alive[c] = 0;
            n_dead++;
        }
    }

    if (n_dead == 0 || n_alive == 0) {
        return n_dead;
    }

    sort_doubles_inplace(alive_rms, n_alive);
    double bus_rms_med = ((n_alive % 2 == 1)
        ? alive_rms[n_alive / 2]
        : 0.5 * (alive_rms[n_alive / 2 - 1] + alive_rms[n_alive / 2])) + 1e-6;

    double ref_sig[WERR_T12_MAX_W];
    double ref_sq = 0.0;
    for (int t = 0; t < W; ++t) {
        double sum = 0.0;
        for (int c = 0; c < C; ++c) {
            if (alive[c]) sum += out_healed[c][t];
        }
        ref_sig[t] = sum / (double)n_alive;
        ref_sq += ref_sig[t] * ref_sig[t];
    }
    double ref_r = sqrt(ref_sq / (double)W) + 1e-6;
    double ref_scale = (bus_rms_med / ref_r) * 0.5;

    for (int c = 0; c < C; ++c) {
        if (alive[c]) continue;
        int my_g = grp_ids[c];
        int g_cnt = 0;
        for (int k = 0; k < C; ++k) {
            if (alive[k] && grp_ids[k] == my_g) g_cnt++;
        }
        if (g_cnt > 0) {
            for (int t = 0; t < W; ++t) {
                double sum = 0.0;
                for (int k = 0; k < C; ++k) {
                    if (alive[k] && grp_ids[k] == my_g) sum += out_healed[k][t];
                }
                out_healed[c][t] = sum / (double)g_cnt;
            }
        } else {
            for (int t = 0; t < W; ++t) {
                out_healed[c][t] = ref_sig[t] * ref_scale;
            }
        }
    }
    return n_dead;
}

int werr_track1_extract_features_c99(
    double x[WERR_T12_MAX_C][WERR_T12_MAX_W],
    int C,
    int W,
    const int *grp_ids,
    double out_feats[WERR_T12_MAX_FEAT]
) {
    const double eps = 1e-6;
    if (C > WERR_T12_MAX_C) C = WERR_T12_MAX_C;
    if (W > WERR_T12_MAX_W) W = WERR_T12_MAX_W;

    double xc[WERR_T12_MAX_C][WERR_T12_MAX_W];
    double xn[WERR_T12_MAX_C][WERR_T12_MAX_W];
    double rms_c[WERR_T12_MAX_C];
    double log_rms[WERR_T12_MAX_C];
    double rel_log_rms[WERR_T12_MAX_C];
    double lag1_ac[WERR_T12_MAX_C];
    double dx_snr[WERR_T12_MAX_C];
    double max_abs_ch[WERR_T12_MAX_C];

    /* 1. Lag-1 temporal consensus EMI shield + 2. Patch P6 RMS */
    double log_rms_sum = 0.0;
    for (int c = 0; c < C; ++c) {
        double s2 = 0.0;
        for (int t = 0; t < W; ++t) {
            double v = x[c][t];
            double nbr;
            if (t == 0)          nbr = x[c][1];
            else if (t == W - 1) nbr = x[c][W - 2];
            else                 nbr = 0.5 * (x[c][t - 1] + x[c][t + 1]);
            double prod = v * nbr;
            double sgn = (v > 0.0) ? 1.0 : ((v < 0.0) ? -1.0 : 0.0);
            double cv = (prod > 0.0) ? (sgn * sqrt(prod)) : 0.0;
            xc[c][t] = cv;
            s2 += cv * cv;
        }
        rms_c[c] = sqrt(s2 / (double)W) + eps;
        log_rms[c] = log(rms_c[c]);
        log_rms_sum += log_rms[c];
    }
    double mean_log_rms = log_rms_sum / (double)C;
    for (int c = 0; c < C; ++c) {
        rel_log_rms[c] = log_rms[c] - mean_log_rms;
    }

    /* 3. Per-channel Lag-1 autocorr, P6 normalized trajectory, Lag-1 derivative SNR */
    double flat_abs[WERR_T12_MAX_C * WERR_T12_MAX_W];
    int flat_n = 0;
    int cnt15 = 0, cnt25 = 0, cnt40 = 0;
    double bus_l1_snr_sum = 0.0;

    for (int c = 0; c < C; ++c) {
        double mean_c = 0.0;
        for (int t = 0; t < W; ++t) mean_c += xc[c][t];
        mean_c /= (double)W;

        double var_sum = 0.0, cov_sum = 0.0;
        for (int t = 0; t < W; ++t) {
            double d = xc[c][t] - mean_c;
            var_sum += d * d;
            if (t < W - 1) cov_sum += d * (xc[c][t + 1] - mean_c);
        }
        double ac = (cov_sum / (double)(W - 1)) / (var_sum / (double)W + eps);
        if (ac < -1.0) ac = -1.0;
        if (ac >  1.0) ac =  1.0;
        lag1_ac[c] = ac;

        double mabs = 0.0;
        for (int t = 0; t < W; ++t) {
            double v = xc[c][t] / rms_c[c];
            xn[c][t] = v;
            double av = fabs(v);
            if (av > mabs) mabs = av;
            if (av > 1.5) cnt15++;
            if (av > 2.5) cnt25++;
            if (av > 4.0) cnt40++;
            flat_abs[flat_n++] = av;
        }
        max_abs_ch[c] = mabs;

        double dx_prev = xn[c][1] - xn[c][0];
        double dx_raw_sum = dx_prev * dx_prev;
        double dx_l1_sum = 0.0;
        for (int t = 1; t < W - 1; ++t) {
            double dx_cur = xn[c][t + 1] - xn[c][t];
            dx_raw_sum += dx_cur * dx_cur;
            dx_l1_sum += dx_prev * dx_cur;
            dx_prev = dx_cur;
        }
        double dx_l1_e = dx_l1_sum / (double)(W - 2);
        double dx_raw_e = dx_raw_sum / (double)(W - 1) + eps;
        dx_snr[c] = log(((dx_l1_e > eps) ? dx_l1_e : eps) / dx_raw_e);
        bus_l1_snr_sum += dx_snr[c];
    }

    sort_doubles_inplace(flat_abs, flat_n);
    double p6_sh_15 = (double)cnt15 / (double)flat_n;
    double p6_sh_25 = (double)cnt25 / (double)flat_n;
    double p6_sh_40 = (double)cnt40 / (double)flat_n;
    double max_norm_p95 = percentile_sorted(flat_abs, flat_n, 95.0);
    double max_norm_p99 = percentile_sorted(flat_abs, flat_n, 99.0);

    /* Bus energy temporal slope */
    double t_ax[WERR_T12_MAX_W];
    double bus_e_t[WERR_T12_MAX_W];
    double bus_e_mean = 0.0, t_ax_sq = 0.0;
    for (int t = 0; t < W; ++t) {
        t_ax[t] = -1.0 + 2.0 * (double)t / (double)(W - 1);
        t_ax_sq += t_ax[t] * t_ax[t];
        double s2 = 0.0;
        for (int c = 0; c < C; ++c) s2 += xn[c][t] * xn[c][t];
        bus_e_t[t] = sqrt(s2 / (double)C);
        bus_e_mean += bus_e_t[t];
    }
    bus_e_mean /= (double)W;
    double bus_slope_num = 0.0;
    for (int t = 0; t < W; ++t) bus_slope_num += t_ax[t] * (bus_e_t[t] - bus_e_mean);
    double bus_e_slope = bus_slope_num / (t_ax_sq + eps);

    /* Collect channel indices per canonical group (0=gyro, 1=accel, 2=vel, 3=est_acc, 4=ctrl, 5=innov) */
    int g_idx[6][WERR_T12_MAX_C];
    int g_cnt[6] = {0, 0, 0, 0, 0, 0};
    for (int c = 0; c < C; ++c) {
        int g = grp_ids[c];
        if (g >= 0 && g < 6) {
            g_idx[g][g_cnt[g]++] = c;
        }
    }

    double g_stats[18];
    for (int g = 0; g < 6; ++g) {
        if (g_cnt[g] == 0) {
            g_stats[3 * g + 0] = 0.0;
            g_stats[3 * g + 1] = 0.0;
            g_stats[3 * g + 2] = 0.0;
        } else {
            double s_rel = 0.0, s_snr = 0.0, s_bst = 0.0;
            for (int i = 0; i < g_cnt[g]; ++i) {
                int c = g_idx[g][i];
                s_rel += rel_log_rms[c];
                s_snr += dx_snr[c];
                s_bst += max_abs_ch[c];
            }
            g_stats[3 * g + 0] = s_rel / (double)g_cnt[g];
            g_stats[3 * g + 1] = s_snr / (double)g_cnt[g];
            g_stats[3 * g + 2] = s_bst / (double)g_cnt[g];
        }
    }

    /* Cross-group physical consistency checks */
    double kin_corr = 0.0;
    if (g_cnt[2] >= 3 && g_cnt[3] >= 3) {
        double kc_sum = 0.0;
        for (int k = 0; k < 3; ++k) {
            double dv[WERR_T12_MAX_W], ea_mid[WERR_T12_MAX_W];
            int cv = g_idx[2][k], ce = g_idx[3][k];
            for (int t = 0; t < W - 1; ++t) {
                dv[t] = xc[cv][t + 1] - xc[cv][t];
                ea_mid[t] = 0.5 * (xc[ce][t] + xc[ce][t + 1]);
            }
            kc_sum += safe_corr_d(dv, ea_mid, W - 1, eps);
        }
        kin_corr = kc_sum / 3.0;
    }

    double ctrl_gyro_corr = 0.0;
    if (g_cnt[4] >= 3 && g_cnt[0] >= 3) {
        double cmag[WERR_T12_MAX_W], gmag[WERR_T12_MAX_W];
        for (int t = 0; t < W; ++t) {
            double cs = 0.0, gs = 0.0;
            for (int k = 0; k < 3; ++k) {
                double cv = xc[g_idx[4][k]][t];
                double gv = xc[g_idx[0][k]][t];
                cs += cv * cv;
                gs += gv * gv;
            }
            cmag[t] = sqrt(cs);
            gmag[t] = sqrt(gs);
        }
        ctrl_gyro_corr = safe_corr_d(cmag, gmag, W, eps);
    }

    double innov_log_ratio = 0.0, innov_peak_log = 0.0, innov_slope = 0.0;
    if (g_cnt[5] > 0 && g_cnt[1] > 0) {
        double in_r_sum = 0.0, in_r_max = 0.0, acc_r_sum = 0.0, all_r_sum = 0.0;
        for (int i = 0; i < g_cnt[5]; ++i) {
            double r = rms_c[g_idx[5][i]];
            in_r_sum += r;
            if (r > in_r_max) in_r_max = r;
        }
        for (int i = 0; i < g_cnt[1]; ++i) acc_r_sum += rms_c[g_idx[1][i]];
        for (int c = 0; c < C; ++c) all_r_sum += rms_c[c];

        double in_r_mean = in_r_sum / (double)g_cnt[5];
        double acc_r_mean = acc_r_sum / (double)g_cnt[1];
        double all_r_mean = all_r_sum / (double)C;
        innov_log_ratio = log((in_r_mean / (acc_r_mean + eps)) + eps);
        innov_peak_log = log((in_r_max / (all_r_mean + eps)) + eps);

        double in_et[WERR_T12_MAX_W];
        double in_et_mean = 0.0;
        for (int t = 0; t < W; ++t) {
            double s = 0.0;
            for (int i = 0; i < g_cnt[5]; ++i) s += fabs(xc[g_idx[5][i]][t]);
            in_et[t] = s / (double)g_cnt[5];
            in_et_mean += in_et[t];
        }
        in_et_mean /= (double)W;
        double in_norm_mean = 0.0;
        double in_norm[WERR_T12_MAX_W];
        for (int t = 0; t < W; ++t) {
            in_norm[t] = in_et[t] / (in_et_mean + eps);
            in_norm_mean += in_norm[t];
        }
        in_norm_mean /= (double)W;
        double isl_num = 0.0;
        for (int t = 0; t < W; ++t) isl_num += t_ax[t] * (in_norm[t] - in_norm_mean);
        innov_slope = isl_num / (t_ax_sq + eps);
    }

    double gyro_acc_log = 0.0;
    if (g_cnt[0] > 0 && g_cnt[1] > 0) {
        double g_sum = 0.0, a_sum = 0.0;
        for (int i = 0; i < g_cnt[0]; ++i) g_sum += rms_c[g_idx[0][i]];
        for (int i = 0; i < g_cnt[1]; ++i) a_sum += rms_c[g_idx[1][i]];
        gyro_acc_log = log((g_sum / (double)g_cnt[0] + eps) / (a_sum / (double)g_cnt[1] + eps));
    }

    double imu_coh = 0.0;
    int imu_all[6];
    int imu_n = 0;
    for (int i = 0; i < g_cnt[0] && imu_n < 6; ++i) imu_all[imu_n++] = g_idx[0][i];
    for (int i = 0; i < g_cnt[1] && imu_n < 6; ++i) imu_all[imu_n++] = g_idx[1][i];
    if (imu_n >= 4) {
        double csum = 0.0;
        int pairs = 0;
        for (int i = 0; i < imu_n; ++i) {
            for (int j = i + 1; j < imu_n; ++j) {
                csum += fabs(safe_corr_d(xc[imu_all[i]], xc[imu_all[j]], W, eps));
                pairs++;
            }
        }
        imu_coh = csum / (double)pairs;
    }

    double bus_l1_snr = bus_l1_snr_sum / (double)C;

    /* Assemble exact 2*C + 32 output feature vector */
    int idx = 0;
    for (int c = 0; c < C; ++c) out_feats[idx++] = rel_log_rms[c];
    for (int c = 0; c < C; ++c) out_feats[idx++] = lag1_ac[c];
    out_feats[idx++] = p6_sh_15;
    out_feats[idx++] = p6_sh_25;
    out_feats[idx++] = p6_sh_40;
    out_feats[idx++] = max_norm_p95;
    out_feats[idx++] = max_norm_p99;
    out_feats[idx++] = bus_e_slope;
    for (int k = 0; k < 18; ++k) out_feats[idx++] = g_stats[k];
    out_feats[idx++] = kin_corr;
    out_feats[idx++] = ctrl_gyro_corr;
    out_feats[idx++] = innov_log_ratio;
    out_feats[idx++] = innov_peak_log;
    out_feats[idx++] = innov_slope;
    out_feats[idx++] = gyro_acc_log;
    out_feats[idx++] = imu_coh;
    out_feats[idx++] = bus_l1_snr;

    for (int i = 0; i < idx; ++i) {
        if (!isfinite(out_feats[i])) out_feats[i] = 0.0;
    }
    return idx;
}

float werr_track1_uav_infer_c99(
    const float *win,
    int C,
    int W,
    const int *grp_ids,
    const werr_t12_head_t *head
) {
    double x[WERR_T12_MAX_C][WERR_T12_MAX_W];
    for (int c = 0; c < C; ++c) {
        const float *row = win + c * W;
        for (int t = 0; t < W; ++t) x[c][t] = (double)row[t];
    }
    double feats[WERR_T12_MAX_FEAT];
    int nf = werr_track1_extract_features_c99(x, C, W, grp_ids, feats);
    int use_n = (head->n_feats < nf) ? head->n_feats : nf;
    double logit = (double)head->b_eff;
    for (int i = 0; i < use_n; ++i) {
        logit += (double)head->w_eff[i] * feats[i];
    }
    return (float)safe_sigmoid_d(logit);
}

float werr_track2_uav_infer_c99(
    const float *win,
    int C,
    int W,
    const int *grp_ids,
    const uint8_t *tmr_head_3x,
    size_t head_nbytes,
    uint8_t out_pkt_24b[WERR_PACKET_BYTES],
    int *out_n_dead,
    int *out_tmr_corrections
) {
    /* 1. Decode full-weight 3x TMR linear readout & threshold into clean stack struct */
    werr_t12_head_t head;
    memset(&head, 0, sizeof(head));
    int corr = werr_tmr_decode_bytes(tmr_head_3x, head_nbytes, (uint8_t *)&head);
    if (out_tmr_corrections) *out_tmr_corrections = corr;

    /* 2. [WerrSoma] Autonomous 50% sensor-channel dropout healing */
    double healed[WERR_T12_MAX_C][WERR_T12_MAX_W];
    int n_dead = werr_track2_dropout_heal_c99(win, C, W, grp_ids, healed);
    if (out_n_dead) *out_n_dead = n_dead;

    /* 3. [Readable-Physics] Extract scale-invariant Lag-1 + Patch P6 features */
    double feats[WERR_T12_MAX_FEAT];
    int nf = werr_track1_extract_features_c99(healed, C, W, grp_ids, feats);

    /* 4. [WerrSoma] GABAergic homeostatic soft-shunt + folded linear readout */
    int use_n = (head.n_feats < nf) ? head.n_feats : nf;
    double logit = (double)head.b_eff;
    for (int i = 0; i < use_n; ++i) {
        double fs = 8.0 * tanh(feats[i] / 8.0);
        logit += (double)head.w_eff[i] * fs;
    }
    double prob = safe_sigmoid_d(logit);

    /* 5. [OrbitalSAR Reflex] 24-byte <IffffBBH IEEE CRC-16 telemetry packet */
    int is_alert = (prob >= (double)head.thresh) ? 1 : 0;
    uint8_t code = is_alert ? ((n_dead > 0) ? 6u : 4u) : 0u;
    uint8_t sev  = is_alert ? (uint8_t)(prob * 255.0 + 0.5) : 0u;
    if (is_alert && sev == 0) sev = 1;

    if (out_pkt_24b != NULL) {
        werr_encode_packet_24b(
            1766966400u,
            (float)n_dead / (float)C,
            (float)prob,
            (float)prob,
            (float)prob,
            code,
            sev,
            out_pkt_24b
        );
    }
    return (float)prob;
}
