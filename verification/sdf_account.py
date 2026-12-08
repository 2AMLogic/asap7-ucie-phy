#!/usr/bin/env python3
"""Account for every SDF delay entry across klt's normalization chain (issue #274; stdlib only).

    python3 -I verification/sdf_account.py ORIGINAL.sdf RENAMED.sdf STAGE.sdf... [--deferred FILE]

ORIGINAL is the committed SDF, RENAMED the chain's first intermediate (klt_sdf_renamed.sdf) and
each STAGE a later cumulative intermediate, in chain order. Every stage file is the whole SDF as it
stands after one normalization pass, so an entry's class is the first stage that no longer carries
it; entries moved into the deferred file are reported as their own class, and an entry that is absent
from the final stage without the deferred file to land in is `absent:` and fails the run. Entries are
matched on (celltype, instance, kind, from, to, condition) plus an occurrence ordinal, never on delay
text, so a stage that rewrote a delay is reported as a mismatch rather than silently counted as a drop.
Exit 0 iff every entry is classified and the chain reconciles (no delay mismatch, no entry a stage
invented, no `absent:` entry, RENAMED a pure identifier rewrite of ORIGINAL)."""
import argparse
import json
import re
import sys
from collections import Counter, OrderedDict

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
    """Yield ((celltype, instance, kind, from, to, cond), numbers) per IOPATH / INTERCONNECT entry."""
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
                    yield (ctype, inst, "IOPATH", ent[1], ent[2], None), numbers(ent)
                elif head(ent) == "COND":
                    for sub in ent[2:]:
                        if isinstance(sub, list) and head(sub) == "IOPATH":
                            yield (ctype, inst, "IOPATH", sub[1], sub[2], canon(ent[1])), numbers(sub)
                elif head(ent) == "INTERCONNECT":
                    yield (ctype, inst, "INTERCONNECT", ent[1], ent[2], None), numbers(ent)


def load(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        tree = parse(tokenize(fh.read()))
    idx = OrderedDict()
    seen = Counter()
    for key, nums in walk_entries(tree):
        n = seen[key]
        seen[key] += 1
        idx[(key, n)] = tuple(nums)
    return idx


def nonzero(nums):
    return any(abs(x) > 0.0 for x in nums)


def rename_is_pure_rewrite(original, renamed):
    """RENAMED may respell instance names, hence also INTERCONNECT endpoints (which name instances)."""
    out = []
    for idx in (original, renamed):
        ms = Counter()
        for (key, _), nums in idx.items():
            ct, _inst, kind, src, dst, cond = key
            ports = (src, dst) if kind == "IOPATH" else (None, None)
            ms[(ct, kind, ports[0], ports[1], cond, nums)] += 1
        out.append(ms)
    return out[0] == out[1]


def account(original, renamed, stages, deferred=None):
    orig = load(original)
    base = load(renamed)
    stage_idx = [load(p) for p in stages]
    def_idx = load(deferred) if deferred else OrderedDict()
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

    mismatches = 0
    for a, b in zip([base] + stage_idx, stage_idx):
        mismatches += sum(1 for k, nums in b.items() if k in a and a[k] != nums)
    if deferred:
        mismatches += sum(1 for k, nums in def_idx.items() if k in base and base[k] != nums)
    invented = sum(sum(1 for k in idx if k not in base) for idx in stage_idx + [def_idx])
    unclassified = sum(1 for cls in classes.values() if cls.startswith("absent:"))

    per = OrderedDict()
    for k, cls in classes.items():
        (ct, _inst, kind, src, dst, cond), _ = k
        form = "plain" if cond is None else ("COND-expr" if cond.startswith("(") else "COND-simple")
        row = per.setdefault((kind, form, cls), Counter())
        row["count"] += 1
        row["nonzero" if nonzero(base[k]) else "zero"] += 1

    nz_total = sum(1 for k in base if nonzero(base[k]))
    nz_by_class = Counter()
    for k, cls in classes.items():
        if nonzero(base[k]):
            nz_by_class[cls] += 1

    plain_safe = {(k[0][0], k[0][3], k[0][4]) for k in stage_idx[-1] if k[0][2] == "IOPATH" and k[0][5] is None}
    no_twin = Counter()
    for k, cls in classes.items():
        (ct, _inst, kind, src, dst, cond), _ = k
        if kind == "IOPATH" and cond is not None and cls.startswith("dropped:") and nonzero(base[k]):
            if (ct, src, dst) not in plain_safe:
                no_twin[(ct, src, dst)] += 1

    return {
        "rename_is_pure_rewrite": rename_is_pure_rewrite(orig, base),
        "original_entries": len(orig),
        "chain_entries": len(base),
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
        "dropped_cond_nonzero_without_unconditional_twin": {"arcs": len(no_twin), "entries": sum(no_twin.values()),
                                                            "by_arc": {"%s %s->%s" % a: n for a, n in sorted(no_twin.items())}},
        "deferred": {"entries": len(def_idx), "nonzero": sum(1 for v in def_idx.values() if nonzero(v))} if deferred else None,
    }


def render(r):
    print(f"rename pass is a pure identifier rewrite of the original: {r['rename_is_pure_rewrite']}")
    print(f"entries: original {r['original_entries']}, chain baseline {r['chain_entries']}; "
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
    tw = r["dropped_cond_nonzero_without_unconditional_twin"]
    print(f"dropped non-zero COND entries with no unconditional IOPATH twin: {tw['entries']} on {tw['arcs']} arc(s)")
    for arc, n in tw["by_arc"].items():
        print(f"  {arc}: {n}")
    if r["deferred"]:
        print(f"deferred file: {r['deferred']['entries']} entries, non-zero-delay {r['deferred']['nonzero']}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("original")
    ap.add_argument("renamed")
    ap.add_argument("stages", nargs="+")
    ap.add_argument("--deferred")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    r = account(a.original, a.renamed, a.stages, a.deferred)
    if a.json:
        print(json.dumps(r, indent=2, sort_keys=True))
    else:
        render(r)
    ok = (r["rename_is_pure_rewrite"] and r["original_entries"] == r["chain_entries"]
          and r["delay_mismatches"] == 0 and r["invented_entries"] == 0 and r["unclassified_entries"] == 0)
    return 0 if ok else 3


if __name__ == "__main__":
    sys.exit(main())
