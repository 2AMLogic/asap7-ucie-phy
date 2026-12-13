#!/usr/bin/env python3
"""Self-test for regen.py --check-input (stdlib only; run as `python3 -I layout/pnr/test_check_input.py`).

Covers match (0), drift (3), missing or unparseable input (2), pins
tie_constants output against a fixture hash so a change to it cannot go unnoticed,
and checks the scratch-Liberty dont_use staging helper mark_dont_use (issue #287)."""
import hashlib
import importlib.util
import io
import json
import pathlib
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("regen", HERE / "regen.py")
regen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(regen)

FIXTURE = """module top (a, y);
  input a;
  output y;
  FOO u0 (.A(a), .S(1'h1), .R(1'h0), .Y(y));
endmodule
"""
# sha256 of tie_constants(FIXTURE); update deliberately if tie_constants changes.
FIXTURE_HASH = "sha256:cd1222153d12f8d728bf16298e044b67448c0d7d26f90c3dc5bfe4468f91ec8f"

fails = []


def expect(name, got, want):
    if got != want:
        fails.append(f"{name}: got {got!r}, want {want!r}")


def run(netlist, recorded, report_text=None):
    with tempfile.TemporaryDirectory() as t:
        t = pathlib.Path(t)
        if netlist is not None:
            (t / "n.v").write_text(netlist)
        (t / "req.json").write_text(json.dumps({"netlist": "n.v"}))
        rep = t / "rep.json"
        rep.write_text(report_text if report_text is not None else json.dumps(
            {"provenance": {"input": {"content_hash": recorded}}}))
        buf = io.StringIO()
        return regen.check_input(t / "req.json", rep, buf), buf.getvalue()


tied = regen.tie_constants(FIXTURE)
expect("tie_constants hash pin",
       "sha256:" + hashlib.sha256(tied.encode()).hexdigest(), FIXTURE_HASH)
expect("tie rewrites literals", "1'h" in tied, False)
rc, _ = run(FIXTURE, FIXTURE_HASH)
expect("match", rc, 0)
rc, msg = run(FIXTURE, "sha256:" + "0" * 64)
expect("drift", rc, 3)
expect("drift names both hashes", FIXTURE_HASH in msg and "0" * 64 in msg, True)
expect("drift names remedy", "regen.py" in msg, True)
rc, _ = run(None, FIXTURE_HASH)
expect("missing netlist", rc, 2)
rc, _ = run(FIXTURE, None, report_text="{not json")
expect("unparseable report", rc, 2)
rc, _ = run(FIXTURE, None, report_text="{}")
expect("missing hash key", rc, 2)

# mark_dont_use: the scratch-Liberty dont_use staging (issue #287). A named
# master gains `dont_use : true;` directly after its cell opening brace; an
# unnamed cell is untouched; a named-but-absent master is an error, not a
# silently unprotected cell.
LIB = """library (test) {
  cell (KEEP_ASAP7_75t_R) {
    area : 1.0;
  }
  cell (DROP_ASAP7_75t_R) {
    area : 2.0;
  }
  cell (DROP2_ASAP7_75t_R) {
    area : 2.0;
  }
}
"""
marked = regen.mark_dont_use(LIB, ["DROP_ASAP7_75t_R", "DROP2_ASAP7_75t_R"])
expect("mark inserts dont_use on named cells", marked.count("dont_use : true;"), 2)
expect("mark keeps un-named cell clean", "dont_use" in marked.split("cell (KEEP_ASAP7_75t_R) {")[1].split("cell (")[0], False)
expect("mark inserts directly after the opening brace",
       "cell (DROP_ASAP7_75t_R) {\n            dont_use : true;\n" in marked, True)
expect("mark is idempotent",
       regen.mark_dont_use(marked, ["DROP_ASAP7_75t_R", "DROP2_ASAP7_75t_R"]).count("dont_use : true;"), 2)
try:
    regen.mark_dont_use(LIB, ["ABSENT_ASAP7_75t_R"])
    fails.append("mark absent master: no error raised")
except SystemExit as e:
    expect("mark absent master names it", "ABSENT_ASAP7_75t_R" in str(e), True)

# dont_use_masters reads the committed synthesis request, so the P&R staging
# and the synthesis exclusion cannot drift apart.
masters = regen.dont_use_masters()
expect("dont_use masters load", len(masters), 38)
expect("dont_use includes the AOI21x1 fold cell", "AOI21x1_ASAP7_75t_R" in masters, True)
expect("dont_use includes the #20 series-order-port-swap cells",
       "AO21x1_ASAP7_75t_R" in masters and "OAI31xp33_ASAP7_75t_R" in masters, True)
expect("dont_use keeps the #228 deviators", "BUFx2_ASAP7_75t_R" in masters, True)

# inline_feedthroughs / prepare_netlist: pure-assign feedthrough submodules are
# expanded into top-level assigns in the scratch netlist handed to OpenROAD so
# post-route write_verilog preserves all top-level port bindings
# (2AMLogic/klayout-tools#9892, issue #20).
FT_FIXTURE = """module pass_mod(a, b, y);
  input [1:0] a;
  wire [1:0] a;
  input [1:0] b;
  wire [1:0] b;
  output [3:0] y;
  wire [3:0] y;
  assign y = { b[1], a[1], b[0], a[0] };
endmodule

module top(in_a, in_b, out_q);
  input [3:0] in_a;
  input [3:0] in_b;
  output [7:0] out_q;
  wire [7:0] bus_w;
  pass_mod \\g[0].u_p  (
    .a(in_a[1:0]),
    .b(in_b[1:0]),
    .y(bus_w[3:0])
  );
  pass_mod u_p1 (
    .a(in_a[3:2]),
    .b(in_b[3:2]),
    .y(bus_w[7:4])
  );
  FOO u0 (.A(bus_w[0]), .S(1'h1), .Y(out_q[0]));
endmodule
"""
FT_PREPARED = regen.prepare_netlist(FT_FIXTURE)
expect("prepare_netlist drops feedthrough module definition",
       "module pass_mod" in FT_PREPARED, False)
expect("prepare_netlist expands escaped instance",
       "assign bus_w[3:0] = { in_b[1], in_a[1], in_b[0], in_a[0] };" in FT_PREPARED, True)
expect("prepare_netlist expands plain instance",
       "assign bus_w[7:4] = { in_b[3], in_a[3], in_b[2], in_a[2] };" in FT_PREPARED, True)
expect("prepare_netlist still ties constants", "1'h1" in FT_PREPARED, False)
expect("inline_feedthroughs is idempotent",
       regen.inline_feedthroughs(FT_PREPARED), FT_PREPARED)
FT_HASH = "sha256:" + hashlib.sha256(FT_PREPARED.encode("utf-8")).hexdigest()
rc, _ = run(FT_FIXTURE, FT_HASH)
expect("check_input matches feedthrough fixture", rc, 0)
rc, _ = run(FT_FIXTURE, "sha256:" + hashlib.sha256(regen.tie_constants(FT_FIXTURE).encode("utf-8")).hexdigest())
expect("check_input detects un-inlined hash drift", rc, 3)

# Standalone pure-assign module with no caller must be kept untouched.
STANDALONE_FT = """module only_ft(a, y);
  input [1:0] a;
  output [1:0] y;
  assign y = { a[0], a[1] };
endmodule
"""
expect("standalone feedthrough kept untouched",
       regen.inline_feedthroughs(STANDALONE_FT), STANDALONE_FT)

# Port mismatch and out-of-range bit-select fail closed.
BAD_PORT_FT = FT_FIXTURE.replace(".b(in_b[1:0]),\n", "")
try:
    regen.inline_feedthroughs(BAD_PORT_FT)
    fails.append("feedthrough port mismatch: no error raised")
except ValueError as e:
    expect("feedthrough port mismatch names module", "pass_mod" in str(e), True)

BAD_SLICE_FT = FT_FIXTURE.replace(".a(in_a[1:0])", ".a(in_a[0:0])")
try:
    regen.inline_feedthroughs(BAD_SLICE_FT)
    fails.append("feedthrough out-of-range bit-select: no error raised")
except ValueError as e:
    expect("feedthrough out-of-range bit-select fails closed", "out of range" in str(e), True)

for netlist, diagnostic in (
    (BAD_PORT_FT, "port mismatch instantiating pass_mod"),
    (BAD_SLICE_FT, "pass_mod: bit-select a[1] out of range for actual in_a[0:0]"),
):
    rc, msg = run(netlist, FT_HASH)
    expect(f"check_input rejects {diagnostic}", rc, 2)
    expect(f"check_input reports {diagnostic}", diagnostic in msg, True)

# Real committed synthesized netlist: lane_rx_des fully inlined into 16 assigns.
real_netlist = (HERE.parent.parent / "design" / "netlist" / "slice_asap7.v").read_text()
real_prepared = regen.prepare_netlist(real_netlist)
expect("real netlist drops lane_rx_des module", "module lane_rx_des" in real_prepared, False)
expect("real netlist drops lane_rx_des instances", "lane_rx_des " in real_prepared, False)
expect("real netlist emits 16 des_word assigns",
       sum(1 for ln in real_prepared.splitlines() if ln.strip().startswith("assign des_word[")), 16)
expect("real netlist maps lane 0",
       "assign des_word[3:0] = { rx_b[1], rx_a[1], rx_b[0], rx_a[0] };" in real_prepared, True)
expect("real netlist maps lane 15",
       "assign des_word[63:60] = { rx_b[31], rx_a[31], rx_b[30], rx_a[30] };" in real_prepared, True)

# prove_feedthrough_equivalence: no-op when unchanged, passes only on exit 0 with
# the proof banner, fails closed on nonzero exit or missing banner (stubbed $YOSYS,
# so this self-test stays stdlib-only).
import os
with tempfile.TemporaryDirectory() as eq_dir:
    eq_p = pathlib.Path(eq_dir)
    expect("equiv no-op when prepared == tied",
           regen.prove_feedthrough_equivalence(eq_p, eq_p / "x.lib", "top", "m", "m"), None)
    old_yosys = os.environ.get("YOSYS")
    try:
        for tag, body, want_ok in (
            ("pass", "#!/bin/sh\necho 'Equivalence successfully proven!'\nexit 0\n", True),
            ("fail-rc", "#!/bin/sh\necho 'ERROR: unproven'\nexit 1\n", False),
            ("fail-silent", "#!/bin/sh\nexit 0\n", False),
        ):
            stub = eq_p / f"yosys_{tag}.sh"
            stub.write_text(body)
            stub.chmod(0o755)
            os.environ["YOSYS"] = str(stub)
            sub = eq_p / tag
            sub.mkdir()
            try:
                got = regen.prove_feedthrough_equivalence(sub, eq_p / "x.lib", "top", "a", "b")
                expect(f"equiv stub {tag}", want_ok and got == "proven", True)
            except SystemExit:
                expect(f"equiv stub {tag} refused", want_ok, False)
    finally:
        if old_yosys is None:
            os.environ.pop("YOSYS", None)
        else:
            os.environ["YOSYS"] = old_yosys

for f in fails:
    print("FAIL", f, file=sys.stderr)
sys.exit(1 if fails else 0)
