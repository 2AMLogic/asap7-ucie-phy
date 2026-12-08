#!/usr/bin/env python3
"""Self-test for sdf_account.py (stdlib only; run as `python3 -I verification/test_sdf_account.py`).

Builds a small SDF and a synthetic normalization chain in a temp directory and checks the class
counts, the non-zero-delay accounting, the no-unconditional-twin report, byte-identical-twin
handling, and that a chain which rewrote a delay, invented an entry or renamed beyond identifiers
is reported rather than counted as a clean drop."""
import contextlib
import importlib.util
import io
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
 (TIMESCALE 1ps)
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
     (IOPATH A Y (5:6:7) (4:5:6)))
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


ORIGINAL = sdf()
RENAMED = sdf(inst="u_1_", src="u_1_/Y")
AFTER_COND = RENAMED.replace("(COND (~A2 & B1)\n     (IOPATH A1 Y (9:11:13) (8:10:12)))\n", "").replace(
    "(COND ~A\n     (IOPATH A Y (5:6:7) (4:5:6)))\n", "")
AFTER_BUS = AFTER_COND.replace("    (INTERCONNECT ui[0] u3/B (0:0:0) (0:0:0))\n", "")
SAFE = AFTER_BUS.replace("    (INTERCONNECT u_1_/Y u3/A (1:2:3) (1:2:3))\n", "")
DEFERRED = ('(DELAYFILE\n (CELL\n  (CELLTYPE "top")\n  (DELAY\n   (ABSOLUTE\n'
            '    (INTERCONNECT u_1_/Y u3/A (1:2:3) (1:2:3))\n   )\n  )\n )\n)\n')
INVENTED = ('(DELAYFILE (CELL (CELLTYPE "NEW") (INSTANCE uX) (DELAY (ABSOLUTE '
            '(IOPATH A Y (1:1:1) (1:1:1))))))\n')
expect("invented fixture is balanced", INVENTED.count("("), INVENTED.count(")"))


def main_quiet(argv):
    """Run main() with its report swallowed; only the exit code is under test."""
    sink = io.StringIO()
    with contextlib.redirect_stdout(sink):
        return acc.main(argv)


def write(t, name, text):
    p = t / name
    p.write_text(text)
    return str(p)


def run_case(t, original, renamed, stages, deferred_text=None, tag=""):
    paths = [write(t, f"{tag}original.sdf", original), write(t, f"{tag}renamed.sdf", renamed)]
    paths += [write(t, f"{tag}stage{i}.sdf", s) for i, s in enumerate(stages)]
    d = write(t, f"{tag}deferred.sdf", deferred_text) if deferred_text is not None else None
    return acc.account(paths[0], paths[1], paths[2:], d), paths


expect("fixtures actually drop", (AFTER_COND != RENAMED, AFTER_BUS != AFTER_COND, SAFE != AFTER_BUS), (True, True, True))

with tempfile.TemporaryDirectory() as tmp:
    t = pathlib.Path(tmp)

    r, paths = run_case(t, ORIGINAL, RENAMED, [AFTER_COND, AFTER_BUS, SAFE], DEFERRED)
    expect("rename is a pure rewrite", r["rename_is_pure_rewrite"], True)
    expect("entries reconcile", (r["original_entries"], r["chain_entries"], r["delay_mismatches"], r["invented_entries"], r["unclassified_entries"]),
           (9, 9, 0, 0, 0))
    expect("iopath census", r["iopath"], {"total": 6, "cond": 3, "plain": 3})
    expect("interconnect census", r["interconnect"], {"total": 3, "nonzero": 1})
    rows = {(c["kind"], c["form"], c["class"]): (c["count"], c.get("nonzero", 0), c.get("zero", 0)) for c in r["classes"]}
    expect("class rows", rows, {
        ("IOPATH", "plain", "retained:stage2.sdf"): (3, 1, 2),
        ("IOPATH", "COND-simple", "retained:stage2.sdf"): (1, 1, 0),
        ("IOPATH", "COND-expr", "dropped:stage0.sdf"): (1, 1, 0),
        ("IOPATH", "COND-simple", "dropped:stage0.sdf"): (1, 1, 0),
        ("INTERCONNECT", "plain", "retained:stage2.sdf"): (1, 0, 1),
        ("INTERCONNECT", "plain", "deferred:deferred.sdf"): (1, 1, 0),
        ("INTERCONNECT", "plain", "dropped:stage1.sdf"): (1, 0, 1),
    })
    expect("non-zero accounting", (r["nonzero_total"], r["nonzero_retained"], r["nonzero_by_class"]),
           (5, 2, {"deferred:deferred.sdf": 1, "dropped:stage0.sdf": 2, "retained:stage2.sdf": 2}))
    expect("no-twin report", r["dropped_cond_nonzero_without_unconditional_twin"],
           {"arcs": 1, "entries": 1, "by_arc": {"XOR A->Y": 1}})
    expect("deferred census", r["deferred"], {"entries": 1, "nonzero": 1})
    expect("main() exits 0 on a reconciling chain", main_quiet(paths + ["--deferred", str(t / "deferred.sdf"), "--json"]), 0)

    r, _ = run_case(t, ORIGINAL, RENAMED, [AFTER_COND, AFTER_BUS, SAFE], tag="b")
    expect("without --deferred the moved entry is unclassified", r["unclassified_entries"], 1)
    expect("without --deferred the deferred block is null", r["deferred"], None)

    r, paths = run_case(t, ORIGINAL, sdf(inst="u_1_", src="u_1_/Y", oai_expr="(9.5:11:13) (8:10:12)"),
                        [AFTER_COND, AFTER_BUS, SAFE], DEFERRED, tag="c")
    expect("a rewrite that changed a delay is not a pure rename", r["rename_is_pure_rewrite"], False)
    expect("main() exits 3 when the rename is not pure", main_quiet(paths + ["--deferred", str(t / "cdeferred.sdf"), "--json"]), 3)

    r, _ = run_case(t, ORIGINAL, RENAMED, [AFTER_COND, AFTER_BUS, SAFE],
                    DEFERRED.replace("(1:2:3) (1:2:3)", "(2:2:3) (1:2:3)"), tag="d")
    expect("a stage that rewrote a delay is a mismatch", r["delay_mismatches"], 1)

    r, _ = run_case(t, ORIGINAL, RENAMED, [AFTER_COND, AFTER_BUS, SAFE + INVENTED], DEFERRED, tag="e")
    expect("an entry a stage invented is counted", r["invented_entries"], 1)

    try:
        acc.parse(acc.tokenize(SAFE[: len(SAFE) // 2]))
    except ValueError as e:
        expect("a truncated SDF fails closed", "unbalanced" in str(e), True)
    else:
        fails.append("a truncated SDF fails closed: no ValueError raised")

for f in fails:
    print("FAIL", f, file=sys.stderr)
sys.exit(1 if fails else 0)
