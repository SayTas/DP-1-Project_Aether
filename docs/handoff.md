# Aether — Handoff

## Current checkpoint — 2026-12-28

- **Command UI.** The HTML, CSS, and JavaScript prototype is in `frontend/prototype/`. The command input and glass controls were checked manually in Helium using the preview URL. The four UI files were committed as `161e1e8` and pushed to `origin/main`.
- **Shared Python setup.** `feature/2-python-environment` defines Python 3.12, uses `uv` to lock dependencies, and adds Python-version and SQLite FTS5 smoke tests. The team agreed on Python 3.12 and uv. Locked setup and both tests passed on Ubuntu and native Windows 11 before the merge.
- **Desktop integration.** PySide6 is the intended desktop toolkit. The next UI experiment is to load the existing web prototype in a small PySide6 window and verify the glass rendering and controls there.
- **Next checkpoint.** The merge of `origin/main` into the Issue #2 branch is in progress. Finish the merge and repeat the locked checks on Ubuntu before opening the pull request.

---

## Earlier checkpoints

Last updated 26 November 2026. This checkpoint records the initial documentation commit b548e14 on docs/setup.

## §1 Current Focus

The seven development docs are in doc/ and were committed on docs/setup as b548e14. The next step is to commit this checkpoint and push the branch for team review.

## §2 Sub-task State

### Done and verified

- Irfan cloned the repo, entered its root and ran git status. At that time, main matched origin/main and the working tree was clean.
- dir /b and git ls-files each showed README.md.

### Drafted, pending local verification

- Seven revised development documents, including the LazyCow checkpoint rhythm, pending edits, journal template and session onboarding.

### Blockers and failed attempts

No implementation blocker has been reported. For each investigation record the symptom, **Tried**, **Why it failed** and **Next attempt** here while it affects the next session.

## §3 Last Verified Test

Irfan's Command Prompt output verified the clone and the README-only inventory. Application tests in this repository are pending. Keep earlier prototype results labeled with the environment and feature actually exercised.

## §4 Open Questions

- Confirm the exact shared Final Build v1.5 copy. The drafts use the fuller 20 November v1.5 copy. The pinned 1.4 file is an older revision.
- Confirm owners for the first implementation tasks before assigning them.

## §5 Uncommitted and recent commits

Git reported a clean working tree on docs/setup immediately after b548e14. The journal, handoff, and mission updates form the follow-up checkpoint.

### §5-PENDING

- [ ] Commit the documentation checkpoint and push docs/setup for team review.

For teammate-applied patches, record the pending change here before giving the FIND/REPLACE. If only the teammate can edit the local repo, give them the exact handoff edit and track it in the conversation until they confirm it is applied. Clear the pending entry after the teammate confirms the result.

## §6 Bootstrap order

1. Current branch and working-tree status, root README and tracked file list.
2. Affected feature entry point and the module implementing the operation, once those paths exist.
3. Adjacent adapters, fixtures and verifier as needed for the active task. Record confirmed paths in [context.md](context.md).

## §7 Update rules

Update at checkpoint, sync or commit, after a verified sub-task, when a bug is found or closed, and when a decision changes. Before switching topics, capture what remains and where to resume. Move durable rationale to [decisions.md](decisions.md) and per-commit evidence to [journal.md](journal.md).


---

## Checkpoint — Ayman — 2026-12-28

### Current focus

- **Owner:** Ayman (Member 1 — Search & Retrieval).
- **Issue:** [GitHub #2 — Shared Python development environment](https://github.com/SayTas/DP-1-Project_Aether/issues/2).
- **Branch:** `feature/2-python-environment`.
- **Status:** In progress.

### Done and verified

- Initialized the Python project using uv and Python 3.12.
- Configured `.gitignore`, `.python-version`, `pyproject.toml` and `uv.lock`.
- Committed and pushed the initial configuration as `77e0774`.
- Successfully reproduced the initial environment on Ubuntu after migrating from Kali Linux.
- Added pytest as a development dependency.
- Implemented Python version and SQLite FTS5 smoke tests.
- Verified dependency consistency using locked mode.
- Pushed the smoke tests and [setup guide](development-setup.md) in `7df8719`.
- Updated the README and active missions.

### Last verified test

- **Tools:** Python 3.12.16, uv 0.14.0 and pytest 9.2.0.
- **Commands:** `uv sync --locked` followed by `uv run --locked pytest -v`.
- **Expected:** Locked setup succeeds and both `test_python_version` and `test_sqlite_fts5_available` pass.
- **Ubuntu Linux on Lenovo LOQ:** Setup succeeded and both tests passed in 0.01–0.02s before the merge.
- **Native Windows 11:** On 2026-12-28 at `7df8719`, setup succeeded and pytest reported 2 passed in 0.31s. The Windows working tree remained clean.

### Git state

- **Feature branch:** Local and remote tips are at `7df8719`.
- **Merge in progress:** Incoming changes from `origin/main` (`7f18f8d`) are staged, including the resolved journal conflict. Both developers’ entries are preserved. The Issue #2 documentation updates remain unstaged.

### Blockers and open questions

- No known setup blockers. Final Ubuntu verification is pending after the merge.

### Development workflow

Maintain separate repository clones and virtual environments on Ubuntu and Windows. Synchronize committed changes through GitHub.

### Resume point

1. Review the staged merge and unstaged documentation updates, then finish the merge on the feature branch.
2. On Ubuntu, repeat `uv sync --locked` and `uv run --locked pytest -v`. Record the results.
3. Push the verified branch, open the Issue #2 pull request and obtain teammate review before merging into `main`.

Ayman’s next Search & Retrieval milestone is file discovery and scanning in approved folders.
