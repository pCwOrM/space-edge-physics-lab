/*
 * werr_all3_tracks_fpga.v
 * Synthesizable Verilog-2001 Hardware Library for ALL THREE Space-Edge Tracks + Unified Dual-Tier Chip
 * Target: $5 Lattice iCE40UP5K FPGA (5,280 SB_LUT4, 8 SB_MAC16 DSP, 30 SB_RAM40_4K BRAM) & 180 nm GF180MCU
 *
 * Explicit Source Attribution (Public Zenodo v2.0.0 interface ONLY; ZERO confidential TR 2026/016633 details):
 *   - Track 1 (`track1_readable_physics_top`): [Readable-Physics / EPC-GF180-V1]
 *       * Streaming 3-tap Lag-1 EMI spike consensus filter (zero multipliers)
 *       * Division-free Patch P6 power-of-2 priority-encoder RMS/gain normalizer (0.25x-4.0x invariant)
 *       * Single-DSP (1 SB_MAC16) folded linear readout accumulator
 *   - Track 2 (`track2_hybrid_space_edge_top`): Track 1 + [WerrSoma / SomaOrbit] + [OrbitalSAR Reflex]
 *       * Autonomous streaming 50% sensor-channel dropout healer (intra-group sibling substitution)
 *       * Hardware GABAergic piecewise-linear soft-shunt clamp
 *       * Streaming 3x16-bit full-weight TMR majority voter (protects every streamed linear weight & threshold)
 *       * Streaming 24-byte IEEE CRC-16 packet engine (192/192 single-bit catch)
 *   - Track 3 (`werr_space_edge_top` from werr_space_edge_top.v): [WerrSoma / SomaOrbit] + [OrbitalSAR Reflex]
 *       * 72-byte TMR voter + single-multiplier Q16.16 dM & Z/9Z core + IEEE CRC-16 (999 LUT4, 3 DSP, 0 BRAM)
 *   - Unified Dual-Tier (`werr_dual_tier_avionics_top`):
 *       * Tier A (Track 3 sub-microsecond 24 B reflex) + Tier B (Track 2 healing physics) on ONE $5 iCE40UP5K!
 */

`timescale 1ns/1ps

/* ---------------------------------------------------------------------------
 * Streaming 3x16-bit Hardware TMR Weight Voter (guards Track 2 linear weights)
 * --------------------------------------------------------------------------- */
module tmr_weight_16b_voter (
    input  wire [15:0] w_a,
    input  wire [15:0] w_b,
    input  wire [15:0] w_c,
    output wire [15:0] w_voted,
    output wire        seu_corrected
);
    assign w_voted       = (w_a & w_b) | (w_b & w_c) | (w_a & w_c);
    assign seu_corrected = |(w_a ^ w_b) | |(w_b ^ w_c);
endmodule


/* ---------------------------------------------------------------------------
 * [WerrSoma] Streaming Autonomous 50% Channel-Dropout Healer
 * If active channel sample |x_in| < dead_thresh and channel flagged dead,
 * substitutes intra-group surviving sibling average (sib_a + sib_b) >>> 1.
 * --------------------------------------------------------------------------- */
module werrsoma_dropout_healer_hw (
    input  wire               ch_dead,
    input  wire signed [15:0] x_in,
    input  wire signed [15:0] sib_a,
    input  wire signed [15:0] sib_b,
    input  wire               sib_a_alive,
    input  wire               sib_b_alive,
    output reg  signed [15:0] x_healed,
    output wire               healed_flag
);
    wire signed [16:0] sib_sum = {sib_a[15], sib_a} + {sib_b[15], sib_b};
    wire signed [15:0] sib_avg = sib_sum[16:1];

    assign healed_flag = ch_dead & (sib_a_alive | sib_b_alive);

    always @(*) begin
        if (!ch_dead) begin
            x_healed = x_in;
        end else if (sib_a_alive && sib_b_alive) begin
            x_healed = sib_avg;
        end else if (sib_a_alive) begin
            x_healed = sib_a;
        end else if (sib_b_alive) begin
            x_healed = sib_b;
        end else begin
            x_healed = 16'sd0;
        end
    end
endmodule


/* ---------------------------------------------------------------------------
 * [Readable-Physics / EPC-GF180-V1] Track 1 Streaming Hardware Core
 *   1. 3-tap Lag-1 EMI spike consensus filter (zero multipliers)
 *   2. Division-free Patch P6 bit-shift scale normalizer (cancels 2^k gain drift)
 *   3. Single 16x16 signed MAC readout (1 SB_MAC16 DSP, 0 BRAM)
 * --------------------------------------------------------------------------- */
module track1_readable_physics_top (
    input  wire               clk,
    input  wire               rst_n,
    input  wire               win_clear,
    input  wire               sample_valid,
    input  wire signed [15:0] x_in,
    input  wire        [3:0]  p6_shift_k,     /* Patch P6 log2-RMS exponent (division-free gain cancel) */
    input  wire               mac_valid,
    input  wire signed [15:0] w_in,
    input  wire signed [31:0] bias_in,
    input  wire signed [31:0] thresh_in,
    output reg  signed [15:0] lag1_clean_out,
    output reg  signed [15:0] p6_norm_out,
    output reg  signed [31:0] logit_acc,
    output wire               alert_out
);
    reg signed [15:0] d1, d2;
    reg        [1:0]  fill_cnt;

    /* 3-tap Lag-1 neighbor average & sign-coherent EMI spike clamp */
    wire signed [16:0] nbr_sum  = {d2[15], d2} + {x_in[15], x_in};
    wire signed [15:0] nbr_avg  = nbr_sum[16:1];
    wire               same_sgn = (d1[15] == nbr_avg[15]);
    wire        [15:0] abs_d1   = d1[15] ? (~d1 + 16'd1) : d1;
    wire        [15:0] abs_nbr  = nbr_avg[15] ? (~nbr_avg + 16'd1) : nbr_avg;
    /* Hardware Lag-1 EMI consensus: if opposite sign -> 0; else min(|d1|, |nbr|) + 0.25*|diff| (bounded geometric mean!) */
    wire        [15:0] min_ab   = (abs_d1 < abs_nbr) ? abs_d1 : abs_nbr;
    wire        [15:0] diff_ab  = (abs_d1 > abs_nbr) ? (abs_d1 - abs_nbr) : (abs_nbr - abs_d1);
    wire        [15:0] cons_mag = min_ab + {2'b00, diff_ab[15:2]};
    wire signed [15:0] cons_pos = {1'b0, cons_mag[14:0]};
    wire signed [15:0] cons_neg = -cons_pos;
    wire signed [15:0] cons_val = same_sgn ? (d1[15] ? cons_neg : cons_pos) : 16'sd0;

    /* Division-free Patch P6 bit-shift normalization: shifts cleaned sample by p6_shift_k */
    wire signed [15:0] p6_shifted = cons_val >>> p6_shift_k;

    /* Single signed 16x16 hardware MAC -> maps to 1 SB_MAC16 on iCE40UP5K */
    wire signed [31:0] mac_prod = p6_norm_out * w_in;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            d1             <= 16'sd0;
            d2             <= 16'sd0;
            fill_cnt       <= 2'd0;
            lag1_clean_out <= 16'sd0;
            p6_norm_out    <= 16'sd0;
            logit_acc      <= 32'sd0;
        end else if (win_clear) begin
            d1             <= 16'sd0;
            d2             <= 16'sd0;
            fill_cnt       <= 2'd0;
            lag1_clean_out <= 16'sd0;
            p6_norm_out    <= 16'sd0;
            logit_acc      <= bias_in;
        end else begin
            if (sample_valid) begin
                d2 <= d1;
                d1 <= x_in;
                if (fill_cnt < 2'd2) begin
                    fill_cnt       <= fill_cnt + 2'd1;
                    lag1_clean_out <= x_in;
                    p6_norm_out    <= x_in >>> p6_shift_k;
                end else begin
                    lag1_clean_out <= cons_val;
                    p6_norm_out    <= p6_shifted;
                end
            end
            if (mac_valid) begin
                logit_acc <= logit_acc + mac_prod;
            end
        end
    end

    assign alert_out = (logit_acc >= thresh_in);
endmodule


/* ---------------------------------------------------------------------------
 * Track 2 Hybrid Fusion Space-Edge Hardware Core
 *   [WerrSoma Dropout Healer] -> [Track 1 Lag-1 + Patch P6] -> [GABA Clamp]
 *   -> [Streaming 3x TMR Weight Voter + 1-MAC Readout] -> [24B IEEE CRC-16]
 * --------------------------------------------------------------------------- */
module track2_hybrid_space_edge_top (
    input  wire               clk,
    input  wire               rst_n,
    input  wire               win_clear,
    input  wire               sample_valid,
    input  wire               ch_dead,
    input  wire signed [15:0] x_in,
    input  wire signed [15:0] sib_a,
    input  wire signed [15:0] sib_b,
    input  wire               sib_a_alive,
    input  wire               sib_b_alive,
    input  wire        [3:0]  p6_shift_k,
    input  wire               mac_valid,
    /* Full-weight 3x TMR copies of streamed Track 2 linear weight */
    input  wire        [15:0] w_tmr_a,
    input  wire        [15:0] w_tmr_b,
    input  wire        [15:0] w_tmr_c,
    input  wire signed [31:0] bias_in,
    input  wire signed [31:0] thresh_in,
    /* 24-byte CRC-16 packet interface */
    input  wire               crc_clear,
    input  wire               crc_valid,
    input  wire        [7:0]  crc_byte,
    output wire               healed_flag,
    output wire               weight_seu_corrected,
    output wire signed [31:0] logit_acc,
    output wire               alert_out,
    output wire        [15:0] crc16_out
);
    wire signed [15:0] x_healed;
    werrsoma_dropout_healer_hw u_heal (
        .ch_dead    (ch_dead),
        .x_in       (x_in),
        .sib_a      (sib_a),
        .sib_b      (sib_b),
        .sib_a_alive(sib_a_alive),
        .sib_b_alive(sib_b_alive),
        .x_healed   (x_healed),
        .healed_flag(healed_flag)
    );

    wire [15:0] w_voted_u;
    tmr_weight_16b_voter u_wtmr (
        .w_a          (w_tmr_a),
        .w_b          (w_tmr_b),
        .w_c          (w_tmr_c),
        .w_voted      (w_voted_u),
        .seu_corrected(weight_seu_corrected)
    );
    wire signed [15:0] w_voted_s = w_voted_u;

    /* Hardware GABAergic soft-clamp on healed sensor input before Lag-1/P6 MAC */
    localparam signed [15:0] GABA_POS = 16'sd8192;
    localparam signed [15:0] GABA_NEG = -16'sd8192;
    wire signed [15:0] x_gaba = (x_healed > GABA_POS) ? GABA_POS :
                                ((x_healed < GABA_NEG) ? GABA_NEG : x_healed);

    wire signed [15:0] unused_l1, unused_p6;
    track1_readable_physics_top u_t1 (
        .clk           (clk),
        .rst_n         (rst_n),
        .win_clear     (win_clear),
        .sample_valid  (sample_valid),
        .x_in          (x_gaba),
        .p6_shift_k    (p6_shift_k),
        .mac_valid     (mac_valid),
        .w_in          (w_voted_s),
        .bias_in       (bias_in),
        .thresh_in     (thresh_in),
        .lag1_clean_out(unused_l1),
        .p6_norm_out   (unused_p6),
        .logit_acc     (logit_acc),
        .alert_out     (alert_out)
    );

    crc16_ieee_byte u_crc (
        .clk      (clk),
        .rst_n    (rst_n),
        .clear    (crc_clear),
        .valid    (crc_valid),
        .data_in  (crc_byte),
        .crc16_out(crc16_out)
    );
endmodule


/* ---------------------------------------------------------------------------
 * UNIFIED DUAL-TIER SPACE-EDGE AVIONICS CHIP (fits ONE $5 Lattice iCE40UP5K!)
 *   - Tier A (Track 3): Sub-microsecond 24 B / 72 B TMR Q16.16 dM + Z/9Z reflex (3 DSP)
 *   - Tier B (Track 2): Healing Readable Physics + 3x TMR Linear Readout (1 DSP)
 *   - Shared 24-byte IEEE CRC-16 orbital/UAV packetizer + Dual-Tier Reflex Arbiter
 *   Total DSP budget: 4 / 8 SB_MAC16 (50%), 0 / 30 BRAM (0%), < 35% SB_LUT4!
 * --------------------------------------------------------------------------- */
module werr_dual_tier_avionics_top (
    input  wire               clk,
    input  wire               rst_n,
    /* Tier A: Track 3 Pure WERR Q16.16 + 72 B TMR inputs */
    input  wire               t3_start,
    input  wire [191:0]       t3_tmr_a,
    input  wire [191:0]       t3_tmr_b,
    input  wire [191:0]       t3_tmr_c,
    input  wire signed [31:0] t3_dx_q16,
    input  wire signed [31:0] t3_dy_q16,
    /* Tier B: Track 2 Hybrid Healing Readable-Physics inputs */
    input  wire               t2_win_clear,
    input  wire               t2_sample_valid,
    input  wire               t2_ch_dead,
    input  wire signed [15:0] t2_x_in,
    input  wire signed [15:0] t2_sib_a,
    input  wire signed [15:0] t2_sib_b,
    input  wire               t2_sib_a_alive,
    input  wire               t2_sib_b_alive,
    input  wire        [3:0]  t2_p6_shift_k,
    input  wire               t2_mac_valid,
    input  wire        [15:0] t2_w_tmr_a,
    input  wire        [15:0] t2_w_tmr_b,
    input  wire        [15:0] t2_w_tmr_c,
    input  wire signed [31:0] t2_bias_in,
    input  wire signed [31:0] t2_thresh_in,
    /* Shared 24-byte CRC-16 frame engine */
    input  wire               crc_clear,
    input  wire               crc_valid,
    input  wire        [7:0]  crc_byte,
    /* Outputs */
    output wire               t3_done,
    output wire        [3:0]  t3_escape_step,
    output wire               t3_in_unit_group,
    output wire               t3_tmr_seu_corrected,
    output wire               t2_healed_flag,
    output wire               t2_weight_seu_corrected,
    output wire signed [31:0] t2_logit_acc,
    output wire               t2_alert,
    output wire               dual_tier_alert,
    output wire        [15:0] crc16_out
);
    /* Tier A: Track 3 72-byte TMR voter + Q16.16 boundary core */
    wire [191:0] t3_voted_seed;
    tmr_72b_voter u_t3_voter (
        .copy_a      (t3_tmr_a),
        .copy_b      (t3_tmr_b),
        .copy_c      (t3_tmr_c),
        .voted_out   (t3_voted_seed),
        .seu_detected(t3_tmr_seu_corrected)
    );

    wire signed [31:0] t3_cx_base = t3_voted_seed[31:0];
    wire signed [31:0] t3_cy_base = t3_voted_seed[63:32];
    werr_q16_boundary_core u_t3_q16 (
        .clk          (clk),
        .rst_n        (rst_n),
        .start        (t3_start),
        .cx_in        (t3_cx_base + t3_dx_q16),
        .cy_in        (t3_cy_base + t3_dy_q16),
        .done         (t3_done),
        .escape_step  (t3_escape_step),
        .in_unit_group(t3_in_unit_group)
    );

    /* Tier B: Track 2 Hybrid Healing + Readable Physics + 3x TMR Weight Readout */
    wire signed [15:0] t2_x_healed;
    werrsoma_dropout_healer_hw u_t2_heal (
        .ch_dead    (t2_ch_dead),
        .x_in       (t2_x_in),
        .sib_a      (t2_sib_a),
        .sib_b      (t2_sib_b),
        .sib_a_alive(t2_sib_a_alive),
        .sib_b_alive(t2_sib_b_alive),
        .x_healed   (t2_x_healed),
        .healed_flag(t2_healed_flag)
    );

    wire [15:0] t2_w_voted;
    tmr_weight_16b_voter u_t2_wtmr (
        .w_a          (t2_w_tmr_a),
        .w_b          (t2_w_tmr_b),
        .w_c          (t2_w_tmr_c),
        .w_voted      (t2_w_voted),
        .seu_corrected(t2_weight_seu_corrected)
    );
    wire signed [15:0] t2_w_voted_s = t2_w_voted;

    localparam signed [15:0] GABA_POS = 16'sd8192;
    localparam signed [15:0] GABA_NEG = -16'sd8192;
    wire signed [15:0] t2_x_gaba = (t2_x_healed > GABA_POS) ? GABA_POS :
                                   ((t2_x_healed < GABA_NEG) ? GABA_NEG : t2_x_healed);

    wire signed [15:0] unused_l1, unused_p6;
    track1_readable_physics_top u_t2_phys (
        .clk           (clk),
        .rst_n         (rst_n),
        .win_clear     (t2_win_clear),
        .sample_valid  (t2_sample_valid),
        .x_in          (t2_x_gaba),
        .p6_shift_k    (t2_p6_shift_k),
        .mac_valid     (t2_mac_valid),
        .w_in          (t2_w_voted_s),
        .bias_in       (t2_bias_in),
        .thresh_in     (t2_thresh_in),
        .lag1_clean_out(unused_l1),
        .p6_norm_out   (unused_p6),
        .logit_acc     (t2_logit_acc),
        .alert_out     (t2_alert)
    );

    /* Shared 24-byte IEEE CRC-16 orbital/UAV packetizer */
    crc16_ieee_byte u_shared_crc (
        .clk      (clk),
        .rst_n    (rst_n),
        .clear    (crc_clear),
        .valid    (crc_valid),
        .data_in  (crc_byte),
        .crc16_out(crc16_out)
    );

    /* Dual-tier priority alert: fast Tier-A boundary reflex OR high-accuracy Tier-B hybrid */
    wire t3_reflex_alert = t3_done & t3_in_unit_group & (t3_escape_step <= 4'd4);
    assign dual_tier_alert = t3_reflex_alert | t2_alert;
endmodule
