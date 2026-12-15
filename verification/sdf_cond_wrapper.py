#!/usr/bin/env python3
"""Move SDF conditional-path delays the simulator cannot annotate into per-instance timing
wrappers (stdlib only; run as `python3 -I`).

Icarus 13.0 discards every `(COND <expr> (IOPATH ...))` it parses: vpi/sdf_parse.y frees the
entry unannotated (its own words under `vvp <file> -sdf-warn`: `COND not supported.`) and an
operator condition is `Invalid/malformed COND`. A bare IOPATH is bound by port names alone
(vpi/sys_sdf.c, sdf_iopath_delays) to every module path on that (from, to), so it can carry one
value, not a state-dependent pair. klt therefore drops operator-conditioned COND entries before
annotation (`iopath_cond_expression`, klayout-tools#5296), and r33-q15 (klayout-tools#9513)
refuses a run whose dropped COND arc has no bare twin rather than fold it. Icarus does simulate
conditional `specify` paths natively, so an arc whose SDF entries are all COND-wrapped keeps its
state-dependent delays only if they reach the simulator as `if` paths.

    sdf_cond_wrapper.py [SDF NETLIST] --out DIR
        For every instance with a non-zero operator-COND entry on an arc that has no bare IOPATH
        twin (the r33-q15 refusal set) or a non-zero COND entry beside a bare one, write a wrapper
        module -- same ports, one inner instance of the cell, a specify block carrying that
        instance's own typ delays -- and derive DIR/<NETLIST name> (each such instance retyped to
        its wrapper, the wrappers appended), DIR/<SDF name> (those instances' IOPATH entries
        removed), DIR/baked.sdf (the removed cells' entries verbatim, for `sdf_account.py
        --baked`) and DIR/bake.json (the record, the source hashes bound in). Every IOPATH entry
        of a wrapped instance is moved, including its bare-signal COND siblings, which Icarus
        discards just the same. A bare entry beside COND entries is the SDF's default for the
        input states in which no condition holds, so it becomes an `ifnone` path; Icarus applies
        only the unconditional delay to a path that has both. The instance's whole two-valued
        input space is enumerated to prove that exactly one entry is selected per arc and state
        and that every entry is selected somewhere. Any entry this script cannot carry exactly
        refuses the whole derivation (exit 2), including a second CELL record for an instance to
        be wrapped.
    sdf_cond_wrapper.py SDF NETLIST --out DIR --measure --models DIR
        Also simulate every wrapper under the pinned Icarus with the pinned cell model found in
        --models, driving every input state and flipping each input, with the bare cell beside
        the wrapper as the function's own word on whether a flip reaches the output. Each output
        transition must match the bare cell's, and its delay the typ value of the entry the SDF
        selects in that state -- the one whose condition holds, or else the bare one (Icarus
        rounds a path delay to the wrapper's 1 ps precision, so the tolerance is 1 ps). Every
        moved entry must be observed on every edge some input state propagates; an edge none
        propagates is recorded as unobservable, never as observed. The result is recorded in
        bake.json under simulator_check; exit 4 on a mismatch.
    sdf_cond_wrapper.py --check
        exit 0 if the committed verification/functional-verification-sdf.bake.json reproduces
        from the committed SDF and netlist, 3 on drift, 2 on bad input. The record's
        simulator_check is written by the harness run and is not compared.
"""
import argparse
import hashlib
import itertools
import json
import operator
import pathlib
import re
import subprocess
import sys
import tempfile
from collections import Counter

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
SDF = REPO / "layout" / "slice_routed.sdf"
NETLIST = REPO / "layout" / "slice_routed.v"
RECORD = HERE / "functional-verification-sdf.bake.json"
PINS = HERE / "tool-versions.txt"

TOKEN = re.compile(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()"]+')
#: The characters that make klt drop a COND entry (klayout-tools, _SDF_COND_EXPRESSION_CHARS_RE).
OPERATOR_COND = re.compile(r"[~!&|^()]")
IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
BIT_SELECT = re.compile(r"\[[^\]]*\]")
VALUE = re.compile(r"^(-?\d+(?:\.\d+)?)(?::(-?\d+(?:\.\d+)?):(-?\d+(?:\.\d+)?))?$")
WRAPPER_PREFIX = "sdfwrap_"
COND_TOKEN = re.compile(r"\s*(1'[bB][01]|[A-Za-z_][A-Za-z0-9_]*|===|!==|==|!=|&&|\|\||[~!&|^()])")
# Verilog binary precedence, lowest to highest. For one-bit 0/1 operands,
# logical and bitwise AND/OR have the same truth tables but different precedence.
COND_BINARY = {
    "||": (1, operator.or_),
    "&&": (2, operator.and_),
    "|": (3, operator.or_),
    "^": (4, operator.xor),
    "&": (5, operator.and_),
    "==": (6, operator.eq),
    "!=": (6, operator.ne),
    "===": (6, operator.eq),
    "!==": (6, operator.ne),
}
SETTLE_NS = 1000
TOLERANCE_PS = 1


class Refusal(Exception):
    """The derivation cannot carry an entry exactly, so nothing is written."""


class Node(list):
    """One SDF group or atom, carrying its span in the source text."""

    __slots__ = ("start", "end")

    def __init__(self, start=0, end=0):
        super().__init__()
        self.start = start
        self.end = end


def parse(text):
    root = Node()
    stack = [root]
    for m in TOKEN.finditer(text):
        tok = m.group(0)
        if tok == "(":
            n = Node(m.start())
            stack.append(n)
        elif tok == ")":
            if len(stack) == 1:
                raise ValueError("unbalanced ')' in SDF text")
            n = stack.pop()
            n.end = m.end()
            stack[-1].append(n)
        else:
            leaf = Node(m.start(), m.end())
            leaf.append(tok)
            stack[-1].append(leaf)
    if len(stack) != 1:
        raise ValueError(f"unbalanced '(' in SDF text: {len(stack) - 1} unclosed group(s)")
    return root


def atom(node):
    """The one token of an atom, or of a group holding exactly one atom, else None."""
    if node is None or len(node) != 1:
        return None
    if isinstance(node[0], str):
        return node[0]
    if isinstance(node[0], Node) and len(node[0]) == 1 and isinstance(node[0][0], str):
        return node[0][0]
    return None


def head(node):
    return atom(node[0]) if node and isinstance(node[0], Node) else None


def unquote(tok):
    if isinstance(tok, str) and len(tok) >= 2 and tok[0] == '"' and tok[-1] == '"':
        tok = tok[1:-1]
    return re.sub(r"\\(.)", r"\1", tok) if isinstance(tok, str) else tok


def children(node, name):
    return [c for c in node if isinstance(c, Node) and head(c) == name]


def numbers(node):
    out = []
    for child in node:
        if isinstance(child, Node):
            out.extend(numbers(child))
        else:
            for part in child.split(":"):
                try:
                    out.append(float(part))
                except ValueError:
                    pass
    return out


def cond_tokens(cond):
    """Tokenize an SDF condition, refusing any character this script cannot read."""
    out, pos = [], 0
    while pos < len(cond):
        if cond[pos:].strip() == "":
            break
        m = COND_TOKEN.match(cond, pos)
        if not m:
            raise Refusal(f"condition {cond!r} has an unreadable token at {cond[pos:].strip()!r}")
        out.append(m.group(1))
        pos = m.end()
    if not out:
        raise Refusal("empty condition")
    return out


def eval_cond(cond, values):
    """Evaluate the emitted Verilog condition over {port: 0/1}."""
    toks = cond_tokens(cond)
    pos = 0

    def peek():
        return toks[pos] if pos < len(toks) else None

    def take():
        nonlocal pos
        tok = toks[pos]
        pos += 1
        return tok

    def atom_value(tok):
        if re.fullmatch(r"1'[bB][01]", tok):
            return int(tok[-1])
        if IDENT.fullmatch(tok) and tok in values:
            return values[tok]
        raise Refusal(f"condition {cond!r} names {tok!r}, which is not a 1-bit arc port")

    def parse_binary(min_precedence=1):
        left = parse_unary()
        while (binary := COND_BINARY.get(peek())) is not None:
            precedence, apply = binary
            if precedence < min_precedence:
                break
            take()
            # Only tighter operators bind on the right. Equal precedence groups to the left.
            right = parse_binary(precedence + 1)
            left = int(apply(left, right))
        return left

    def parse_unary():
        tok = peek()
        if tok in ("~", "!"):
            take()
            return 1 - parse_unary()
        if tok == "(":
            take()
            v = parse_binary()
            if peek() != ")":
                raise Refusal(f"condition {cond!r} has an unbalanced parenthesis")
            take()
            return v
        if tok in (None, ")"):
            raise Refusal(f"condition {cond!r} has an unbalanced parenthesis")
        return atom_value(take())

    v = parse_binary()
    if pos != len(toks):
        raise Refusal(f"condition {cond!r} has trailing tokens {toks[pos:]!r}")
    return v


def verilog_cond(cond):
    """The condition as a Verilog `if` expression; the token set above is Verilog's own."""
    text = " ".join(cond_tokens(cond))
    return re.sub(r"([~!]) ", r"\1", text).replace("( ", "(").replace(" )", ")")


def selected(arc, values):
    """The entries whose delay the SDF selects for one arc in input state `values`: those whose
    condition holds or, if none does, the bare entry(s)."""
    holding = [e for e in arc if e.cond is not None and eval_cond(e.cond, values)]
    return holding or [e for e in arc if e.cond is None]


def selected_entry(arc, values):
    chosen = selected(arc, values)
    e = arc[0]
    context = f"{e.cell.label}: arc {e.src}->{e.dst} in input state {values}"
    if not chosen:
        raise Refusal(f"{context} selects no delay entry")
    if len(chosen) > 1:
        raise Refusal(f"{context}: conditions {chosen[0].cond!r} and {chosen[1].cond!r} hold together")
    return chosen[0]


class Entry:
    """One IOPATH of a CELL's ABSOLUTE section, with its COND wrapper if any."""

    def __init__(self, node, cond, cell):
        self.cond, self.cell = cond, cell
        self.src, self.dst = atom(node[1]), atom(node[2])
        # klt's twin key (_sdf_iopath_arc): the bit-select is dropped from both ends.
        self.arc = (BIT_SELECT.sub("", self.src) if self.src else None, BIT_SELECT.sub("", self.dst) if self.dst else None)
        self.oper = self.cond is not None and OPERATOR_COND.search(self.cond) is not None
        self.operands = node[3:]
        self.nonzero = any(abs(float(p)) > 0.0 for op in self.operands for p in numbers(op))
        self.typ = None
        self.states = 0

    def carry(self):
        """(rise, fall) typ values as the SDF spells them; refuses any operand shape but a
        populated one- or two-value form."""
        vals = []
        for op in self.operands:
            m = VALUE.fullmatch(atom(op) or "")
            if not m:
                raise Refusal(f"{self.cell.label}: IOPATH {self.src} {self.dst} has an operand this script "
                              "cannot carry (empty, or not a value or min:typ:max triple)")
            vals.append(m.group(2) or m.group(1))
        if len(vals) == 1:
            self.typ = (vals[0], vals[0])
        elif len(vals) == 2:
            self.typ = (vals[0], vals[1])
        else:
            raise Refusal(f"{self.cell.label}: IOPATH {self.src} {self.dst} has {len(vals)} delay operands")
        return self.typ


def instance_of(cell):
    """The INSTANCE name of a CELL node as the SDF spells it, backslash escapes included ("" for the
    top level)."""
    insts = children(cell, "INSTANCE")
    tok = atom(insts[0][1]) if insts and len(insts[0]) > 1 else None
    return tok[1:-1] if isinstance(tok, str) and len(tok) >= 2 and tok[0] == '"' and tok[-1] == '"' else (tok or "")


class Cell:
    def __init__(self, node, text):
        self.node = node
        types = children(node, "CELLTYPE")
        self.celltype = unquote(atom(types[0][1])) if types and len(types[0]) > 1 else None
        self.sdf_instance = instance_of(node)
        self.instance = unquote(self.sdf_instance)
        self.label = f"{self.celltype} {self.instance}"
        self.entries = []
        self.stray = False
        for delay in children(node, "DELAY"):
            absolutes = children(delay, "ABSOLUTE")
            self.stray |= len(delay) != 2 or len(absolutes) != 1
            for absolute in absolutes:
                for ent in absolute[1:]:
                    if not isinstance(ent, Node) or head(ent) not in ("IOPATH", "COND"):
                        self.stray = True
                        continue
                    if head(ent) == "IOPATH":
                        self.entries.append(Entry(ent, None, self))
                        continue
                    iopaths = [sub for sub in ent[2:] if isinstance(sub, Node) and head(sub) == "IOPATH"]
                    if len(iopaths) != 1 or ent[-1] is not iopaths[0]:
                        self.stray = True
                    for sub in iopaths:
                        self.entries.append(Entry(sub, unquote(text[ent[1].start:sub.start].strip()), self))
        # Anything else in the cell (an INCREMENT section, a stray group) is not carried, so it refuses.
        self.stray |= any(head(n) not in ("CELLTYPE", "INSTANCE", "DELAY", "TIMINGCHECK") for n in node[1:] if isinstance(n, Node))
        self.bare_arcs = {e.arc for e in self.entries if e.cond is None}
        self.twinless = [e for e in self.entries
                         if e.cond is not None and e.oper and e.nonzero and e.arc not in self.bare_arcs]
        self.mixed = [e for e in self.entries if e.cond is not None and e.nonzero and e.arc in self.bare_arcs]
        self.wrapper = WRAPPER_PREFIX + re.sub(r"[^A-Za-z0-9_]", "_", self.instance)


def sdf_verilog_instance(name):
    plain = name and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_$]*", name)
    return name if plain else "\\" + name + " "


def line_span(text, start, end):
    """A span widened to its whole lines when it already occupies them alone."""
    ls = text.rfind("\n", 0, start) + 1
    nl = text.find("\n", end)
    le = len(text) if nl < 0 else nl + 1
    if not text[ls:start].strip() and not text[end:le].strip():
        return ls, le
    return start, end


def bake(sdf_path, netlist_path):
    """Parse both inputs, select the instances to wrap and validate every entry they carry."""
    text = pathlib.Path(sdf_path).read_text(encoding="utf-8")
    netlist = pathlib.Path(netlist_path).read_text(encoding="utf-8")
    try:
        files = children(parse(text), "DELAYFILE")
    except ValueError as e:
        raise Refusal(f"{sdf_path}: {e}")
    if len(files) != 1:
        raise Refusal(f"{sdf_path}: expected one DELAYFILE, found {len(files)}")
    scale = children(files[0], "TIMESCALE")
    scale_tok = atom(scale[0][1]) if scale else None
    if scale_tok != "1ns":
        raise Refusal(f"{sdf_path}: TIMESCALE {scale_tok!r} is not 1ns; the wrappers' `timescale 1ns/1ps` "
                      "assumes the SDF's delays are nanoseconds")
    cells = [Cell(n, text) for n in children(files[0], "CELL")]
    wrapped = [c for c in cells if c.twinless or c.mixed]
    if not wrapped:
        raise Refusal("no instance carries a non-zero COND arc that Icarus cannot apply; nothing to wrap")
    record_counts = Counter(c.instance for c in cells)
    for c in wrapped:
        if record_counts[c.instance] != 1:
            raise Refusal(f"{c.label}: multiple CELL records address this instance; retyping it requires "
                          "carrying every record")
        if not c.instance:
            raise Refusal("the top-level CELL carries a COND arc to move; there is no instance to wrap")
        if c.stray:
            raise Refusal(f"{c.label}: its CELL carries a shape this script does not carry; it moves exactly the "
                          "IOPATH entries of DELAY/ABSOLUTE and keeps only CELLTYPE and INSTANCE")
        if children(c.node, "TIMINGCHECK"):
            # The instance is retyped to the wrapper, so a check left under the library CELLTYPE/INSTANCE
            # would not annotate (Icarus: "Module u in tb.dut is not a X2; it is a sdfwrap_u").
            raise Refusal(f"{c.label}: its CELL carries a TIMINGCHECK, which would be left addressed to an instance "
                          "the netlist retypes; this script does not carry it")
        c.verilog_name = sdf_verilog_instance(c.instance)
        by_arc = {}
        for e in c.entries:
            if not e.src or not e.dst or not IDENT.fullmatch(e.src) or not IDENT.fullmatch(e.dst):
                raise Refusal(f"{c.label}: IOPATH {e.src} {e.dst} is not a plain port-to-port arc (edge qualifier "
                              "or bit-select), which this script does not carry")
            e.carry()
            if e.cond is not None:
                verilog_cond(e.cond)
            by_arc.setdefault(e.arc, []).append(e)
        for (src, dst), es in by_arc.items():
            bare = [e for e in es if e.cond is None]
            if len(bare) > 1:
                raise Refusal(f"{c.label}: arc {src}->{dst} has {len(bare)} bare IOPATH entries")
            conds = [e.cond for e in es if e.cond is not None]
            if len(set(conds)) != len(conds):
                raise Refusal(f"{c.label}: arc {src}->{dst} repeats a condition")
        c.ins = sorted({e.src for e in c.entries})
        c.outs = sorted({e.dst for e in c.entries})
        ports = set(c.ins) | set(c.outs)
        for e in c.entries:
            for tok in (cond_tokens(e.cond) if e.cond is not None else []):
                if IDENT.fullmatch(tok) and tok not in ports:
                    raise Refusal(f"{c.label}: condition {e.cond!r} names {tok!r}, which is not one of the arc ports "
                                  "the wrapper would declare")
        if set(c.ins) & set(c.outs):
            raise Refusal(f"{c.label}: {sorted(set(c.ins) & set(c.outs))} is both an arc source and a destination")
        for (src, dst), es in by_arc.items():
            for e in es:
                if e.cond is not None and {src, dst} & set(cond_tokens(e.cond)):
                    raise Refusal(f"{c.label}: condition {e.cond!r} names the arc's own port, which the flip "
                                  "itself changes, so no single input state selects the delay")
        for state in itertools.product((0, 1), repeat=len(c.ins)):
            values = dict(zip(c.ins, state))
            for es in by_arc.values():
                selected_entry(es, values).states += 1
        for e in c.entries:
            if not e.states:
                raise Refusal(f"{c.label}: {'COND ' + repr(e.cond) if e.cond is not None else 'the bare IOPATH'} on arc "
                              f"{e.src}->{e.dst} is selected by no input state, so its delay could not be observed")
        if c.wrapper in netlist:
            raise Refusal(f"{c.label}: wrapper module name {c.wrapper} already appears in the netlist")
        pat = re.compile(r"^([ \t]*)%s([ \t]+)%s(?=[ \t]*\()" % (re.escape(c.celltype), re.escape(c.verilog_name)), re.M)
        hits = list(pat.finditer(netlist))
        if len(hits) != 1:
            raise Refusal(f"{netlist_path}: expected exactly one instance of {c.celltype} named {c.instance!r}, "
                          f"found {len(hits)}")
        c.hit = hits[0]
        stmt = re.compile(re.escape(c.verilog_name) + r"[ \t]*\((.*?)\);", re.S)
        body = stmt.search(netlist, c.hit.end() - len(c.verilog_name))
        conns = re.findall(r"\.([A-Za-z_][A-Za-z0-9_$]*)\s*\(", body.group(1)) if body else []
        if not conns or sorted(conns) != sorted(ports):
            raise Refusal(f"{c.label}: the netlist instance connects {sorted(set(conns))}, but its arcs name "
                          f"{sorted(ports)}; a port without an arc has no direction to declare")
        c.port_order = conns
    return text, netlist, sorted(wrapped, key=lambda c: c.hit.start()), scale_tok


def wrapper_module(c):
    decls = "\n\t".join(("input %s;" if p in c.ins else "output %s;") % p for p in c.port_order)
    inner = ", ".join(".%s(%s)" % (p, p) for p in c.port_order)
    paths = []
    for e in c.entries:
        rise, fall = e.typ
        if e.cond is not None:
            paths.append("\t\tif (%s) (%s => %s) = (%s, %s);" % (verilog_cond(e.cond), e.src, e.dst, rise, fall))
        elif any(x.cond is not None for x in c.entries if x.arc == e.arc):
            paths.append("\t\tifnone (%s => %s) = (%s, %s);" % (e.src, e.dst, rise, fall))
        else:
            paths.append("\t\t(%s => %s) = (%s, %s);" % (e.src, e.dst, rise, fall))
    return ("`timescale 1ns/1ps\nmodule %s (%s);\n\t%s\n\t%s inner (%s);\n\tspecify\n%s\n\tendspecify\nendmodule\n"
            % (c.wrapper, ", ".join(c.port_order), decls, c.celltype, inner, "\n".join(paths)))


def derive_netlist(netlist, wrapped):
    out = netlist
    for c in sorted(wrapped, key=lambda c: c.hit.start(), reverse=True):
        h = c.hit
        out = out[:h.start()] + h.group(1) + c.wrapper + h.group(2) + c.verilog_name + out[h.end():]
    last = None
    for m in re.finditer(r"^endmodule[ \t]*$", out, re.M):
        last = m
    if last is None:
        raise Refusal("the netlist has no line of its own reading endmodule")
    return out[:last.end()] + "\n\n" + "\n".join(wrapper_module(c) for c in wrapped) + out[last.end():]


def derive_sdf(text, wrapped):
    """Move the complete, validated CELL records into the side file."""
    out = text
    for start, end in sorted((line_span(text, c.node.start, c.node.end) for c in wrapped), reverse=True):
        out = out[:start] + out[end:]
    baked = '(DELAYFILE\n (SDFVERSION "3.0")\n (TIMESCALE 1ns)\n' + "".join(
        text[c.node.start:c.node.end] + "\n" for c in wrapped) + ")\n"
    return out, baked


def sha256(path):
    return "sha256:" + hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def rel(path):
    path = pathlib.Path(path).resolve()
    try:
        return str(path.relative_to(REPO))
    except ValueError:
        return str(path)


def build_record(sdf_path, netlist_path, baked=None):
    text, netlist, wrapped, scale = baked if baked else bake(sdf_path, netlist_path)
    return {
        "schema_version": 2,
        "kind": "sdf-cond-wrapper-bake",
        "generator": "verification/sdf_cond_wrapper.py",
        "simulator": "Icarus Verilog 13.0 annotates no SDF COND entry: vpi/sdf_parse.y frees every one it parses",
        "source": {"sdf": {"path": rel(sdf_path), "sha256": sha256(sdf_path)},
                   "netlist": {"path": rel(netlist_path), "sha256": sha256(netlist_path)}},
        "sdf_timescale": scale,
        "corner": "typ",
        "wrapper_timescale": "1ns/1ps",
        "summary": {
            "instances": len(wrapped),
            "entries_moved": sum(len(c.entries) for c in wrapped),
            "cond_entries_moved": sum(1 for c in wrapped for e in c.entries if e.cond is not None),
            "bare_entries_moved": sum(1 for c in wrapped for e in c.entries if e.cond is None),
            "twinless_entries": sum(len(c.twinless) for c in wrapped),
            "twinless_arcs": sorted({f"{c.celltype} {e.src}->{e.dst}" for c in wrapped for e in c.twinless}),
            "mixed_entries": sum(len(c.mixed) for c in wrapped),
            "mixed_arcs": sorted({f"{c.celltype} {e.src}->{e.dst}" for c in wrapped for e in c.mixed}),
            "defaults_moved": sum(1 for c in wrapped for e in c.entries if e.cond is None and any(
                x.cond is not None for x in c.entries if x.arc == e.arc)),
        },
        "instances": [
            {"instance": c.instance, "sdf_instance": c.sdf_instance, "verilog_instance": c.verilog_name.strip(),
             "celltype": c.celltype, "wrapper": c.wrapper, "ports": c.port_order,
             "entries": [{"cond": e.cond, "from": e.src, "to": e.dst, "typ_ns": list(e.typ), "states": e.states}
                         for e in c.entries]}
            for c in wrapped],
    }


def dump(record):
    """The record as one compact JSON document: with an entry per moved delay it runs to thousands."""
    return json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n"


def measure_tb(c):
    """A bench that drives every input state and flips each input from it, twice, on the wrapper
    and on the bare cell beside it, which says whether the function lets a flip reach the output."""
    regs = {p: f"r_{p}" for p in c.ins}
    wires = {p: f"w_{p}" for p in c.outs}
    bare = {p: f"y_{p}" for p in c.outs}
    top_ports = ", ".join(c.port_order)
    top_decls = "\n  ".join(("input %s;" if p in c.ins else "output %s;") % p for p in c.port_order)
    conns = ", ".join(".%s(%s)" % (p, (regs | wires)[p]) for p in c.port_order)
    inner = ", ".join(".%s(%s)" % (p, p) for p in c.port_order)
    ref = ", ".join(".%s(%s)" % (p, (regs | bare)[p]) for p in c.port_order)
    watches = "\n\t".join('always @(%s) $display("%s %%0d %s %%0b %%0.3f", step, %s, $realtime);'
                           % (net, tag, p, net) for p in c.outs for tag, net in (("OUT", wires[p]), ("REF", bare[p])))
    flips = []
    lines = []
    step = 0
    outputs = "{" + ", ".join(bare.values()) + "}"
    for state in itertools.product((0, 1), repeat=len(c.ins)):
        lines.append("\t\tstep = -1; " + "; ".join("%s = 1'b%d" % (regs[p], b) for p, b in zip(c.ins, state)) + f"; #{SETTLE_NS};")
        lines.append(f'\t\tif ((^{outputs}) === 1\'bx) $fatal(1, "unknown settled reference output");')
        for j, p in enumerate(c.ins):
            for back in (0, 1):
                before = state[:j] + (1 - state[j],) + state[j + 1:] if back else state
                lines.append(f'\t\tstep = {step}; $display("FLIP %0d %0.3f", step, $realtime); {regs[p]} = ~{regs[p]}; #{SETTLE_NS};')
                flips.append({"step": step, "port": p, "state": dict(zip(c.ins, before))})
                step += 1
    lines.append('\t\t$display("MEASURE_DONE"); $finish;')
    return ("`timescale 1ns/1ps\n"
            f"module top({top_ports});\n  {top_decls}\n  {c.wrapper} u ({inner});\nendmodule\n"
            "`timescale 1ns/1ps\nmodule tb;\n"
            "\tinteger step = -1;\n\t" + "\n\t".join("reg %s;" % regs[p] for p in c.ins) + "\n\t"
            + "\n\t".join("wire %s;" % net for p in c.outs for net in (wires[p], bare[p])) + "\n"
            f"\ttop dut ({conns});\n\t{c.celltype} bare_cell ({ref});\n\t{watches}\n\tinitial begin\n" + "\n".join(lines) + "\n\tend\nendmodule\n"), flips


def pinned_iverilog():
    want = re.search(r"^iverilog=(.*)$", PINS.read_text(), re.M).group(1).strip()
    try:
        cp = subprocess.run(["iverilog", "-V"], capture_output=True, text=True)
    except OSError as e:
        raise Refusal(f"iverilog is not available for --measure: {e}")
    have = re.search(r"version (\S+)", cp.stdout + cp.stderr)
    have = have.group(1) if have else "?"
    if have != want:
        raise Refusal(f"iverilog is {have} but {PINS} pins {want}; not measuring with another simulator")
    return have


def read_trace(c, stdout, flips):
    """Require all flip windows, in bench order, including the last settling interval."""
    times = []
    events = {"REF": {}, "OUT": {}}
    done = False
    for line in stdout.splitlines():
        parts = line.split()
        if not parts:
            continue
        tag = parts[0]
        if tag == "FLIP":
            if done or len(parts) != 3 or parts[1] != str(len(times)) or len(times) >= len(flips):
                raise Refusal(f"{c.label}: unexpected flip in simulator trace: {line}")
            times.append(float(parts[2]))
        elif tag in events:
            if len(parts) != 5 or parts[2] not in c.outs:
                raise Refusal(f"{c.label}: malformed simulator event: {line}")
            if parts[1] == "-1":  # settling a new starting state
                continue
            if done or not times or parts[1] != str(len(times) - 1) or parts[3] not in ("0", "1"):
                raise Refusal(f"{c.label}: unexpected simulator event: {line}")
            events[tag].setdefault((len(times) - 1, parts[2]), []).append((parts[3], float(parts[4])))
        elif tag == "MEASURE_DONE":
            if done or len(times) != len(flips):
                raise Refusal(f"{c.label}: unexpected end of measurement after {len(times)} flips")
            done = True
    if not done:
        raise Refusal(f"{c.label}: incomplete simulation after {len(times)}/{len(flips)} flips")
    return times, events


def measure(wrapped, models_dir, work):
    """Simulate every wrapper beside its bare cell under the pinned model; check every flip against
    the bare cell's function and each output transition's delay against the SDF's selected entry.
    Each instance's rows stand in the order of that instance's entries in the record."""
    version = pinned_iverilog()
    work.mkdir(parents=True, exist_ok=True)
    texts = {p: p.read_text(encoding="utf-8", errors="replace") for p in sorted(pathlib.Path(models_dir).resolve().glob("*.v"))}
    report = {"iverilog": version, "tolerance_ps": TOLERANCE_PS, "models": [], "instances": []}
    bad = 0
    for c in wrapped:
        model = next((p for p, t in texts.items()
                      if re.search(r"^module\s+%s\s*\(" % re.escape(c.celltype), t, re.M)), None)
        if model is None:
            raise Refusal(f"{c.label}: no file in {models_dir} defines module {c.celltype}")
        if rel(model) not in [m["path"] for m in report["models"]]:
            report["models"].append({"path": rel(model), "sha256": sha256(model)})
        tb, flips = measure_tb(c)
        for name, content in (("tb.v", tb), ("wrap.v", wrapper_module(c))):
            (work / name).write_text(content)
        cp = subprocess.run(["iverilog", "-g2012", "-gspecify", "-o", "sim.vvp", "tb.v", "wrap.v", str(model)],
                            cwd=work, capture_output=True, text=True)
        if cp.returncode:
            raise Refusal(f"{c.label}: iverilog failed to compile its wrapper: {cp.stderr[-800:]}")
        vp = subprocess.run(["vvp", "-n", "sim.vvp"], cwd=work, capture_output=True, text=True)
        if vp.returncode:
            raise Refusal(f"{c.label}: vvp exited {vp.returncode}: {(vp.stdout + vp.stderr)[-800:]}")
        t_flip, events = read_trace(c, vp.stdout, flips)
        rows = {"wrapper": c.wrapper, "model": rel(model), "flips": len(flips), "observed": 0,
                "lost": 0, "spurious": 0, "mismatches": 0,
                "entries": [{"measured_ps": {"rise": [], "fall": []}, "propagated": {"rise": 0, "fall": 0}}
                            for e in c.entries]}
        by_entry = dict(zip(c.entries, rows["entries"]))
        arcs = {}
        for e in c.entries:
            arcs.setdefault(e.arc, []).append(e)
        for flip in flips:
            k = flip["step"]
            for out in c.outs:
                arc = arcs.get((flip["port"], out))
                entry = selected_entry(arc, flip["state"]) if arc else None
                ref = events["REF"].get((k, out), [])
                got = events["OUT"].get((k, out), [])
                if len(ref) > 1:
                    raise Refusal(f"{c.label}: flip {k} produced {len(ref)} reference transitions on {out}")
                if not ref:
                    rows["spurious"] += len(got)
                    continue
                edge = "rise" if ref[0][0] == "1" else "fall"
                if entry:
                    by_entry[entry]["propagated"][edge] += 1
                if len(got) > 1:
                    rows["spurious"] += len(got) - 1
                    continue
                if not got or got[0][0] != ref[0][0]:
                    rows["lost"] += 1
                    continue
                if not entry:  # no declared timing path for this input/output pair
                    continue
                delay = round((got[0][1] - t_flip[k]) * 1000)
                by_entry[entry]["measured_ps"][edge].append(delay)
                rows["observed"] += 1
                if abs(delay - round(float(entry.typ[edge == "fall"]) * 1000)) > TOLERANCE_PS:
                    rows["mismatches"] += 1
        for row in rows["entries"]:
            for edge in ("rise", "fall"):
                row["measured_ps"][edge] = sorted(set(row["measured_ps"][edge]))
                if not row["propagated"][edge]:
                    row.setdefault("unobservable", []).append(edge)
            del row["propagated"]
        rows["mismatches"] += rows["lost"] + rows["spurious"]
        bad += rows["mismatches"]
        report["instances"].append(rows)
    report["flips"] = sum(r["flips"] for r in report["instances"])
    report["observed"] = sum(r["observed"] for r in report["instances"])
    report["unobservable_entries"] = sum("unobservable" in row for r in report["instances"] for row in r["entries"])
    report["mismatches"] = bad
    return report, bad


def check(sdf=SDF, netlist=NETLIST, record=RECORD, out=sys.stderr):
    try:
        fresh = build_record(sdf, netlist)
        have = json.loads(pathlib.Path(record).read_text(encoding="utf-8"))
    except (OSError, ValueError, Refusal) as e:
        print(f"check: cannot read or derive the inputs: {e}", file=out)
        return 2
    have.pop("simulator_check", None)
    if have == fresh:
        return 0
    print(f"drifted: {record} does not match a fresh derivation from {rel(sdf)} and {rel(netlist)}\n"
          "remedy: KEEP_RUN=<fresh-path> ./verification/functional_verification_sdf.sh", file=out)
    return 3


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("sdf", nargs="?", default=str(SDF))
    ap.add_argument("netlist", nargs="?", default=str(NETLIST))
    ap.add_argument("--out")
    ap.add_argument("--measure", action="store_true")
    ap.add_argument("--models")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--record", default=str(RECORD))
    a = ap.parse_args()
    if a.check:
        return check(pathlib.Path(a.sdf), pathlib.Path(a.netlist), pathlib.Path(a.record))
    if not a.out:
        ap.error("--out DIR is required (or --check)")
    if a.measure and not a.models:
        ap.error("--measure needs --models DIR")
    out = pathlib.Path(a.out)
    text, netlist, wrapped, scale = bake(a.sdf, a.netlist)
    sdf, baked = derive_sdf(text, wrapped)
    derived = derive_netlist(netlist, wrapped)
    record = build_record(a.sdf, a.netlist, (text, netlist, wrapped, scale))
    if a.measure:
        with tempfile.TemporaryDirectory(prefix="sdf-cond-measure-") as tmp:
            record["simulator_check"], bad = measure(wrapped, a.models, pathlib.Path(tmp))
    out.mkdir(parents=True, exist_ok=True)
    (out / pathlib.Path(a.netlist).name).write_text(derived, encoding="utf-8")
    (out / pathlib.Path(a.sdf).name).write_text(sdf, encoding="utf-8")
    (out / "baked.sdf").write_text(baked, encoding="utf-8")
    (out / "bake.json").write_text(dump(record), encoding="utf-8")
    if a.measure:
        print(f"simulator check: {record['simulator_check']['observed']} arc delays observed under Icarus "
              f"{record['simulator_check']['iverilog']}, {bad} mismatch(es)")
        return 4 if bad else 0
    s = record["summary"]
    print(f"wrapped {s['instances']} instance(s): {s['entries_moved']} IOPATH entries moved to specify paths "
          f"({s['twinless_entries']} of them on {len(s['twinless_arcs'])} arc type(s) without an unconditional twin, "
          f"{s['mixed_entries']} beside a bare twin on {len(s['mixed_arcs'])} arc type(s), {s['defaults_moved']} of "
          "those bare defaults kept for the states no condition covers)")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Refusal as e:
        print(f"sdf_cond_wrapper: refusing to derive: {e}", file=sys.stderr)
        sys.exit(2)
