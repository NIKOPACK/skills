#!/usr/bin/env python3
"""Sync all open-source upstream skills declared in manifest.json."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

IGNORED_NAMES = {".git", "__pycache__", ".DS_Store"}
IGNORED_SUFFIXES = (".pyc", ".pyo")


def run(cmd: list[str], cwd: Path | None = None) -> str:
    proc = subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    return proc.stdout.strip()


def iter_sync_skills(manifest: dict) -> list[dict]:
    items: list[dict] = []
    cats = manifest.get("categories", {})
    for skill in cats.get("universal", {}).get("skills", []):
        if "sync" in skill:
            items.append(skill)
    for group in cats.get("tool_specific", {}).values():
        for skill in group.get("skills", []):
            if "sync" in skill:
                items.append(skill)
    return items


def should_skip(rel_parts: tuple[str, ...]) -> bool:
    for part in rel_parts:
        if part in IGNORED_NAMES or part.endswith(IGNORED_SUFFIXES):
            return True
    return False


def dir_digest(root: Path) -> str:
    h = hashlib.sha256()
    if not root.exists():
        return ""
    files = sorted(
        p for p in root.rglob("*") if p.is_file() and not p.is_symlink()
    )
    for p in files:
        rel = p.relative_to(root)
        if should_skip(rel.parts):
            continue
        h.update(rel.as_posix().encode("utf-8"))
        h.update(b"\0")
        h.update(p.read_bytes())
        h.update(b"\0")
    return h.hexdigest()


def copy_clean_tree(src: Path, dst: Path) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True, exist_ok=True)
    for item in src.rglob("*"):
        rel = item.relative_to(src)
        if should_skip(rel.parts):
            continue
        target = dst / rel
        if item.is_symlink():
            continue
        if item.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        elif item.is_file():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, target)


def clone_upstream(
    repo_url: str, branch: str, subpaths: list[str], dest: Path
) -> str:
    needs_full = any(sp == "" for sp in subpaths)
    if needs_full:
        run(
            [
                "git",
                "clone",
                "--depth",
                "1",
                "--branch",
                branch,
                "--single-branch",
                repo_url,
                str(dest),
            ]
        )
    else:
        run(
            [
                "git",
                "clone",
                "--depth",
                "1",
                "--filter=blob:none",
                "--sparse",
                "--branch",
                branch,
                "--single-branch",
                repo_url,
                str(dest),
            ]
        )
        run(["git", "sparse-checkout", "set", *subpaths], cwd=dest)
    return run(["git", "rev-parse", "--short", "HEAD"], cwd=dest)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Check only; do not write files")
    parser.add_argument("--summary-file", type=Path, help="Write markdown summary of updated skills")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent.parent
    manifest_path = repo_root / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    skills = iter_sync_skills(manifest)

    grouped: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for skill in skills:
        sync_cfg = skill["sync"]
        grouped[(sync_cfg["repo"], sync_cfg.get("branch", "main"))].append(skill)

    updated: list[str] = []
    unchanged: list[str] = []

    with tempfile.TemporaryDirectory(prefix="skills-sync-") as tmp:
        tmp_path = Path(tmp)
        for idx, ((repo_url, branch), group_skills) in enumerate(grouped.items()):
            subpaths = [s["sync"].get("subpath", "").strip("/") for s in group_skills]
            clone_dir = tmp_path / f"repo-{idx}"
            sha = clone_upstream(repo_url, branch, subpaths, clone_dir)

            for skill, subpath in zip(group_skills, subpaths):
                src_dir = clone_dir / subpath if subpath else clone_dir
                skill_md = src_dir / "SKILL.md"
                if not skill_md.is_file():
                    raise RuntimeError(
                        f"Upstream {repo_url} ({subpath or '/'}) missing SKILL.md for {skill['name']}"
                    )

                dst_dir = repo_root / skill["path"]
                old_hash = dir_digest(dst_dir)
                new_hash = dir_digest(src_dir)
                if old_hash == new_hash:
                    unchanged.append(f"{skill['name']} ({sha})")
                    print(f"[up-to-date] {skill['name']} @ {sha}")
                else:
                    line = f"- {skill['name']} -> {repo_url.removesuffix('.git')} @ `{sha}`"
                    updated.append(line)
                    if args.dry_run:
                        print(f"[would-update] {skill['name']} @ {sha}")
                    else:
                        copy_clean_tree(src_dir, dst_dir)
                        print(f"[updated] {skill['name']} @ {sha}")

    if args.summary_file:
        body = "\n".join(updated) if updated else "No upstream skill changes."
        args.summary_file.write_text(body + "\n", encoding="utf-8")

    print(f"\nDone: {len(updated)} updated, {len(unchanged)} up-to-date.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
