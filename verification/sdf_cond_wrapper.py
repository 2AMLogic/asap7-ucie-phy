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
        twin (the r33-q15 refusal set), write a wrapper module -- same ports, one inner instance
        of the cell, a specify block carrying that instance's own typ delays -- and derive
        DIR/<NETLIST name> (each such instance retyped to its wrapper, the wrappers appended),
        DIR/<SDF name> (those instances' IOPATH entries removed), DIR/baked.sdf (the removed
        cells' entries verbatim, for `sdf_account.py --baked`) and DIR/bake.json (the record, the
        source hashes bound in). Every IOPATH entry of a wrapped instance is moved, including its
        bare-signal COND siblings, which Icarus discards just the same. Any entry this script
        cannot carry exactly refuses the whole derivation (exit 2).
    sdf_cond_wrapper.py SDF NETLIST --out DIR --measure --models DIR
        Also simulate every wrapper under the pinned Icarus with the pinned cell model found in
        --models, driving every input state and comparing each observed arc delay with the typ
        value of the entry whose condition held (Icarus rounds a path delay to the wrapper's
        1 ps precision, so the tolerance is 1 ps). Every moved entry must be observed. The
        result is recorded in bake.json under simulator_check; exit 4 on a mismatch.
    sdf_cond_wrapper.py --check
        exit 0 if the committed verification/functional-verification-sdf.bake.json reproduces
        from the committed SDF and netlist, 3 on drift, 2 on bad input. The record's
        simulator_check is written by the harness run and is not compared.
"""
import argparse
import hashlib
import itertools
import json
import pathlib
import re
import subprocess
import sys
import tempfile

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
    """Evaluate a condition over {port: 0/1}: `|`/`||` over `&`/`&&` over unary `~`/`!` over
    atoms, an atom optionally compared with `==`, `!=`, `===` or `!==`."""
    toks = cond_tokens(cond)
    pos = [0]

    def peek():
        return toks[pos[0]] if pos[0] < len(toks) else None

    def take():
        tok = toks[pos[0]]
        pos[0] += 1
        return tok

    def atom_value(tok):
        if re.fullmatch(r"1'[bB][01]", tok):
            return int(tok[-1])
        if IDENT.fullmatch(tok) and tok in values:
            return values[tok]
        raise Refusal(f"condition {cond!r} names {tok!r}, which is not a 1-bit arc port")

    def parse_or():
        v = parse_and()
        while peek() in ("|", "||"):
            take()
            v = parse_and() | v
        return v

    def parse_and():
        v = parse_unary()
        while peek() in ("&", "&&"):
            take()
            v = parse_unary() & v
        return v

    def parse_unary():
        tok = peek()
        if tok in ("~", "!"):
            take()
            return 1 - parse_unary()
        if tok == "(":
            take()
            v = parse_or()
            if take() != ")":
                raise Refusal(f"condition {cond!r} has an unbalanced parenthesis")
            return v
        if tok in (None, ")"):
            raise Refusal(f"condition {cond!r} has an unbalanced parenthesis")
        v = atom_value(take())
        if peek() in ("==", "!=", "===", "!=="):
            op = take()
            r = atom_value(take())
            same = int(v == r)
            return same if op in ("==", "===") else 1 - same
        return v

    v = parse_or()
    if pos[0] != len(toks):
        raise Refusal(f"condition {cond!r} has trailing tokens {toks[pos[0]:]!r}")
    return v


def verilog_cond(cond):
    """The condition as a Verilog `if` expression; the token set above is Verilog's own."""
    text = " ".join(cond_tokens(cond))
    return re.sub(r"([~!]) ", r"\1", text).replace("( ", "(").replace(" )", ")")


class Entry:
    """One IOPATH of a CELL's ABSOLUTE section, with its COND wrapper if any."""

    def __init__(self, node, top, cond, cell):
        self.node, self.top, self.cond, self.cell = node, top, cond, cell
        self.src, self.dst = atom(node[1]), atom(node[2])
        # klt's twin key (_sdf_iopath_arc): the bit-select is dropped from both ends.
        self.arc = (BIT_SELECT.sub("", self.src) if self.src else None, BIT_SELECT.sub("", self.dst) if self.dst else None)
        self.oper = self.cond is not None and OPERATOR_COND.search(self.cond) is not None
        self.operands = node[3:]
        self.nonzero = any(abs(float(p)) > 0.0 for op in self.operands for p in numbers(op))
        self.typ = None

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
                        self.entries.append(Entry(ent, ent, None, self))
                        continue
                    iopaths = [sub for sub in ent[2:] if isinstance(sub, Node) and head(sub) == "IOPATH"]
                    if len(iopaths) != 1 or ent[-1] is not iopaths[0]:
                        self.stray = True
                    for sub in iopaths:
                        self.entries.append(Entry(sub, ent, unquote(text[ent[1].start:sub.start].strip()), self))
        # Anything else in the cell (an INCREMENT section, a stray group) is not carried, so it refuses.
        self.stray |= any(head(n) not in ("CELLTYPE", "INSTANCE", "DELAY", "TIMINGCHECK") for n in node[1:] if isinstance(n, Node))
        self.bare_arcs = {e.arc for e in self.entries if e.cond is None and e.operands and e.nonzero}
        self.twinless = [e for e in self.entries
                         if e.cond is not None and e.oper and e.nonzero and e.arc not in self.bare_arcs]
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
    wrapped = [c for c in cells if c.twinless]
    if not wrapped:
        raise Refusal("no instance carries a non-zero operator-COND arc without a bare IOPATH twin; nothing to wrap")
    for c in wrapped:
        if not c.instance:
            raise Refusal("the top-level CELL carries a twinless COND arc; there is no instance to wrap")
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
            if bare and len(bare) < len(es):
                raise Refusal(f"{c.label}: arc {src}->{dst} mixes a bare IOPATH with COND entries; Icarus applies "
                              "only the bare delay to a path that has both, so the conditional ones would not be preserved")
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
        if e.cond is None:
            paths.append("\t\t(%s => %s) = (%s, %s);" % (e.src, e.dst, rise, fall))
        else:
            paths.append("\t\tif (%s) (%s => %s) = (%s, %s);" % (verilog_cond(e.cond), e.src, e.dst, rise, fall))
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
    """The SDF without the wrapped cells' IOPATH entries, and those cells' DELAY clauses verbatim.

    Two passes over the structure: the entries go first, then the text is parsed again and every
    DELAY clause the removal emptied, and every CELL left with nothing but its CELLTYPE and
    INSTANCE, goes too -- Icarus checks a CELL's CELLTYPE against the retyped module."""
    out = text
    for start, end in sorted((line_span(text, e.top.start, e.top.end) for c in wrapped for e in c.entries), reverse=True):
        out = out[:start] + out[end:]
    names = {c.sdf_instance for c in wrapped}
    empties = []
    files = children(parse(out), "DELAYFILE")
    for cell in children(files[0], "CELL"):
        if instance_of(cell) not in names:
            continue
        delays = [d for d in children(cell, "DELAY")
                  if not any(isinstance(x, Node) for a in children(d, "ABSOLUTE") for x in a[1:])]
        gone = {id(d) for d in delays}
        if all(head(n) in ("CELLTYPE", "INSTANCE") or id(n) in gone for n in cell[1:] if isinstance(n, Node)):
            empties.append(line_span(out, cell.start, cell.end))
        else:
            empties.extend(line_span(out, d.start, d.end) for d in delays)
    for start, end in sorted(empties, reverse=True):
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
        "schema_version": 1,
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
        },
        "instances": [
            {"instance": c.instance, "sdf_instance": c.sdf_instance, "verilog_instance": c.verilog_name.strip(),
             "celltype": c.celltype, "wrapper": c.wrapper, "ports": c.port_order,
             "entries": [{"cond": e.cond, "from": e.src, "to": e.dst, "typ_ns": list(e.typ)} for e in c.entries]}
            for c in wrapped],
    }


def measure_tb(c):
    """A bench that drives every input state and flips each input from it, twice."""
    regs = {p: f"r_{p}" for p in c.ins}
    wires = {p: f"w_{p}" for p in c.outs}
    top_ports = ", ".join(c.port_order)
    top_decls = "\n  ".join(("input %s;" if p in c.ins else "output %s;") % p for p in c.port_order)
    conns = ", ".join(".%s(%s)" % (p, (regs | wires)[p]) for p in c.port_order)
    inner = ", ".join(".%s(%s)" % (p, p) for p in c.port_order)
    watches = "\n\t".join('always @(%s) $display("OUT %%0d %s %%0b %%0.3f", step, %s, $realtime);'
                          % (wires[p], p, wires[p]) for p in c.outs)
    flips = []
    lines = []
    step = 0
    for state in itertools.product((0, 1), repeat=len(c.ins)):
        lines.append("\t\t" + "; ".join("%s = 1'b%d" % (regs[p], b) for p, b in zip(c.ins, state)) + f"; #{SETTLE_NS};")
        for j, p in enumerate(c.ins):
            for back in (0, 1):
                before = state[:j] + (1 - state[j],) + state[j + 1:] if back else state
                lines.append(f'\t\tstep = {step}; $display("FLIP %0d %0.3f", step, $realtime); {regs[p]} = ~{regs[p]}; #{SETTLE_NS};')
                flips.append({"step": step, "port": p, "state": dict(zip(c.ins, before))})
                step += 1
    lines.append("\t\t$finish;")
    return ("`timescale 1ns/1ps\n"
            f"module top({top_ports});\n  {top_decls}\n  {c.wrapper} u ({inner});\nendmodule\n"
            "`timescale 1ns/1ps\nmodule tb;\n"
            "\tinteger step = -1;\n\t" + "\n\t".join("reg %s;" % regs[p] for p in c.ins) + "\n\t"
            + "\n\t".join("wire %s;" % wires[p] for p in c.outs) + "\n"
            f"\ttop dut ({conns});\n\t{watches}\n\tinitial begin\n" + "\n".join(lines) + "\n\tend\nendmodule\n"), flips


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


def measure(wrapped, models_dir, work):
    """Simulate every wrapper with its pinned cell model; record each observed arc delay."""
    version = pinned_iverilog()
    work.mkdir(parents=True, exist_ok=True)
    texts = {p: p.read_text(encoding="utf-8", errors="replace") for p in sorted(pathlib.Path(models_dir).glob("*.v"))}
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
        rows = {"wrapper": c.wrapper, "model": rel(model), "observed": 0, "mismatches": 0,
                "entries": [{"cond": e.cond, "from": e.src, "to": e.dst,
                             "expected_ps": [round(float(v) * 1000) for v in e.typ], "measured_ps": {"rise": [], "fall": []}}
                            for e in c.entries]}
        by_key = {(r["cond"], r["from"], r["to"]): r for r in rows["entries"]}
        t_flip, state, port, pending = None, None, None, False
        for line in vp.stdout.splitlines():
            if line.startswith("FLIP "):
                _, step, t = line.split()
                flip = flips[int(step)]
                t_flip, state, port, pending = float(t), flip["state"], flip["port"], True
            elif line.startswith("OUT ") and pending:
                _, _, out, value, t = line.split()
                pending = False
                applicable = [e for e in c.entries if e.src == port and e.dst == out
                              and (e.cond is None or eval_cond(e.cond, state))]
                if len(applicable) != 1:
                    continue
                got = round((float(t) - t_flip) * 1000)
                want = round(float(applicable[0].typ[value != "1"]) * 1000)
                row = by_key[(applicable[0].cond, applicable[0].src, applicable[0].dst)]
                row["measured_ps"]["rise" if value == "1" else "fall"].append(got)
                rows["observed"] += 1
                if abs(got - want) > TOLERANCE_PS:
                    rows["mismatches"] += 1
        for row in rows["entries"]:
            for edge in ("rise", "fall"):
                row["measured_ps"][edge] = sorted(set(row["measured_ps"][edge]))
                if not row["measured_ps"][edge]:
                    rows["mismatches"] += 1
                    row.setdefault("unobserved", []).append(edge)
        bad += rows["mismatches"]
        report["instances"].append(rows)
    report["observed"] = sum(r["observed"] for r in report["instances"])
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
    out = pathlib.Path(a.out)
    text, netlist, wrapped, scale = bake(a.sdf, a.netlist)
    sdf, baked = derive_sdf(text, wrapped)
    out.mkdir(parents=True, exist_ok=True)
    (out / pathlib.Path(a.netlist).name).write_text(derive_netlist(netlist, wrapped), encoding="utf-8")
    (out / pathlib.Path(a.sdf).name).write_text(sdf, encoding="utf-8")
    (out / "baked.sdf").write_text(baked, encoding="utf-8")
    record = build_record(a.sdf, a.netlist, (text, netlist, wrapped, scale))
    if a.measure:
        if not a.models:
            ap.error("--measure needs --models DIR")
        with tempfile.TemporaryDirectory(prefix="sdf-cond-measure-") as tmp:
            record["simulator_check"], bad = measure(wrapped, a.models, pathlib.Path(tmp))
        (out / "bake.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"simulator check: {record['simulator_check']['observed']} arc delays observed under Icarus "
              f"{record['simulator_check']['iverilog']}, {bad} mismatch(es)")
        return 4 if bad else 0
    (out / "bake.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    s = record["summary"]
    print(f"wrapped {s['instances']} instance(s): {s['entries_moved']} IOPATH entries moved to specify paths "
          f"({s['twinless_entries']} of them on {len(s['twinless_arcs'])} arc(s) without an unconditional twin)")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Refusal as e:
        print(f"sdf_cond_wrapper: refusing to derive: {e}", file=sys.stderr)
        sys.exit(2)
