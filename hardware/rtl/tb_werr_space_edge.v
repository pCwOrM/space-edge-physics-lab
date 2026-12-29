/*
 * tb_werr_space_edge.v
 * Self-checking Verilog-2001 RTL Testbench verifying:
 *   1. Exact Lean 4 Q16.16 Complex Quadratic Boundary Dynamics & Z/9Z vectors
 *   2. Exhaustive 576/576 single-bit SEU bit-exact recovery on 72-byte TMR voter
 *   3. Exhaustive 192/192 single-bit SEU detection on 24-byte IEEE CRC-16 packet engine
 */

`timescale 1ns/1ps

module tb_werr_space_edge;
    reg               clk = 0;
    reg               rst_n = 0;
    reg               start = 0;
    reg [191:0]       tmr_a, tmr_b, tmr_c;
    reg signed [31:0] sensory_dx_q16, sensory_dy_q16;
    reg               crc_clear = 0;
    reg               crc_valid = 0;
    reg [7:0]         crc_byte = 8'd0;

    wire              done;
    wire [3:0]        escape_step;
    wire              in_unit_group;
    wire              tmr_seu_corrected;
    wire [191:0]      voted_seed_out;
    wire [15:0]       crc16_out;

    always #5 clk = ~clk;

    werr_space_edge_top dut (
        .clk              (clk),
        .rst_n            (rst_n),
        .start            (start),
        .tmr_a            (tmr_a),
        .tmr_b            (tmr_b),
        .tmr_c            (tmr_c),
        .sensory_dx_q16   (sensory_dx_q16),
        .sensory_dy_q16   (sensory_dy_q16),
        .crc_clear        (crc_clear),
        .crc_valid        (crc_valid),
        .crc_byte         (crc_byte),
        .done             (done),
        .escape_step      (escape_step),
        .in_unit_group    (in_unit_group),
        .tmr_seu_corrected(tmr_seu_corrected),
        .voted_seed_out   (voted_seed_out),
        .crc16_out        (crc16_out)
    );

    integer k, b, tmr_ok, crc_caught, lean_ok;
    reg [191:0] gold_seed;
    reg [7:0]   pkt [0:23];
    reg [15:0]  gold_crc;

    task compute_pkt_crc(output [15:0] out_c);
        integer j;
        begin
            @(negedge clk); crc_clear = 1; crc_valid = 0;
            @(negedge clk); crc_clear = 0;
            for (j = 0; j < 22; j = j + 1) begin
                crc_byte = pkt[j]; crc_valid = 1;
                @(negedge clk);
            end
            crc_valid = 0;
            #1;
            out_c = crc16_out;
        end
    endtask

    reg [15:0] rx_c, calc_c;

    initial begin
        gold_seed = 192'h00008000_00008000_00014CCC_00003333_00000F5C_FFFFC000;
        tmr_a = gold_seed; tmr_b = gold_seed; tmr_c = gold_seed;
        sensory_dx_q16 = 0; sensory_dy_q16 = 0;
        #20 rst_n = 1;

        /* 1. Lean 4 Q16.16 parity vectors (positive, negative, escaping, clamped, bounded):
         *    Vec 1: cx=+65536,  cy=+65536  -> esc=2, unit=1
         *    Vec 2: cx=0,       cy=+16384  -> esc=9, unit=0
         *    Vec 3: cx=-65536,  cy=-65536  -> esc=3, unit=0
         *    Vec 4: cx=+200000, cy=-200000 (clamped +/-131072) -> esc=1, unit=1
         *    Vec 5: cx=+32768,  cy=-45875  -> esc=4, unit=1 */
        lean_ok = 1;
        tmr_a = 192'd0; tmr_b = 192'd0; tmr_c = 192'd0;
        sensory_dx_q16 = 32'sd65536; sensory_dy_q16 = 32'sd65536;
        @(negedge clk); start = 1; @(negedge clk); start = 0;
        wait (done); #1;
        if (escape_step !== 4'd2 || in_unit_group !== 1'b1) lean_ok = 0;

        @(negedge clk);
        sensory_dx_q16 = 32'sd0; sensory_dy_q16 = 32'sd16384;
        start = 1; @(negedge clk); start = 0;
        wait (done); #1;
        if (escape_step !== 4'd9 || in_unit_group !== 1'b0) lean_ok = 0;

        @(negedge clk);
        sensory_dx_q16 = -32'sd65536; sensory_dy_q16 = -32'sd65536;
        start = 1; @(negedge clk); start = 0;
        wait (done); #1;
        if (escape_step !== 4'd3 || in_unit_group !== 1'b0) lean_ok = 0;

        @(negedge clk);
        sensory_dx_q16 = 32'sd200000; sensory_dy_q16 = -32'sd200000; /* clamped to +/-131072 */
        start = 1; @(negedge clk); start = 0;
        wait (done); #1;
        if (escape_step !== 4'd1 || in_unit_group !== 1'b1) lean_ok = 0;

        @(negedge clk);
        sensory_dx_q16 = 32'sd32768; sensory_dy_q16 = -32'sd45875;
        start = 1; @(negedge clk); start = 0;
        wait (done); #1;
        if (escape_step !== 4'd4 || in_unit_group !== 1'b1) lean_ok = 0;

        /* 2. Exhaustive 576/576 single-bit TMR voter check */
        tmr_ok = 0;
        for (k = 0; k < 576; k = k + 1) begin
            tmr_a = gold_seed; tmr_b = gold_seed; tmr_c = gold_seed;
            if (k < 192)      tmr_a[k] = ~tmr_a[k];
            else if (k < 384) tmr_b[k - 192] = ~tmr_b[k - 192];
            else              tmr_c[k - 384] = ~tmr_c[k - 384];
            #2;
            if (voted_seed_out === gold_seed && tmr_seu_corrected === 1'b1)
                tmr_ok = tmr_ok + 1;
        end

        /* 3. Exhaustive 192/192 single-bit CRC-16 SEU catch check */
        for (b = 0; b < 22; b = b + 1) pkt[b] = (b * 17 + 8'h5A) & 8'hFF;
        compute_pkt_crc(gold_crc);
        pkt[22] = gold_crc[7:0];
        pkt[23] = gold_crc[15:8];

        crc_caught = 0;
        for (k = 0; k < 192; k = k + 1) begin
            pkt[k / 8][k % 8] = ~pkt[k / 8][k % 8];
            compute_pkt_crc(calc_c);
            rx_c = {pkt[23], pkt[22]};
            if (calc_c !== rx_c) crc_caught = crc_caught + 1;
            pkt[k / 8][k % 8] = ~pkt[k / 8][k % 8];
        end

        $display("RTL_LEAN4_PARITY=%0d", lean_ok);
        $display("RTL_TMR_RECOVERED=%0d/576", tmr_ok);
        $display("RTL_CRC16_CAUGHT=%0d/192", crc_caught);
        $display("RTL_GOLD_CRC16=0x%04x", gold_crc);
        if (lean_ok == 1 && tmr_ok == 576 && crc_caught == 192)
            $display("RTL_VERIFICATION=PASS");
        else
            $display("RTL_VERIFICATION=FAIL");
        $finish;
    end
endmodule
