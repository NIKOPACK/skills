#!/usr/bin/env python3
"""tree-docs status: writing progress, uncovered modules, pages awaiting human
acceptance, next page to write, and staleness vs code.

Usage:
    python3 docs_status.py .tree-docs
    python3 docs_status.py .tree-docs --stale
    python3 docs_status.py .tree-docs --json

For "which page owns this code path?" use `docs_query.py owner <path>` — that is
the retrieval entry point and it prints the trust header too.

Reads `_plan.md`'s ``` block under `## Tree` for planned state, and page
frontmatter (via docs_registry) for what actually exists on disk.
"""

import argparse
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import docs_registry as reg  # noqa: E402

import re  # noqa: E402

STATUSES = "surveyed|planned|confirmed|writing|written|verified|skipped"
# `[leaf] auth/session.md  owns=auth.session   [written]` — last bracket wins.
NODE_RE = re.compile(
    r"^[\s│├└─|+`\\-]*"
    r"\[(?P<layer>trunk|branch|leaf)\]\s+"
    r"(?P<path>\S+\.md)"
    r"(?P<mid>.*?)"
    r"\[\s*(?P<status>" + STATUSES + r")\s*\]"
    r"(?P<rest>(?:(?!\[\s*(?:" + STATUSES + r")\s*\]).)*)$"
)
OWNS_RE = re.compile(r"owns\s*[:=]\s*([\w.-]+)")
AXIS_RE = re.compile(r"axis\s*[:=]\s*([\w-]+)")
TBD_RE = re.compile(r"^[\s│├└─|+`\\-]*children:\s*TBD\s*$", re.I)
# A line in the Tree block that looks like a node but parses as none is a
# silent-drop hazard: it would vanish from counts and from next_up.
NODEISH_RE = re.compile(r"^[\s│├└─|+`\\-]*\[(trunk|branch|leaf)\]")
ORDER = ["surveyed", "planned", "confirmed", "writing", "written", "verified", "skipped"]
# `skipped` is terminal-by-decision: it is never "next to write".
TERMINAL = ("verified", "skipped")


def parse_plan(root):
    """Nodes declared in _plan.md's ## Tree block, in file order.

    Returns (nodes, error, malformed). `malformed` holds node-looking lines that
    failed to parse — surfacing them beats dropping a node silently.
    """
    plan = os.path.join(root, "_plan.md")
    if not os.path.isfile(plan):
        return [], "no _plan.md", []
    with open(plan, encoding="utf-8") as f:
        lines = f.read().splitlines()

    in_tree = in_block = False
    nodes, last, malformed = [], None, []
    for line in lines:
        if line.startswith("## "):
            in_tree = line.strip().lower().startswith("## tree")
            in_block = False
            continue
        if not in_tree:
            continue
        if line.lstrip().startswith("```"):
            in_block = not in_block
            continue
        if not in_block:
            continue
        if TBD_RE.match(line):
            if last is not None:
                last["expanded"] = False
            continue
        m = NODE_RE.match(line)
        if not m:
            if NODEISH_RE.match(line):
                malformed.append(line.strip())
            continue
        meta = m.group("mid") + m.group("rest")
        owns = OWNS_RE.search(meta)
        axis = AXIS_RE.search(meta)
        last = {
            "path": m.group("path"),
            "layer": m.group("layer"),
            "status": m.group("status"),
            "owns": owns.group(1) if owns else None,
            "axis": axis.group(1) if axis else None,
            "expanded": True,
        }
        nodes.append(last)
    return nodes, None, malformed


def git_mtime(path):
    """Unix seconds of the last commit touching `path`, or None."""
    try:
        out = subprocess.run(
            ["git", "log", "-1", "--format=%ct", "--", path],
            capture_output=True, text=True, timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    val = out.stdout.strip()
    return int(val) if out.returncode == 0 and val.isdigit() else None


def stale_pages(root, pages):
    """Pages whose owned code changed more recently than the page itself.

    Candidates only — a typo fix does not require a doc update.
    """
    out = []
    for p in sorted(pages.values(), key=lambda x: x["id"]):
        page_t = git_mtime(os.path.join(root, p["path"]))
        if page_t is None:
            continue
        newer = []
        for c in p["code"]:
            code_t = git_mtime(c)
            if code_t and code_t > page_t:
                newer.append(c)
        if newer:
            out.append({"id": p["id"], "code": newer})
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("root")
    ap.add_argument("--stale", action="store_true",
                    help="pages whose owned code changed more recently (git mtime)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    root = args.root.rstrip("/")
    if not os.path.isdir(root):
        print("not a directory: %s" % root, file=sys.stderr)
        return 2

    pages, problems = reg.load_pages(root)
    ledger = reg.load_ledger(root)
    _, _, uncovered, owners = reg.check(root, pages, problems, ledger)
    nodes, plan_err, malformed = parse_plan(root)

    if args.stale:
        st = stale_pages(root, pages)
        if args.json:
            print(json.dumps({"stale": st}, indent=2, ensure_ascii=False))
        elif not st:
            print("no stale candidates")
        else:
            print("stale candidates (code newer than page — verify, do not auto-rewrite):")
            for s in st:
                print("  %-28s <- %s" % (s["id"], ", ".join(s["code"])))
        return 0

    counts = {s: 0 for s in ORDER}
    for n in nodes:
        counts[n["status"]] = counts.get(n["status"], 0) + 1
    unexpanded = [n for n in nodes if not n["expanded"]]
    # Next to write: confirmed and expanded, in plan order.
    next_up = [n for n in nodes if n["status"] == "confirmed" and n["expanded"]]
    # The confirmation gate: `planned` means drafted but NOT yet signed off by the
    # user, so it must not be expanded further or written. Surfacing this is what
    # makes "every level is user-confirmed" survive a context compaction.
    awaiting_confirm = [n for n in nodes if n["status"] == "planned"]

    leaves = [p for p in sorted(pages.values(), key=lambda x: x["id"])
              if p["layer"] == "leaf"]
    accept = {}
    for p in leaves:
        accept.setdefault(reg.accept_state(p, ledger)[0], []).append(p["id"])
    awaiting = [p["id"] for p in leaves
                if reg.accept_state(p, ledger)[0] != "accepted"
                and p["status"] != "draft"]

    if args.json:
        print(json.dumps({
            "plan_error": plan_err, "counts": counts,
            "malformed_plan_lines": malformed,
            "pages_on_disk": len(pages), "modules_owned": len(owners),
            "uncovered": uncovered,
            "unexpanded": [n["path"] for n in unexpanded],
            "awaiting_confirmation": [n["path"] for n in awaiting_confirm],
            "next": [n["path"] for n in next_up],
            "leaves": len(leaves),
            "accepted": len(accept.get("accepted", [])),
            "stale_accept": accept.get("stale-accept", []),
            "awaiting_acceptance": awaiting,
        }, indent=2, ensure_ascii=False))
        return 0

    if plan_err:
        print("plan: %s" % plan_err)
    else:
        print("plan nodes: %d   %s" % (
            len(nodes), "  ".join("%s=%d" % (s, counts[s]) for s in ORDER if counts[s])))
    print("pages on disk: %d   modules owned: %d" % (len(pages), len(owners)))
    if leaves:
        print("leaves: %d   human-accepted: %d   awaiting acceptance: %d" % (
            len(leaves), len(accept.get("accepted", [])), len(awaiting)))

    if malformed:
        print("\nWARN: %d line(s) in ## Tree look like nodes but did not parse —" % len(malformed))
        print("they are NOT counted anywhere. Fix the status bracket:")
        for line in malformed:
            print("  %s" % line)
        print("valid: %s" % " | ".join(ORDER))

    if uncovered:
        print("\nuncovered modules (in Survey, no owning page):")
        for m in uncovered:
            print("  %s" % m)
    if accept.get("stale-accept"):
        print("\naccepted then edited — needs re-acceptance by a human:")
        for pid in accept["stale-accept"]:
            print("  %s" % pid)
    if awaiting:
        print("\nawaiting human acceptance (%d):" % len(awaiting))
        for pid in awaiting:
            print("  %s" % pid)
        print("only a human runs this — prefix with `!` in Claude Code:")
        print("  ! python3 scripts/docs_accept.py %s <page-id> --by <you>" % root)
    if awaiting_confirm:
        print("\nBLOCKED — drafted but NOT yet confirmed by the user (%d):"
              % len(awaiting_confirm))
        for n in awaiting_confirm:
            print("  [%s] %s" % (n["layer"], n["path"]))
        print("show the user this level's functional breakdown and get a yes")
        print("before expanding it further or writing any page.")
    if unexpanded:
        print("\nnot yet planned (children: TBD) — needs PLAN + user confirmation:")
        for n in unexpanded:
            print("  [%s] %s" % (n["layer"], n["path"]))
    if next_up:
        print("\nnext to write (confirmed):")
        for n in next_up:
            print("  [%s] %-32s %s" % (
                n["layer"], n["path"], ("owns=" + n["owns"]) if n["owns"] else ""))
    elif not unexpanded and not awaiting_confirm and nodes:
        print("\nnothing confirmed and pending — plan the next level, or run --check")
    return 0


if __name__ == "__main__":
    sys.exit(main())
