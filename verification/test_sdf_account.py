#!/usr/bin/env python3
"""Self-test for sdf_account.py (stdlib only; run as `python3 -I verification/test_sdf_account.py`).

Builds a small SDF and a synthetic normalization chain in a temp directory and checks the class
counts, the non-zero-delay accounting, the no-unconditional-twin report, the simulator-applied view
(Icarus 13.0 applies no COND entry), the `--baked` side file of verification/sdf_cond_wrapper.py,
and that a chain which rewrote a delay, invented an entry, mis-handled a baked entry or renamed
beyond identifiers is reported rather than counted as a clean drop."""
import contextlib
import hashlib
import importlib.util
import io
import json
import pathlib
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("sdf_account", HERE / "sdf_account.py")
acc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(acc)

fails = []


def expect(name, got, want):
    if got != want:
        fails.append(f"{name}: got {got!r}, want {want!r}")


def sdf(inst="u1", src="u1/Y", oai_expr="(9:11:13) (8:10:12)"):
    return f"""(DELAYFILE
  (SDFVERSION "3.0")
  (TIMESCALE 1ns)
  (CELL
   (CELLTYPE "OAI")
   (INSTANCE {inst})
   (DELAY
    (ABSOLUTE
     (IOPATH A1 Y (10:12:14) (11:13:15))
     (COND (~A2 & B1)
      (IOPATH A1 Y {oai_expr}))
     (COND B1
      (IOPATH A1 Y (7:8:9) (6:7:8)))
     (IOPATH SETN QN () (0.000:0.000:0.000))
     (IOPATH SETN QN () (0.000:0.000:0.000))
    )
   )
  )
  (CELL
   (CELLTYPE "XOR")
   (INSTANCE u2)
   (DELAY
    (ABSOLUTE
     (COND ~A
      (IOPATH B Y (5:6:7) (4:5:6)))
     (COND A
      (IOPATH B Y (3:4:5) (2:3:4)))
    )
   )
  )
  (CELL
   (CELLTYPE "top")
   (DELAY
    (ABSOLUTE
     (INTERCONNECT {src} u2/A (0:0:0) (0:0:0))
     (INTERCONNECT {src} u3/A (1:2:3) (1:2:3))
     (INTERCONNECT ui[0] u3/B (0:0:0) (0:0:0))
    )
   )
  )
)
"""


XOR_NEG = "(COND ~A\n      (IOPATH B Y (5:6:7) (4:5:6)))\n"
XOR_POS = "(COND A\n      (IOPATH B Y (3:4:5) (2:3:4)))\n"

ORIGINAL = sdf()
RENAMED = sdf(inst="u_1_", src="u_1_/Y")
AFTER_COND = RENAMED.replace("(COND (~A2 & B1)\n      (IOPATH A1 Y (9:11:13) (8:10:12)))\n", "").replace(XOR_NEG, "")
AFTER_BUS = AFTER_COND.replace("    (INTERCONNECT ui[0] u3/B (0:0:0) (0:0:0))\n", "")
SAFE = AFTER_BUS.replace("    (INTERCONNECT u_1_/Y u3/A (1:2:3) (1:2:3))\n", "")
DEFERRED = ('(DELAYFILE\n (CELL\n  (CELLTYPE "top")\n  (DELAY\n   (ABSOLUTE\n'
            '    (INTERCONNECT u_1_/Y u3/A (1:2:3) (1:2:3))\n   )\n  )\n )\n)\n')
INVENTED = ('(DELAYFILE (CELL (CELLTYPE "NEW") (INSTANCE uX) (DELAY (ABSOLUTE '
            '(IOPATH A Y (1:1:1) (1:1:1))))))\n')
# The bake removes the whole XOR cell's entries from the chain input and carries them verbatim, under
# the original's own spelling, in its side file.
RENAMED_B = RENAMED.replace(XOR_NEG, "").replace(XOR_POS, "")
BAKED_CHAIN = [RENAMED_B, AFTER_COND.replace(XOR_POS, ""), AFTER_BUS.replace(XOR_POS, ""), SAFE.replace(XOR_POS, "")]
BAKED = ('(DELAYFILE\n (SDFVERSION "3.0")\n (TIMESCALE 1ns)\n (CELL\n  (CELLTYPE "XOR")\n  (INSTANCE u2)\n'
         '  (DELAY\n   (ABSOLUTE\n    ' + XOR_NEG.rstrip("\n") + "\n    " + XOR_POS.rstrip("\n") + "\n   )\n  )\n )\n)\n")
expect("invented fixture is balanced", INVENTED.count("("), INVENTED.count(")"))
expect("baked fixture is balanced", BAKED.count("("), BAKED.count(")"))


def main_quiet(argv):
    """Run main() with its report swallowed; only the exit code is under test."""
    sink = io.StringIO()
    with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
        return acc.main(argv)


def write(t, name, text):
    p = t / name
    p.write_text(text)
    return str(p)


def run_case(t, original, renamed, stages, deferred_text=None, baked_text=None, tag=""):
    d = t / tag
    d.mkdir(exist_ok=True)
    paths = [write(d, "original.sdf", original), write(d, "renamed.sdf", renamed)]
    paths += [write(d, f"stage{i}.sdf", s) for i, s in enumerate(stages)]
    b = write(d, "baked.sdf", baked_text) if baked_text is not None else None
    return acc.account(paths[0], paths[1], paths[2:], write(d, "deferred.sdf", deferred_text) if deferred_text is not None
                       else None, b), paths + [b]


def rows_of(r):
    return {(c["kind"], c["form"], c["class"]): (c["count"], c.get("nonzero", 0), c.get("zero", 0)) for c in r["classes"]}


expect("fixtures actually drop", (AFTER_COND != RENAMED, AFTER_BUS != AFTER_COND, SAFE != AFTER_BUS), (True, True, True))
expect("fixtures actually bake", BAKED_CHAIN[0] != RENAMED and XOR_NEG not in BAKED_CHAIN[0], True)

with tempfile.TemporaryDirectory() as tmp:
    t = pathlib.Path(tmp)

    r, paths = run_case(t, ORIGINAL, RENAMED, [AFTER_COND, AFTER_BUS, SAFE], DEFERRED)
    expect("rename is a pure rewrite", r["rename_is_pure_rewrite"], True)
    expect("entries reconcile", (r["original_entries"], r["chain_entries"], r["baked_entries"], r["delay_mismatches"],
                                 r["invented_entries"], r["unclassified_entries"]), (10, 10, 0, 0, 0, 0))
    expect("iopath census", r["iopath"], {"total": 7, "cond": 4, "plain": 3})
    expect("interconnect census", r["interconnect"], {"total": 3, "nonzero": 1})
    expect("class rows", rows_of(r), {
        ("IOPATH", "plain", "retained:stage2.sdf"): (3, 1, 2),
        ("IOPATH", "COND-simple", "retained:stage2.sdf"): (2, 2, 0),
        ("IOPATH", "COND-expr", "dropped:stage0.sdf"): (2, 2, 0),
        ("INTERCONNECT", "plain", "retained:stage2.sdf"): (1, 0, 1),
        ("INTERCONNECT", "plain", "deferred:deferred.sdf"): (1, 1, 0),
        ("INTERCONNECT", "plain", "dropped:stage1.sdf"): (1, 0, 1),
    })
    expect("non-zero accounting", (r["nonzero_total"], r["nonzero_retained"], r["nonzero_by_class"]),
           (6, 3, {"deferred:deferred.sdf": 1, "dropped:stage0.sdf": 2, "retained:stage2.sdf": 3}))
    expect("no-twin report", r["dropped_cond_nonzero_without_unconditional_twin"],
           {"arcs": 1, "entries": 1, "by_arc": {"XOR B->Y": 1}})
    expect("retained COND entries are the simulator's to discard", r["nonzero_retained_cond_discarded_by_simulator"], 2)
    expect("applied = plain IOPATHs + baked", (r["nonzero_applied"], r["baked_entries"]), (1, 0))
    expect("the XOR arc has no applied delay although one of its entries was retained",
           r["arcs_without_simulator_applied_delay"], {"arcs": 1, "entries": 2, "by_arc": {"XOR B->Y": 2}})
    expect("deferred census", r["deferred"], {"entries": 1, "nonzero": 1})
    expect("main() exits 0 on a reconciling chain", main_quiet(paths[:5] + ["--deferred", str(t / "deferred.sdf"), "--json"]), 0)

    r, paths = run_case(t, ORIGINAL, BAKED_CHAIN[0], BAKED_CHAIN[1:], DEFERRED, BAKED, tag="k")
    expect("baked: the rewrite is the original less the baked entries", r["rename_is_pure_rewrite"], True)
    expect("baked: entries reconcile as chain + baked", (r["original_entries"], r["chain_entries"], r["baked_entries"],
                                                         r["delay_mismatches"], r["invented_entries"], r["unclassified_entries"]),
           (10, 8, 2, 0, 0, 0))
    expect("baked: class rows", rows_of(r), {
        ("IOPATH", "plain", "retained:stage2.sdf"): (3, 1, 2),
        ("IOPATH", "COND-simple", "retained:stage2.sdf"): (1, 1, 0),
        ("IOPATH", "COND-expr", "dropped:stage0.sdf"): (1, 1, 0),
        ("IOPATH", "COND-expr", "baked:baked.sdf"): (1, 1, 0),
        ("IOPATH", "COND-simple", "baked:baked.sdf"): (1, 1, 0),
        ("INTERCONNECT", "plain", "retained:stage2.sdf"): (1, 0, 1),
        ("INTERCONNECT", "plain", "deferred:deferred.sdf"): (1, 1, 0),
        ("INTERCONNECT", "plain", "dropped:stage1.sdf"): (1, 0, 1),
    })
    expect("baked: non-zero accounting", (r["nonzero_total"], r["nonzero_retained"], r["nonzero_by_class"]),
           (6, 2, {"baked:baked.sdf": 2, "deferred:deferred.sdf": 1, "dropped:stage0.sdf": 1, "retained:stage2.sdf": 2}))
    expect("baked: no twinless arc is left", r["dropped_cond_nonzero_without_unconditional_twin"], {"arcs": 0, "entries": 0, "by_arc": {}})
    expect("baked: every arc has an applied delay", r["arcs_without_simulator_applied_delay"], {"arcs": 0, "entries": 0, "by_arc": {}})
    expect("baked: applied counts the baked entries", (r["nonzero_applied"], r["nonzero_retained_cond_discarded_by_simulator"]), (3, 1))
    expect("baked: main() exits 0",
           main_quiet(paths[:5] + ["--deferred", str(t / "k" / "deferred.sdf"), "--baked", str(t / "k" / "baked.sdf")]), 0)
    expect("without --bake-record no coverage is claimed", r["baked_coverage"], None)

    # The bake record's simulator_check rows stand in each instance's entry order: here the baked
    # XOR's two COND entries, the first observed on both edges and the second unobservable on both.
    entries = [{"from": "B", "to": "Y", "cond": cond, "typ_ns": typ} for cond, typ in
               [("~A", ["6", "5"]), ("A", ["4", "3"])]]
    instance = {"wrapper": "sdfwrap_u2", "sdf_instance": "u2", "celltype": "XOR", "entries": entries}

    def bake_record(rows, mismatches=0, instances=(instance,)):
        record = t / "k" / "bake.json"
        record.write_text(json.dumps({"source": {"sdf": {"sha256": "sha256:" + hashlib.sha256(ORIGINAL.encode()).hexdigest()}},
                                      "instances": instances,
                                      "simulator_check": {"mismatches": mismatches,
                                                          "instances": [{"wrapper": "sdfwrap_u2", "entries": rows}]}}))
        return str(record)

    seen = {"measured_ps": {"rise": [6000], "fall": [5000]}}
    blind = {"measured_ps": {"rise": [], "fall": []}, "unobservable": ["rise", "fall"]}
    rec = bake_record([seen, blind])
    r = acc.account(paths[0], paths[1], paths[2:5], str(t / "k" / "deferred.sdf"), paths[5], rec)
    expect("coverage: one entry observed, one unobservable, nothing unverified", r["baked_coverage"],
           {"entries": 2, "observed_both_edges": 1, "unobservable_both_edges": 1, "unverified_edges": 0,
            "unmatched_instances": 0, "mismatches": 0})
    expect("coverage: main() exits 0 with the record",
           main_quiet(paths[:5] + ["--deferred", str(t / "k" / "deferred.sdf"), "--baked", str(t / "k" / "baked.sdf"), "--bake-record", rec]), 0)
    rec = bake_record([seen, {"measured_ps": {"rise": [4000], "fall": []}}])
    r = acc.account(paths[0], paths[1], paths[2:5], str(t / "k" / "deferred.sdf"), paths[5], rec)
    expect("coverage: an edge neither measured nor unobservable is unverified", r["baked_coverage"]["unverified_edges"], 1)
    expect("coverage: and fails the run",
           main_quiet(paths[:5] + ["--deferred", str(t / "k" / "deferred.sdf"), "--baked", str(t / "k" / "baked.sdf"), "--bake-record", rec]), 3)
    rec = bake_record([seen, blind], mismatches=2)
    r = acc.account(paths[0], paths[1], paths[2:5], str(t / "k" / "deferred.sdf"), paths[5], rec)
    expect("coverage: a recorded mismatch fails the run", r["baked_coverage"]["mismatches"], 2)
    rec = bake_record([seen])
    r = acc.account(paths[0], paths[1], paths[2:5], str(t / "k" / "deferred.sdf"), paths[5], rec)
    expect("coverage: a record with fewer rows than baked entries is an unmatched instance", r["baked_coverage"]["unmatched_instances"], 1)
    rec = bake_record([seen, blind], instances=())
    r = acc.account(paths[0], paths[1], paths[2:5], str(t / "k" / "deferred.sdf"), paths[5], rec)
    expect("coverage: a record that neither derives nor measures the baked instance is unmatched on both sides",
           r["baked_coverage"]["unmatched_instances"], 2)

    rec = bake_record([seen, blind])
    args = paths[:5] + ["--deferred", str(t / "k" / "deferred.sdf")]
    try:
        main_quiet(args + ["--bake-record", rec])
    except SystemExit as e:
        expect("a bake record requires its baked SDF", e.code, 2)
    else:
        fails.append("accepted --bake-record without --baked")
    args += ["--baked", paths[5], "--bake-record", rec]
    pathlib.Path(paths[0]).write_text(ORIGINAL + "\n")
    expect("the record is bound to the exact source bytes", main_quiet(args), 3)
    pathlib.Path(paths[0]).write_text(ORIGINAL)
    for change in ({"cond": "A"}, {"from": "C"}, {"typ_ns": ["7", "5"]}):
        bake_record([seen, blind], instances=[{**instance, "entries": [{**entries[0], **change}, entries[1]]}])
        expect(f"reject a record definition differing from the baked entry: {change}", main_quiet(args), 3)
    bake_record([{"measured_ps": {"rise": [7000], "fall": [5000]}}, blind])
    expect("reject a stale measurement even when the definition matches", main_quiet(args), 3)
    bake_record([dict(seen, unobservable=["fall"]), blind])
    expect("reject contradictory coverage", main_quiet(args), 3)
    bake_record([seen, blind])
    # Both current SDFs agree on the new typ. Only the previous run's record is stale.
    pathlib.Path(paths[0]).write_text(ORIGINAL.replace("(5:6:7)", "(5:6.1:7)"))
    pathlib.Path(paths[5]).write_text(BAKED.replace("(5:6:7)", "(5:6.1:7)"))
    expect("the new delays reconcile without measurement credit", main_quiet(args[:-2]), 0)
    expect("reject measurements bound to an earlier source SDF", main_quiet(args), 3)

    r, _ = run_case(t, ORIGINAL, BAKED_CHAIN[0], BAKED_CHAIN[1:], DEFERRED, tag="m")
    expect("baked entries missing from both chain and side file are not a pure rewrite", r["rename_is_pure_rewrite"], False)

    r, _ = run_case(t, ORIGINAL, BAKED_CHAIN[0], BAKED_CHAIN[1:], DEFERRED, BAKED.replace("(5:6:7)", "(5:6:8)"), tag="n")
    expect("a baked entry with other numbers is a mismatch", r["delay_mismatches"], 1)

    r, _ = run_case(t, ORIGINAL, BAKED_CHAIN[0], BAKED_CHAIN[1:], DEFERRED, BAKED.replace("u2", "u9"), tag="o")
    expect("a baked entry the original never had is unclassified", r["unclassified_entries"], 2)

    r, _ = run_case(t, ORIGINAL, RENAMED, [AFTER_COND, AFTER_BUS, SAFE], DEFERRED, BAKED.replace(XOR_POS.rstrip("\n"), ""), tag="p")
    expect("a baked entry that also rides the chain is a mismatch", r["delay_mismatches"], 1)

    r, _ = run_case(t, ORIGINAL, RENAMED, [AFTER_COND, AFTER_BUS, SAFE], tag="b")
    expect("without --deferred the moved entry is unclassified", r["unclassified_entries"], 1)
    expect("without --deferred the deferred block is null", r["deferred"], None)
    expect("without --baked the baked block is zero", r["baked_entries"], 0)

    r, paths = run_case(t, ORIGINAL, sdf(inst="u_1_", src="u_1_/Y", oai_expr="(9.5:11:13) (8:10:12)"),
                        [AFTER_COND, AFTER_BUS, SAFE], DEFERRED, tag="c")
    expect("a rewrite that changed a delay is not a pure rename", r["rename_is_pure_rewrite"], False)
    expect("main() exits 3 when the rename is not pure", main_quiet(paths[:5] + ["--deferred", str(t / "c" / "deferred.sdf"), "--json"]), 3)

    r, _ = run_case(t, ORIGINAL, RENAMED, [AFTER_COND, AFTER_BUS, SAFE],
                    DEFERRED.replace("(1:2:3) (1:2:3)", "(2:2:3) (1:2:3)"), tag="d")
    expect("a stage that rewrote a delay is a mismatch", r["delay_mismatches"], 1)

    r, _ = run_case(t, ORIGINAL, RENAMED, [AFTER_COND, AFTER_BUS, SAFE + INVENTED], DEFERRED, tag="e")
    expect("an entry a stage invented is counted", r["invented_entries"], 1)

    r, paths = run_case(t, ORIGINAL, BAKED_CHAIN[0], BAKED_CHAIN[1:], DEFERRED, BAKED.replace("(5:6:7)", "(5:6:8)"), tag="q")
    expect("main() exits 3 on a baked mismatch",
           main_quiet(paths[:5] + ["--deferred", str(t / "q" / "deferred.sdf"), "--baked", str(t / "q" / "baked.sdf")]), 3)

    r, paths = run_case(t, ORIGINAL, BAKED_CHAIN[0], BAKED_CHAIN[1:], DEFERRED, BAKED.replace(XOR_POS.rstrip("\n"), XOR_POS.replace("COND A", "COND A == 1'b0").rstrip("\n")), tag="r")
    expect("a baked entry whose whole condition differs is not the original's", r["unclassified_entries"], 1)
    expect("main() exits 3 when a baked condition was edited",
           main_quiet(paths[:5] + ["--deferred", str(t / "r" / "deferred.sdf"), "--baked", str(t / "r" / "baked.sdf")]), 3)

    # Two instances of one cell type with the same ports: baking u2 must not vouch for u3.
    def xor_cell(inst):
        return (f'  (CELL\n   (CELLTYPE "XOR")\n   (INSTANCE {inst})\n   (DELAY\n    (ABSOLUTE\n    {XOR_NEG}'
                f'    {XOR_POS}    )\n   )\n  )\n')
    two = lambda renamed: ('(DELAYFILE\n (CELL\n  (CELLTYPE "top")\n  (DELAY\n   (ABSOLUTE\n   )\n  )\n )\n'
                           + xor_cell("u2") + xor_cell("v3" if renamed else "u3") + ")\n")
    two_o, two_r = two(False), two(True)
    one_b = ('(DELAYFILE\n' + xor_cell("u2") + ")\n")
    chain_in = ('(DELAYFILE\n (CELL\n  (CELLTYPE "top")\n  (DELAY\n   (ABSOLUTE\n   )\n  )\n )\n'
                + xor_cell("v3") + ")\n")
    r, _ = run_case(t, two_o, chain_in, [chain_in], None, one_b, tag="s")
    expect("two-instance fixture reconciles", (r["original_entries"], r["chain_entries"], r["baked_entries"],
                                               r["delay_mismatches"], r["unclassified_entries"]), (4, 2, 2, 0, 0))
    expect("an unbaked instance keeps its uncovered arc although a sibling is baked",
           r["arcs_without_simulator_applied_delay"], {"arcs": 1, "entries": 2, "by_arc": {"XOR B->Y": 2}})

    # Two flops can have identical paths and delays. Merging the instance names preserves
    # the global entry counts but leaves one physical flop without an annotation.
    def flop(inst, pin="Q"):
        return f'(CELL (CELLTYPE "FF") (INSTANCE {inst}) (DELAY (ABSOLUTE (IOPATH CLK {pin} (1)))))'

    def cells(*records):
        return "(DELAYFILE " + " ".join(records) + ")"

    aliased = cells(flop("_07_"), flop("_07_"))
    r, paths = run_case(t, cells(flop("_07_"), flop("_08_")), aliased, [aliased], tag="alias")
    expect("a many-to-one rename fails reconciliation", r["rename_is_pure_rewrite"], False)
    expect("the CLI rejects the aliased flops", main_quiet(paths[:3]), 3)
    expect("an invalid map cannot report applied coverage",
           (r["nonzero_applied"], r["arcs_without_simulator_applied_delay"]), (None, None))

    # Both cell order and one spelling change. The retained flop paths cover both originals.
    reordered = cells(flop("_07_", "QN"), flop("renamed_08"))
    r, paths = run_case(t, cells(flop("_08_"), flop("_07_", "QN")), reordered, [reordered], tag="reorder")
    expect("reordered cells still reconcile", main_quiet(paths[:3]), 0)
    expect("reordering preserves coverage", r["arcs_without_simulator_applied_delay"]["entries"], 0)

    # With no shared names or distinguishing delays, require evidence for each rename.
    old, new = cells(flop("a"), flop("b")), cells(flop("y"), flop("x"))
    r, paths = run_case(t, old, new, [new], tag="ambiguous")
    expect("an ambiguous rename fails reconciliation", main_quiet(paths[:3]), 3)

    def connections(first, second):
        return (f'(CELL (CELLTYPE "top") (INSTANCE) (DELAY (ABSOLUTE '
                f'(INTERCONNECT {first}.Q out1 (1)) (INTERCONNECT {second}.Q out2 (1)))))')

    old = cells(connections("a", "b"), flop("a"), flop("b"))
    new = cells(flop("y"), flop("x"), connections("x", "y"))
    r, paths = run_case(t, old, new, [new], tag="connected")
    expect("top-level endpoints identify reordered identical flops", main_quiet(paths[:3]), 0)
    expect("both mapped flops have coverage", r["arcs_without_simulator_applied_delay"]["entries"], 0)

    try:
        acc.parse(acc.tokenize(SAFE[: len(SAFE) // 2]))
    except ValueError as e:
        expect("a truncated SDF fails closed", "unbalanced" in str(e), True)
    else:
        fails.append("a truncated SDF fails closed: no ValueError raised")

for f in fails:
    print("FAIL", f, file=sys.stderr)
sys.exit(1 if fails else 0)
