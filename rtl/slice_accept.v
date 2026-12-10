// One replica of the TX accept term: a registered copy of link_ready and the
// AND with tx_valid (#72 r11, decision 0009). slice.v instantiates it
// ACCEPT_COPIES times, one per lane group, so the accept net that reached 65
// load pins is now ACCEPT_COPIES nets of about N/ACCEPT_COPIES lanes (4 loads
// each, one lane, at the default).
//
// It is a module of its own because synthesis merges identical flops: two
// attempts inside slice.v (a keep-marked vector, then keep-marked flops in a
// generate block) both collapsed to the one tx_ready flop, since every copy has
// the same D input. `klt synthesize` maps each module separately, so a module
// boundary keeps the copies apart (the same mechanism as rx_cdc_empty_flag.v).
// Behaviour is identical to `accept = tx_valid & tx_ready`: ready is reset to 0
// and loads link_ready every clk edge. No port, interface or latency change.
module slice_accept (
    input  wire clk,
    input  wire rst_n,
    input  wire link_ready,
    input  wire tx_valid,
    output wire accept
);
    reg ready_q;
    assign accept = tx_valid & ready_q;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) ready_q <= 1'b0;
        else        ready_q <= link_ready;
    end
endmodule
