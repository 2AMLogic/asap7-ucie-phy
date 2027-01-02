#!/usr/bin/env python3
"""Regenerate layout/slice_routed.gds with `klt place-and-route` (stdlib only; run as `python3 -I`).

Needs `openroad` and `klt` on PATH (override with $KLT) and the pinned lambdapdk
archive (spec/asap7-bringup.md): pass --pdk-archive, or it is downloaded to a
scratch directory. Nothing from the archive is written into the repo.

klt's PDK resolver cannot read lambdapdk's ASAP7 collateral directly: the
Liberty ships gzipped and split into five cell-group files whose headers differ
(see design/lambdapdk.py), and the LEF and GDS use lambdapdk's own naming.
This script unpacks the RVT TT collateral into a scratch directory and points a
klt-pdk.json descriptor (liberty, views) at it. The per-library CTS, routing,
tapcell, filler and power-pin inputs klt has no built-in ASAP7 table for come
from the `library` block of slice.pnr.json.

    regen.py            overwrite the committed routed GDS, report, post-route netlist and SDF
                        (plus the routed DEF and post-route SPEF the report's timing pair needs)
    regen.py --check    exit 0 if the routed GDS, DEF and SPEF and the post-route
                        netlist and SDF reproduce (stored GDS by SHA-256), 3 on drift;
                        the one exception is the SDF's wall-clock DATE line (measured,
                        issue #235): compared with that line normalized, the rest exact
    regen.py --check-input
                        pure-Python (no klt, OpenROAD or PDK): exit 0 if the tied
                        netlist still hashes to the report's provenance.input.content_hash,
                        3 if the netlist drifted since the stream was routed, 2 on bad input
"""
import argparse
import gzip
import hashlib
import json
import os
import pathlib
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import importlib.util

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent.parent
sys.path.insert(0, str(REPO / "layout"))
import layout_store


def _load_lambdapdk():
    path = REPO / "design" / "lambdapdk.py"
    spec = importlib.util.spec_from_file_location("lambdapdk", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


L = _load_lambdapdk()

REQUEST = HERE / "slice.pnr.json"
GDS = REPO / "layout" / "slice_routed.gds"
REPORT = HERE / "slice.pnr.report.json"
ROUTED_NETLIST = REPO / "layout" / "slice_routed.v"
ROUTED_SDF = REPO / "layout" / "slice_routed.sdf"
#: The routed DEF and the post-route SPEF the request's post_route_spef pass
#: writes: the geometry/parasitics pair sta/slice.sta.routed.json times, so
#: the post-route STA record's inputs are committed, hashed files rather than
#: a discarded scratch directory (issue #228).
ROUTED_DEF = REPO / "layout" / "slice_routed.def"
ROUTED_SPEF = REPO / "layout" / "slice_routed.spef"

ASAP7 = L.ROOT
RVT = ASAP7 + "libs/asap7sc7p5t_rvt/"
#: The synthesis request whose constraints.dont_use list the scratch Liberty
#: below mirrors, so neither ABC/Yosys nor OpenROAD's resizer may instantiate
#: an excluded master (issue #287; the #228 precedent excluded the ten
#: SDT.ACTIVE.AUX.2 deviators, this extends it to the 17 klt 0.9.2
#: KNOWN_UNSUPPORTED_ASAP7_CELLS masters whose drawn topology differs from the
#: library CDL).
SYNTH_REQUEST = REPO / "design" / "synth" / "slice.synth.json"
FILES = {  # archive member -> scratch path under the PDK root
    ASAP7 + "base/apr/asap7_tech.lef": "lef/asap7_tech.lef",
    RVT + "lef/asap7sc7p5t_28_R.lef": "lef/asap7sc7p5t_28_R.lef",
    RVT + "gds/asap7sc7p5t_28_R.gds.gz": "gds/asap7sc7p5t_28_R.gds",
    # LEF layer -> stream layer/datatype. Without it klt's DEF->GDS merge numbers the
    # routing layers sequentially (Via1 on 8/0, Via2 on 10/0, ...), which are the ASAP7
    # Gate, Gcut and Active-adjacent stream layers (verification/drc/README.md).
    # Staged through pin_geometry_on_drawing() (spec/asap7-bringup.md, issue #149).
    ASAP7 + "base/apr/asap7.layermap": "klayout/tech/asap7.map",
}


def tie_constants(text):
    """Drive every bare 1'h1 / 1'h0 connection from a tie cell (scratch copy only).

    klt synthesize has no ASAP7 tie-cell entry, so the committed netlist ties
    async-set pins to literals; OpenROAD types such a net POWER and TritonRoute
    refuses to route it (DRT-0305). One TIEHI/TIELO per module that uses them."""
    out = []
    for mod in re.split(r"(?<=endmodule\n)", text):
        hi, lo = "1'h1" in mod, "1'h0" in mod
        if hi or lo:
            head = re.search(r"\);\n", mod).end()
            add = ""
            if hi:
                add += "  wire tie_hi_n;\n  TIEHIx1_ASAP7_75t_R tie_hi (.H(tie_hi_n));\n"
            if lo:
                add += "  wire tie_lo_n;\n  TIELOx1_ASAP7_75t_R tie_lo (.L(tie_lo_n));\n"
            mod = mod[:head] + add + mod[head:]
            mod = mod.replace("1'h1", "tie_hi_n").replace("1'h0", "tie_lo_n")
        out.append(mod)
    return "".join(out)


def _parse_feedthrough_module(mod_text):
    m = re.match(
        r"^\s*module\s+([A-Za-z_]\w*)\s*\(([^)]*)\)\s*;\s*\n(.*)\n\s*endmodule\s*$",
        mod_text.strip(),
        re.S,
    )
    if not m:
        return None
    name = m.group(1)
    ports = [p.strip() for p in m.group(2).split(",") if p.strip()]
    port_set = set(ports)
    assigns = []
    for raw_line in m.group(3).splitlines():
        line = raw_line.split("//", 1)[0].strip()
        if not line:
            continue
        dm = re.match(r"^(?:input|output|inout|wire)\s+(?:\[\s*\d+\s*:\s*\d+\s*\]\s+)?([A-Za-z_]\w*)\s*;$", line)
        if dm:
            if dm.group(1) not in port_set:
                return None
            continue
        am = re.match(r"^assign\s+(.+?)\s*=\s*(.+?)\s*;$", line)
        if am:
            assigns.append((am.group(1), am.group(2)))
            continue
        return None
    if not assigns:
        return None
    return name, ports, assigns


def _subst_feedthrough_expr(expr, port_map, mod_name):
    def repl_bit(m):
        p, idx = m.group(1), int(m.group(2))
        if p not in port_map:
            return m.group(0)
        act = port_map[p]
        bm = re.match(r"^(\S+?)\[(\d+):(\d+)\]$", act)
        if bm:
            base, hi, lo = bm.group(1), int(bm.group(2)), int(bm.group(3))
            width = abs(hi - lo) + 1
            if idx < 0 or idx >= width:
                raise ValueError(f"{mod_name}: bit-select {p}[{idx}] out of range for actual {act}")
            return f"{base}[{lo + idx}]" if hi >= lo else f"{base}[{lo - idx}]"
        return f"{act}[{idx}]"

    out = re.sub(r"\b([A-Za-z_]\w*)\[(\d+)\]", repl_bit, expr)
    return re.sub(r"\b([A-Za-z_]\w*)\b(?!\[)", lambda m: port_map.get(m.group(1), m.group(1)), out)


def inline_feedthroughs(text):
    """Expand instantiated pure-assign feedthrough submodules into top-level assigns (scratch copy only).

    OpenROAD write_verilog drops top-level port-to-net aliases when they enter through a
    pure-assign feedthrough submodule such as lane_rx_des (2AMLogic/klayout-tools#9892,
    issue #20), leaving the routed Verilog disconnected from its DEF pins. Equivalent
    top-level assigns collapse cleanly in OpenROAD with zero logic or cell change."""
    chunks = re.split(r"(?<=endmodule\n)", text)
    ft = {}
    for ch in chunks:
        parsed = _parse_feedthrough_module(ch)
        if parsed is not None:
            ft[parsed[0]] = parsed
    if not ft:
        return text
    used = set()
    rewritten = []
    for ch in chunks:
        parsed = _parse_feedthrough_module(ch)
        if parsed is not None and parsed[0] in ft:
            rewritten.append((parsed[0], ch))
            continue
        new_ch = ch
        for name, (_n, ports, assigns) in ft.items():
            inst_re = re.compile(
                rf"^[ \t]*{re.escape(name)}\s+(?:\\\S+\s+|[A-Za-z_]\w*\s*)\(\s*(.*?)\s*\)\s*;\n",
                re.M | re.S,
            )

            def repl_inst(im, _name=name, _ports=ports, _assigns=assigns):
                conns = dict(re.findall(r"\.([A-Za-z_]\w*)\s*\(\s*([^)]+?)\s*\)", im.group(1)))
                if set(conns) != set(_ports):
                    raise ValueError(
                        f"port mismatch instantiating {_name}: got {sorted(conns)}, expected {sorted(_ports)}"
                    )
                used.add(_name)
                return "".join(
                    f"  assign {_subst_feedthrough_expr(lhs, conns, _name)} = "
                    f"{_subst_feedthrough_expr(rhs, conns, _name)};\n"
                    for lhs, rhs in _assigns
                )

            new_ch = inst_re.sub(repl_inst, new_ch)
        rewritten.append((None, new_ch))
    if not used:
        return text
    return "".join(ch for ft_name, ch in rewritten if ft_name not in used)


def _tie_and_inline(text):
    """(tied, prepared) of a synthesized netlist: tie_constants(text), and that with its
    feedthroughs inlined. Text only, so --check-input needs neither Yosys nor the PDK."""
    tied = tie_constants(text)
    return tied, inline_feedthroughs(tied)


def prepare_netlist(text):
    """Prepare the synthesized netlist for OpenROAD P&R (scratch copy only)."""
    return _tie_and_inline(text)[1]


def prove_feedthrough_equivalence(scratch, liberty, top, tied, prepared):
    """Refuse to route a prepared netlist Yosys cannot prove equivalent to the tied one.

    The routed Verilog is the LVS reference, so a mis-wired expansion would compare clean
    against its own mistake. Both netlists are flattened to the same library blackboxes
    and proven with equiv_make / equiv_simple; anything but a completed proof exits.

    `liberty` is the staged Liberty file, as stage_pdk() returns it. Yosys runs in `scratch`
    and splits each script line at whitespace, so the script names the file relative to
    `scratch`: no directory above the two -- a $TMPDIR or an --out with a space in it --
    reaches the script (issue #491)."""
    if prepared == tied:
        return None
    liberty = os.path.relpath(os.path.realpath(liberty), os.path.realpath(scratch))
    if re.search(r"\s", liberty):
        sys.exit(f"Liberty path {liberty!r} relative to the proof directory contains whitespace, "
                 "which a Yosys script line cannot carry; refusing to route an unproven netlist")
    (scratch / "equiv_gold.v").write_text(tied)
    (scratch / "equiv_gate.v").write_text(prepared)
    (scratch / "equiv.ys").write_text("\n".join([
        f"read_liberty -lib {liberty}", "read_verilog equiv_gold.v",
        f"hierarchy -check -top {top}", "flatten", f"rename {top} gold", "design -stash gold",
        f"read_liberty -lib {liberty}", "read_verilog equiv_gate.v",
        f"hierarchy -check -top {top}", "flatten", f"rename {top} gate",
        "design -copy-from gold -as gold gold", "equiv_make gold gate equiv",
        "equiv_simple -undef equiv", "equiv_status -assert equiv", ""]))
    try:
        cp = subprocess.run([os.environ.get("YOSYS", "yosys"), "-s", "equiv.ys"],
                            capture_output=True, text=True, cwd=scratch, timeout=600)
    except subprocess.TimeoutExpired:
        sys.exit("feedthrough equivalence proof timed out; refusing to route an unproven netlist")
    if cp.returncode != 0 or "Equivalence successfully proven" not in cp.stdout:
        sys.exit(f"feedthrough equivalence proof FAILED (yosys exit {cp.returncode}); "
                 f"refusing to route an unproven netlist:\n{cp.stdout[-2000:]}{cp.stderr[-2000:]}")
    return "proven"


def prepare_proven_netlist(proof_dir, liberty, top, text):
    """prepare_netlist(text) under its proof: returns (prepared text, proof result).

    The one place the routing flows tie constants, inline feedthroughs and run the Yosys
    proof: main() below, verification/drc/pnr_at_pin.py, and sta/two_clock.py, which
    sta/wreg_experiment.py routes through. The proof runs in the existing directory
    `proof_dir` against the staged Liberty file `liberty`; its result is "proven", or None
    when inlining changed nothing, and a proof that does not complete exits. Writing the
    prepared text, building the request and any rewrite the proof cannot cover stay with
    the caller."""
    tied, prepared = _tie_and_inline(text)
    return prepared, prove_feedthrough_equivalence(proof_dir, liberty, top, tied, prepared)


def patch_diode(lef):
    """Give the stand-in antenna-diode cell a nonzero ANTENNADIFFAREA (scratch copy only).

    The ASAP7 LEF carries no antenna data and no ANTENNACELL, yet klt requires
    library.antenna_diode and OpenROAD refuses a zero-area diode (GRT-0244).
    TIEHIx1 stands in; the area is a placeholder, not a PDK value. With no
    antenna rules in the LEF no net can violate, so no diode is ever inserted
    (the placed-cell counts in the report confirm it)."""
    old = "  PIN H\n    DIRECTION OUTPUT ;\n    USE SIGNAL ;\n"
    i = lef.index("MACRO TIEHIx1_ASAP7_75t_R")
    j = lef.index(old, i)
    return lef[:j] + old + "    ANTENNADIFFAREA 0.1 LAYER M1 ;\n" + lef[j + len(old):]


def pin_geometry_on_drawing(layermap):
    """Also draw each top-level DEF `PINS` rectangle on its own routing layer's
    drawing purpose (scratch copy only).

    The pinned lambdapdk map sends both the `PINS`-section rectangle and its name
    label to the metal's *pin* purpose (`M4 PIN 40 251`, `NAME M4/PIN 40 251`),
    and klt's ASAP7 extraction deck reads `(metal, 251)` as a label layer only --
    its conductors are `(metal, 0)` alone, and a label names a net only where it
    coincides with one. The label is drawn at the pin rectangle's centre while the
    router's own metal reaches just one end of it, so no top-level port label sat
    on a conductor and `klt lvs` extracted 2 pins against 266 in the reference
    (issue #149, measured in spec/asap7-bringup.md).

    Adding the drawing-purpose entry makes the rectangle real routing metal under
    its own label, which is what a top-level pin physically is. The pin-purpose
    entry is left in place, so this only ever adds geometry. Derived from the file
    rather than hardcoded: every LEF layer that declares both a `NET` and a `PIN`
    purpose (M1-M9; the via layers declare no `NET`) gains a `PIN` entry pointing
    at its own `NET` layer/datatype."""
    net = {}
    for line in layermap.splitlines():
        parts = line.split("#", 1)[0].split()
        if len(parts) >= 4 and parts[1] == "NET":
            net.setdefault(parts[0], (parts[-2], parts[-1]))
    added = []
    for line in layermap.splitlines():
        parts = line.split("#", 1)[0].split()
        if len(parts) >= 4 and parts[1] == "PIN" and parts[0] in net:
            layer, datatype = net[parts[0]]
            added.append(f"{parts[0]}\tPIN\t\t{layer}\t\t{datatype}")
    if not added:
        sys.exit("pinned layermap declares no NET+PIN layer pair; refusing to stage it")
    return (layermap.rstrip("\n") + "\n"
            + "# Appended by layout/pnr/regen.py (issue #149): the DEF PINS rectangle\n"
            + "# also on the metal's drawing purpose, so its own label names a conductor.\n"
            + "\n".join(added) + "\n")


def dont_use_masters(request=None):
    """The constraints.dont_use master list of design/synth/slice.synth.json.

    klt place-and-route (0.9.2) has no request-level dont_use constraint, so the
    resizer's only guard is the Liberty attribute; the list is read from the
    synthesis request so the two flows can never drift apart."""
    request = SYNTH_REQUEST if request is None else pathlib.Path(request)
    try:
        masters = json.loads(request.read_text())["constraints"]["dont_use"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        sys.exit(f"cannot read constraints.dont_use from {request}: {e!r}")
    if not masters:
        sys.exit(f"{request} declares an empty constraints.dont_use")
    return masters


def mark_dont_use(liberty, masters):
    """Stage `dont_use : true;` on every named master (scratch copy only).

    One attribute line directly after each cell group's opening brace, so the
    malformed `area : <x>` lines some INVBUF cells ship (design/synth/regen.py
    patches them for klt's own reader; OpenROAD tolerates them) are never
    touched. A named master absent from the Liberty is an error, not a
    silently unprotected cell."""
    want = set(masters)
    lines = liberty.splitlines(keepends=True)
    out = []
    seen = set()
    for i, line in enumerate(lines):
        out.append(line)
        m = re.match(r"^\s*cell\s*\(\s*([^\s)]+)\s*\)\s*\{\s*$", line)
        if not (m and m.group(1) in want):
            continue
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        if re.match(r"^\s*dont_use\s*:\s*true\s*;\s*$", nxt):
            seen.add(m.group(1))  # already staged; idempotent
            continue
        out.append(" " * 12 + "dont_use : true;\n")
        seen.add(m.group(1))
    missing = sorted(want - seen)
    if missing:
        sys.exit(f"scratch Liberty is missing dont_use masters {missing}")
    return "".join(out)


def unpack(archive, root):
    with tarfile.open(archive) as tar:
        for m in tar:
            if m.name in FILES:
                data = tar.extractfile(m).read()
                if m.name.endswith(".gz"):
                    data = gzip.decompress(data)
                dest = root / FILES[m.name]
                if m.name.endswith("_R.lef"):
                    data = patch_diode(data.decode()).encode()
                if m.name.endswith(".layermap"):
                    data = pin_geometry_on_drawing(data.decode()).encode()
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(data)
    missing = [p for p in FILES.values() if not (root / p).is_file()]
    if missing:
        sys.exit(f"pinned archive is missing {missing}")


def stage_pdk(archive, root):
    """Stage the P&R PDK files of the pinned archive under `root`; returns the Liberty path.

    Shared with verification/drc/pnr_at_pin.py and sta/two_clock.py, so the scratch routes
    start from the committed route's base inputs."""
    liberty = root / "lib" / "asap7sc7p5t_rvt_TT.lib"
    liberty.parent.mkdir(parents=True)
    liberty.write_text(mark_dont_use(L.merged_liberty(archive), dont_use_masters()))
    unpack(archive, root)
    return liberty


def write_descriptor(root):
    """Write the klt-pdk.json that points klt at the files stage_pdk() staged under `root`."""
    (root / "klt-pdk.json").write_text(json.dumps({
        "schema_version": 1, "variant": "asap7",
        "assets": {"klayout": "klayout"},
        "liberty": {"asap7sc7p5t_rvt": {"tt": "lib/asap7sc7p5t_rvt_TT.lib"}},
        "views": {"asap7sc7p5t_rvt": {
            "cell_lef": "lef/asap7sc7p5t_28_R.lef",
            "tech_lef": {"nom": "lef/asap7_tech.lef"},
            "gds": "gds/asap7sc7p5t_28_R.gds"}}}))


def sdf_without_date(data):
    """Mask the SDF's wall-clock DATE stamp, the one line shown to vary across runs.

    OpenROAD's STA writes `(DATE "...")` from the wall clock, so two regen runs of
    this stream produced SDFs differing only there (measured, issue #235); masking
    exactly that line for the --check comparison keeps every other byte of the file
    gated — any changed delay, header field or structure still drifts."""
    return re.sub(rb'\(DATE "[^"]*"\)', b'(DATE "<regenerated>")', data)


def check_input(request=None, report=None, out=sys.stderr):
    """Compare the prepared netlist's hash with the one the committed stream was routed from.

    Returns 0 on a match, 3 on drift, 2 on missing or unparseable input."""
    request = REQUEST if request is None else pathlib.Path(request)
    report = REPORT if report is None else pathlib.Path(report)
    try:
        req = json.loads(request.read_text())
        text = (request.parent / req["netlist"]).read_text()
        recorded = json.loads(report.read_text())["provenance"]["input"]["content_hash"]
        prepared = prepare_netlist(text)
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"check-input: cannot read or prepare inputs: {e}", file=out)
        return 2
    current = "sha256:" + hashlib.sha256(prepared.encode("utf-8")).hexdigest()
    if current == recorded:
        return 0
    print(f"drifted: netlist hashes to {current}\n"
          f"         report records      {recorded}\n"
          "remedy: python3 -I layout/pnr/regen.py", file=out)
    return 3


def check_outputs(fresh, fresh_def, fresh_spef, fresh_netlist, fresh_sdf):
    if not layout_store.matches(GDS, fresh):
        print(f"drifted: {GDS} (GDS)", file=sys.stderr)
        return 3
    for label, committed, fresh_bytes, normalize in (
            ("DEF", ROUTED_DEF, fresh_def, None),
            ("SPEF", ROUTED_SPEF, fresh_spef, None),
            ("netlist", ROUTED_NETLIST, fresh_netlist, None),
            ("SDF", ROUTED_SDF, fresh_sdf, sdf_without_date)):
        fresh_cmp = fresh_bytes if normalize is None else normalize(fresh_bytes)
        have_cmp = None
        if committed.is_file():
            have = committed.read_bytes()
            have_cmp = have if normalize is None else normalize(have)
        if have_cmp != fresh_cmp:
            print(f"drifted: {committed} ({label})", file=sys.stderr)
            return 3
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdk-archive")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--check-input", action="store_true")
    args = ap.parse_args()
    if args.check_input:
        return check_input()
    with tempfile.TemporaryDirectory(prefix="slice-pnr-") as tmp:
        scratch = pathlib.Path(tmp)
        archive = L.fetch(scratch, args.pdk_archive)
        root = scratch / "pdk"
        liberty = stage_pdk(archive, root)
        write_descriptor(root)
        # klt writes .klt/place-and-route/ next to the request: run from a copy.
        run = scratch / "run"
        run.mkdir()
        req = json.loads(REQUEST.read_text())
        prepared_netlist, _ = prepare_proven_netlist(
            run, liberty, req["hdl_toplevel"], (HERE / req["netlist"]).read_text())
        netlist = run / "slice_tied.v"
        netlist.write_text(prepared_netlist)
        req["netlist"] = str(netlist)
        (run / "request.json").write_text(json.dumps(req))
        cp = subprocess.run(
            shlex.split(os.environ.get("KLT", "klt")) + ["place-and-route", str(run / "request.json"),
             "--pdk-root", str(root), "--format", "json"],
            capture_output=True, text=True, cwd=REPO)
        if cp.returncode != 0:
            sys.exit(f"klt place-and-route exited {cp.returncode}:\n{cp.stdout}{cp.stderr}")
        report = json.loads(cp.stdout)
        fresh = pathlib.Path(report["gds_path"]).read_bytes()
        # Post-route netlist, SDF, routed DEF and SPEF (request.post_route_spef /
        # post_route_sdf); the STA pair is <top>_route.spef beside the routed
        # netlist, the DEF the report's def_path names.
        vpath = pathlib.Path(report["verilog_path"])
        sdf_path = vpath.parent / "slice_route.sdf"  # klt writes it beside the routed netlist
        if not sdf_path.is_file():
            sys.exit(f"no post-route SDF beside {vpath}: {sorted(p.name for p in vpath.parent.iterdir())}")
        fresh_netlist = vpath.read_bytes()
        fresh_sdf = sdf_path.read_bytes()
        spef_src = report.get("spef_path") or vpath.parent / "slice_route.spef"
        if not pathlib.Path(spef_src).is_file():
            sys.exit(f"no post-route SPEF at {spef_src}: {sorted(p.name for p in vpath.parent.iterdir())}")
        fresh_spef = pathlib.Path(spef_src).read_bytes()
        def_src = report.get("def_path")
        if not def_src or not pathlib.Path(def_src).is_file():
            sys.exit(f"report names no routed DEF (def_path={def_src!r})")
        fresh_def = pathlib.Path(def_src).read_bytes()
        # Scratch paths are not evidence: keep the verdict fields, redact the rest.
        text = json.dumps(report, indent=2, sort_keys=True).replace(str(scratch), "<scratch>")
        text = text.replace(str(REPO), "<repo>") + "\n"
    if args.check:
        return check_outputs(fresh, fresh_def, fresh_spef, fresh_netlist, fresh_sdf)
    GDS.write_bytes(fresh)
    ROUTED_NETLIST.write_bytes(fresh_netlist)
    ROUTED_SDF.write_bytes(fresh_sdf)
    ROUTED_DEF.write_bytes(fresh_def)
    ROUTED_SPEF.write_bytes(fresh_spef)
    REPORT.write_text(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
