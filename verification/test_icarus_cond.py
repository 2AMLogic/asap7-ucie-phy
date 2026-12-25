#!/usr/bin/env python3
"""What the pinned Icarus does with an SDF conditional path (needs iverilog; run as
`python3 verification/test_icarus_cond.py`).

The premise of verification/sdf_cond_wrapper.py, measured rather than quoted, on a synthetic
two-input cell whose every module path is conditional -- the shape of a library XOR. Nothing here
comes from a PDK archive. Each case compiles the same bench with iverilog -gspecify and reads the
A -> Y delay at B = 0 and at B = 1 off the transcript:

  1. `(COND ~B (IOPATH A Y ...))` is `Invalid/malformed COND`, and the whole annotation aborts.
  2. `(COND B (IOPATH A Y ...))` parses, raises no diagnostic, and applies nothing: Icarus prints
     `COND not supported.` for it only under `-sdf-warn`.
  3. A bare `(IOPATH A Y ...)` on the same cell applies its one value in both states of B.
  4. The cell's own conditional specify paths simulate state-dependently, with no SDF at all.
  5. A wrapper derived by sdf_cond_wrapper.py from an SDF like 1+2 delivers each state's own typ
     value under the pinned simulator (its --measure leg, on the same synthetic model), and a wrong
     delay in the wrapper text is a mismatch, never an observation.
  6. An unconditional path and `if` paths on one arc apply only the unconditional delay, in every
     state of the other input -- which is why a bare IOPATH beside COND entries cannot be written
     as a plain specify path beside `if` paths.
  7. An `ifnone` path applies exactly where no `if` path on its arc does, and nowhere else.
  8. Mixed logical and bitwise conditions select the same delay in the checker and Icarus.

Exit 0 iff every fact holds; 2 when iverilog is not the pinned tool-versions.txt one, so nothing
is ever skipped into a pass."""
import importlib.util
import json
import pathlib
import re
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("sdf_cond_wrapper", HERE / "sdf_cond_wrapper.py")
w = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)

MODEL = """`timescale 1ns/1ps
module X2 (Y, A, B);
	output Y;
	input A, B;
	wire A__bar, B__bar, f0, f1;
	not (A__bar, A);
	and (f0, A__bar, B);
	not (B__bar, B);
	and (f1, A, B__bar);
	or (Y, f1, f0);
	specify
%s
	endspecify
endmodule
"""
ZERO_PATHS = "\t\tif (~B)\n\t\t\t(A => Y) = 0;\n\t\tif (B)\n\t\t\t(A => Y) = 0;\n\t\tif (~A)\n\t\t\t(B => Y) = 0;\n\t\tif (A)\n\t\t\t(B => Y) = 0;\n"
TYPED_PATHS = ("\t\tif (~B)\n\t\t\t(A => Y) = (0.023841, 0.022389);\n\t\tif (B)\n\t\t\t(A => Y) = (0.016264, 0.012147);\n"
               "\t\tif (~A)\n\t\t\t(B => Y) = (0.025316, 0.022159);\n\t\tif (A)\n\t\t\t(B => Y) = (0.015044, 0.015615);\n")
BENCH = """`timescale 1ns/1ps
module top(input A, input B, output Y);
	X2 u (.A(A), .B(B), .Y(Y));
endmodule
`timescale 1ns/1ps
module tb;
	reg A = 1'b0, B = 1'b0;
	wire Y;
	real t_a;
	integer n = 0;
	top dut (.A(A), .B(B), .Y(Y));
	always @(A) t_a = $realtime;
	always @(Y) $display("MEAS %%0d %%0b %%.3f", n, Y, ($realtime - t_a) * 1000.0);
	initial begin
%s
		#1000;
		B = 1'b0; #1000; n = 100; A = 1'b1; #1000; n = 101; A = 1'b0; #1000;
		n = 0; B = 1'b1; #1000; n = 110; A = 1'b1; #1000; n = 111; A = 1'b0; #1000;
		$display("BENCH_DONE"); $finish;
	end
endmodule
"""
SDF = """(DELAYFILE
 (SDFVERSION "3.0")
 (TIMESCALE 1ns)
 (CELL
  (CELLTYPE "X2")
  (INSTANCE u)
  (DELAY
   (ABSOLUTE
%s
   )
  )
 )
)
"""
COND_NEG = "    (COND ~B\n     (IOPATH A Y (0.023056:0.023841:0.024626) (0.021874:0.022389:0.022903)))\n"
COND_POS = "    (COND B\n     (IOPATH A Y (0.015514:0.016264:0.017014) (0.011460:0.012147:0.012834)))\n"
COND_NEG_B = "    (COND ~A\n     (IOPATH B Y (0.022550:0.025316:0.028081) (0.019185:0.022159:0.025134)))\n"
COND_POS_B = "    (COND A\n     (IOPATH B Y (0.012473:0.015044:0.017615) (0.012765:0.015615:0.018465)))\n"
BARE = "    (IOPATH A Y (0.020000:0.020000:0.020000) (0.021000:0.021000:0.021000))\n"
NETLIST = "module slice (a, b, y);\n  input a, b;\n  output y;\n  X2 u (.A(a), .B(b), .Y(y));\nendmodule\n"

fails = []


def expect(name, got, want):
    ok = got == want
    print(f"{'PASS' if ok else 'FAIL'}  {name}: {got!r}" + ("" if ok else f"  (want {want!r})"))
    if not ok:
        fails.append(name)


def run(work, paths, sdf_text, sdf_arg=True, vpp_args=()):
    for name, text in paths.items():
        (work / name).write_text(text)
    if sdf_text is not None:
        (work / "a.sdf").write_text(SDF % sdf_text)
        bench = BENCH % ('\t\t$sdf_annotate("a.sdf", dut);\n\t\t#1000;' if sdf_arg else "\t\t#1000;")
    else:
        bench = BENCH % "\t\t#1000;"
    (work / "tb.v").write_text(bench)
    cp = subprocess.run(["iverilog", "-g2012", "-gspecify", "-o", "sim.vvp", "tb.v", "m.v"], cwd=work, capture_output=True, text=True)
    if cp.returncode:
        return None, f"iverilog failed: {cp.stderr[-300:]}"
    vp = subprocess.run(["vvp", "-n", "sim.vvp", *vpp_args], cwd=work, capture_output=True, text=True)
    log = vp.stdout + vp.stderr
    if vp.returncode or "BENCH_DONE" not in vp.stdout.splitlines():
        raise RuntimeError(f"vvp exited {vp.returncode} or stopped before bench completion: {log[-300:]}")
    got = {}
    expected = {"100": ("1", "B0 rise"), "101": ("0", "B0 fall"), "110": ("0", "B1 fall"), "111": ("1", "B1 rise")}
    for line in log.splitlines():
        m = re.fullmatch(r"MEAS (\d+) (\S+) ([\d.]+)", line)
        if m and m[1] in expected:
            bit, label = expected[m[1]]
            if m[2] != bit or label in got:
                raise ValueError(f"unexpected transition during {label}: {line}")
            got[label] = round(float(m[3]))
    return got, log


try:
    version = w.pinned_iverilog()
except w.Refusal as e:
    print(f"test_icarus_cond: {e}", file=sys.stderr)
    sys.exit(2)
print(f"iverilog {version}")

with tempfile.TemporaryDirectory(prefix="icarus-cond-") as tmp:
    work = pathlib.Path(tmp)
    zero, typed = {"m.v": MODEL % ZERO_PATHS}, {"m.v": MODEL % TYPED_PATHS}

    got, log = run(work, zero, COND_NEG + COND_POS)
    expect("1  an operator COND is Invalid/malformed COND", "Invalid/malformed COND" in log, True)
    expect("1  and the aborted annotation applies nothing", got, {"B0 rise": 0, "B0 fall": 0, "B1 fall": 0, "B1 rise": 0})

    got, log = run(work, zero, COND_POS)
    expect("2  a bare-signal COND parses without a diagnostic", [l for l in log.splitlines() if "SDF" in l], [])
    expect("2  and applies nothing in either state", got, {"B0 rise": 0, "B0 fall": 0, "B1 fall": 0, "B1 rise": 0})
    _, log = run(work, zero, COND_POS, vpp_args=("-sdf-warn",))
    expect("2  Icarus says so under -sdf-warn", log.count("COND not supported."), 1)

    got, _ = run(work, zero, BARE)
    expect("3  a bare IOPATH applies one value in both states", got, {"B0 rise": 20, "B0 fall": 21, "B1 fall": 21, "B1 rise": 20})

    got, log = run(work, typed, None)
    expect("4  the specify paths alone are state-dependent", got, {"B0 rise": 24, "B0 fall": 22, "B1 fall": 12, "B1 rise": 16})

    (work / "models").mkdir()
    (work / "models" / "x2.v").write_text(MODEL % ZERO_PATHS)
    (work / "slice.v").write_text(NETLIST)
    (work / "slice.sdf").write_text(SDF % (COND_NEG + COND_POS + COND_NEG_B + COND_POS_B))
    text, netlist, wrapped, _ = w.bake(str(work / "slice.sdf"), str(work / "slice.v"))
    report, bad = w.measure(wrapped, work / "models", work / "measure")
    expect("5  the derived wrapper delivers each state's own typ value",
           [(e.cond, e.src, row["measured_ps"]) for e, row in zip(wrapped[0].entries, report["instances"][0]["entries"])],
           [("~B", "A", {"rise": [24], "fall": [22]}), ("B", "A", {"rise": [16], "fall": [12]}),
            ("~A", "B", {"rise": [25], "fall": [22]}), ("A", "B", {"rise": [15], "fall": [16]})])
    expect("5  with every moved entry observed and no mismatch", (report["observed"], bad), (16, 0))

    real = w.wrapper_module
    w.wrapper_module = lambda c: real(c).replace("(~B) (A => Y) = (0.023841, 0.022389)", "(~B) (A => Y) = (0.030000, 0.022389)")
    try:
        report, bad = w.measure(wrapped, work / "models", work / "measure")
    finally:
        w.wrapper_module = real
    expect("5  a wrong rise delay in the wrapper text is a mismatch on every flip that selects the entry",
           (bad, report["instances"][0]["mismatches"], report["instances"][0]["entries"][0]["measured_ps"]), (2, 2, {"rise": [30], "fall": [22]}))

    measure_cmd = [sys.executable, "-I", str(HERE / "sdf_cond_wrapper.py"), "slice.sdf", "slice.v",
                   "--measure", "--models", "models", "--out", "bake"]
    for statement, diagnostic in [('initial #1 $fatal(1, "aborted");', 'vvp exited 1'),
                                  ('initial #19500 $finish;', 'incomplete simulation after 16/16 flips')]:
        (work / "models" / "x2.v").write_text((MODEL % ZERO_PATHS).replace("endmodule", statement + "\nendmodule"))
        cp = subprocess.run(measure_cmd, cwd=work, capture_output=True, text=True)
        expect("an interrupted run gives no coverage: " + statement,
               (cp.returncode, diagnostic in cp.stderr, (work / "bake/bake.json").exists()), (2, True, False))

    # Glitch the measured wire after the first correct transition and release it 10 ps later.
    pulse = "initial begin #1000.050; force tb.w_Y = 0; #0.010; release tb.w_Y; end"
    (work / "models" / "x2.v").write_text((MODEL % ZERO_PATHS).replace("endmodule", pulse + "\nendmodule"))
    cp = subprocess.run(measure_cmd, cwd=work, capture_output=True, text=True)
    r = json.loads((work / "bake/bake.json").read_text())["simulator_check"]["instances"][0]
    expect("a flip with two extra transitions receives no delay credit",
           (cp.returncode, r["flips"], r["spurious"], r["mismatches"], r["observed"]), (4, 16, 2, 2, 15))

    (work / "models" / "x2.v").write_text(MODEL % ZERO_PATHS)
    (work / "slice.sdf").write_text(SDF % ("(IOPATH A Y (0))\n" + COND_POS + "(IOPATH B Y (0))"))
    cp = subprocess.run(measure_cmd, cwd=work, capture_output=True, text=True)
    record = json.loads((work / "bake/bake.json").read_text())
    r = record["simulator_check"]["instances"][0]
    expect("a simple COND beside a zero bare twin wraps and measures both selected delays",
           (cp.returncode, record["summary"]["mixed_entries"], [e["measured_ps"] for e in r["entries"][:2]]),
           (0, 1, [{"rise": [0], "fall": [0]}, {"rise": [16], "fall": [12]}]))

    for trace in ("FLIP 0 1000\nFLIP 2 3000", "FLIP 0 1000\nFLIP 0 2000", "FLIP 0 1000\nMEASURE_DONE"):
        try:
            w.read_trace(wrapped[0], trace, list(range(3)))
        except w.Refusal:
            pass
        else:
            fails.append(f"accepted missing or duplicate flip: {trace}")

    MIXED = "\t\t(A => Y) = (0.020000, 0.020000);\n\t\tif (~B)\n\t\t\t(A => Y) = (0.023841, 0.022389);\n"
    got, _ = run(work, {"m.v": MODEL % MIXED}, "")
    expect("6  an unconditional path beside an if path applies only its own delay",
           got, {"B0 rise": 20, "B0 fall": 20, "B1 fall": 20, "B1 rise": 20})
    IFNONE = "\t\tif (~B)\n\t\t\t(A => Y) = (0.023841, 0.022389);\n\t\tifnone (A => Y) = (0.020000, 0.020000);\n"
    got, _ = run(work, {"m.v": MODEL % IFNONE}, "")
    expect("7  an ifnone path applies only where no if path does",
           got, {"B0 rise": 24, "B0 fall": 22, "B1 fall": 20, "B1 rise": 20})

    (work / "models" / "x4.v").write_text("""`timescale 1ns/1ps
module X4(input A, B, C, D, output Y);
    assign Y = A ^ B ^ C ^ D;
endmodule
""")
    (work / "slice.v").write_text("""module slice(input a, b, c, d, output y);
  X4 u (.A(a), .B(b), .C(c), .D(d), .Y(y));
endmodule
""")
    x4_paths = "(IOPATH A Y (0.050))\n" + "\n".join(f"(IOPATH {pin} Y (0.020))" for pin in "BCD")
    x4_sdf = SDF.replace('"X2"', '"X4"')
    (work / "slice.sdf").write_text(x4_sdf % (x4_paths + """
(COND !(B && C | D) (IOPATH A Y (0.020)))
(COND ~B & D (IOPATH A Y (0.010)))
"""))
    (work / "bake/bake.json").unlink()
    cp = subprocess.run(measure_cmd, cwd=work, capture_output=True, text=True)
    expect("8  overlapping conditions under Verilog precedence are refused",
           (cp.returncode, "arc A->Y" in cp.stderr, "hold together" in cp.stderr, (work / "bake/bake.json").exists()),
           (2, True, True, False))

    (work / "slice.sdf").write_text(x4_sdf % (x4_paths + "\n(COND B && C | D (IOPATH A Y (0.010)))"))
    cp = subprocess.run(measure_cmd, cwd=work, capture_output=True, text=True)
    report = json.loads((work / "bake/bake.json").read_text())["simulator_check"]
    rows = report["instances"][0]["entries"]
    expect("8  each state selects the expected default or conditional delay",
           (cp.returncode, report["observed"], report["mismatches"], rows[0]["measured_ps"], rows[-1]["measured_ps"]),
           (0, 128, 0, {"rise": [50], "fall": [50]}, {"rise": [10], "fall": [10]}))

for f in fails:
    print("FAIL", f, file=sys.stderr)
print(f"test_icarus_cond: {len(fails)} failure(s)")
sys.exit(1 if fails else 0)
