// Opt-in experiment variant of rtl/rx_cdc_fifo.v (issue #477): registered write-side
// full flag and one-hot write select. NOT adopted and not a default source: it
// defines the same module name, so a flow takes it by listing this file in place
// of rtl/rx_cdc_fifo.v. It sits in rtl/variants/ so that rtl/*.v stays the default
// design. Ports, parameters, usable depth (seven) and latency are those of the
// default, cycle for cycle (verification/test_rx_cdc_fifo.py). Everything from
// "// read side" to the end of the file is copied verbatim from the default.
//
// Gray-pointer asynchronous FIFO, 8 entries, sticky overflow; see the default for
// the interface.
module rx_cdc_fifo #(
    parameter W = 4,
    // Replicas of the registered one-hot read-select; each drives about W/COPIES
    // data bits (decision 0009 option 1). COPIES must divide W.
    parameter COPIES = 2,
    // 1 adds a read-pipeline stage between the 8:1 mux and rdata/rvalid, one rclk
    // more latency (#72 r6, decision 0009). Measured, not adopted: 0.
    parameter RPIPE = 0,
    // 1 keeps the registered `empty` flag in its own module, rx_cdc_empty_flag.v,
    // so synthesis cannot fold the flag's select into the two compares (#72 r10,
    // decision 0009). Measured, not adopted: 0.
    parameter FLAGMOD = 0
) (
    input  wire           wclk,
    input  wire           wrst_n,
    input  wire [W-1:0]   wdata,
    output reg            overflow,
    input  wire           rclk,
    input  wire           rrst_n,
    output reg  [W-1:0]   rdata,
    output reg            rvalid
);
    // Optional read-pipeline stage (RPIPE = 1): rdata_p/rvalid_p hold the word one
    // rclk before rdata/rvalid. Unused, and removed by synthesis, when RPIPE = 0.
    reg [W-1:0] rdata_p;
    reg         rvalid_p;
    reg [W-1:0] mem [0:7];

    reg  [3:0] rbin, rgray;

    // write side
    //
    // `full_q` equals the default's `full` on every wclk cycle. The default compares
    // the next Gray pointer with the second synchronizer stage, which on the next
    // edge takes rgray_w1; so the flag is formed one cycle ahead from rgray_w1, for
    // both outcomes of the present cycle (hold or push), and `full_q` selects. The
    // second stage is then not kept as a register. All state moves only on wclk
    // edges, so a paused forwarded clock changes nothing. As with `empty` on the
    // read side, exactly one flop samples logic fed by the first stage.
    //
    // wsel[c][k] is high when wbin[2:0] == k, replicated like rsel, and is the whole
    // memory write enable: no 3-to-8 decode, no compare and no full term. A write
    // offered to a full FIFO therefore lands in the slot at the write pointer. That
    // slot is always free, because no more than seven entries are ever occupied,
    // and the pointer does not advance, so the word is never read; rdata is
    // undefined while rvalid is low, as before. full_q gates only the pointers,
    // wsel and overflow.
    // wgray_nx / wgray_nx2 are the Gray codes of wbin + 1 and wbin + 2, registered.
    reg  [3:0] wbin, wgray, wgray_nx, wgray_nx2;
    reg  [3:0] rgray_w1;
    reg        full_q;
    (* keep *) reg [7:0] wsel [0:COPIES-1];
    wire [3:0] wbin_n  = wbin + 4'd1;
    wire [3:0] wbin_n3 = wbin + 4'd3;
    wire [3:0] rfull   = {~rgray_w1[3:2], rgray_w1[1:0]};
    wire       full_n  = full_q ? (wgray_nx == rfull) : (wgray_nx2 == rfull);
    integer wc, wk;

    always @(posedge wclk or negedge wrst_n) begin
        if (!wrst_n) begin
            wbin      <= 4'd0;
            wgray     <= 4'd0;
            wgray_nx  <= 4'b0001;
            wgray_nx2 <= 4'b0011;
            rgray_w1  <= 4'd0;
            full_q    <= 1'b0;
            overflow  <= 1'b0;
            for (wc = 0; wc < COPIES; wc = wc + 1)
                wsel[wc] <= 8'b0000_0001;
        end else begin
            rgray_w1 <= rgray;
            full_q   <= full_n;
            for (wc = 0; wc < COPIES; wc = wc + 1)
                for (wk = 0; wk < 8; wk = wk + 1)
                    if (wsel[wc][wk])
                        mem[wk][wc*(W/COPIES) +: W/COPIES] <= wdata[wc*(W/COPIES) +: W/COPIES];
            if (full_q) begin
                overflow <= 1'b1;
            end else begin
                wbin      <= wbin_n;
                wgray     <= wgray_nx;
                wgray_nx  <= wgray_nx2;
                wgray_nx2 <= wbin_n3 ^ (wbin_n3 >> 1);
                for (wc = 0; wc < COPIES; wc = wc + 1)
                    wsel[wc] <= {wsel[wc][6:0], wsel[wc][7]};
            end
        end
    end

    // read side
    reg  [3:0] wgray_r1;

    // Registered one-hot read select, replicated. rsel[c][k] is high when
    // rbin[2:0] == k; it advances exactly when rbin does, so the mux needs no
    // 3-to-8 decode and each flop drives only W/COPIES AND terms. The keep
    // attribute stops synthesis merging the identical replicas.
    localparam G = W / COPIES;
    (* keep *) reg [7:0] rsel [0:COPIES-1];
    wire [W-1:0] rdata_n;
    genvar gc, gb, gk;
    generate
        for (gc = 0; gc < COPIES; gc = gc + 1) begin : g_sel
            for (gb = 0; gb < G; gb = gb + 1) begin : g_bit
                wire [7:0] terms;
                for (gk = 0; gk < 8; gk = gk + 1) begin : g_k
                    assign terms[gk] = rsel[gc][gk] & mem[gk][gc*G+gb];
                end
                assign rdata_n[gc*G+gb] = |terms;
            end
        end
    endgenerate

    wire [3:0] rbin_n  = rbin + 4'd1;
    wire [3:0] rgray_n = rbin_n ^ (rbin_n >> 1);
    integer ci;

    // Registered `empty` (decision 0009 follow-up, #72 r5). Equal to
    // (rgray == wgray_r2) on every cycle, where wgray_r2 is the second synchronizer
    // stage, i.e. wgray_r1 delayed one rclk; it is computed one cycle ahead from the
    // next-state pointers so the pointer increment is gated by a flop output
    // instead of a 4-bit Gray compare. wgray_r2 would take wgray_r1 on the next
    // edge, so wgray_r2 is not kept as a register; rgray takes rgray_n only if the
    // FIFO is not empty now. Both compares are
    // formed in parallel and `empty` only selects between them. No latency change.
    // rgray_nx is a registered copy of rgray_n (Gray code of rbin + 1), advanced
    // with the pointer, so the advance-case compare starts at a flop and does not
    // pass through the incrementer carry chain.
    reg        empty;
    reg  [3:0] rgray_nx;
    wire       empty_x;
    wire [3:0] rbin_n2   = rbin + 4'd2;
    wire [3:0] rgray_n2  = rbin_n2 ^ (rbin_n2 >> 1);
    wire       eq_hold = (rgray    == wgray_r1);
    wire       eq_adv  = (rgray_nx == wgray_r1);
    wire       empty_n = empty ? eq_hold : eq_adv;

    // FLAGMOD = 1 takes the flag from rx_cdc_empty_flag.v, a module of its own
    // because `klt synthesize` maps each module separately: inside the boundary
    // the flag drives only its own next-state select, so its loop is
    // flop -> select -> flop. With the flag in the FIFO, ABC folds the select
    // into the compares. The r9 slow-corner worst path was
    // flop QN -> INV -> NOR2 -> AOI21 -> XOR2 -> NOR4 -> flop D (-0.09690 ns).
    // Synthesis removes the unused implementation.
    generate
        if (FLAGMOD) begin : g_flag_module
            rx_cdc_empty_flag u_empty_flag (
                .rclk(rclk),
                .rrst_n(rrst_n),
                .eq_hold(eq_hold),
                .eq_adv(eq_adv),
                .empty(empty_x)
            );
        end else begin : g_flag_flat
            assign empty_x = empty;
        end
    endgenerate

    always @(posedge rclk or negedge rrst_n) begin
        if (!rrst_n) begin
            rbin     <= 4'd0;
            rgray    <= 4'd0;
            wgray_r1 <= 4'd0;
            empty    <= 1'b1;
            rgray_nx <= 4'b0001;
            rdata_p  <= {W{1'b0}};
            rvalid_p <= 1'b0;
            rdata    <= {W{1'b0}};
            rvalid   <= 1'b0;
            for (ci = 0; ci < COPIES; ci = ci + 1)
                rsel[ci] <= 8'b0000_0001;
        end else begin
            wgray_r1 <= wgray;
            empty    <= empty_n;
            rvalid_p <= !empty_x;
            rvalid   <= RPIPE ? rvalid_p : !empty_x;
            // rdata loads every edge so `empty` does not fan out to the data
            // bits (decision 0007); rvalid marks the word, rdata is undefined
            // while rvalid is low.
            rdata_p  <= rdata_n;
            rdata    <= RPIPE ? rdata_p : rdata_n;
            if (!empty_x) begin
                rbin  <= rbin_n;
                rgray <= rgray_n;
                rgray_nx <= rgray_n2;
                for (ci = 0; ci < COPIES; ci = ci + 1)
                    rsel[ci] <= {rsel[ci][6:0], rsel[ci][7]};
            end
        end
    end
endmodule
