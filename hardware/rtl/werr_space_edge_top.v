/*
 * werr_space_edge_top.v
 * Synthesizable Verilog-2001 Space-Edge & UAV Hardware Core
 * Target: Lattice iCE40UP5K FPGA ($2, 5,280 LUTs) & 180 nm GF180MCU ASIC
 *
 * Explicit Attribution (Public Zenodo v2.0.0 interface ONLY; ZERO confidential TR 2026/016633 details):
 *   1. tmr_72b_voter: 72-byte (3x192-bit) Triple Modular Redundancy combinational majority voter
 *      ([WerrSoma / SomaOrbit]).
 *   2. werr_q16_boundary_core: Iterative Q16.16 Complex Quadratic Boundary Dynamics (dM: z^2+c)
 *      and Z/9Z Modular Residue Ring partition (I_3={0,3,6} vs U(Z/9Z)={1,2,4,5,7,8}),
 *      bit-exact with Lean 4 WerrSomaV2 ([WerrSoma / SomaOrbit]).
 *   3. crc16_ieee_byte: Streaming IEEE 802.3 CRC-32 low-16 engine for 24-byte alert frames
 *      ([NASA Space Apps 2026: OrbitalSAR Reflex]).
 */

`timescale 1ns/1ps

module tmr_72b_voter (
    input  wire [191:0] copy_a,
    input  wire [191:0] copy_b,
    input  wire [191:0] copy_c,
    output wire [191:0] voted_out,
    output wire         seu_detected
);
    assign voted_out    = (copy_a & copy_b) | (copy_b & copy_c) | (copy_a & copy_c);
    assign seu_detected = |(copy_a ^ copy_b) | |(copy_b ^ copy_c);
endmodule


module werr_q16_boundary_core (
    input  wire               clk,
    input  wire               rst_n,
    input  wire               start,
    input  wire signed [31:0] cx_in,
    input  wire signed [31:0] cy_in,
    output reg                done,
    output reg         [3:0]  escape_step,
    output reg                in_unit_group
);
    /*
     * Single-Multiplier Time-Multiplexed Q16.16 Architecture (fits Lattice iCE40UP5K 8-DSP budget!)
     * Mathematical bound (Lean 4 WerrSomaV2 invariant):
     *   |cx|, |cy| <= 2.0 (131072). Before escape, zx^2 + zy^2 <= 4.0 (262144), so |zx|,|zy| <= 2.0
     *   and |nzx|, |nzy| <= 4.0 + 2.0 = 6.0 (393216 < 2^19 = 524288).
     *   Therefore zx, zy fit strictly in 20-bit signed [-524288, +524287] with zero overflow,
     *   sharing ONE signed 20x20 multiplier across 3 micro-cycles (PHASE_ZX2 -> PHASE_ZY2 -> PHASE_ZXY)
     *   for <= 27 clocks/eval (0.54 us @ 50 MHz) and <= 4 SB_MAC16 DSPs (0 BRAM)!
     */
    localparam signed [31:0] BOUND_POS    = 32'sd131072;   /* +2.0 in Q16.16 */
    localparam signed [31:0] BOUND_NEG    = -32'sd131072;  /* -2.0 in Q16.16 */
    localparam signed [23:0] ESCAPE_LIMIT = 24'sd262144;   /*  4.0 in Q16.16 */

    localparam [1:0] PH_IDLE = 2'd0;
    localparam [1:0] PH_ZX2  = 2'd1;
    localparam [1:0] PH_ZY2  = 2'd2;
    localparam [1:0] PH_ZXY  = 2'd3;

    reg        [1:0]  phase;
    reg        [3:0]  step;
    reg signed [19:0] cx_reg, cy_reg;
    reg signed [19:0] zx, zy;
    reg signed [23:0] zx2_reg, zy2_reg;

    /* Single shared signed 20x20 hardware multiplier */
    wire signed [19:0] mul_a = (phase == PH_ZY2) ? zy : zx;
    wire signed [19:0] mul_b = (phase == PH_ZX2) ? zx : zy;
    wire signed [39:0] mul_p = mul_a * mul_b;

    wire signed [23:0] sq_q16  = mul_p[39:16];  /* arithmetic >> 16 for zx^2, zy^2 */
    wire signed [23:0] zxy_q15 = mul_p[38:15];  /* arithmetic >> 15 for 2*zx*zy */
    wire signed [24:0] rad2    = {zx2_reg[23], zx2_reg} + {zy2_reg[23], zy2_reg};
    wire signed [24:0] nzx_w   = {zx2_reg[23], zx2_reg} - {zy2_reg[23], zy2_reg} + {{5{cx_reg[19]}}, cx_reg};
    wire signed [24:0] nzy_w   = {zxy_q15[23], zxy_q15} + {{5{cy_reg[19]}}, cy_reg};

    wire signed [31:0] cx_clamped = (cx_in > BOUND_POS) ? BOUND_POS : ((cx_in < BOUND_NEG) ? BOUND_NEG : cx_in);
    wire signed [31:0] cy_clamped = (cy_in > BOUND_POS) ? BOUND_POS : ((cy_in < BOUND_NEG) ? BOUND_NEG : cy_in);

    /* Z/9Z unit-group indicator for step in 0..9: I_3 = {0,3,6,9} -> 0; U(Z/9Z) = {1,2,4,5,7,8} -> 1 */
    function automatic is_z9_unit(input [3:0] s);
        begin
            case (s)
                4'd0, 4'd3, 4'd6, 4'd9: is_z9_unit = 1'b0;
                default:                is_z9_unit = 1'b1;
            endcase
        end
    endfunction

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            phase         <= PH_IDLE;
            done          <= 1'b0;
            step          <= 4'd0;
            escape_step   <= 4'd0;
            in_unit_group <= 1'b0;
            cx_reg        <= 20'sd0;
            cy_reg        <= 20'sd0;
            zx            <= 20'sd0;
            zy            <= 20'sd0;
            zx2_reg       <= 24'sd0;
            zy2_reg       <= 24'sd0;
        end else begin
            done <= 1'b0;
            case (phase)
                PH_IDLE: begin
                    if (start) begin
                        phase   <= PH_ZX2;
                        step    <= 4'd0;
                        cx_reg  <= cx_clamped[19:0];
                        cy_reg  <= cy_clamped[19:0];
                        zx      <= 20'sd0;
                        zy      <= 20'sd0;
                        zx2_reg <= 24'sd0;
                        zy2_reg <= 24'sd0;
                    end
                end
                PH_ZX2: begin
                    zx2_reg <= sq_q16;
                    phase   <= PH_ZY2;
                end
                PH_ZY2: begin
                    zy2_reg <= sq_q16;
                    phase   <= PH_ZXY;
                end
                PH_ZXY: begin
                    if (rad2 > {1'b0, ESCAPE_LIMIT}) begin
                        escape_step   <= step;
                        in_unit_group <= is_z9_unit(step);
                        phase         <= PH_IDLE;
                        done          <= 1'b1;
                    end else if (step == 4'd8) begin
                        /* Completed 9 iterations without escaping -> escape_step = 9 (in I_3) */
                        escape_step   <= 4'd9;
                        in_unit_group <= 1'b0;
                        phase         <= PH_IDLE;
                        done          <= 1'b1;
                    end else begin
                        zx    <= nzx_w[19:0];
                        zy    <= nzy_w[19:0];
                        step  <= step + 4'd1;
                        phase <= PH_ZX2;
                    end
                end
            endcase
        end
    end
endmodule


module crc16_ieee_byte (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        clear,
    input  wire        valid,
    input  wire [7:0]  data_in,
    output wire [15:0] crc16_out
);
    reg [31:0] crc_reg;
    integer i;
    reg [31:0] c_next;

    always @(*) begin
        c_next = crc_reg ^ {24'd0, data_in};
        for (i = 0; i < 8; i = i + 1) begin
            if (c_next[0])
                c_next = (c_next >> 1) ^ 32'hEDB88320;
            else
                c_next = (c_next >> 1);
        end
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            crc_reg <= 32'hFFFFFFFF;
        else if (clear)
            crc_reg <= 32'hFFFFFFFF;
        else if (valid)
            crc_reg <= c_next;
    end

    wire [31:0] crc_final = crc_reg ^ 32'hFFFFFFFF;
    assign crc16_out = crc_final[15:0];
endmodule


module werr_space_edge_top (
    input  wire               clk,
    input  wire               rst_n,
    input  wire               start,
    input  wire [191:0]       tmr_a,
    input  wire [191:0]       tmr_b,
    input  wire [191:0]       tmr_c,
    input  wire signed [31:0] sensory_dx_q16,
    input  wire signed [31:0] sensory_dy_q16,
    input  wire               crc_clear,
    input  wire               crc_valid,
    input  wire [7:0]         crc_byte,
    output wire               done,
    output wire [3:0]         escape_step,
    output wire               in_unit_group,
    output wire               tmr_seu_corrected,
    output wire [191:0]       voted_seed_out,
    output wire [15:0]        crc16_out
);
    tmr_72b_voter u_voter (
        .copy_a      (tmr_a),
        .copy_b      (tmr_b),
        .copy_c      (tmr_c),
        .voted_out   (voted_seed_out),
        .seu_detected(tmr_seu_corrected)
    );

    wire signed [31:0] cx_base = voted_seed_out[31:0];
    wire signed [31:0] cy_base = voted_seed_out[63:32];

    werr_q16_boundary_core u_q16 (
        .clk          (clk),
        .rst_n        (rst_n),
        .start        (start),
        .cx_in        (cx_base + sensory_dx_q16),
        .cy_in        (cy_base + sensory_dy_q16),
        .done         (done),
        .escape_step  (escape_step),
        .in_unit_group(in_unit_group)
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
