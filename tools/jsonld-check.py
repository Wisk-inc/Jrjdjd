#!/usr/bin/env python3
"""Check every page's JSON-LD against the schema.org vocabulary. Run it from the repo root:

  npm pack schema-dts && tar -xzf schema-dts-*.tgz        (once, anywhere outside the repo)
  python3 -I tools/jsonld-check.py <path to package/dist/schema.d.ts> [-v] [path-prefix ...]

It reports properties that a node's type does not have, types that do not exist, and typed values outside a
property's expected types. The vocabulary comes from schema-dts' schema.d.ts, which is read as text and
never run. tools/seo-audit.py checks what Google requires on top of the vocabulary.
"""
import json, re, sys
from collections import defaultdict
from pathlib import Path

args = [a for a in sys.argv[1:] if a != "-v"]
VERBOSE = "-v" in sys.argv
DTS = Path(args[0]).read_text(encoding="utf-8")
PREFIXES = args[1:]

base_parents = {}            # XBase -> [YBase, ...]
base_props = defaultdict(dict)   # XBase -> {prop: [range types]}
leaf_base = {}               # X -> XBase (or the base it extends)
children = defaultdict(set)  # X -> direct subtypes
stringy = set()              # types whose values may be plain strings
cur = None
for line in DTS.splitlines():
    m = re.match(r"interface (\w+Base) extends (.+?) \{", line)
    if m:
        cur = m.group(1)
        base_parents[cur] = [p.strip() for p in re.split(r",\s*", m.group(2)) if p.strip().endswith("Base")]
        continue
    m = re.match(r"export interface (\w+)Leaf extends (\w+Base)", line)
    if m:
        leaf_base[m.group(1)] = m.group(2); cur = None; continue
    if line.startswith("}"):
        cur = None; continue
    if cur:
        m = re.match(r'\s+"(\w+)"\?: SchemaValue<(.+), "\w+">;', line)
        if m:
            base_props[cur][m.group(1)] = [t.strip() for t in m.group(2).split("|")]
        continue
    m = re.match(r"export type (\w+) = (.+);", line)
    if m:
        name, rhs = m.group(1), m.group(2)
        parts = [p.strip() for p in rhs.split("|")]
        if any(p in ("string", "number", "boolean") or p.startswith(("`", '"')) for p in parts):
            stringy.add(name)
        for p in parts:
            if re.fullmatch(r"\w+", p) and not p.endswith("Leaf") and p not in ("string", "number", "boolean"):
                children[name].add(p)

def props_of(type_name):
    """Every property a type has, with its expected types, through its ancestors."""
    out = {}
    seen = set()
    stack = [leaf_base.get(type_name)]
    while stack:
        b = stack.pop()
        if not b or b in seen: continue
        seen.add(b)
        for k, v in base_props.get(b, {}).items(): out.setdefault(k, v)
        stack += base_parents.get(b, [])
    return out

def descendants(t, seen=None):
    seen = seen if seen is not None else set()
    if t in seen: return seen
    seen.add(t)
    for c in children.get(t, ()): descendants(c, seen)
    return seen

DATATYPES = {"Text", "URL", "Date", "DateTime", "Time", "Number", "Integer", "Float", "Boolean", "CssSelectorType",
             "XPathType", "PronounceableText"}
find = defaultdict(list)

def check(node, page, where=""):
    if isinstance(node, list):
        for x in node: check(x, page, where)
        return
    if not isinstance(node, dict): return
    types = node.get("@type")
    types = types if isinstance(types, list) else ([types] if types else [])
    known = [t for t in types if t in leaf_base]
    for t in types:
        if t not in leaf_base: find[f"type {t} is not in schema.org"].append((page, where))
    allowed = {}
    for t in known:
        for k, v in props_of(t).items(): allowed.setdefault(k, []); allowed[k] = sorted(set(allowed[k]) | set(v))
    label = "+".join(types) if types else "(untyped)"
    for k, v in node.items():
        if k.startswith("@"):
            if k == "@graph": check(v, page, where)
            continue
        if types and known and k not in allowed:
            find[f"{label} has no property {k}"].append((page, str(node.get("@id") or node.get("name") or "")[:70]))
            check(v, page, f"{label}.{k}")
            continue
        rng = allowed.get(k, [])
        ok_types = set()
        for r in rng: ok_types |= descendants(r)
        vals = v if isinstance(v, list) else [v]
        for x in vals:
            if isinstance(x, dict):
                xt = x.get("@type")
                xt = xt if isinstance(xt, list) else ([xt] if xt else [])
                if xt and rng and not (set(xt) & ok_types) and not any(t in ("Role",) for t in xt):
                    find[f"{label}.{k} expects {' or '.join(r for r in rng if r != 'IdReference')}, got {'+'.join(xt)}"].append((page, str(x.get("name") or x.get("@id") or "")[:60]))
                if not xt and set(x) - {"@id"} and types:
                    find[f"{label}.{k} holds an untyped object"].append((page, str(x)[:70]))
            elif isinstance(x, (str, int, float, bool)) and rng and types and known:
                if isinstance(x, str) and re.match(r"https?://", x): continue      # an address stands for the thing
                if not any(r in DATATYPES or r in stringy for r in rng):
                    find[f"{label}.{k} expects {' or '.join(r for r in rng if r != 'IdReference')}, got plain text"].append((page, str(x)[:60]))
        check(v, page, f"{label}.{k}")

n_pages = n_blocks = 0
for f in sorted(Path(".").rglob("*.html")):
    p = f.as_posix()
    if any(p.startswith(s) for s in ("node_modules/", "tools/", ".git/", "netlify/", "api/")): continue
    if PREFIXES and not any(p.startswith(x) for x in PREFIXES): continue
    n_pages += 1
    for raw in re.findall(r'<script type="application/ld\+json">(.*?)</script>', f.read_text(encoding="utf-8"), re.S):
        n_blocks += 1
        try: data = json.loads(raw)
        except Exception as e:
            find["does not parse"].append((p, str(e)[:80])); continue
        check(data, p)

print(f"{n_pages} pages, {n_blocks} JSON-LD blocks, {len(leaf_base)} schema.org types known\n")
for k in sorted(find, key=lambda k: -len(find[k])):
    items = find[k]
    pages = sorted({a for a, _ in items})
    print(f"== {k}: {len(items)} on {len(pages)} pages")
    for a, b in (items if VERBOSE else items[:5]): print(f"     {a}  {b}")
if not find: print("nothing found")
sys.exit(1 if find else 0)
