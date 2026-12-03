#!/usr/bin/env python3
"""Self-test for slice_routed.r13.netdiff.py's instance-pairing invariants.

Exercises anchor_pair() on synthetic fixtures that the committed r13 inputs
cannot reach (their realised pairing is injective, so the collision branch is
dead on them): a within-round collision -- two reference instances whose
unique full-vote match is the same extract index -- must defer every claimant
instead of committing one arbitrarily or both, a deferred claimant must still
pair on a later round once more nets are mapped, and the post-fixpoint
injectivity guard must reject a map that points two reference names at one
extract instance.

Also exercises the two helpers the r18 sibling imports instead of copying
(pair_netlists and correspond_nets), by calling the production functions: the
five setup stages end to end on a netlist unlike the committed one, a display
name rejected as a seed because its membership profile disagrees, a 1:1
correspondence, a split net filed as without counterpart on both sides, and
the shared-key partial branch the r18 copy had dropped (dead on every
committed input, so its maps are built by hand).

Also exercises the refnets entry point over the shared parsers, which
slice_routed.r13.refnets.py loads from this module by file path instead of
carrying its own copies: the pin-occurrence counter beside the per-port
pairing map (a comma-separated connection tallies every token, the map keeps
the last), a matched empty port as an instance with zero pins, a bare
instance as none, the SPICE top chosen by eligible X-cards, the absence
of a second parser in refnets, and canonical port-bit classification across
assign equivalence classes regardless of net visitation order.
Run: python3 -I slice_routed.r13.netdiff.selftest.py
"""
import collections
import importlib.util
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))

_spec = importlib.util.spec_from_file_location(
    "netdiff_under_test",
    os.path.join(HERE, "slice_routed.r13.netdiff.py"))
netdiff = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(netdiff)

_refnets_spec = importlib.util.spec_from_file_location(
    "refnets_under_test",
    os.path.join(HERE, "slice_routed.r13.refnets.py"))
refnets = importlib.util.module_from_spec(_refnets_spec)
_refnets_spec.loader.exec_module(refnets)

T = "slice"  # SPICE nodes are namespaced per .SUBCKT; fixtures use one

CONCAT = "module m;\n  input a, b;\n  CELL u (.A({a,b}));\nendmodule\n"
EMPTY_PORT = "module m;\n  input a;\n  CELL u (.A());\nendmodule\n"
BARE = "module m;\n  CELL u ();\nendmodule\n"
ASSIGN_ALIAS = (
    "module m;\n"
    "  input p1, p0, pa, pb, pc, pd, pm;\n"
    "  wire w1, w0, wm1, wm2, wi;\n"
    "  assign w1 = p1;\n"
    "  assign w0 = p0;\n"
    "  assign wm1 = pm;\n"
    "  assign wm2 = wm1;\n"
    "  assign pa = pb;\n"
    "  assign pc = pd;\n"
    "  CELL u1 (.A(p1), .B(pa), .C(wm2), .D(wi));\n"
    "endmodule\n")
SPICE_PROBE = (
    "* probe\n"
    ".SUBCKT leaf A Y VDD VSS\n"
    "M1 A Y VDD VSS nch\n"
    ".ENDS leaf\n"
    "\n"
    ".SUBCKT top a y vdd vss\n"
    "X$1 a n1 vdd vss leaf\n"
    "X$2 n1 y vdd vss\n"
    "+ leaf\n"
    "Xbad leaf\n"
    "M9 a y vdd vss nch\n"
    ".ENDS top\n")

COUNT_FIELDS = (
    "format", "top", "instances", "nets_total", "port_bits",
    "assign_statements", "nets_with_exactly_one_cell_pin",
    "of_which_port_bits", "nets_with_exactly_two_cell_pins",
    "nets_with_zero_cell_pins", "zero_pin_of_which_port_bits",
    "rx_clk_cell_pins")


def materialize(tmp, files):
    paths = {}
    for name, text in files.items():
        paths[name] = os.path.join(tmp, name)
        with open(paths[name], "w") as fh:
            fh.write(text)
    return paths


def counts(result):
    return tuple(result[k] for k in COUNT_FIELDS)


def inst(name, base, **conn):
    return {"name": name, "base": base, "conn": conn}


def ext(idx, base, **conn):
    return {"idx": idx, "base": base, "conn": conn}


def run(name, ok, detail=""):
    print("  %-34s %s%s" % (name, "ok" if ok else "FAIL",
                            ("  " + detail) if detail and not ok else ""))
    return ok


def case_collision_defers_both():
    # Two identical reference instances each uniquely full-vote-match the
    # single extract instance in round 1. Neither may win: both are deferred,
    # nothing commits, and the map stays empty rather than double-pairing
    # (the pre-guard behaviour committed both names against idx 0).
    refs = [inst("r1", "BUF", X="a", Y="y"), inst("r2", "BUF", X="a", Y="y")]
    exts = [ext(0, "BUF", X=(T, "n_a"), Y=(T, "n_y"))]
    paired, netmap, rev, rounds = netdiff.anchor_pair(
        refs, {}, exts, {}, {"a": (T, "n_a")})
    ok = paired == {} and rounds == 1
    ok &= len(rev) == 1 and rev[(T, "n_a")] == "a"
    return run("collision_defers_both", ok,
               "paired=%r rounds=%r" % (paired, rounds))


def case_collision_resolves_next_round():
    # r1 and r2 collide on extract idx 0 in round 1 (only CK is mapped) and
    # are both deferred; r0 pairs idx 1 unmoved. In round 2 r2's D maps to
    # idx 1's node, so r2 no longer full-vote-matches idx 0, and r1 pairs it.
    # The map ends injective; r2 -- whose connectivity straddles both extract
    # instances -- stays unpaired instead of being double-committed. Without
    # the guard this fixture exits with an inconsistent-net-map failure,
    # because the first-claimant commit would map d1 twice.
    refs = [inst("r0", "DFF", D="d1", CK="w", Q="q1"),
            inst("r1", "DFF", D="d0", CK="a", Q="q0"),
            inst("r2", "DFF", D="d1", CK="a", Q="q0")]
    exts = [ext(0, "DFF", D=(T, "n_d0"), CK=(T, "n_a"), Q=(T, "n_q0")),
            ext(1, "DFF", D=(T, "n_d1"), CK=(T, "n_w"), Q=(T, "n_q1"))]
    paired, netmap, rev, rounds = netdiff.anchor_pair(
        refs, {}, exts, {}, {"a": (T, "n_a"), "w": (T, "n_w")})
    ok = paired == {"r0": 1, "r1": 0} and "r2" not in paired
    ok &= rounds == 3 and len(set(paired.values())) == len(paired)
    ok &= netmap.get("d1") == (T, "n_d1") and netmap.get("d0") == (T, "n_d0")
    return run("collision_resolves_next_round", ok,
               "paired=%r rounds=%r" % (paired, rounds))


def case_unresolvable_ends_unpaired():
    # Identical references against one extract instance never resolve: every
    # round re-contests the same index, nothing commits, and both stay
    # unpaired (diagnose() files them as ambiguous) instead of coverage
    # reading 100% against one extract instance.
    refs = [inst("r1", "DFF", D="d0", CK="a", Q="q0"),
            inst("r2", "DFF", D="d0", CK="a", Q="q0")]
    exts = [ext(0, "DFF", D=(T, "n_d0"), CK=(T, "n_a"), Q=(T, "n_q0"))]
    paired, netmap, rev, rounds = netdiff.anchor_pair(
        refs, {}, exts, {}, {"a": (T, "n_a")})
    ok = paired == {} and rounds == 1
    return run("unresolvable_ends_unpaired", ok,
               "paired=%r rounds=%r" % (paired, rounds))


def case_uncontested_round_untouched():
    # Positive control: distinct full-vote matches in one round still commit
    # in that round; the guard must not disturb unambiguous pairing. rounds
    # reads 2 because the loop needs one round past completion to observe the
    # empty newly (the committed r13 run's propagation_rounds: 9 likewise).
    refs = [inst("r1", "BUF", X="a", Y="y0"), inst("r2", "BUF", X="b", Y="y1")]
    exts = [ext(0, "BUF", X=(T, "n_a"), Y=(T, "n_y0")),
            ext(1, "BUF", X=(T, "n_b"), Y=(T, "n_y1"))]
    seeds = {"a": (T, "n_a"), "b": (T, "n_b"),
             "y0": (T, "n_y0"), "y1": (T, "n_y1")}
    paired, netmap, rev, rounds = netdiff.anchor_pair(refs, {}, exts, {}, seeds)
    ok = paired == {"r1": 0, "r2": 1} and rounds == 2
    ok &= len(set(paired.values())) == len(paired)
    return run("uncontested_round_untouched", ok,
               "paired=%r rounds=%r" % (paired, rounds))


def case_injective_guard():
    # The post-fixpoint guard accepts an injective map ...
    ok1 = False
    try:
        netdiff.require_injective({"r1": 0, "r2": 1, "r3": 2})
        ok1 = True
    except SystemExit as e:
        print("    injective map rejected: %s" % e)
    ok = run("injective_map_accepted", ok1)
    # ... and hard-fails (a bare sys.exit, deliberately not a checks entry)
    # naming every colliding extract index and its claimants.
    caught = None
    try:
        netdiff.require_injective({"r1": 5, "r2": 5, "r3": 7, "r4": 7})
    except SystemExit as e:
        caught = str(e)
    ok &= caught is not None \
        and "idx 5 claimed by ['r1', 'r2']" in caught \
        and "idx 7 claimed by ['r3', 'r4']" in caught
    return run("non_injective_rejected", ok, repr(caught))


def clean_netlist():
    """A two-instance netlist shaped like the parsers' output: a $VAR variant
    instantiated as its base cell on the reference side, extract-only VDD/VSS
    pins the reference does not name, and one two-terminal net."""
    ref = {"module": "slice", "ports": {"a", "y"}, "nets": set(), "assigns": [],
           "instances": [
               {"cell": "BUF", "name": "u1", "conn": {"A": "a", "Y": "n1"}},
               {"cell": "INV", "name": "u2", "conn": {"A": "n1", "Y": "y"}}],
           "connectionless_instances": 0}
    leaf = {"ports": ["A", "Y", "VDD", "VSS"], "xcards": [], "mcards": []}
    subs = {
        "slice": {"ports": ["a", "y", "VDD", "VSS"], "mcards": [], "xcards": [
            ["X$1", "a", "n1", "VDD", "VSS", "BUF$VAR1"],
            ["X$2", "n1", "y", "VDD", "VSS", "INV"]]},
        "BUF": leaf, "BUF$VAR1": leaf, "INV": leaf,
    }
    return ref, subs


def case_pair_netlists():
    # The five shared setup stages, each output pinned: top selection, the
    # variant instantiating as its base cell, the extract-only pins kept out
    # of the pairing domain, the membership maps, display-name seeding, and
    # the anchored pairing (rounds reads 2 as in the uncontested case above).
    p = netdiff.pair_netlists(*clean_netlist())
    ok = p["top"] == "slice" and dict(p["target_counts"]) == {"BUF$VAR1": 1, "INV": 1}
    ok &= p["ext_insts"][0]["base"] == "BUF" and p["ext_insts"][0]["cell"] == "BUF$VAR1"
    ok &= p["ext_insts"][0]["conn"] == {"a": (T, "a"), "y": (T, "n1"),
                                        "vdd": (T, "VDD"), "vss": (T, "VSS")}
    ok &= p["common_ports"] == {"BUF": {"a", "y"}, "INV": {"a", "y"}}
    ok &= dict(p["ref_members"]) == {"a": [("u1", "a")],
                                     "n1": [("u1", "y"), ("u2", "a")],
                                     "y": [("u2", "y")]}
    ok &= p["ref_net_of"] == {"u1": {"a": "a", "y": "n1"}, "u2": {"a": "n1", "y": "y"}}
    ok &= p["ext_net_of"][1] == {"a": (T, "n1"), "y": (T, "y")}
    ok &= p["seeds"] == {"a": (T, "a"), "n1": (T, "n1"), "y": (T, "y")}
    ok &= p["seed_profile_mismatch"] == [] and p["seed_ambiguous"] == []
    ok &= p["paired"] == {"u1": 0, "u2": 1} and p["rev_inst_map"] == {0: "u1", 1: "u2"}
    ok &= p["rounds"] == 2
    ok &= p["netmap"] == {"a": (T, "a"), "n1": (T, "n1"), "y": (T, "y")}
    ok &= p["rev"] == {(T, "a"): "a", (T, "n1"): "n1", (T, "y"): "y"}
    return run("pair_netlists: stages end to end", ok,
               "paired=%r seeds=%r" % (p.get("paired"), p.get("seeds")))


def case_pair_netlists_seed_profile_mismatch():
    # A display name seeds only when the full membership profile agrees. n1
    # and n2 each name exactly one extract node, but u2's A and Y are shorted
    # onto n2 in the extract, so both are recorded as profile mismatches,
    # neither seeds, and pairing proceeds from the accepted seed alone: u1
    # pairs, u2 has no candidate and stays unpaired.
    ref = {"module": "slice", "ports": {"a"}, "nets": set(), "assigns": [],
           "instances": [
               {"cell": "BUF", "name": "u1", "conn": {"A": "a", "Y": "n1"}},
               {"cell": "BUF", "name": "u2", "conn": {"A": "n1", "Y": "n2"}}],
           "connectionless_instances": 0}
    subs = {"slice": {"ports": ["a"], "mcards": [], "xcards": [
                ["X$1", "a", "n1", "VDD", "VSS", "BUF"],
                ["X$2", "n2", "n2", "VDD", "VSS", "BUF"]]},
            "BUF": {"ports": ["A", "Y", "VDD", "VSS"], "xcards": [], "mcards": []}}
    p = netdiff.pair_netlists(ref, subs)
    ok = p["seed_profile_mismatch"] == ["n1", "n2"] and p["seeds"] == {"a": (T, "a")}
    ok &= p["paired"] == {"u1": 0} and p["rounds"] == 2
    ok &= p["netmap"] == {"a": (T, "a"), "n1": (T, "n1")}
    return run("pair_netlists: profile-mismatched name does not seed", ok,
               "mismatch=%r paired=%r" % (p.get("seed_profile_mismatch"),
                                          p.get("paired")))


def case_correspond_nets_1to1():
    # Every pairing-domain net of the clean netlist matches 1:1 by key; the
    # key of a two-terminal net is its (port, paired instance) terminal set.
    p = netdiff.pair_netlists(*clean_netlist())
    c = netdiff.correspond_nets(p["ref_members"], p["ref_net_of"],
                                p["ext_members"], p["ext_net_of"], p["paired"])
    ok = c["matched_pairs"] == [
        {"reference": "a", "layout": "a", "shared_terminals": 1},
        {"reference": "n1", "layout": "n1", "shared_terminals": 2},
        {"reference": "y", "layout": "y", "shared_terminals": 1}]
    ok &= not c["splits"] and not c["merges"] and not c["partials"] \
        and not c["ref_unpaired_membership"] and not c["ext_unpaired_membership"]
    ok &= c["ref_key"]("n1") == (("a", 1), ("y", 0)) \
        and c["ext_key"]((T, "n1")) == (("a", 1), ("y", 0)) \
        and c["ref_by_key"][c["ref_key"]("n1")] == ["n1"] \
        and c["ext_by_key"][c["ext_key"]((T, "n1"))] == [(T, "n1")]
    return run("correspond_nets: 1:1 by key", ok,
               "matched=%r" % (c.get("matched_pairs"),))


def case_correspond_nets_split_unpaired():
    # A reference net whose paired terminals sit on two extract nodes holds a
    # key no extract node has, and each of those nodes holds a key no
    # reference net has: the key-based classifier files it as without
    # counterpart on BOTH sides, never as a splits entry (the extract side is
    # walked in key order, so the A-port node precedes the Y-port one). The
    # maps are built by hand because anchor_pair cannot produce this pairing
    # (its net-map consistency guard exits first).
    ref_members = {"a": [("r1", "A")], "n": [("r1", "Y"), ("r2", "A")],
                   "y": [("r2", "Y")]}
    ref_net_of = {"r1": {"A": "a", "Y": "n"}, "r2": {"A": "n", "Y": "y"}}
    ext_members = {(T, "a"): [(0, "A")], (T, "p"): [(0, "Y")],
                   (T, "q"): [(1, "A")], (T, "y"): [(1, "Y")]}
    ext_net_of = {0: {"A": (T, "a"), "Y": (T, "p")}, 1: {"A": (T, "q"), "Y": (T, "y")}}
    c = netdiff.correspond_nets(ref_members, ref_net_of, ext_members,
                                ext_net_of, {"r1": 0, "r2": 1})
    ok = [m["reference"] for m in c["matched_pairs"]] == ["a", "y"]
    ok &= c["ref_unpaired_membership"] == ["n"] \
        and c["ext_unpaired_membership"] == ["q", "p"]
    ok &= not c["splits"] and not c["merges"] and not c["partials"]
    return run("correspond_nets: split net unpaired on both sides", ok,
               "ref_unpaired=%r ext_unpaired=%r" % (
                   c.get("ref_unpaired_membership"), c.get("ext_unpaired_membership")))


def case_correspond_nets_shared_key_partial():
    # Two reference nets holding the same key against one extract node: the
    # shared terminals touch exactly one layout net, so each reference net is
    # a partial naming that net -- not a split (two or more layout nets
    # touched), not without counterpart. The parsers put every (instance,
    # port) on exactly one net, so no committed input reaches this branch;
    # the maps are built by hand.
    ref_members = {"n1": [("r1", "A")], "n2": [("r1", "A")]}
    ref_net_of = {"r1": {"A": "n1"}}
    ext_members = {(T, "X"): [(0, "A")]}
    ext_net_of = {0: {"A": (T, "X")}}
    c = netdiff.correspond_nets(ref_members, ref_net_of, ext_members,
                                ext_net_of, {"r1": 0})
    ok = [d for d in c["partials"] if isinstance(d["reference"], str)] == [
        {"reference": "n1", "layout": ["X"], "paired_terminals": 1},
        {"reference": "n2", "layout": ["X"], "paired_terminals": 1}]
    ok &= not c["splits"] and not c["merges"] and not c["matched_pairs"] \
        and not c["ref_unpaired_membership"] and not c["ext_unpaired_membership"]
    return run("correspond_nets: shared key is a partial, not a split", ok,
               "partials=%r" % (c.get("partials"),))


def case_parser_pin_occurrences():
    with tempfile.TemporaryDirectory() as tmp:
        p = materialize(tmp, {"concat.v": CONCAT, "empty.v": EMPTY_PORT,
                              "bare.v": BARE})
        c = netdiff.parse_verilog(p["concat.v"])
        e = netdiff.parse_verilog(p["empty.v"])
        b = netdiff.parse_verilog(p["bare.v"])
    ok = c["cell_pins"] == collections.Counter({"{a": 1, "b}": 1})
    ok &= [i["conn"] for i in c["instances"]] == [{"A": "b}"}]
    ok &= c["connectionless_instances"] == 0
    ok &= e["cell_pins"] == collections.Counter() and e["instances"] == []
    ok &= e["connectionless_instances"] == 1
    ok &= b["cell_pins"] == collections.Counter() and b["instances"] == []
    ok &= b["connectionless_instances"] == 0
    return run("parse_verilog: every pin occurrence counted", ok,
               "concat cell_pins=%r conn=%r; empty cell_pins=%r instances=%r "
               "connectionless=%r; bare instances=%r connectionless=%r" % (
                   c["cell_pins"], [i["conn"] for i in c["instances"]],
                   e["cell_pins"], e["instances"], e["connectionless_instances"],
                   b["instances"], b["connectionless_instances"]))


def case_refnets_verilog_fixtures():
    with tempfile.TemporaryDirectory() as tmp:
        p = materialize(tmp, {"concat.v": CONCAT, "empty.v": EMPTY_PORT,
                              "bare.v": BARE})
        c = refnets.parse_verilog(p["concat.v"])
        e = refnets.parse_verilog(p["empty.v"])
        b = refnets.parse_verilog(p["bare.v"])
    ok = counts(c) == ("verilog", "m", 1, 4, 2, 0, 2, 0, 0, 2, 2, 0)
    ok &= counts(e) == ("verilog", "m", 1, 1, 1, 0, 0, 0, 0, 1, 1, 0)
    ok &= counts(b) == ("verilog", "m", 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
    return run("refnets parse_verilog: Champion fixtures", ok,
               "concat=%r empty=%r bare=%r" % (counts(c), counts(e), counts(b)))


def case_refnets_spice_top_selection():
    with tempfile.TemporaryDirectory() as tmp:
        p = materialize(tmp, {"probe.spice": SPICE_PROBE})
        r = refnets.parse_spice(p["probe.spice"])
        subs = netdiff.parse_spice(p["probe.spice"])
    ok = counts(r) == ("spice", "top", 2, 5, 4, 0, 2, 2, 3, 0, 0, 0)
    ok &= list(subs) == ["leaf", "top"]
    ok &= subs["top"]["xcards"] == [
        ["X$1", "a", "n1", "vdd", "vss", "leaf"],
        ["X$2", "n1", "y", "vdd", "vss", "leaf"],
        ["Xbad", "leaf"]]
    ok &= subs["top"]["mcards"] == [["M9", "a", "y", "vdd", "vss", "nch"]]
    ok &= subs["leaf"] == {"ports": ["A", "Y", "VDD", "VSS"], "xcards": [],
                           "mcards": [["M1", "A", "Y", "VDD", "VSS", "nch"]]}
    return run("refnets parse_spice: top by eligible X-cards", ok,
               "refnets=%r subs=%r" % (counts(r), subs))


def case_refnets_has_no_second_parser():
    carried = [n for n in ("DECL", "ASSIGN", "expand") if hasattr(refnets, n)]
    return run("refnets: duplicate parsers removed", not carried,
               "carried=%r" % (carried,))


def case_refnets_assign_port_roots():
    # Ordered net sequences make visitation order independent of PYTHONHASHSEED:
    # testing both ["w", "p"] and ["p", "w"] catches any first-visited check on
    # assign equivalence classes for both 1-pin and 0-pin nets, multi-hop assign
    # chains, and assign-shorted port pairs.
    def run_finish(ports, pins, nets_order, assigns):
        return refnets.finish("mem.v", "verilog", "m", 1 if pins else 0,
                              ports, collections.Counter(pins), nets_order,
                              assigns)

    # 1-cell-pin mixed port/wire class (pin on port, and pin on wire)
    r1_wp = run_finish({"p"}, {"p": 1}, ["w", "p"], [("w", "p")])
    r1_pw = run_finish({"p"}, {"p": 1}, ["p", "w"], [("w", "p")])
    r1w_wp = run_finish({"p"}, {"w": 1}, ["w", "p"], [("w", "p")])
    r1w_pw = run_finish({"p"}, {"w": 1}, ["p", "w"], [("w", "p")])
    exp_1 = ("verilog", "m", 1, 1, 1, 1, 1, 1, 0, 0, 0, 0)
    ok = (counts(r1_wp) == exp_1 and counts(r1_pw) == exp_1
          and counts(r1w_wp) == exp_1 and counts(r1w_pw) == exp_1)

    # 0-cell-pin mixed port/wire class
    r0_wp = run_finish({"p"}, {}, ["w", "p"], [("w", "p")])
    r0_pw = run_finish({"p"}, {}, ["p", "w"], [("w", "p")])
    exp_0 = ("verilog", "m", 0, 1, 1, 1, 0, 0, 0, 1, 1, 0)
    ok &= counts(r0_wp) == exp_0 and counts(r0_pw) == exp_0

    # Multi-hop assign chain: p -> w1 -> w2 (both 1-pin on w2 and 0-pin)
    chain = [("w1", "p"), ("w2", "w1")]
    rm1_rev = run_finish({"p"}, {"w2": 1}, ["w2", "w1", "p"], chain)
    rm1_fwd = run_finish({"p"}, {"w2": 1}, ["p", "w1", "w2"], chain)
    exp_m1 = ("verilog", "m", 1, 1, 1, 2, 1, 1, 0, 0, 0, 0)
    ok &= counts(rm1_rev) == exp_m1 and counts(rm1_fwd) == exp_m1

    rm0_rev = run_finish({"p"}, {}, ["w2", "w1", "p"], chain)
    rm0_fwd = run_finish({"p"}, {}, ["p", "w1", "w2"], chain)
    exp_m0 = ("verilog", "m", 0, 1, 1, 2, 0, 0, 0, 1, 1, 0)
    ok &= counts(rm0_rev) == exp_m0 and counts(rm0_fwd) == exp_m0

    # Assign-shorted port pairs: portbits increments at most once per class
    rp1_a = run_finish({"p1", "p2"}, {"p1": 1}, ["p1", "p2"], [("p1", "p2")])
    rp1_b = run_finish({"p1", "p2"}, {"p1": 1}, ["p2", "p1"], [("p1", "p2")])
    exp_p1 = ("verilog", "m", 1, 1, 2, 1, 1, 1, 0, 0, 0, 0)
    ok &= (counts(rp1_a) == exp_p1 and counts(rp1_b) == exp_p1
           and 0 <= rp1_a["of_which_port_bits"]
           <= rp1_a["nets_with_exactly_one_cell_pin"])

    rp0_a = run_finish({"p1", "p2"}, {}, ["p1", "p2"], [("p1", "p2")])
    rp0_b = run_finish({"p1", "p2"}, {}, ["p2", "p1"], [("p1", "p2")])
    exp_p0 = ("verilog", "m", 0, 1, 2, 1, 0, 0, 0, 1, 1, 0)
    ok &= (counts(rp0_a) == exp_p0 and counts(rp0_b) == exp_p0
           and 0 <= rp0_a["zero_pin_of_which_port_bits"]
           <= rp0_a["nets_with_zero_cell_pins"])

    # Pure internal-wire assign class: never classified as port bit
    rw1 = run_finish(set(), {"w1": 1}, ["w1", "w2"], [("w1", "w2")])
    rw0 = run_finish(set(), {}, ["w1", "w2"], [("w1", "w2")])
    ok &= counts(rw1) == ("verilog", "m", 1, 1, 0, 1, 1, 0, 0, 0, 0, 0)
    ok &= counts(rw0) == ("verilog", "m", 0, 1, 0, 1, 0, 0, 0, 1, 0, 0)

    return run("refnets finish: assign port roots", ok,
               "1pin=%r/%r 0pin=%r/%r chain1=%r/%r chain0=%r/%r "
               "ports1=%r/%r ports0=%r/%r" % (
                   counts(r1_wp), counts(r1_pw), counts(r0_wp), counts(r0_pw),
                   counts(rm1_rev), counts(rm1_fwd),
                   counts(rm0_rev), counts(rm0_fwd),
                   counts(rp1_a), counts(rp1_b),
                   counts(rp0_a), counts(rp0_b)))


def case_refnets_verilog_assign_fixture():
    with tempfile.TemporaryDirectory() as tmp:
        p = materialize(tmp, {"assign_alias.v": ASSIGN_ALIAS})
        r = refnets.parse_verilog(p["assign_alias.v"])
    ok = counts(r) == ("verilog", "m", 1, 6, 7, 6, 4, 3, 0, 2, 2, 0)
    ok &= 0 <= r["of_which_port_bits"] <= r["nets_with_exactly_one_cell_pin"]
    ok &= 0 <= r["zero_pin_of_which_port_bits"] <= r["nets_with_zero_cell_pins"]
    return run("refnets parse_verilog: assign aliases", ok,
               "assign_alias=%r" % (counts(r),))


def main():
    print("slice_routed.r13.netdiff pairing invariants:")
    allok = case_collision_defers_both()
    allok &= case_collision_resolves_next_round()
    allok &= case_unresolvable_ends_unpaired()
    allok &= case_uncontested_round_untouched()
    allok &= case_injective_guard()
    print("shared helpers the r18 sibling imports:")
    allok &= case_pair_netlists()
    allok &= case_pair_netlists_seed_profile_mismatch()
    allok &= case_correspond_nets_1to1()
    allok &= case_correspond_nets_split_unpaired()
    allok &= case_correspond_nets_shared_key_partial()
    print("refnets view of the shared parsers:")
    allok &= case_parser_pin_occurrences()
    allok &= case_refnets_verilog_fixtures()
    allok &= case_refnets_spice_top_selection()
    allok &= case_refnets_has_no_second_parser()
    allok &= case_refnets_assign_port_roots()
    allok &= case_refnets_verilog_assign_fixture()
    print("selftest: %s" % ("PASS" if allok else "FAIL"))
    return 0 if allok else 1


if __name__ == "__main__":
    sys.exit(main())
