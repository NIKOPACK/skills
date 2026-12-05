#!/usr/bin/env python3
"""tree-docs acceptance: record, revoke, and list HUMAN sign-off on doc pages.

Usage:
    python3 docs_accept.py .tree-docs --list
    python3 docs_accept.py .tree-docs --list --pending
    python3 docs_accept.py .tree-docs auth/session --by niko
    python3 docs_accept.py .tree-docs auth/session --by niko --note "对过并发那段"
    python3 docs_accept.py .tree-docs auth/session --revoke --by niko
    python3 docs_accept.py .tree-docs --diff auth/session   # what changed since sign-off

Acceptance is stored in `_accepted.json`, NOT in page frontmatter. Two reasons:
a page rewrite must not be able to carry its own sign-off along with it, and the
ledger binds each entry to a content hash — edit the page and the entry
degrades to `stale-accept` on the next `--check`.

An agent may run this on the user's behalf, but ONLY after the user has said
they accept that specific page, and it must pass `--by <the human>`. Recording
sign-off the user did not give makes the whole ledger worthless.
"""

import argparse
import datetime
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import docs_registry as reg  # noqa: E402

LEDGER = reg.ACCEPT_LEDGER


def read_ledger(root):
    path = os.path.join(root, LEDGER)
    if not os.path.isfile(path):
        return {"version": 1, "pages": {}}
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    data.setdefault("pages", {})
    return data


def write_ledger(root, data):
    with open(os.path.join(root, LEDGER), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False, sort_keys=True)
        f.write("\n")


def today():
    return datetime.date.today().isoformat()


def cmd_list(root, pages, ledger, only_pending, as_json):
    rows = []
    for p in sorted(pages.values(), key=lambda x: (x["layer"] != "leaf", x["id"])):
        state, entry = reg.accept_state(p, ledger)
        if only_pending and state == "accepted":
            continue
        rows.append({
            "id": p["id"], "layer": p["layer"], "status": p["status"],
            "accepted": state,
            "by": entry.get("by") if entry else None,
            "at": entry.get("at") if entry else None,
        })
    if as_json:
        print(json.dumps({"pages": rows}, indent=2, ensure_ascii=False))
        return 0
    if not rows:
        print("nothing pending — every page is accepted")
        return 0
    print("%-30s %-7s %-9s %-13s %s" % ("PAGE", "LAYER", "STATUS", "ACCEPTED", "BY / AT"))
    for r in rows:
        who = "%s %s" % (r["by"] or "", r["at"] or "") if r["by"] else ""
        print("%-30s %-7s %-9s %-13s %s" % (
            r["id"], r["layer"], r["status"], r["accepted"], who.strip()))
    leaves = [r for r in rows if r["layer"] == "leaf"]
    if leaves and only_pending:
        print("\n%d leaf page(s) awaiting human acceptance." % len(leaves))
        print("Only a human runs this — in Claude Code, prefix with `!`:")
        print("  ! python3 scripts/docs_accept.py %s <page-id> --by <you>" % root)
    return 0


def cmd_diff(root, pages, ledger, pid):
    p = pages.get(pid)
    if not p:
        print("no such page: %s" % pid, file=sys.stderr)
        return 2
    state, entry = reg.accept_state(p, ledger)
    if state == "none":
        print("%s has never been accepted" % pid)
        return 1
    if state == "accepted":
        print("%s is accepted and unchanged (by %s on %s)" % (pid, entry["by"], entry["at"]))
        return 0
    print("%s changed since %s accepted it on %s" % (pid, entry["by"], entry["at"]))
    print("  accepted hash: %s" % entry.get("hash"))
    print("  current hash:  %s" % p["hash"])
    commit = entry.get("commit")
    if commit:
        print("\nreview the drift:")
        print("  git diff %s -- %s" % (commit, os.path.join(root, p["path"])))
    else:
        print("\n(no commit recorded at acceptance time; compare manually)")
    return 1


def git_head(root):
    import subprocess
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root or ".",
                             capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout.strip() if out.returncode == 0 else None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("root")
    ap.add_argument("page", nargs="?", help="page id, e.g. auth/session")
    ap.add_argument("--by", help="the HUMAN accepting (required to accept/revoke)")
    ap.add_argument("--note", default="", help="what was checked")
    ap.add_argument("--revoke", action="store_true", help="withdraw acceptance")
    ap.add_argument("--list", action="store_true", help="acceptance status of every page")
    ap.add_argument("--pending", action="store_true", help="with --list: hide accepted pages")
    ap.add_argument("--diff", metavar="PAGE", help="show what changed since sign-off")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    root = args.root.rstrip("/")
    if not os.path.isdir(root):
        print("not a directory: %s" % root, file=sys.stderr)
        return 2

    pages, _ = reg.load_pages(root)
    data = read_ledger(root)
    ledger = data["pages"]

    if args.diff:
        return cmd_diff(root, pages, ledger, args.diff)
    if args.list or not args.page:
        return cmd_list(root, pages, ledger, args.pending, args.json)

    pid = args.page
    p = pages.get(pid)
    if not p:
        print("no such page: %s" % pid, file=sys.stderr)
        print("run with --list to see valid page ids", file=sys.stderr)
        return 2
    if not args.by:
        print("--by <name> is required: acceptance must name the human who gave it",
              file=sys.stderr)
        return 2

    if args.revoke:
        if pid not in ledger:
            print("%s was not accepted; nothing to revoke" % pid)
            return 0
        prev = ledger.pop(pid)
        write_ledger(root, data)
        print("revoked acceptance of %s (was %s on %s)" % (pid, prev.get("by"), prev.get("at")))
        return 0

    if p["status"] == "draft":
        print("refusing: %s is still status: draft — finish it before accepting" % pid,
              file=sys.stderr)
        return 1

    prev = ledger.get(pid)
    ledger[pid] = {"by": args.by, "at": today(), "hash": p["hash"], "note": args.note}
    commit = git_head(root)
    if commit:
        ledger[pid]["commit"] = commit
    write_ledger(root, data)

    verb = "re-accepted" if prev else "accepted"
    print("%s %s  by %s  on %s  (hash %s)" % (verb, pid, args.by, today(), p["hash"]))
    print("edit this page and the entry degrades to stale-accept on the next --check")
    return 0


if __name__ == "__main__":
    sys.exit(main())
