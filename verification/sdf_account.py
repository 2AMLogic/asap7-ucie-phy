#!/usr/bin/env python3
"""Account for every SDF delay entry across klt's normalization chain (issue #274; stdlib only).

    python3 -I verification/sdf_account.py ORIGINAL.sdf RENAMED.sdf STAGE.sdf... [--deferred FILE] [--baked FILE] \
                                                                               [--bake-record FILE]

ORIGINAL is the committed SDF, RENAMED the chain's first intermediate (klt_sdf_renamed.sdf) and
each STAGE a later cumulative intermediate, in chain order. Every stage file is the whole SDF as it
stands after one normalization pass, so an entry's class is the first stage that no longer carries
it; entries moved into the deferred file are reported as their own class, and an entry that is absent
from the final stage without the deferred file to land in is `absent:` and fails the run. BAKED is
the side file verification/sdf_cond_wrapper.py writes: the IOPATH entries it moved out of the SDF
into per-instance specify blocks, verbatim; those are their own class and must be the original's
own entries, with their numbers, absent from the whole chain. BAKE_RECORD is that script's
bake.json: its simulator_check then reads per baked entry -- observed on both edges, or
unobservable because no input state propagates the arc through the pinned model -- and any
other edge fails the run. Entries are
matched on (celltype, instance, kind, from, to, condition) plus an occurrence ordinal, never on delay
text, so a stage that rewrote a delay is reported as a mismatch rather than silently counted as a drop.
Exit 0 iff every entry is classified and the chain reconciles (no delay mismatch, no entry a stage
invented, no `absent:` entry, RENAMED a pure identifier rewrite of ORIGINAL less the baked entries).

Completeness is read off the per-class counts, not the exit code. `retained:` means an entry reached
the annotated SDF; it does not mean the simulator applied it: Icarus 13.0 annotates no COND entry
(verification/test_icarus_cond.py), so the non-zero delays the simulator applies are the plain IOPATHs
in the final stage plus the baked entries, and `arcs_without_simulator_applied_delay` names every
arc, by celltype, with none. Applied coverage is unavailable when the instance rename cannot
be reconciled."""
import argparse
import hashlib
import json
import pathlib
import re
import sys
from collections import Counter, OrderedDict, defaultdict

TOKEN = re.compile(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()"]+')


def tokenize(text):
    return TOKEN.findall(text)


def parse(tokens):
    stack = [[]]
    for tok in tokens:
        if tok == "(":
            stack.append([])
        elif tok == ")":
            if len(stack) == 1:
                raise ValueError("unbalanced ')' in SDF text")
            node = stack.pop()
            stack[-1].append(node)
        else:
            stack[-1].append(tok)
    if len(stack) != 1:
        raise ValueError(f"unbalanced '(' in SDF text: {len(stack) - 1} unclosed group(s)")
    return stack[0]


def head(node):
    return node[0] if node and isinstance(node[0], str) else None


def find_all(node, name):
    for child in node:
        if isinstance(child, list):
            if head(child) == name:
                yield child
            yield from find_all(child, name)


def unquote(tok):
    if isinstance(tok, str) and len(tok) >= 2 and tok[0] == '"' and tok[-1] == '"':
        return tok[1:-1]
    return tok


def canon(node):
    if isinstance(node, list):
        return "(" + " ".join(canon(c) for c in node) + ")"
    return str(node)


def numbers(node):
    out = []
    for child in node:
        if isinstance(child, list):
            out.extend(numbers(child))
        else:
            for part in str(child).split(":"):
                try:
                    out.append(float(part))
                except ValueError:
                    pass
    return out


def walk_entries(tree):
    """Yield the identity and delay operands of each IOPATH / INTERCONNECT entry."""
    for cell in find_all(tree, "CELL"):
        ctype = inst = None
        for child in cell:
            if isinstance(child, list):
                if head(child) == "CELLTYPE":
                    ctype = unquote(child[1])
                elif head(child) == "INSTANCE":
                    inst = child[1] if len(child) > 1 and isinstance(child[1], str) else ""
        for absolute in find_all(cell, "ABSOLUTE"):
            for ent in absolute:
                if not isinstance(ent, list):
                    continue
                if head(ent) == "IOPATH":
                    yield (ctype, inst, "IOPATH", ent[1], ent[2], None), ent[3:]
                elif head(ent) == "COND":
                    # the whole condition, every token before the IOPATH: `B` and `B == 1'b0` differ
                    cond = " ".join(canon(c) for c in ent[1:] if not (isinstance(c, list) and head(c) == "IOPATH"))
                    for sub in ent[1:]:
                        if isinstance(sub, list) and head(sub) == "IOPATH":
                            yield (ctype, inst, "IOPATH", sub[1], sub[2], cond), sub[3:]
                elif head(ent) == "INTERCONNECT":
                    yield (ctype, inst, "INTERCONNECT", ent[1], ent[2], None), ent[3:]


def load(path, required_scale=None):
    with open(path, encoding="utf-8", errors="replace") as fh:
        tree = parse(tokenize(fh.read()))
    if required_scale and list(find_all(tree, "TIMESCALE")) != [["TIMESCALE", required_scale]]:
        raise ValueError(f"{path}: the bake record requires a TIMESCALE of {required_scale}")
    idx = OrderedDict()
    seen = Counter()
    for key, operands in walk_entries(tree):
        n = seen[key]
        seen[key] += 1
        idx[(key, n)] = tuple(tuple(numbers(op)) for op in operands)
    return idx


def nonzero(nums):
    return any(x != 0.0 for operand in nums for x in operand)


def form_of(cond):
    """klt's own split (_SDF_COND_EXPRESSION_CHARS_RE): an operator anywhere makes a COND entry an
    expression Icarus rejects; only a bare signal or a simple equality is simple."""
    return "plain" if cond is None else ("COND-expr" if re.search(r"[~!&|^()]", cond) else "COND-simple")


def _endpoint(path):
    """Separate an instance path from its final pin, preserving SDF escapes and divider."""
    parts = re.findall(r"(?:\\.|[^./\\])+", path)
    if len(parts) < 2:
        return None, path
    suffix = len(parts[-1]) + 1
    return path[:-suffix], path[-suffix:]


def _instance_profiles(idx):
    """Index delay contents and endpoint uses by instance, independently of CELL order."""
    entries = defaultdict(Counter)
    top_uses = defaultdict(list)
    top_ordinal = 0
    for ((ct, inst, kind, src, dst, cond), _), nums in idx.items():
        if kind == "INTERCONNECT":
            pins = []
            for side, path in enumerate((src, dst)):
                owner, pin = _endpoint(path)
                pins.append(pin)
                if owner is not None:
                    entries[owner][(kind, side, pin, nums)] += 1
                    if not inst:
                        top_uses[owner].append((top_ordinal, side))
            if not inst:
                top_ordinal += 1
            src, dst = pins
        entries[inst][(ct, kind, src, dst, cond, nums)] += 1
    return {inst: frozenset(counts.items()) for inst, counts in entries.items()}, top_uses


def _identities(profiles, top_uses, unchanged):
    """Retain shared names. For identical renamed profiles, klt's in-place rewrite
    of the top CELL's interconnects supplies independent evidence of identity."""
    multiplicity = Counter(profile for name, profile in profiles.items() if name not in unchanged)
    identities = {}
    for name, profile in profiles.items():
        if name in unchanged:
            key = ("shared", name, profile)
        elif multiplicity[profile] == 1:
            key = ("unique", profile)
        else:
            key = ("connected", profile, tuple(top_uses[name]))
        if key in identities:
            return None
        identities[key] = name
    return identities


def _original_instances(original, renamed, baked):
    """Return a verified target -> source instance map, or None if reconciliation fails."""
    if any(k not in original or original[k] != nums for k, nums in baked.items()):
        return None
    rest = {k: nums for k, nums in original.items() if k not in baked}
    before, old_uses = _instance_profiles(rest)
    after, new_uses = _instance_profiles(renamed)
    shared = before.keys() & after.keys()
    old_names = _identities(before, old_uses, shared)
    new_names = _identities(after, new_uses, shared)
    if old_names is None or new_names is None or old_names.keys() != new_names.keys():
        return None
    spelling = {target: old_names[key] for key, target in new_names.items()}

    baked_instances = {key[1] for key, _ in baked}
    if any(spelling[name] != name for name in baked_instances & spelling.keys()):
        return None

    def original_endpoint(path):
        owner, pin = _endpoint(path)
        return spelling[owner] + pin if owner is not None else pin

    # The inferred bijection must reproduce every original entry, including both ends
    # of each connection and the occurrence ordinal on repeated paths.
    for ((ct, inst, kind, src, dst, cond), n), nums in renamed.items():
        if kind == "INTERCONNECT":
            src, dst = original_endpoint(src), original_endpoint(dst)
        key = ((ct, spelling[inst], kind, src, dst, cond), n)
        if rest.get(key) != nums:
            return None
    return spelling


def baked_typ(operands):
    """Expand the wrapper's one- or two-operand SDF form into rise and fall typ delays."""
    if len(operands) not in (1, 2) or any(len(op) not in (1, 3) for op in operands):
        raise ValueError(f"unsupported baked delay operands: {operands}")
    return (operands[0][len(operands[0]) // 2], operands[-1][len(operands[-1]) // 2])


def entry_key(src, dst, cond):
    return src, dst, tuple(tokenize(unquote(cond))) if cond is not None else None


def count_edges(cov, row, typ, label):
    blind = row.get("unobservable", [])
    if not isinstance(blind, list) or len(set(blind)) != len(blind) or set(blind) - {"rise", "fall"}:
        raise ValueError(f"{label}: invalid unobservable edges")
    seen = []
    for edge, ns in zip(("rise", "fall"), typ):
        delays = row["measured_ps"][edge]
        if not isinstance(delays, list) or any(type(ps) is not int or abs(ps - round(ns * 1000)) > 1 for ps in delays):
            raise ValueError(f"{label}: {edge} measurement differs from baked typ {ns} ns")
        if delays:
            if edge in blind:
                raise ValueError(f"{label}: {edge} is both observed and unobservable")
            seen.append(edge)
    cov["entries"] += 1
    cov["observed_both_edges"] += len(seen) == 2
    cov["unobservable_both_edges"] += len(blind) == 2
    cov["unverified_edges"] += 2 - len(seen) - len(blind)


def baked_coverage(original, bake_idx, record_path):
    """Match both record sections to the baked SDF before crediting their measured edges."""
    with open(record_path, encoding="utf-8") as fh:
        record = json.load(fh)
    digest = hashlib.sha256(pathlib.Path(original).read_bytes()).hexdigest()
    if record["source"]["sdf"]["sha256"] != "sha256:" + digest:
        raise ValueError(f"{record_path}: source SDF hash does not match {original}")
    check = record["simulator_check"]
    derived = {i["wrapper"]: i for i in record["instances"]}
    if len(derived) != len(record["instances"]):
        raise ValueError("duplicate wrapper in bake record")
    per = defaultdict(list)
    for ((ct, inst, kind, src, dst, cond), n), operands in bake_idx.items():
        if n or kind != "IOPATH":
            raise ValueError(f"unexpected baked entry: {ct} {inst} {kind} {src}->{dst} {cond}")
        per[ct, unquote(inst)].append((entry_key(src, dst, cond), baked_typ(operands)))
    cov = {"entries": 0, "observed_both_edges": 0, "unobservable_both_edges": 0, "unverified_edges": 0,
           "unmatched_instances": 0, "mismatches": check["mismatches"]}
    matched = set()
    for r in check["instances"]:
        inst = derived.pop(r["wrapper"], None)
        if inst is None:
            cov["unmatched_instances"] += 1
            continue
        key = inst["celltype"], inst["sdf_instance"]
        if key not in per or key in matched:
            cov["unmatched_instances"] += 1
            continue
        matched.add(key)
        expected = per[key]
        rows = r["entries"]
        if len(rows) != len(expected) or len(rows) != len(inst["entries"]):
            cov["unmatched_instances"] += 1
            continue
        # Measurement rows are positional within their wrapper's definition.
        for (arc, typ), entry, row in zip(expected, inst["entries"], rows):
            if entry_key(entry["from"], entry["to"], entry["cond"]) != arc or tuple(map(float, entry["typ_ns"])) != typ:
                raise ValueError(f"{key}: bake record entry {arc} or its typ delays differ from the baked SDF")
            count_edges(cov, row, typ, f"{key} {arc}")
    cov["unmatched_instances"] += len(derived) + len(per.keys() - matched)
    return cov


def account(original, renamed, stages, deferred=None, baked=None, bake_record=None):
    if bake_record and not baked:
        raise ValueError("--bake-record requires --baked")
    record_scale = "1ns" if bake_record else None
    orig = load(original, record_scale)
    base = load(renamed)
    stage_idx = [load(p) for p in stages]
    def_idx = load(deferred) if deferred else OrderedDict()
    bake_idx = load(baked, record_scale) if baked else OrderedDict()
    name = lambda p: p.split("/")[-1]

    classes = OrderedDict()
    for k in base:
        cls = None
        for path, idx in zip(stages[:-1], stage_idx[:-1]):
            if k not in idx:
                cls = "dropped:" + name(path)
                break
        if cls is None:
            if k in stage_idx[-1]:
                cls = "retained:" + name(stages[-1])
            elif k in def_idx:
                cls = "deferred:" + name(deferred)
            else:
                cls = "absent:" + name(stages[-1])
        classes[k] = cls
    baked_cls = OrderedDict((k, "baked:" + name(baked) if k in orig else "absent:" + name(baked)) for k in bake_idx)

    mismatches = 0
    for a, b in zip([base] + stage_idx, stage_idx):
        mismatches += sum(1 for k, nums in b.items() if k in a and a[k] != nums)
    if deferred:
        mismatches += sum(1 for k, nums in def_idx.items() if k in base and base[k] != nums)
    if baked:  # a baked entry is the original's own, with its numbers, and does not also ride the chain
        mismatches += sum(1 for k, nums in bake_idx.items()
                          if k in orig and (orig[k] != nums or any(k in idx for idx in [base] + stage_idx + [def_idx])))
    invented = sum(sum(1 for k in idx if k not in base) for idx in stage_idx + [def_idx])
    unclassified = sum(1 for cls in list(classes.values()) + list(baked_cls.values()) if cls.startswith("absent:"))

    per = OrderedDict()
    for k, cls, nums in ([(k, cls, base[k]) for k, cls in classes.items()] + [(k, cls, bake_idx[k]) for k, cls in baked_cls.items()]):
        (ct, _inst, kind, src, dst, cond), _ = k
        row = per.setdefault((kind, form_of(cond), cls), Counter())
        row["count"] += 1
        row["nonzero" if nonzero(nums) else "zero"] += 1

    nz_total = sum(1 for k in base if nonzero(base[k])) + sum(1 for k in bake_idx if k in orig and nonzero(bake_idx[k]))
    nz_by_class = Counter()
    for k, cls in classes.items():
        if nonzero(base[k]):
            nz_by_class[cls] += 1
    for k, cls in baked_cls.items():
        if k in orig and nonzero(bake_idx[k]):
            nz_by_class[cls] += 1

    plain_safe = {(k[0][0], k[0][1], k[0][3], k[0][4]) for k in stage_idx[-1] if k[0][2] == "IOPATH" and k[0][5] is None}
    no_twin = Counter()
    for k, cls in classes.items():
        (ct, _inst, kind, src, dst, cond), _ = k
        if kind == "IOPATH" and cond is not None and cls.startswith("dropped:") and nonzero(base[k]):
            if (ct, _inst, src, dst) not in plain_safe:
                no_twin[(ct, src, dst)] += 1

    # Icarus 13.0 annotates no COND entry, so a non-zero cell delay reaches the simulator only as a
    # plain IOPATH in the final stage or as a baked entry; every other arc runs at zero delay.
    # Coverage is per instance: another instance of the same cell type with the same port names must
    # not vouch for this one. The chain renames instances, so its entries are put back into the
    # original's spelling before they meet the baked entries, which carry the original's names.
    spelling = _original_instances(orig, base, bake_idx)
    applied_count = uncovered = None
    if spelling is not None:
        applied = set()
        applied_count = 0
        for k, cls in classes.items():
            (ct, inst, kind, src, dst, cond), _ = k
            if kind == "IOPATH" and cond is None and cls.startswith("retained:") and nonzero(base[k]):
                applied.add((ct, spelling[inst], src, dst))
                applied_count += 1
        for ((ct, inst, kind, src, dst, cond), _), nums in bake_idx.items():
            if nonzero(nums):
                applied.add((ct, inst, src, dst))
                applied_count += 1
        dead = Counter()
        for ((ct, inst, kind, src, dst, _cond), _), nums in orig.items():
            if kind == "IOPATH" and nonzero(nums) and (ct, inst, src, dst) not in applied:
                dead[(ct, src, dst)] += 1
        uncovered = {"arcs": len(dead), "entries": sum(dead.values()),
                     "by_arc": {"%s %s->%s" % a: n for a, n in sorted(dead.items())}}

    return {
        "baked_coverage": baked_coverage(original, bake_idx, bake_record) if bake_record else None,
        "rename_is_pure_rewrite": spelling is not None,
        "original_entries": len(orig),
        "chain_entries": len(base),
        "baked_entries": len(bake_idx) if baked else 0,
        "delay_mismatches": mismatches,
        "invented_entries": invented,
        "unclassified_entries": unclassified,
        "iopath": {"total": sum(1 for k in base if k[0][2] == "IOPATH"),
                   "cond": sum(1 for k in base if k[0][2] == "IOPATH" and k[0][5] is not None),
                   "plain": sum(1 for k in base if k[0][2] == "IOPATH" and k[0][5] is None)},
        "interconnect": {"total": sum(1 for k in base if k[0][2] == "INTERCONNECT"),
                         "nonzero": sum(1 for k in base if k[0][2] == "INTERCONNECT" and nonzero(base[k]))},
        "classes": [{"kind": k[0], "form": k[1], "class": k[2], **dict(v)} for k, v in sorted(per.items())],
        "nonzero_total": nz_total,
        "nonzero_by_class": dict(sorted(nz_by_class.items())),
        "nonzero_retained": sum(n for cls, n in nz_by_class.items() if cls.startswith("retained:")),
        "nonzero_retained_cond_discarded_by_simulator": sum(
            v["nonzero"] for (kind, form, cls), v in per.items()
            if cls.startswith("retained:") and kind == "IOPATH" and form != "plain"),
        "nonzero_applied": applied_count,
        "dropped_cond_nonzero_without_unconditional_twin": {"arcs": len(no_twin), "entries": sum(no_twin.values()),
                                                             "by_arc": {"%s %s->%s" % a: n for a, n in sorted(no_twin.items())}},
        "arcs_without_simulator_applied_delay": uncovered,
        "deferred": {"entries": len(def_idx), "nonzero": sum(1 for v in def_idx.values() if nonzero(v))} if deferred else None,
    }


def render(r):
    print(f"rename pass is a pure identifier rewrite of the original: {r['rename_is_pure_rewrite']}")
    baked = f", moved to specify blocks {r['baked_entries']}" if r["baked_entries"] else ""
    print(f"entries: original {r['original_entries']}, chain baseline {r['chain_entries']}{baked}; "
          f"delay mismatches {r['delay_mismatches']}, invented {r['invented_entries']}, unclassified {r['unclassified_entries']}")
    print(f"IOPATH {r['iopath']['total']} (COND-wrapped {r['iopath']['cond']}, plain {r['iopath']['plain']}); "
          f"INTERCONNECT {r['interconnect']['total']} (non-zero-delay {r['interconnect']['nonzero']})")
    print()
    print(f"{'kind':<12} {'form':<11} {'class':<50} {'count':>7} {'nonzero':>8} {'zero':>6}")
    for row in r["classes"]:
        print(f"{row['kind']:<12} {row['form']:<11} {row['class']:<50} {row['count']:>7} {row.get('nonzero', 0):>8} {row.get('zero', 0):>6}")
    print()
    print(f"non-zero-delay entries: {r['nonzero_total']}")
    for cls, n in r["nonzero_by_class"].items():
        print(f"  {cls:<50} {n:>7}  ({100.0 * n / r['nonzero_total']:.2f}%)")
    print(f"  carried by the annotated SDF: {r['nonzero_retained']} of {r['nonzero_total']}")
    print(f"  of those, COND entries Icarus 13.0 applies as zero delay: {r['nonzero_retained_cond_discarded_by_simulator']}")
    if r["rename_is_pure_rewrite"]:
        print(f"  non-zero delays the simulator applies (plain IOPATHs + specify blocks): {r['nonzero_applied']} of {r['nonzero_total']}")
    tw = r["dropped_cond_nonzero_without_unconditional_twin"]
    print(f"dropped non-zero COND entries with no unconditional IOPATH twin: {tw['entries']} on {tw['arcs']} arc(s)")
    for arc, n in tw["by_arc"].items():
        print(f"  {arc}: {n}")
    dead = r["arcs_without_simulator_applied_delay"]
    if dead is None:
        print("simulator-applied coverage unavailable: the instance rename did not reconcile")
    else:
        print(f"arcs with no simulator-applied non-zero delay: {dead['entries']} non-zero entry(es) on {dead['arcs']} arc(s)")
        for arc, n in dead["by_arc"].items():
            print(f"  {arc}: {n}")
    if r["deferred"]:
        print(f"deferred file: {r['deferred']['entries']} entries, non-zero-delay {r['deferred']['nonzero']}")
    cov = r["baked_coverage"]
    if cov:
        print(f"baked entries by simulator coverage: {cov['observed_both_edges']} observed on both edges, "
              f"{cov['unobservable_both_edges']} unobservable on both (no input state propagates the arc), "
              f"{cov['unverified_edges']} unverified edge(s), {cov['unmatched_instances']} unmatched instance(s), "
              f"{cov['mismatches']} mismatch(es)")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("original")
    ap.add_argument("renamed")
    ap.add_argument("stages", nargs="+")
    ap.add_argument("--deferred")
    ap.add_argument("--baked")
    ap.add_argument("--bake-record", help="the bake.json sdf_cond_wrapper.py wrote for --baked")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.bake_record and not a.baked:
        ap.error("--bake-record requires --baked")
    try:
        r = account(a.original, a.renamed, a.stages, a.deferred, a.baked, a.bake_record)
    except (KeyError, TypeError, ValueError, OSError) as exc:
        print(f"sdf_account: {exc}", file=sys.stderr)
        return 3
    if a.json:
        print(json.dumps(r, indent=2, sort_keys=True))
    else:
        render(r)
    cov = r["baked_coverage"]
    ok = (r["rename_is_pure_rewrite"] and r["original_entries"] == r["chain_entries"] + r["baked_entries"]
          and r["delay_mismatches"] == 0 and r["invented_entries"] == 0 and r["unclassified_entries"] == 0
          and (cov is None or (cov["unverified_edges"] == 0 and cov["unmatched_instances"] == 0 and cov["mismatches"] == 0)))
    return 0 if ok else 3


if __name__ == "__main__":
    sys.exit(main())
