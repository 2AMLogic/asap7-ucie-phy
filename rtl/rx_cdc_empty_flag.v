// Registered `empty` flag of rx_cdc_fifo, in a module of its own (decision 0009
// follow-up, #72 r10). Reset to 1, then
//     flag <= flag ? eq_hold : eq_adv,
// which equals (rgray == wgray_r2) on every cycle: eq_hold is
// (rgray == wgray_r1) and eq_adv is (rgray_nx == wgray_r1), so the flag is the
// next value of (rgray == wgray_r2) whether or not the FIFO reads this cycle.
//
// `klt synthesize` maps every module separately. Inside this boundary the flag
// drives only its own next-state select, so its own loop is flop -> select -> flop
// (two cells; the library has no mux cell). Flat inside the FIFO, ABC folds the
// select into the compares that feed it. The r9 slow-corner worst path was
// flop QN -> INV -> NOR2 -> AOI21 -> XOR2 -> NOR4 -> flop D (-0.09690 ns).
// eq_hold and eq_adv therefore stay in the FIFO and enter here as ports.
//
// rx_cdc_fifo.v takes the flag from here only with FLAGMOD = 1. Measured in
// sta/slice.sta.r10.report.json and not adopted: the loop passes (+0.092 ns at
// ss) but ss still fails on paths outside it, and the committed netlist stays
// the one the routed layout was built from.
module rx_cdc_empty_flag (
    input  wire rclk,
    input  wire rrst_n,
    input  wire eq_hold,
    input  wire eq_adv,
    output wire empty
);
    reg flag;
    assign empty = flag;

    always @(posedge rclk or negedge rrst_n) begin
        if (!rrst_n) flag <= 1'b1;
        else         flag <= flag ? eq_hold : eq_adv;
    end
endmodule
