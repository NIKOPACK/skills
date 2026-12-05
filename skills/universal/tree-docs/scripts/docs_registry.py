#!/usr/bin/env python3
"""tree-docs registry: build `_registry.json` from page frontmatter, and check
the six tree invariants.

Usage:
    python3 docs_registry.py .tree-docs            # build _registry.json
    python3 docs_registry.py .tree-docs --check    # build + check, exit 1 on failure
    python3 docs_registry.py .tree-docs --check --json

Ownership lives ONLY in each page's YAML frontmatter. This script generates
`_registry.json` from it — never hand-write that file.

Human acceptance lives ONLY in `_accepted.json`, written by `docs_accept.py`.
It is deliberately NOT in frontmatter: a page rewrite must not be able to carry
its own acceptance along with it.

Checks:
  1. uniqueness  no two pages `owns` the same module id
  2. coverage    every module in _plan.md's Survey table has an owner
  3. links       every relative markdown link resolves to an existing page
  4. orphans     every page is reachable from the trunk
  5. shape       exactly one trunk; leaf owns exactly 1; depth <= 4;
                 declared `code:` paths exist; `refs:` matches body links
  6. accept      acceptance ledger entries still match page content hashes
"""

import argparse
import hashlib
import json
import os
import re
import sys

FM_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---\s*\r?\n", re.S)
# Markdown links that are not images, not absolute, not external, not anchors.
LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(\s*(?!https?:|mailto:|#|/)([^)\s#]+)")
# Survey table row in _plan.md: | auth.session | src/... | ... |
SURVEY_ROW_RE = re.compile(r"^\|\s*([A-Za-z_][\w.-]*)\s*\|")
MAX_DEPTH = 4
DOC_STATUSES = ("draft", "written", "verified")
ACCEPT_LEDGER = "_accepted.json"
# Leaves are split by capability, not by directory. These are the parts of
# references/splitting-rules.md a script can actually judge; the rest (does this
# capability sentence match the code?) is for a human reading `tree --full`.
CONJUNCTIONS = ("和", "以及", "顺便", "同时", "、", " and ", "&")
JUNK_DRAWER = ("utils", "util", "helpers", "helper", "common", "misc",
               "shared", "core", "base", "types", "constants", "const")
MAX_CODE_FILES = 8


def body_hash(body):
    """Stable hash of page body, insensitive to trailing/blank-line churn.

    Acceptance binds to this. Reformatting whitespace does not invalidate a
    human's sign-off; changing a word does.
    """
    norm = "\n".join(line.rstrip() for line in body.strip().splitlines())
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:12]


def load_ledger(root):
    """{page_id: {by, at, hash, note}} — written only by docs_accept.py."""
    path = os.path.join(root, ACCEPT_LEDGER)
    if not os.path.isfile(path):
        return {}
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (ValueError, OSError):
        return {}
    return data.get("pages", {}) if isinstance(data, dict) else {}



# --------------------------------------------------------------------------
# minimal frontmatter parsing (scalars + inline `[a, b]` lists only)
# --------------------------------------------------------------------------

def _scalar(raw):
    raw = raw.strip()
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in "\"'":
        raw = raw[1:-1]
    if raw in ("null", "~", ""):
        return None
    return raw


def parse_frontmatter(text):
    """Return (dict, ok). Only the subset the page contract specifies."""
    m = FM_RE.match(text)
    if not m:
        return {}, False
    data = {}
    key = None
    for line in m.group(1).splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.startswith((" ", "\t")) and key and line.lstrip().startswith("- "):
            data.setdefault(key, [])
            if isinstance(data[key], list):
                v = _scalar(line.lstrip()[2:])
                if v is not None:
                    data[key].append(v)
            continue
        if ":" not in line:
            continue
        key, _, raw = line.partition(":")
        key = key.strip()
        raw = raw.strip()
        if raw.startswith("[") and raw.endswith("]"):
            inner = raw[1:-1].strip()
            data[key] = [] if not inner else [
                v for v in (_scalar(p) for p in inner.split(",")) if v is not None
            ]
        elif raw == "":
            data[key] = []          # block list may follow, or genuinely empty
        else:
            data[key] = _scalar(raw)
    return data, True


def as_list(v):
    if v is None:
        return []
    return v if isinstance(v, list) else [v]


def normalize_ref(ref, from_id):
    """Coerce a `refs:` entry to a page id.

    The contract says `refs:` holds page ids and the body holds relative paths,
    but writers mix them up constantly. Accept `auth/token.md`, `./token`, and
    `../http/middleware.md` and resolve them all to the id, so the id/path
    confusion produces one precise warning instead of a pile of false "dead ref"
    noise.
    """
    r = (ref or "").strip()
    if r.endswith(".md"):
        r = r[:-3]
    if r.startswith("./") or r.startswith("../"):
        base = os.path.dirname(from_id)
        r = os.path.normpath(os.path.join(base, r)) if base else os.path.normpath(r)
        r = r.replace(os.sep, "/")
    if r.endswith("/index"):
        r = r[:-6]
    return r.lstrip("/")


# --------------------------------------------------------------------------
# loading
# --------------------------------------------------------------------------

def page_id_for(root, path):
    rel = os.path.relpath(path, root).replace(os.sep, "/")
    rel = rel[:-3] if rel.endswith(".md") else rel
    return "index" if rel == "index" else (rel[:-6] if rel.endswith("/index") else rel)


def load_pages(root):
    pages, problems = {}, []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not d.startswith((".", "_"))]
        for fn in sorted(filenames):
            if not fn.endswith(".md") or fn.startswith("_"):
                continue
            path = os.path.join(dirpath, fn)
            with open(path, encoding="utf-8") as f:
                text = f.read()
            fm, ok = parse_frontmatter(text)
            pid = page_id_for(root, path)
            if not ok:
                problems.append(("frontmatter", pid, "missing or malformed frontmatter"))
                continue
            body = text[FM_RE.match(text).end():]
            declared = fm.get("id")
            if declared and declared != pid:
                problems.append(
                    ("frontmatter", pid, "id: %r does not match path (expected %r)" % (declared, pid))
                )
            pages[pid] = {
                "id": pid,
                "path": os.path.relpath(path, root).replace(os.sep, "/"),
                "layer": fm.get("layer"),
                "status": fm.get("status") or "draft",
                "does": fm.get("does") or "",
                "owns": as_list(fm.get("owns")),
                "refs": as_list(fm.get("refs")),
                "code": as_list(fm.get("code")),
                "parent": fm.get("parent"),
                "updated": fm.get("updated"),
                "hash": body_hash(body),
                "links": resolve_links(root, path, body),
            }
    return pages, problems


def resolve_links(root, path, body):
    """Body links -> (target_page_id or None, raw) pairs."""
    out = []
    base = os.path.dirname(path)
    for raw in LINK_RE.findall(body):
        target = os.path.normpath(os.path.join(base, raw))
        if not target.endswith(".md"):
            for cand in (target + ".md", os.path.join(target, "index.md")):
                if os.path.isfile(cand):
                    target = cand
                    break
        out.append((page_id_for(root, target) if os.path.isfile(target) else None, raw))
    return out


def survey_modules(root):
    """Module ids from the Survey table of _plan.md. Empty if absent."""
    plan = os.path.join(root, "_plan.md")
    if not os.path.isfile(plan):
        return []
    with open(plan, encoding="utf-8") as f:
        lines = f.read().splitlines()
    mods, in_survey = [], False
    for line in lines:
        if line.startswith("## "):
            in_survey = line.strip().lower().startswith("## survey")
            continue
        if not in_survey:
            continue
        m = SURVEY_ROW_RE.match(line)
        if m and m.group(1) not in ("模块", "模块 id", "module", "id", "---"):
            mods.append(m.group(1))
    return mods


# --------------------------------------------------------------------------
# checks
# --------------------------------------------------------------------------

def accept_state(page, ledger):
    """Human-acceptance state of one page. Never derived from frontmatter.

    none         no ledger entry — nobody has signed off
    accepted     ledger hash matches current body
    stale-accept ledger entry exists but body changed since sign-off
    """
    entry = ledger.get(page["id"])
    if not entry:
        return "none", None
    return ("accepted" if entry.get("hash") == page["hash"] else "stale-accept"), entry


def check(root, pages, problems, ledger=None):
    ledger = load_ledger(root) if ledger is None else ledger
    errs = ["%s [%s] %s" % (kind, pid, msg) for kind, pid, msg in problems]
    warns = []

    # 1. uniqueness
    owners = {}
    for p in pages.values():
        for mod in p["owns"]:
            owners.setdefault(mod, []).append(p["id"])
    for mod, pids in sorted(owners.items()):
        if len(pids) > 1:
            errs.append("uniqueness: module %r owned by %s" % (mod, ", ".join(sorted(pids))))

    # 2. coverage
    uncovered = [m for m in survey_modules(root) if m not in owners]
    for m in uncovered:
        errs.append("coverage: module %r in Survey has no owning page" % m)

    # 3. links
    for p in pages.values():
        for target, raw in p["links"]:
            if target is None:
                errs.append("links: [%s] dead link -> %s" % (p["id"], raw))
            elif target not in pages:
                errs.append("links: [%s] -> %s (file exists, no valid frontmatter)" % (p["id"], raw))

    # 4. orphans (reachable from trunk via body links)
    trunks = [p["id"] for p in pages.values() if p["layer"] == "trunk"]
    if trunks:
        seen, stack = set(), [trunks[0]]
        while stack:
            pid = stack.pop()
            if pid in seen or pid not in pages:
                continue
            seen.add(pid)
            stack.extend(t for t, _ in pages[pid]["links"] if t)
        for pid in sorted(set(pages) - seen):
            errs.append("orphan: [%s] not reachable from trunk %r" % (pid, trunks[0]))

    # 5. shape
    if len(trunks) == 0:
        errs.append("shape: no page with layer: trunk")
    elif len(trunks) > 1:
        errs.append("shape: %d trunks (%s); exactly one allowed" % (len(trunks), ", ".join(sorted(trunks))))
    for p in sorted(pages.values(), key=lambda x: x["id"]):
        pid, layer = p["id"], p["layer"]
        if layer not in ("trunk", "branch", "leaf"):
            errs.append("shape: [%s] layer must be trunk|branch|leaf, got %r" % (pid, layer))
        if layer == "leaf" and len(p["owns"]) != 1:
            errs.append("shape: [%s] leaf must own exactly 1 module, owns %d" % (pid, len(p["owns"])))
        if layer in ("trunk", "branch") and p["owns"]:
            warns.append("shape: [%s] %s owns %s — ownership belongs on leaves" % (pid, layer, p["owns"]))
        depth = 0 if pid == "index" else pid.count("/") + 1
        if depth > MAX_DEPTH:
            errs.append("shape: [%s] depth %d exceeds max %d" % (pid, depth, MAX_DEPTH))
        # `parent` is load-bearing: docs_query builds tree/path from it alone.
        # A missing one leaves the page unreachable by retrieval even when every
        # other check is green, so this is FAIL, not WARN.
        if layer == "trunk":
            if p["parent"] is not None:
                errs.append("shape: [%s] trunk must have parent: null, got %r" % (pid, p["parent"]))
        elif not p["parent"]:
            errs.append("shape: [%s] missing parent: — retrieval builds the tree from it" % pid)
        elif p["parent"] not in pages:
            errs.append("shape: [%s] parent %r is not an existing page" % (pid, p["parent"]))
        for c in p["code"]:
            if not os.path.exists(os.path.join(root, "..", c)) and not os.path.exists(c):
                errs.append("shape: [%s] code path does not exist: %s" % (pid, c))
        body_refs = {t for t, _ in p["links"] if t}
        # `refs:` takes page ids; the body takes relative paths. Writers routinely
        # confuse the two, so normalize before comparing and say so explicitly —
        # otherwise every malformed entry surfaces as a misleading "no link to it".
        for r in p["refs"]:
            norm = normalize_ref(r, pid)
            if norm != r and norm in body_refs:
                warns.append("shape: [%s] refs entry %r should be the page id %r "
                             "(no .md, no ./ or ../)" % (pid, r, norm))
            elif norm not in body_refs:
                warns.append("shape: [%s] refs lists %r but body has no link to it" % (pid, r))
        norm_refs = {normalize_ref(r, pid) for r in p["refs"]}
        for r in sorted(body_refs - norm_refs):
            warns.append("shape: [%s] links to %r but refs does not list it" % (pid, r))
        if p["status"] not in DOC_STATUSES:
            errs.append("shape: [%s] status must be one of %s, got %r"
                        % (pid, "|".join(DOC_STATUSES), p["status"]))

    # A parent cycle silently truncates `docs_query.py path`, so name it here.
    for pid in sorted(pages):
        seen, cur = set(), pid
        while cur in pages and cur not in seen:
            seen.add(cur)
            cur = pages[cur]["parent"]
        if cur in seen:
            errs.append("shape: [%s] parent chain forms a cycle" % pid)

    # 5b. split — leaves are one capability each (references/splitting-rules.md).
    # Only the mechanically checkable parts live here; judging whether the
    # capability sentence is honest is what `tree --full` is for.
    for p in sorted(pages.values(), key=lambda x: x["id"]):
        if p["layer"] != "leaf":
            continue
        pid, does = p["id"], (p["does"] or "").strip()
        if not does:
            errs.append("split: [%s] leaf has no `does:` — state the one capability "
                        "it owns, as a verb phrase" % pid)
        else:
            hit = [c for c in CONJUNCTIONS if c in does]
            if hit:
                warns.append("split: [%s] `does:` contains %r — two capabilities in one "
                             "leaf? (%s)" % (pid, hit[0].strip(), does))
        leaf_name = pid.rsplit("/", 1)[-1].lower()
        mod_names = [m.rsplit(".", 1)[-1].lower() for m in p["owns"]]
        for junk in JUNK_DRAWER:
            if leaf_name == junk or junk in mod_names:
                warns.append("split: [%s] %r is a junk-drawer name, not a capability — "
                             "reassign its contents to the capabilities that use them"
                             % (pid, junk))
                break
        if len(p["code"]) > MAX_CODE_FILES:
            warns.append("split: [%s] `code:` lists %d files (>%d) — capability may be "
                         "too big; look for sub-capabilities"
                         % (pid, len(p["code"]), MAX_CODE_FILES))

    # 6. accept — the ledger must still describe the pages it signed off on
    for pid in sorted(ledger):
        if pid not in pages:
            errs.append("accept: ledger has %r but no such page (renamed or deleted?)" % pid)
    for p in sorted(pages.values(), key=lambda x: x["id"]):
        state, entry = accept_state(p, ledger)
        if state == "stale-accept":
            warns.append("accept: [%s] changed since %s accepted it on %s — needs re-acceptance"
                         % (p["id"], entry.get("by", "?"), entry.get("at", "?")))
        elif state == "none" and p["status"] == "verified":
            warns.append("accept: [%s] status: verified but nobody has accepted it" % p["id"])

    return errs, warns, uncovered, owners


# --------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("root", help="docs tree root, e.g. .tree-docs")
    ap.add_argument("--check", action="store_true", help="run the six checks; exit 1 on error")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument("--no-write", action="store_true", help="do not write _registry.json")
    args = ap.parse_args()

    root = args.root.rstrip("/")
    if not os.path.isdir(root):
        print("not a directory: %s" % root, file=sys.stderr)
        return 2

    pages, problems = load_pages(root)
    ledger = load_ledger(root)
    errs, warns, uncovered, owners = check(root, pages, problems, ledger)

    def entry(p):
        state, acc = accept_state(p, ledger)
        d = {k: v for k, v in p.items() if k != "links"}
        d["accepted"] = state
        d["accepted_by"] = acc.get("by") if acc else None
        d["accepted_at"] = acc.get("at") if acc else None
        return d

    leaves = [p for p in pages.values() if p["layer"] == "leaf"]
    registry = {
        "root": root,
        "pages": {pid: entry(p) for pid, p in sorted(pages.items())},
        "owners": {m: pids[0] for m, pids in sorted(owners.items()) if len(pids) == 1},
        "code_index": {
            c: p["id"] for p in sorted(pages.values(), key=lambda x: x["id"]) for c in p["code"]
        },
        "leaf_progress": {
            "total": len(leaves),
            "verified": sum(1 for p in leaves if p["status"] == "verified"),
            "accepted": sum(1 for p in leaves if accept_state(p, ledger)[0] == "accepted"),
            "stale_accept": sum(1 for p in leaves if accept_state(p, ledger)[0] == "stale-accept"),
        },
    }
    if not args.no_write:
        with open(os.path.join(root, "_registry.json"), "w", encoding="utf-8") as f:
            json.dump(registry, f, indent=2, ensure_ascii=False, sort_keys=True)
            f.write("\n")

    if args.json:
        print(json.dumps(
            {"pages": len(pages), "modules": len(owners), "uncovered": uncovered,
             "leaf_progress": registry["leaf_progress"],
             "errors": errs, "warnings": warns},
            indent=2, ensure_ascii=False))
    else:
        lp = registry["leaf_progress"]
        print("pages: %d   modules owned: %d" % (len(pages), len(owners)))
        print("leaves: %d   verified: %d   human-accepted: %d%s" % (
            lp["total"], lp["verified"], lp["accepted"],
            ("   stale-accept: %d" % lp["stale_accept"]) if lp["stale_accept"] else ""))
        for w in warns:
            print("  WARN  %s" % w)
        for e in errs:
            print("  FAIL  %s" % e)
        if args.check and not errs:
            print("  OK    all six checks pass")

    return 1 if (args.check and errs) else 0


if __name__ == "__main__":
    sys.exit(main())
