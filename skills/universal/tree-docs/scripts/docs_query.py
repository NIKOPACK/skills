#!/usr/bin/env python3
"""tree-docs query: the agent's entry point into a docs tree.

Read this instead of globbing `.tree-docs/` — the tree is built so that any
question has ONE answer page, and these subcommands find it.

    docs_query.py .tree-docs owner  src/auth/session.ts   # code path -> its ONE page
    docs_query.py .tree-docs find   "会话过期"              # full-text, ranked, with owners
    docs_query.py .tree-docs show   auth/session           # one page + its trust header
    docs_query.py .tree-docs path   auth/session           # trunk -> ... -> page (read in order)
    docs_query.py .tree-docs tree                          # whole tree w/ status + acceptance
    docs_query.py .tree-docs tree --full                   # + each leaf's capability & code
    docs_query.py .tree-docs module auth.session           # module id -> its ONE page

Every subcommand takes --json. `show` and `find` print a trust header
(status + human acceptance) first, so you never quote an unaccepted or
stale-accepted page as if it were settled fact.
"""

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import docs_registry as reg  # noqa: E402

MARK = {"accepted": "✓", "stale-accept": "!", "none": "·"}


def trust(p, ledger):
    state, entry = reg.accept_state(p, ledger)
    if state == "accepted":
        note = "human-accepted by %s on %s" % (entry["by"], entry["at"])
    elif state == "stale-accept":
        note = ("ACCEPTED THEN EDITED — %s signed off on %s, page changed since; "
                "treat as unverified" % (entry["by"], entry["at"]))
    else:
        note = "NOT human-accepted — agent-written, unreviewed"
    return state, "[%s] status: %s | %s" % (MARK[state], p["status"], note)


def load(root):
    pages, _ = reg.load_pages(root)
    return pages, reg.load_ledger(root)


def page_body(root, p):
    with open(os.path.join(root, p["path"]), encoding="utf-8") as f:
        text = f.read()
    m = reg.FM_RE.match(text)
    return text[m.end():] if m else text


# --------------------------------------------------------------------------

def cmd_owner(root, pages, ledger, args):
    target = os.path.normpath(args.value)
    hits = sorted(p for p in pages.values()
                  if any(os.path.normpath(c) == target for c in p["code"]))
    return _report_hits(root, hits, ledger, args, "no page owns %s" % args.value)


def cmd_module(root, pages, ledger, args):
    hits = sorted((p for p in pages.values() if args.value in p["owns"]),
                  key=lambda p: p["id"])
    return _report_hits(root, hits, ledger, args,
                        "no page owns module %r" % args.value)


def _report_hits(root, hits, ledger, args, empty_msg):
    hits = sorted(hits, key=lambda p: p["id"])
    if args.json:
        print(json.dumps({"owners": [
            dict(id=p["id"], path=p["path"], status=p["status"],
                 accepted=reg.accept_state(p, ledger)[0]) for p in hits]},
            indent=2, ensure_ascii=False))
        return 0 if len(hits) == 1 else 1
    if not hits:
        print(empty_msg)
        print("it is undocumented, or the owning page's `code:` does not list it")
        return 1
    if len(hits) > 1:
        print("AMBIGUOUS — claimed by: %s" % ", ".join(p["id"] for p in hits))
        print("single-source violated; pick one owner (references/single-source.md)")
        return 1
    p = hits[0]
    print("%s\n%s" % (os.path.join(root, p["path"]), trust(p, ledger)[1]))
    return 0


def cmd_find(root, pages, ledger, args):
    """Rank pages by term frequency, but always name the owning page first."""
    terms = [t for t in re.split(r"\s+", args.value.strip()) if t]
    scored = []
    for p in sorted(pages.values(), key=lambda x: x["id"]):
        body = page_body(root, p)
        low = body.lower()
        score = sum(low.count(t.lower()) for t in terms)
        if not score:
            continue
        # A leaf that owns the concept beats a branch that merely links to it.
        score += 5 if p["layer"] == "leaf" else 0
        line = next((l.strip() for l in body.splitlines()
                     if any(t.lower() in l.lower() for t in terms)), "")
        scored.append((score, p, line[:110]))
    scored.sort(key=lambda x: (-x[0], x[1]["id"]))
    scored = scored[:args.limit]

    if args.json:
        print(json.dumps({"hits": [
            dict(id=p["id"], path=p["path"], layer=p["layer"], score=s,
                 accepted=reg.accept_state(p, ledger)[0], excerpt=line)
            for s, p, line in scored]}, indent=2, ensure_ascii=False))
        return 0 if scored else 1
    if not scored:
        print("no page mentions %r" % args.value)
        return 1
    for s, p, line in scored:
        st = reg.accept_state(p, ledger)[0]
        print("%s %-28s %-7s  %s" % (MARK[st], p["id"], p["layer"], line))
    print("\nlegend: ✓ human-accepted   ! accepted-then-edited   · unreviewed")
    print("read the top leaf hit — it is the definition; the rest only link to it")
    return 0


def cmd_show(root, pages, ledger, args):
    p = pages.get(args.value)
    if not p:
        print("no such page: %s (try `find`)" % args.value, file=sys.stderr)
        return 2
    body = page_body(root, p)
    state, header = trust(p, ledger)
    if args.json:
        print(json.dumps(dict(id=p["id"], path=p["path"], layer=p["layer"],
                              status=p["status"], accepted=state, owns=p["owns"],
                              code=p["code"], body=body), indent=2, ensure_ascii=False))
        return 0
    print(header)
    print("owns: %s | code: %s" % (", ".join(p["owns"]) or "—", ", ".join(p["code"]) or "—"))
    print("-" * 72)
    print(body.rstrip())
    return 0


def cmd_path(root, pages, ledger, args):
    """Trunk -> ... -> page. Read in this order to get context before detail."""
    chain, pid, seen = [], args.value, set()
    while pid and pid in pages and pid not in seen:
        seen.add(pid)
        chain.append(pages[pid])
        pid = pages[pid]["parent"]
    chain.reverse()
    if not chain:
        print("no such page: %s" % args.value, file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps({"path": [dict(id=p["id"], path=p["path"], layer=p["layer"])
                                   for p in chain]}, indent=2, ensure_ascii=False))
        return 0
    for i, p in enumerate(chain):
        print("%s%s %-26s %s" % ("  " * i, MARK[reg.accept_state(p, ledger)[0]],
                                 p["id"], os.path.join(root, p["path"])))
    return 0


def cmd_tree(root, pages, ledger, args):
    kids = {}
    for p in pages.values():
        kids.setdefault(p["parent"], []).append(p)
    roots = [p for p in pages.values() if p["layer"] == "trunk"] or \
            [p for p in pages.values() if p["parent"] not in pages]
    out, flat = [], []

    def walk(p, depth):
        state = reg.accept_state(p, ledger)[0]
        flat.append(dict(id=p["id"], layer=p["layer"], status=p["status"],
                         accepted=state, owns=p["owns"], does=p["does"],
                         code=p["code"], depth=depth))
        if args.full:
            # Inspection view: everything needed to challenge the split without
            # opening a single page (see references/splitting-rules.md §8).
            out.append("%s%s %-24s %-6s %-9s %s" % (
                "  " * depth, MARK[state], p["id"], p["layer"], p["status"],
                ("owns=" + p["owns"][0]) if len(p["owns"]) == 1 else ""))
            if p["layer"] == "leaf":
                pad = "  " * depth + "    "
                flag = ""
                if not p["does"]:
                    flag = "   <-- NO does: — capability not stated"
                elif any(c in p["does"] for c in reg.CONJUNCTIONS):
                    flag = "   <-- conjunction: two capabilities?"
                out.append("%s能力: %s%s" % (pad, p["does"] or "(未声明)", flag))
                out.append("%s代码: %s" % (pad, ", ".join(p["code"]) or "(无)"))
        else:
            out.append("%s%s %-26s %-7s %-9s %s" % (
                "  " * depth, MARK[state], p["id"], p["layer"], p["status"],
                ("owns=" + p["owns"][0]) if len(p["owns"]) == 1 else ""))
        for c in sorted(kids.get(p["id"], []), key=lambda x: (x["layer"] != "branch", x["id"])):
            walk(c, depth + 1)

    for r in sorted(roots, key=lambda x: x["id"]):
        walk(r, 0)

    leaves = [f for f in flat if f["layer"] == "leaf"]
    acc = sum(1 for f in leaves if f["accepted"] == "accepted")
    stale = sum(1 for f in leaves if f["accepted"] == "stale-accept")
    if args.json:
        print(json.dumps({"tree": flat, "leaves": len(leaves),
                          "accepted": acc, "stale_accept": stale},
                         indent=2, ensure_ascii=False))
        return 0
    print("\n".join(out))
    print("\nleaves: %d   human-accepted: %d%s   pending: %d" % (
        len(leaves), acc, ("   stale-accept: %d" % stale) if stale else "",
        len(leaves) - acc))
    print("legend: ✓ human-accepted   ! accepted-then-edited   · unreviewed")
    if args.full:
        print("\n检查拆分时逐行问三句（references/splitting-rules.md §8）:")
        print("  1. 能力句里有\"和\"吗？        → 有则该拆成两个叶子")
        print("  2. 相邻能力会不会总是一起改？ → 会则该合并")
        print("  3. 能力句与代码路径对得上吗？ → 对不上则有一个是错的")
    return 0


COMMANDS = {"owner": cmd_owner, "module": cmd_module, "find": cmd_find,
            "show": cmd_show, "path": cmd_path, "tree": cmd_tree}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("root")
    ap.add_argument("command", choices=sorted(COMMANDS))
    ap.add_argument("value", nargs="?", default="")
    ap.add_argument("--limit", type=int, default=8, help="max hits for `find`")
    ap.add_argument("--full", action="store_true",
                    help="with `tree`: also show each leaf's capability + code paths "
                         "(the view for checking the split)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    root = args.root.rstrip("/")
    if not os.path.isdir(root):
        print("not a directory: %s" % root, file=sys.stderr)
        return 2
    if args.command != "tree" and not args.value:
        print("%s needs a value" % args.command, file=sys.stderr)
        return 2

    pages, ledger = load(root)
    if not pages:
        print("no pages with valid frontmatter under %s" % root, file=sys.stderr)
        return 2
    return COMMANDS[args.command](root, pages, ledger, args)


if __name__ == "__main__":
    sys.exit(main())
