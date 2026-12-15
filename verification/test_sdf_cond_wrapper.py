#!/usr/bin/env python3
"""Self-test for sdf_cond_wrapper.py (stdlib only; run as `python3 -I verification/test_sdf_cond_wrapper.py`).

A small SDF and netlist stand in for the routed ones: two XOR instances (one under an escaped
hierarchical name) whose every arc is COND-wrapped, a three-input cell with a twinless COND arc
beside bare arcs, an OAI whose COND arc keeps its bare twin (the bare entry becomes an ifnone
path), and a bare-only buffer that is left alone (its TIMINGCHECK survives). Checks which
instances are wrapped, the wrapper text against the SDF's own typ values, the derived netlist and
SDF (what moves, what stays, byte for byte outside the moves), the side file's reconciliation
through sdf_account.py, the record and its --check contract, the condition evaluator and the
SDF's own entry selection per input state, and a refusal for every entry shape the script must
not carry."""
import importlib.util
import json
import pathlib
import subprocess
import sys
import tempfile
import types


HERE = pathlib.Path(__file__).resolve().parent


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


w = load("sdf_cond_wrapper")
acc = load("sdf_account")
fails = []


def expect(name, got, want):
    if got != want:
        fails.append(f"{name}: got {got!r}, want {want!r}")


def refuses(name, text, netlist=None, needle=""):
    try:
        w.bake(write(text, "r.sdf"), write(netlist or NETLIST, "r.v"))
    except w.Refusal as e:
        if needle not in str(e):
            fails.append(f"{name}: refusal {str(e)!r} does not mention {needle!r}")
        return
    except ValueError as e:
        fails.append(f"{name}: a plain ValueError escaped, not a Refusal: {e!r}")
        return
    fails.append(f"{name}: no refusal raised")


TMP = pathlib.Path(tempfile.mkdtemp(prefix="sdf-cond-wrapper-test-"))


def write(text, name="t.sdf"):
    p = TMP / name
    p.write_text(text)
    return str(p)


def cell(ctype, inst, entries, extra=""):
    return f""" (CELL
  (CELLTYPE "{ctype}")
  (INSTANCE {inst})
  (DELAY
   (ABSOLUTE
{entries}
   )
  ){extra}
 )
"""


def cond(c, src, dst, rise, fall):
    return f"    (COND {c}\n     (IOPATH {src} {dst} ({rise}) ({fall})))"


def plain(src, dst, rise, fall):
    return f"    (IOPATH {src} {dst} ({rise}) ({fall}))"


def sdf(*cells, scale="1ns"):
    return ('(DELAYFILE\n (SDFVERSION "3.0")\n (DESIGN "slice")\n (DATE "x")\n (DIVIDER .)\n'
            f' (TIMESCALE {scale})\n' + "".join(cells) + """ (CELL
  (CELLTYPE "top")
  (DELAY
   (ABSOLUTE
    (INTERCONNECT u2/Y u1/B (0.000000:0.000000:0.000000))
    (INTERCONNECT u_cdc\\/_2711_.Y u1/A1 (0.000000:0.000000:0.000000))
   )
  )
 )
)
""")


XOR_ENTRIES = "\n".join([
    cond("~B", "A", "Y", "0.023056:0.023841:0.024626", "0.021874:0.022389:0.022903"),
    cond("B", "A", "Y", "0.015514:0.016264:0.017014", "0.011460:0.012147:0.012834"),
    cond("~A", "B", "Y", "0.022550:0.025316:0.028081", "0.019185:0.022159:0.025134"),
    cond("A", "B", "Y", "0.012473:0.015044:0.017615", "0.012765:0.015615:0.018465")])
X3_ENTRIES = "\n".join([
    cond("~B&C", "A", "Y", "0.010000:0.011000:0.012000", "0.013000:0.014000:0.015000"),
        cond("B|~C", "A", "Y", "0.020000:0.021000:0.022000", "0.023000:0.024000:0.025000"),
    plain("B", "Y", "0.001000:0.002000:0.003000", "0.004000:0.005000:0.006000"),
    plain("C", "Y", "0.007000:0.008000:0.009000", "0.010000:0.011000:0.012000")])
OAI_ENTRIES = "\n".join([
    plain("A1", "Y", "0.019947:0.022062:0.024177", "0.018429:0.019881:0.021334"),
    plain("A2", "Y", "0.029960:0.033537:0.037115", "0.025869:0.028505:0.031141"),
    plain("B", "Y", "0.012698:0.014294:0.015890", "0.015891:0.017514:0.019136"),
    cond("(~A1 & A2)", "B", "Y", "0.012235:0.013824:0.015414", "0.014856:0.016461:0.018067")])
TCHK = "\n  (TIMINGCHECK\n    (SETUP A C (0.001:0.002:0.003))\n  )"
BUF_TCHK = "\n  (TIMINGCHECK\n    (WIDTH Y (0.001:0.002:0.003))\n  )"
BUF_ENTRIES = plain("A", "Y", "0.003000:0.004000:0.005000", "0.006000:0.007000:0.008000")

SDF = sdf(cell("OAI21xp33_ASAP7_75t_R", "u1", OAI_ENTRIES), cell("XOR2xp5_ASAP7_75t_R", "u2", XOR_ENTRIES),
          cell("XOR2xp5_ASAP7_75t_R", "u_cdc\\/_2711_", XOR_ENTRIES), cell("X3", "u5", X3_ENTRIES),
          cell("BUFx3_ASAP7_75t_R", "u3", BUF_ENTRIES, BUF_TCHK))
NETLIST = """module slice (a, b, y);
  input a, b;
  output y;
  wire n1, n2, n3, n4;

  OAI21xp33_ASAP7_75t_R u1 (.A1(n2), .A2(a), .B(n1), .Y(y));
  XOR2xp5_ASAP7_75t_R u2 (.A(a), .B(b), .Y(n1));
  XOR2xp5_ASAP7_75t_R \\u_cdc/_2711_  (.A(a),
    .B(b),
    .Y(n2));
    X3 u5 (.A(a), .B(b), .C(a), .Y(n3));
  BUFx3_ASAP7_75t_R u3 (.A(n3), .Y(n4));
endmodule
"""

text, netlist, wrapped, scale = w.bake(write(SDF), write(NETLIST, "slice.v"))
expect("timescale carried", scale, "1ns")
expect("the instances wrapped, in netlist order", [c.instance for c in wrapped], ["u1", "u2", "u_cdc/_2711_", "u5"])
expect("the bare-only buffer is left alone", any(c.instance == "u3" for c in wrapped), False)
expect("twinless inventory", [len(c.twinless) for c in wrapped], [0, 2, 2, 2])
expect("mixed-arc inventory", [len(c.mixed) for c in wrapped], [1, 0, 0, 0])
for c in wrapped:
    per_arc = {}
    for e in c.entries:
        per_arc[e.arc] = per_arc.get(e.arc, 0) + e.states
    expect(f"{c.wrapper}: every arc is selected exactly once per input state", set(per_arc.values()), {2 ** len(c.ins)})

wrappers = {c.wrapper: w.wrapper_module(c) for c in wrapped}
expect("wrapper for u2", wrappers["sdfwrap_u2"], """`timescale 1ns/1ps
module sdfwrap_u2 (A, B, Y);
	input A;
	input B;
	output Y;
	XOR2xp5_ASAP7_75t_R inner (.A(A), .B(B), .Y(Y));
	specify
		if (~B) (A => Y) = (0.023841, 0.022389);
		if (B) (A => Y) = (0.016264, 0.012147);
		if (~A) (B => Y) = (0.025316, 0.022159);
		if (A) (B => Y) = (0.015044, 0.015615);
	endspecify
endmodule
""")
x3 = wrappers["sdfwrap_u5"]
expect("wrapper for u5 carries bare and conditional paths", [l.strip() for l in x3.splitlines() if " => " in l], [
        "if (~B & C) (A => Y) = (0.011000, 0.014000);", "if (B | ~C) (A => Y) = (0.021000, 0.024000);",
    "(B => Y) = (0.002000, 0.005000);", "(C => Y) = (0.008000, 0.011000);"])
expect("the OAI's bare twin becomes an ifnone path beside its COND path", wrappers["sdfwrap_u1"], """`timescale 1ns/1ps
module sdfwrap_u1 (A1, A2, B, Y);
	input A1;
	input A2;
	input B;
	output Y;
	OAI21xp33_ASAP7_75t_R inner (.A1(A1), .A2(A2), .B(B), .Y(Y));
	specify
		(A1 => Y) = (0.022062, 0.019881);
		(A2 => Y) = (0.033537, 0.028505);
		ifnone (B => Y) = (0.014294, 0.017514);
		if ((~A1 & A2)) (B => Y) = (0.013824, 0.016461);
	endspecify
endmodule
""")
expect("u5's port order follows the netlist", "module sdfwrap_u5 (A, B, C, Y);" in x3, True)
expect("escaped name becomes a plain wrapper name", ("sdfwrap_u_cdc__2711_" in wrappers, "module sdfwrap_u_cdc__2711_ (A, B, Y);" in wrappers["sdfwrap_u_cdc__2711_"]), (True, True))

derived_v = w.derive_netlist(netlist, wrapped)
expect("instances retyped in place", [l in derived_v for l in (
    "  sdfwrap_u1 u1 (.A1(n2), .A2(a), .B(n1), .Y(y));", "  sdfwrap_u2 u2 (.A(a), .B(b), .Y(n1));",
    "  sdfwrap_u_cdc__2711_ \\u_cdc/_2711_  (.A(a),", "  sdfwrap_u5 u5 (.A(a), .B(b), .C(a), .Y(n3));")],
    [True, True, True, True])
expect("the untouched instance is byte-identical", "  BUFx3_ASAP7_75t_R u3 (.A(n3), .Y(n4));" in derived_v, True)
order = ("sdfwrap_u1", "sdfwrap_u2", "sdfwrap_u_cdc__2711_", "sdfwrap_u5")
expect("wrappers follow the last endmodule", derived_v.endswith("endmodule\n\n" + "\n".join(wrappers[n] for n in order) + "\n"), True)
restored = derived_v
for c in wrapped:
    restored = restored.replace(wrappers[c.wrapper], "")
    restored = restored.replace(f"{c.wrapper} {c.verilog_name}", f"{c.celltype} {c.verilog_name}")
expect("outside the moves the netlist is byte-identical", restored.rstrip(), netlist.rstrip())

derived_sdf, baked = w.derive_sdf(text, wrapped)
for needle, want in (("(INSTANCE u2)", False), ("(INSTANCE u_cdc\\/_2711_)", False), ("(CELLTYPE \"XOR2xp5_ASAP7_75t_R\")", False),
                     ("(INTERCONNECT u2/Y u1/B", True), ("(INTERCONNECT u_cdc\\/_2711_.Y u1/A1", True),
                                          ("(INSTANCE u5)", False), ("(WIDTH Y (0.001:0.002:0.003))", True), ("(IOPATH C Y", False),
                     ("(INSTANCE u1)", False), ("ifnone", False), (OAI_ENTRIES, False),
                     ("(INSTANCE u3)", True), (BUF_ENTRIES, True)):
    expect(f"derived SDF carries {needle!r}: {want}", (needle in derived_sdf), want)
expect("u5's emptied CELL is gone, no CELL of the wrapped X3 remains", 'CELLTYPE "X3"' in derived_sdf, False)
expect("derived SDF is balanced", derived_sdf.count("("), derived_sdf.count(")"))

orig, der, bak = acc.load(write(SDF, "o.sdf")), acc.load(write(derived_sdf, "d.sdf")), acc.load(write(baked, "b.sdf"))
expect("every entry is in the derived SDF or the side file", len(orig), len(der) + len(bak))
expect("the side file holds exactly the moved entries, numbers intact",
       sorted(str(k) + str(v) for k, v in bak.items() if k[0][2] == "IOPATH"),
       sorted(str(k) + str(v) for k, v in orig.items() if k[0][2] == "IOPATH" and k not in der))
expect("the derived SDF's entries are the original's own", all(k in orig and orig[k] == v for k, v in der.items()), True)
r = acc.account(write(SDF, "o.sdf"), write(derived_sdf, "d.sdf"), [write(derived_sdf, "d1.sdf")], None, write(baked, "b.sdf"))
expect("the account reconciles original = derived + baked", (r["rename_is_pure_rewrite"], r["original_entries"], r["chain_entries"],
                                                            r["baked_entries"], r["delay_mismatches"], r["unclassified_entries"]),
              (True, 19, 3, 16, 0, 0))
expect("no arc is left without an applied delay", r["arcs_without_simulator_applied_delay"]["arcs"], 0)
r = acc.account(write(SDF, "o.sdf"), write(derived_sdf, "d.sdf"), [write(derived_sdf, "d1.sdf")])
expect("without the side file the account refuses the removal", r["rename_is_pure_rewrite"], False)

record = w.build_record(write(SDF), write(NETLIST, "slice.v"))
s = record["summary"]
expect("record summary", (s["instances"], s["entries_moved"], s["cond_entries_moved"], s["bare_entries_moved"], s["twinless_entries"], s["twinless_arcs"]),
              (4, 16, 11, 5, 6, ["X3 A->Y", "XOR2xp5_ASAP7_75t_R A->Y", "XOR2xp5_ASAP7_75t_R B->Y"]))
expect("record summary counts the mixed arcs and their defaults", (s["mixed_entries"], s["mixed_arcs"], s["defaults_moved"]),
        (1, ["OAI21xp33_ASAP7_75t_R B->Y"], 1))
expect("record instances", [(i["instance"], i["sdf_instance"], i["verilog_instance"], i["wrapper"], i["ports"]) for i in record["instances"]],
              [("u1", "u1", "u1", "sdfwrap_u1", ["A1", "A2", "B", "Y"]),
        ("u2", "u2", "u2", "sdfwrap_u2", ["A", "B", "Y"]),
         ("u_cdc/_2711_", "u_cdc\\/_2711_", "\\u_cdc/_2711_", "sdfwrap_u_cdc__2711_", ["A", "B", "Y"]),
        ("u5", "u5", "u5", "sdfwrap_u5", ["A", "B", "C", "Y"])])
expect("a condition spanning several tokens is read whole", (record["instances"][3]["entries"][0]["cond"], record["instances"][3]["entries"][1]["cond"]), ("~B&C", "B|~C"))
expect("record entries carry the SDF's own spelling of typ and their selected states", record["instances"][1]["entries"][0],
       {"cond": "~B", "from": "A", "to": "Y", "typ_ns": ["0.023841", "0.022389"], "states": 2})
expect("the default of a mixed arc counts the states no condition selects", [(e["cond"], e["states"]) for e in record["instances"][0]["entries"]],
       [(None, 8), (None, 8), (None, 6), ("(~A1 & A2)", 2)])
expect("record binds its sources", sorted(record["source"]), ["netlist", "sdf"])
rec = TMP / "rec.json"
rec.write_text(json.dumps(record) + "\n")
expect("--check accepts a fresh record", w.check(pathlib.Path(write(SDF)), pathlib.Path(write(NETLIST, "slice.v")), rec), 0)
rec.write_text(json.dumps({**record, "simulator_check": {"observed": 0}}) + "\n")
expect("--check ignores the harness's simulator_check", w.check(pathlib.Path(write(SDF)), pathlib.Path(write(NETLIST, "slice.v")), rec), 0)
rec.write_text(json.dumps({**record, "summary": {**s, "instances": 2}}) + "\n")
expect("--check reports drift", w.check(pathlib.Path(write(SDF)), pathlib.Path(write(NETLIST, "slice.v")), rec), 3)
rec.write_text("{not json")
expect("--check fails closed on a bad record", w.check(pathlib.Path(write(SDF)), pathlib.Path(write(NETLIST, "slice.v")), rec), 2)
expect("--check fails closed on a missing input", w.check(TMP / "missing.sdf", pathlib.Path(write(NETLIST, "slice.v")), rec), 2)
rec.unlink()

v = w.eval_cond
expect("~B", [v("~B", {"B": b}) for b in (0, 1)], [1, 0])
expect("(~A1 & A2)", [v("(~A1 & A2)", {"A1": a, "A2": b}) for a in (0, 1) for b in (0, 1)], [0, 1, 0, 0])
expect("A|B", [v("A|B", {"A": a, "B": b}) for a in (0, 1) for b in (0, 1)], [0, 1, 1, 1])
expect("!A", [v("!A", {"A": a}) for a in (0, 1)], [1, 0])
expect("A==1'b0", [v("A==1'b0", {"A": a}) for a in (0, 1)], [1, 0])
expect("A&&B || A!=1'b1", [v("A&&B || A!=1'b1", {"A": a, "B": b}) for a in (0, 1) for b in (0, 1)], [1, 1, 0, 1])
expect("~A&B|C binds like ((~A)&B)|C", [v("~A&B|C", {"A": a, "B": b, "C": c}) for a in (0, 1) for b in (0, 1) for c in (0, 1)],
              [int(((1 - a) & b) | c) for a in (0, 1) for b in (0, 1) for c in (0, 1)])
expect("bitwise OR binds before logical AND", v("A && B | C", {"A": 0, "B": 0, "C": 1}), 0)
expect("parentheses override bitwise OR precedence", v("(A && B) | C", {"A": 0, "B": 0, "C": 1}), 1)
expect("bitwise AND binds before XOR", v("A ^ B & C", {"A": 1, "B": 1, "C": 0}), 1)
expect("bitwise XOR binds before OR", v("A | B ^ C", {"A": 1, "B": 1, "C": 1}), 1)
expect("equality binds before bitwise AND", v("A & B == C", {"A": 0, "B": 0, "C": 0}), 0)
E = lambda cond: types.SimpleNamespace(cond=cond)
arc = [E(None), E("~A1 & A2")]
expect("the SDF selects the entry whose condition holds, else the bare one",
       [[e.cond for e in w.selected(arc, st)] for st in ({"A1": 0, "A2": 1}, {"A1": 1, "A2": 1}, {"A1": 1, "A2": 0}, {"A1": 0, "A2": 0})],
       [["~A1 & A2"], [None], [None], [None]])
expect("~CLK&~D&SETN", [w.verilog_cond(c) for c in ("(~A1 & A2)", "~CLK&~D&SETN", "!(A) && B")], ["(~A1 & A2)", "~CLK & ~D & SETN", "!(A) && B"])

X = "XOR2xp5_ASAP7_75t_R"
refuses("a TIMINGCHECK in a wrapped cell", sdf(cell(X, "u2", XOR_ENTRIES, TCHK)), NETLIST, "TIMINGCHECK")
for extra in ("(DELAY (INCREMENT (IOPATH A Y (0.003) (0.004))))", TCHK):
    other_record = f' (CELL (CELLTYPE "{X}") (INSTANCE u2) {extra})\n'
    refuses("a second record for a wrapped instance", sdf(other_record, cell(X, "u2", XOR_ENTRIES)),
            NETLIST, "multiple CELL records")
refuses("a bit-select on an arc", sdf(cell(X, "u2", cond("~B", "A[0]", "Y", "1:2:3", "4:5:6") + "\n" + plain("B", "Y", "1:2:3", "4:5:6"))),
        NETLIST, "plain port-to-port arc")
refuses("an edge-qualified arc", sdf(cell(X, "u2", cond("~B", "(posedge A)", "Y", "1:2:3", "4:5:6"))), NETLIST, "plain port-to-port arc")
refuses("an empty operand", sdf(cell(X, "u2", cond("~B", "A", "Y", "()", "4:5:6"))), NETLIST, "operand")
refuses("three delay operands", sdf(cell(X, "u2", "    (COND ~B\n     (IOPATH A Y (1:2:3) (4:5:6) (7:8:9)))\n" + plain("B", "Y", "1:2:3", "4:5:6"))),
        NETLIST, "delay operands")
refuses("a stray group inside a COND", sdf(cell(X, "u2", cond("~B", "A", "Y", "1:2:3", "4:5:6")[:-1] + " (7:8:9))\n" + plain("B", "Y", "1:2:3", "4:5:6"))),
        NETLIST, "does not carry")
refuses("an INTERCONNECT inside a wrapped cell", sdf(cell(X, "u2", XOR_ENTRIES + "\n    (INTERCONNECT A Y (0.1:0.2:0.3))")),
        NETLIST, "does not carry")
refuses("an INCREMENT section on a wrapped cell", sdf(cell(X, "u2", XOR_ENTRIES, extra="\n  (INCREMENT\n   (ABSOLUTE\n    (IOPATH A Y (0.1:0.2:0.3) (0.1:0.2:0.3))\n   )\n  )")),
        NETLIST, "does not carry")
refuses("an unreadable condition", sdf(cell(X, "u2", cond("~(A)>B", "A", "Y", "1:2:3", "4:5:6"))), NETLIST, "unreadable token")
refuses("an unbalanced condition", sdf(cell(X, "u2", cond("~(B", "A", "Y", "1:2:3", "4:5:6"))), NETLIST, "unbalanced")
refuses("a condition naming a port the wrapper would not have", sdf(cell(X, "u2", cond("~D", "A", "Y", "1:2:3", "4:5:6"))), NETLIST, "names 'D'")
refuses("two conditions that hold together on one arc",
         sdf(cell(X, "u2", cond("~B", "A", "Y", "1:2:3", "4:5:6") + "\n" + cond("B|~B", "A", "Y", "1:2:3", "4:5:6")
                       + "\n" + cond("~A", "B", "Y", "1:2:3", "4:5:6"))), NETLIST, "hold together")
refuses("an uncovered input state on a declared arc",
        sdf(cell(X, "u2", XOR_ENTRIES.replace(cond("B", "A", "Y", "0.015514:0.016264:0.017014",
                                                   "0.011460:0.012147:0.012834"), ""))), NETLIST, "selects no delay entry")
refuses("a default that no input state selects",
         sdf(cell(X, "u2", plain("A", "Y", "1:2:3", "4:5:6") + "\n" + cond("~B", "A", "Y", "1:2:3", "4:5:6")
                       + "\n" + cond("B", "A", "Y", "1:2:3", "4:5:6") + "\n" + plain("B", "Y", "1:2:3", "4:5:6"))),
         NETLIST, "selected by no input state")
refuses("a condition that never holds",
         sdf(cell(X, "u2", plain("A", "Y", "1:2:3", "4:5:6") + "\n" + cond("B&~B", "A", "Y", "1:2:3", "4:5:6")
                       + "\n" + plain("B", "Y", "1:2:3", "4:5:6"))), NETLIST, "selected by no input state")
refuses("a condition naming the arc's own source",
         sdf(cell(X, "u2", cond("~A", "A", "Y", "1:2:3", "4:5:6") + "\n" + cond("~B", "B", "Y", "1:2:3", "4:5:6"))), NETLIST, "the arc's own port")
refuses("a repeated condition on one arc", sdf(cell(X, "u2", cond("~B", "A", "Y", "1:2:3", "4:5:6") + "\n" + cond("~B", "A", "Y", "1:2:3", "4:5:6"))),
        NETLIST, "repeats a condition")
refuses("two bare entries on one arc", sdf(cell(X, "u2", plain("A", "Y", "1:2:3", "4:5:6") + "\n" + plain("A", "Y", "1:2:3", "4:5:6") + "\n" + cond("~B", "B", "Y", "1:2:3", "4:5:6"))),
        NETLIST, "2 bare IOPATH entries")
refuses("a port that is both source and destination", sdf(cell(X, "u2", cond("~Y", "A", "Y", "1:2:3", "4:5:6") + "\n" + cond("~A", "Y", "A", "1:2:3", "4:5:6"))),
        NETLIST, "both an arc source and a destination")
refuses("a timescale the wrappers do not assume", sdf(cell(X, "u2", XOR_ENTRIES), scale="10ps"), NETLIST, "TIMESCALE")
refuses("an instance the netlist does not have", sdf(cell(X, "u9", XOR_ENTRIES)), NETLIST, "found 0")
refuses("an instance the netlist has twice", sdf(cell(X, "u2", XOR_ENTRIES)), NETLIST + NETLIST.replace("module slice", "module slice2"), "found 2")
refuses("a netlist port without an arc", sdf(cell(X, "u2", XOR_ENTRIES)), NETLIST.replace(".Y(n1));", ".Y(n1), .Q(n3));"), "connects")
refuses("a wrapper name already in the netlist", sdf(cell(X, "u2", XOR_ENTRIES)), NETLIST.replace("wire n1, n2, n3, n4;", "wire n1, n2, n3, n4, sdfwrap_u2;"),
        "already appears")
refuses("a twinless arc on the top-level cell",
        '(DELAYFILE\n (SDFVERSION "3.0")\n (TIMESCALE 1ns)\n (CELL\n  (CELLTYPE "slice")\n  (DELAY\n   (ABSOLUTE\n'
        + cond("~B", "A", "Y", "1:2:3", "4:5:6") + "\n   )\n  )\n )\n)\n", NETLIST, "top-level CELL")
refuses("nothing to wrap", sdf(cell("BUFx3_ASAP7_75t_R", "u3", BUF_ENTRIES, TCHK)), NETLIST, "nothing to wrap")
refuses("an unbalanced SDF", SDF[:-2], NETLIST, "unbalanced")

cli = [sys.executable, "-I", str(HERE / "sdf_cond_wrapper.py")]
out = TMP / "out"
cp = subprocess.run(cli + [write(SDF), write(NETLIST, "slice.v"), "--out", str(out)], capture_output=True, text=True)
expect("CLI derives", (cp.returncode, sorted(p.name for p in out.iterdir())), (0, ["bake.json", "baked.sdf", "slice.v", "t.sdf"]))
expect("CLI --check accepts what it wrote", subprocess.run(cli + [write(SDF), write(NETLIST, "slice.v"), "--check", "--record", str(out / "bake.json")], capture_output=True).returncode, 0)
expect("CLI --check reports the missing committed record", subprocess.run(cli + [write(SDF), write(NETLIST, "slice.v"), "--check", "--record", str(TMP / "none.json")], capture_output=True).returncode, 2)
cp = subprocess.run(cli + [write(sdf(cell(X, "u2", cond("~B", "A[0]", "Y", "1:2:3", "4:5:6")))), write(NETLIST, "slice.v"), "--out", str(TMP / "no")],
                    capture_output=True, text=True)
expect("CLI refuses with exit 2 and names the entry", (cp.returncode, "refusing to derive" in cp.stderr, "plain port-to-port arc" in cp.stderr, (TMP / "no").exists()),
       (2, True, True, False))
expect("CLI --measure needs --models", subprocess.run(cli + [write(SDF), write(NETLIST, "slice.v"), "--out", str(TMP / "m"), "--measure"], capture_output=True).returncode, 2)

for f in fails:
    print("FAIL", f, file=sys.stderr)
print(f"test_sdf_cond_wrapper: {len(fails)} failure(s)")
sys.exit(1 if fails else 0)
