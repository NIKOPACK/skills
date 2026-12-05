---
name: code-review
description: Review a branch, PR, or uncommitted changes for bugs, regressions, and compliance with repository standards and the requested spec.
---

# Code Review

## Establish the review scope

Inspect Git status and the user's target before choosing a diff:

- PR or branch: resolve both the requested base and review head from the PR metadata or named branch. Use `git diff <base>...<review-head>` and record both revisions; use `HEAD` only when it is the intended review head. If objects are missing, fetch the required refs without replacing the working tree.
- Staged changes: use `git diff --cached`.
- All uncommitted changes: use `git diff HEAD` for tracked files and inspect relevant untracked files from Git status separately.
- Unstaged changes only: use `git diff` and clarify inclusion of untracked files if it affects the request.

Validate refs and report an empty diff accurately. Ask for a base only when it cannot be reliably determined from the request or repository metadata. Preserve the working tree; review does not imply implementation or permission to publish comments.

## Review two perspectives

Read applicable repository instructions and relevant standards. Use a supplied spec, issue, or task description to check intended behavior. If no spec is available, continue the bug/regression review and state the resulting limit on requirement coverage; do not initialize an issue tracker just to review code.

- **Standards and correctness:** trace changed behavior through callers, dependencies, and tests. Check concrete failures, compatibility, data integrity, duplicated authority, hidden error handling, and documented conventions. Skip formatting already enforced by tooling and avoid speculative design complaints.
- **Spec:** check requested behavior, missing cases, unintended additions, and the evidence that tests exercise the intended contract.

For substantial independent review work, use available read-only subagents when authorized. Supply the exact scope, relevant sources, and expected evidence. Review directly when delegation adds no value or is unavailable.

## Report

Verify candidate findings against the current diff and surrounding code. Deduplicate overlapping findings and prioritize by impact. For each actionable finding, provide the affected line, the concrete trigger, the consequence, and the relevant requirement or invariant. Label documented violations separately from design judgments and preserve which perspective produced each finding.

If there are no actionable findings, say so and identify material validation gaps. Report what was actually checked; missing specifications or tests are limits, not invented bugs.
