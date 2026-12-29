#!/usr/bin/env bash
# Host-independent repo gate: the checks that run anywhere python3 runs.
#
# This is what `npm run check:ci` / `check:all` / `test` resolve to
# (package.json). Those names are what the agent roles in .loom/roles/ are
# instructed to call as a build gate, so they must verify something real: a
# gate that exits 0 without running a check is a false-green verification
# signal, which CLAUDE.md forbids ("no claim without a testbench or a recorded
# tool run") and .loom/CLAUDE.md restates for CI ("a check that cannot run must
# never look like one that passed").
#
# SCOPE -- read this before quoting an exit 0.
#
# Every check below is stdlib-only python3: no klayout-tools CLI, no klayout
# module, no OpenROAD, no yosys, no iverilog, no PDK archive, no network. The
# JSON-validity check additionally needs git and a working checkout of this
# repo: it calls `verification/check-records-json.sh --validate` (git
# ls-files plus the stdlib per-document walk, still no signoff toolchain);
# outside a checkout it fails closed rather than passing vacuously. That is the point -- it is the same verdict on any host,
# so there is no "tool missing, so skipped, so passed" path. The cost is that
# it is NOT T1 signoff and NOT the functional testbench. An exit 0 here says
# the committed cell netlists, the routed-stream input tie-off and the
# committed JSON records have not drifted. It says nothing about DRC, LVS,
# STA, the cocotb bench or the signoff verdict. Those need the toolchain and
# are listed under "Reproduce" in README.md; CI runs the attestation --check
# commands in .github/workflows/signoff.yml.
#
# Adding a check here: it must run unconditionally. Never guard one behind
# `command -v <tool>` and fall through to success when the tool is absent --
# that reintroduces exactly the vacuous pass this script replaced. A check that
# needs a toolchain belongs in README.md's Reproduce list or the signoff
# workflow, not here.

set -uo pipefail

cd "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)" || exit 1

if ! command -v python3 >/dev/null 2>&1; then
    echo "check.sh: python3 not found on PATH -- cannot run any check" >&2
    echo "check.sh: FAILING rather than reporting a vacuous pass" >&2
    exit 1
fi

RAN=0
FAILED=0

# Run one check. Non-zero (any code -- the regen scripts use 3 for drift and 2
# for bad input) is a failure.
run_check() {
    local name="$1"
    shift
    RAN=$((RAN + 1))
    printf '==> %s\n' "$name"
    if "$@"; then
        printf '    PASS  %s\n' "$name"
    else
        local rc=$?
        printf '    FAIL  %s (exit %d)\n' "$name" "$rc"
        FAILED=$((FAILED + 1))
    fi
}

# Committed TX/RX cell netlists still reproduce from their generator.
run_check "design/gen_cells.py --check" \
    python3 -I design/gen_cells.py --check

# The tied netlist still hashes to the provenance recorded in the routed
# report, i.e. the committed stream was routed from the committed input.
run_check "layout/pnr/regen.py --check-input" \
    python3 -I layout/pnr/regen.py --check-input

# Self-test of that --check-input gate: match, drift, bad input, and the
# tie_constants fixture hash. A gate nobody tests is the defect this file fixes.
run_check "layout/pnr/test_check_input.py" \
    python3 -I layout/pnr/test_check_input.py

# Self-test of the scratch P&R harness's tech-LEF edits (issue #444): the
# VIA12 M1 landing pad widened east and west and LAYER M1's two SPACING
# values replaced, each against a minimal LEF fixture, nothing else in the
# file moving, an edit whose text is not found exactly once refused rather
# than silently skipped, and the --drop-post-route-extraction request copy.
# stdlib-only python3.
run_check "verification/drc/test_pnr_at_pin.py" \
    python3 -I verification/drc/test_pnr_at_pin.py

# The routed STA report's input tie-off, and the self-test of that gate: the
# same pair as the pnr block above, for the sta regen script. Both are
# stdlib-only python3.
run_check "sta/regen.py --check-input" \
    python3 -I sta/regen.py --check-input

run_check "sta/test_check_input.py" \
    python3 -I sta/test_check_input.py

# The post-route target-clock STA record (issue #436): it still matches the
# request it was run from and the committed DEF and SPEF it times, by content
# hash; its violating-endpoint lists agree with its counts and are untruncated;
# the register census and the figures sta/README.md quotes from it hold.
# stdlib-only python3.
run_check "sta/test_target_record.py" \
    python3 -I sta/test_target_record.py

# The two-route place-and-route record (issue #456): the control still
# reproduces the committed route and the committed target-clock census, the
# figures sta/README.md quotes hold, and a two-clock entry whose request or
# constraint script lacks rx_clk is refused. stdlib-only python3.
run_check "sta/test_two_clock_record.py" \
    python3 -I sta/test_two_clock_record.py

# The registered-full FIFO experiment record (issue #477): the default side still
# equals the two-clock r2 route, both sides carry the same constraints, the figures
# sta/README.md quotes hold, and the variant's read side is still the default's.
# stdlib-only python3.
run_check "sta/test_wreg_record.py" \
    python3 -I sta/test_wreg_record.py

# The post-route SDF's clock-mode attribution (issue #467): the committed
# evidence/sdf-clock-mode.r1.json agrees with the eight committed `klt sta`
# records it summarizes, names the committed layout/slice_routed.sdf, and that
# SDF's clock-to-Q and timing-check statistics are the propagated-clock run's.
# stdlib-only python3.
run_check "layout/pnr/sdf_clock_mode.py check" \
    python3 -I layout/pnr/sdf_clock_mode.py check

# Self-test of the SDF normalization-chain accounting tool behind the
# drop-class counts quoted in verification/README.md (issue #274): class
# counts, the non-zero-delay accounting, deferred entries, and fail-closed on
# a rewritten delay, an invented entry or an unbalanced SDF. stdlib-only.
run_check "verification/test_sdf_account.py" \
    python3 -I verification/test_sdf_account.py

# The committed bake record still reproduces from the committed routed SDF and
# netlist: the per-instance timing wrappers that carry the COND arcs' delays for
# Icarus (issue #417) -- twinless ones and ones beside a bare default -- bound to
# those inputs by content hash. The harness-written simulator_check half is
# measured, not derived, and is not compared. stdlib-only.
run_check "verification/sdf_cond_wrapper.py --check" \
    python3 -I verification/sdf_cond_wrapper.py --check

# Self-test of that derivation: which instances are wrapped, the wrapper text
# against the SDF's own typ values, what the derived netlist and SDF keep and
# drop (byte-identical outside the moves), the side file's reconciliation
# through sdf_account.py, the --check contract, the condition evaluator, and a
# refusal for every entry shape it must not carry. stdlib-only.
run_check "verification/test_sdf_cond_wrapper.py" \
    python3 -I verification/test_sdf_cond_wrapper.py

# Every committed JSON project record is a valid JSON document stream
# (spec/decisions/0011-json-document-stream.md): one or more JSON documents
# separated only by whitespace -- a single-document record is the n == 1
# case. The single copy of that rule is verification/check-records-json.sh
# --validate (git + python3 only, never the signoff toolchain), so this check
# calls it instead of carrying a second copy of the convention. It still
# needs git and a working checkout of this repo (the record set comes from
# `git ls-files` inside the gate); outside a checkout it fails closed rather
# than passing vacuously. Covers the whole tracked record set -- evidence/,
# attest/, sta/, verification/, sim/, design/ and manifests/ alike -- so a
# malformed record outside manifests/ fails here too rather than only in CI.
run_check "committed JSON records parse (whole tracked record set)" \
    bash verification/check-records-json.sh --validate

# Self-test of the stream walker inside that gate: byte-exact per-document
# slices of multi-document records for LF and CRLF streams carrying
# multibyte UTF-8 (the #308 regression class), fail-closed rejection of
# every invalid stream shape, and the fail-closed splitter leg of --changed.
# Hermetic like the gate it tests (bash + git + python3, a stubbed klt, no
# network), so it stays inside this file's stdlib-only scope.
run_check "JSON stream walker byte-exact split selftest" \
    bash verification/test-stream-walker.sh

# Structural guard on this script itself, not a comment asking nicely: if the
# check list is ever emptied or every invocation is edited away, exit non-zero
# instead of inheriting FAILED=0 and reporting the vacuous pass that issue #153
# removed.
if [ "$RAN" -eq 0 ]; then
    echo "check.sh: no checks ran -- refusing to report a pass" >&2
    exit 1
fi

echo
if [ "$FAILED" -ne 0 ]; then
    printf 'check.sh: %d of %d checks FAILED\n' "$FAILED" "$RAN" >&2
    exit 1
fi

printf 'check.sh: %d checks passed (stdlib-only scope -- not T1 signoff)\n' "$RAN"
