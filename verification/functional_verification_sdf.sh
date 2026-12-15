#!/usr/bin/env bash
# Post-route, SDF-annotated cocotb loopback (T1 item 7, digital): the same
# test_slice bench as run.sh, but against layout/slice_routed.v (the routed gate
# netlist) with layout/slice_routed.sdf applied through `klt functional-verification`
# options.sdf. 16 lanes only: the netlist is the synthesized N=16 slice.
#   functional_verification_sdf.sh [--pdk-archive <lambdapdk tarball>]
# Exit 0 iff every test passes. The report is written either way (a timing-driven
# failure is a legitimate recorded result). The ASAP7 cell Verilog models come
# from the pinned lambdapdk archive (design/lambdapdk.py) and are unpacked into
# the gitignored verification/.sdf-models/; nothing from the archive is committed.
# Test clock: the bench's CLK_PS in test_slice.py (10 ns), not the 0.25 ns STA target.
#
# Icarus 13.0 annotates no SDF COND entry (verification/test_icarus_cond.py), so
# the committed SDF and netlist are not what klt runs: verification/sdf_cond_wrapper.py
# first derives, in scratch, a netlist and SDF in which every instance with a non-zero
# COND entry -- on an arc without an unconditional twin (klayout-tools#9513, r33-q15) or
# beside one -- is a wrapper carrying that instance's own delays as conditional specify
# paths (a bare entry beside COND entries becomes an ifnone path), and simulates each
# wrapper beside the bare cell against the pinned model (functional-verification-sdf.bake.json
# records both). The committed inputs stay the LVS reference and OpenSTA's output; only the
# copy klt annotates is derived.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$HERE/.."
KLT_PIN="$(cat "$ROOT/.github/klt-version")"
ARCHIVE=""; [ "${1:-}" = "--pdk-archive" ] && ARCHIVE="${2:?--pdk-archive needs a path}"

. "$HERE/tool-pins.sh"
check_iverilog

SCRATCH="$(mktemp -d)"; trap 'rm -rf "$SCRATCH"' EXIT
python3 -I - "$ROOT" "$HERE/.sdf-models" "$ARCHIVE" "$SCRATCH" <<'PY'
import importlib.util, pathlib, sys, tarfile
root, dest, given, scratch = sys.argv[1:5]
root, dest, scratch = map(pathlib.Path, (root, dest, scratch))
# given stays the raw string: pathlib.Path("") is Path("."), which fetch would take as a real path.
spec = importlib.util.spec_from_file_location("lambdapdk", root / "design" / "lambdapdk.py")
L = importlib.util.module_from_spec(spec); spec.loader.exec_module(L)
archive = L.fetch(scratch, given or None)
dest.mkdir(exist_ok=True)
prefix = L.ROOT + "libs/asap7sc7p5t_rvt/verilog/"
with tarfile.open(archive) as tar:
    for m in tar:
        if m.name.startswith(prefix) and m.name.endswith(".v"):
            (dest / pathlib.Path(m.name).name).write_bytes(tar.extractfile(m).read())
PY

BAKE="$SCRATCH/bake"
python3 -I "$HERE/sdf_cond_wrapper.py" "$ROOT/layout/slice_routed.sdf" "$ROOT/layout/slice_routed.v" \
  --out "$BAKE" --measure --models "$HERE/.sdf-models"
cp "$BAKE/bake.json" "$HERE/functional-verification-sdf.bake.json"
# klt annotates the derived copies; --base-dir keeps the request's other relative
# paths (the models, test_slice.py) resolving against verification/.
python3 -I - "$HERE/functional-verification-sdf.json" "$BAKE" > "$SCRATCH/request.json" <<'PY'
import json, pathlib, sys
request, bake = sys.argv[1:3]
cfg = json.loads(pathlib.Path(request).read_text())
cfg["sources"][0] = str(pathlib.Path(bake) / "slice_routed.v")
cfg["options"]["sdf"]["file"] = str(pathlib.Path(bake) / "slice_routed.sdf")
sys.stdout.write(json.dumps(cfg, indent=2) + "\n")
PY

export SEED="${SEED:-$(pin seed)}" LANES=16 NEG_CONTROL=0 SUMMARY_PATH="$SCRATCH/summary.json"
out="$HERE/functional-verification-sdf.report.json"
set +e
uvx --quiet --from "klayout-tools[functional-verification]==$KLT_PIN" klt functional-verification \
  "$SCRATCH/request.json" --base-dir "$HERE" -o "$SCRATCH/run" --format json >"$out" 2>"$SCRATCH/err"
krc=$?
set -e
# klt writes a refusal (no verdict) to stderr; keep it as the record, scratch paths redacted.
[ -s "$out" ] || sed "s|$SCRATCH|<scratch>|g; s|$(cd "$ROOT" && pwd)/||g" "$SCRATCH/err" >"$out"
sed -i "s|$SCRATCH|<scratch>|g; s|$(cd "$ROOT" && pwd)/||g" "$out"
echo "klt exit=$krc report=$out"
if [ -n "${KEEP_RUN:-}" ]; then
  cp -r "$SCRATCH/run" "$KEEP_RUN"
  mkdir -p "$KEEP_RUN" && cp -r "$BAKE" "$KEEP_RUN/bake"
fi
exit $krc
