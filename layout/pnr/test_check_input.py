#!/usr/bin/env python3
"""Self-test for regen.py --check-input (stdlib only; run as `python3 -I layout/pnr/test_check_input.py`).

Covers match (0), drift (3), missing or unparseable input (2), pins
tie_constants output against a fixture hash so a change to it cannot go unnoticed,
checks the scratch-Liberty dont_use staging helper mark_dont_use (issue #287), and runs
the Yosys proof setup the routing flows share under a directory with spaces in its name
(issue #491)."""
import hashlib
import importlib.util
import io
import json
import os
import pathlib
import shlex
import subprocess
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

# prove_feedthrough_equivalence and prepare_proven_netlist, the helper the routing flows
# share: no-op when unchanged, passes only on exit 0 with the proof banner, fails closed on
# nonzero exit or missing banner (stubbed $YOSYS, so this self-test stays stdlib-only).
# Everything sits under a parent directory with spaces in its name (issue #491): the passing
# stub splits equiv.ys at whitespace as Yosys does, and refuses a read_liberty line that
# does not pass exactly one relative filename naming the staged Liberty from the proof
# directory.
YOSYS_PASS = """#!/bin/sh
# Stand-in for `yosys -s equiv.ys`, started in the proof directory.
seen=0
while read -r cmd flag file extra; do
    [ "$cmd" = read_liberty ] || continue
    seen=$((seen + 1))
    if [ "$flag" != -lib ] || [ -z "$file" ] || [ -n "$extra" ]; then
        echo "ERROR: read_liberty does not pass one filename: $flag $file $extra"
        exit 1
    fi
    case "$file" in
        /*) echo "ERROR: read_liberty filename is not relative: $file"; exit 1 ;;
    esac
    if ! cmp -s "$file" @STAGED@; then
        echo "ERROR: $file is not the staged Liberty from $PWD"
        exit 1
    fi
done < "$2"
if [ "$seen" -eq 0 ]; then
    echo "ERROR: no read_liberty line"
    exit 1
fi
echo 'Equivalence successfully proven!'
"""
with tempfile.TemporaryDirectory() as eq_dir:
    eq_p = pathlib.Path(eq_dir) / "parent with spaces"
    staged = eq_p / "pdk" / "lib" / "staged.lib"
    staged.parent.mkdir(parents=True)
    staged.write_text(f"library (staged_{os.getpid()}) {{\n}}\n")
    (eq_p / "pdk" / "lib" / "other.lib").write_text("library (other) {\n}\n")
    stubs = {}
    for tag, body in (
        ("pass", YOSYS_PASS.replace("@STAGED@", shlex.quote(str(staged)))),
        ("fail-rc", "#!/bin/sh\necho 'ERROR: unproven'\nexit 1\n"),
        ("fail-silent", "#!/bin/sh\nexit 0\n"),
    ):
        stubs[tag] = eq_p / f"yosys_{tag}.sh"
        stubs[tag].write_text(body)
        stubs[tag].chmod(0o755)

    def proof_dir(name):
        path = eq_p / name
        path.mkdir()
        return path

    def shared_helper(*args):
        """regen.prepare_proven_netlist(*args), or its refusal as text."""
        try:
            return regen.prepare_proven_netlist(*args)
        except SystemExit as e:
            return f"refused: {e}"

    def written(path):
        return path.read_text() if path.is_file() else None

    # The passing stub's own requirement: a stub that accepted any script would make the
    # regression below vacuous.
    stub_dir = proof_dir("stub")
    for tag, lines, want_rc, want_out in (
        ("relative", ["read_liberty -lib ../pdk/lib/staged.lib"] * 2, 0, "successfully proven"),
        ("absolute under spaces", [f"read_liberty -lib {staged}"], 1, "does not pass one filename"),
        ("absolute", ["read_liberty -lib /staged.lib"], 1, "is not relative"),
        ("another file", ["read_liberty -lib ../pdk/lib/other.lib"], 1, "is not the staged Liberty"),
        ("no read_liberty", ["read_verilog equiv_gold.v"], 1, "no read_liberty line"),
    ):
        (stub_dir / "equiv.ys").write_text("\n".join(lines + ["flatten", ""]))
        cp = subprocess.run([str(stubs["pass"]), "-s", "equiv.ys"],
                            capture_output=True, text=True, cwd=stub_dir)
        expect(f"yosys stub on {tag}: exit", cp.returncode, want_rc)
        expect(f"yosys stub on {tag}: says {want_out!r}", want_out in cp.stdout, True)

    old_yosys = os.environ.get("YOSYS")
    try:
        os.environ["YOSYS"] = str(stubs["fail-rc"])
        expect("equiv no-op when prepared == tied",
               regen.prove_feedthrough_equivalence(eq_p, staged, "top", "m", "m"), None)
        for tag, want_ok in (("pass", True), ("fail-rc", False), ("fail-silent", False)):
            os.environ["YOSYS"] = str(stubs[tag])
            try:
                got = regen.prove_feedthrough_equivalence(proof_dir(tag), staged, "top", "a", "b")
                expect(f"equiv stub {tag}", want_ok and got == "proven", True)
            except SystemExit:
                expect(f"equiv stub {tag} refused", want_ok, False)

        # The shared helper, under the parent with spaces: the prepared text and the proof
        # result, with the tied and the prepared netlist as the proof's two sides.
        os.environ["YOSYS"] = str(stubs["pass"])
        shared = proof_dir("shared")
        expect("shared helper proves under a parent with spaces",
               shared_helper(shared, staged, "top", FT_FIXTURE), (FT_PREPARED, "proven"))
        expect("shared helper proves against the tied netlist",
               written(shared / "equiv_gold.v"), regen.tie_constants(FT_FIXTURE))
        expect("shared helper proves the prepared netlist",
               written(shared / "equiv_gate.v"), FT_PREPARED)
        expect("shared helper names the Liberty relative to the proof directory",
               [ln for ln in (written(shared / "equiv.ys") or "").splitlines()
                if ln.startswith("read_liberty")],
               ["read_liberty -lib ../pdk/lib/staged.lib"] * 2)
        for tag in ("fail-rc", "fail-silent"):
            os.environ["YOSYS"] = str(stubs[tag])
            expect(f"shared helper is a no-op when nothing is inlined ({tag})",
                   shared_helper(proof_dir(f"noop-{tag}"), staged, "top", FIXTURE), (tied, None))
            got = shared_helper(proof_dir(f"shared-{tag}"), staged, "top", FT_FIXTURE)
            expect(f"shared helper with stub {tag} refuses to route",
                   isinstance(got, str) and "refusing to route" in got, True)

        # A Liberty whose path from the proof directory itself carries a space cannot be
        # written on a script line: refused by name, before Yosys runs.
        spaced = eq_p / "pdk" / "lib dir" / "staged.lib"
        spaced.parent.mkdir()
        spaced.write_text(staged.read_text())
        os.environ["YOSYS"] = str(stubs["pass"])
        refused = proof_dir("spaced")
        got = shared_helper(refused, spaced, "top", FT_FIXTURE)
        expect("Liberty path with a space is refused by name",
               isinstance(got, str) and "contains whitespace" in got and "lib dir" in got, True)
        expect("Liberty path with a space is refused before Yosys runs",
               written(refused / "equiv.ys"), None)
    finally:
        if old_yosys is None:
            os.environ.pop("YOSYS", None)
        else:
            os.environ["YOSYS"] = old_yosys

for f in fails:
    print("FAIL", f, file=sys.stderr)
sys.exit(1 if fails else 0)
