# Aether — Change Journal

Append entries in order and identify each commit by hash. At checkpoint, capture the actual test evidence. Once the commit exists, use its hash and diff to fill in the issue, solution, files and verified fields. Use a FIND/REPLACE against the pending block when a teammate is applying the edit.

## Entry format

Copy the format below for an actual commit. The date, subject and hash come from Git.

```markdown
## YYYY-MM-DD — <actual commit subject>
- **Issue:** (fill in)
- **Solution:** (fill in)
- **Files:** (fill in)
- **Verified:** (fill in)
- **Commit:** <actual hash>
```

For a bug fix, add **Root cause** when it is known. In **Verified**, identify the command or manual steps, expected behavior, observed result and any pending checks. Partial evidence can be useful. A created workbook and the correct workbook displayed in Calc are distinct observations.

The planned post-commit hook should append one stub per new hash and preserve earlier entries. Until tooling is installed and tested, create missing stubs from actual Git output during checkpoint. Consider archiving older entries around 500 lines. Keep their dates, hashes and order.

## Recorded commits

## 2026-11-26 — Add Aether development workflow documentation

- **Issue:** Aether needed a shared way to track decisions, active work, handoffs, and verification.
- **Solution:** Added seven development Markdown files using the LazyCow workflow as a reference and Final Build v1.5 as the Aether design authority.
- **Files:** `doc/context.md`, `doc/decisions.md`, `doc/handoff.md`, `doc/journal.md`, `doc/missions.md`, `doc/onboarding.md`, `doc/voice.md`.
- **Verified:** All seven files were present in the staged diff, the wording fixes were reviewed, and `git diff --cached --check` produced no output. `git status --short --branch` showed a clean `docs/setup` branch after the commit.
- **Commit:** `b548e14`

## 2026-11-26 — Record initial Aether docs checkpoint and add journal hook

- **Issue:** Aether needed automatic journal slots after commits and a checkpoint for the initial documentation.
- **Solution:** Recorded the initial docs checkpoint and added a post-commit hook that appends a journal slot with the commit date, subject, and hash.
- **Files:** `.githooks/post-commit`, `doc/handoff.md`, `doc/journal.md`, `doc/missions.md`.
- **Verified:** The staged whitespace check passed. After committing on Windows, the journal contained one new slot for `cff490f` with all four fill-in fields.
- **Commit:** `cff490f`

## 2026-11-26 — Document Aether team Git workflow

- **Issue:** (fill in)
- **Solution:** (fill in)
- **Files:** (fill in)
- **Verified:** (fill in)
- **Commit:** `439a58a`

## 2026-11-27 — Add Aether Command UI prototype

- **Issue:** (fill in)
- **Solution:** (fill in)
- **Files:** (fill in)
- **Verified:** (fill in)
- **Commit:** `32b2867`

## 2026-12-25 — chore: initialize Python development environment (#2)

- **Issue:** Establish a reproducible shared Python development environment.
- **Solution:** Initialized the uv-managed Python project, restricted the supported Python version to 3.12.x, generated the initial lockfile and configured Git exclusions.
- **Files:** `.gitignore`, `.python-version`, `pyproject.toml`, `uv.lock`.
- **Verified:** Initial environment successfully created on Kali Linux and subsequently reproduced on Ubuntu using `uv sync --locked`. Project Python 3.12.16 verified. System Python remained unchanged. Native Windows verification pending.
- **Commit:** `77e0774`

## 2026-12-28 — chore: add environment smoke tests and setup documentation (#2)

- **Issue:** Developers needed a reproducible way to check Python 3.12 and SQLite FTS5 on Linux and Windows.
- **Solution:** Added pytest as a development dependency, two smoke tests and a guide to locked setup and verification.
- **Files:** `README.md`, `docs/decisions.md`, `docs/development-setup.md`, `docs/handoff.md`, `docs/journal.md`, `docs/missions.md`, `pyproject.toml`, `tests/test_environment.py`, `uv.lock`.
- **Verified:** With Python 3.12.16, uv 0.14.0 and pytest 9.2.0, `uv sync --locked` succeeded and `uv run --locked pytest -v` passed both expected checks (`test_python_version` and `test_sqlite_fts5_available`). Ubuntu reported 2 passed in 0.01–0.02s. Native Windows 11 at this commit reported 2 passed in 0.31s on 2026-12-28 and the working tree stayed clean. Ubuntu verification after merging `origin/main` is pending.
- **Commit:** `7df8719`

## 2026-12-28 — Polish Aether command UI and liquid glass controls

- **Issue:** Polish the Command prototype and make the glass controls respond consistently across its main surfaces.
- **Solution:** Updated the Command UI and added a dedicated liquid-glass script. The glass settings control blur, tint, refraction and dispersion.
- **Files:** `frontend/prototype/command.html`, `frontend/prototype/composer-effects.css`, `frontend/prototype/composer-effects.js`, `frontend/prototype/liquid-glass.js`.
- **Verified:** Manually checked the command input and glass controls in Helium via the preview URL. Native PySide6 rendering is pending.
- **Commit:** `161e1e8`, pushed to `origin/main`.


## 2026-12-28 — Merge pull request #3 from SayTas/feature/2-python-environment

- **Issue:** #2 — Shared Python development environment.
- **Solution:** Merged the environment branch into `main` through PR #3. This supersedes the earlier pending-merge checkpoint; historical entries above retain their original state.
- **Files:** Integrated environment configuration, smoke tests and setup documentation, alongside the branch's documentation updates; see the feature commits above for those paths.
- **Verified:** Git history confirms merge `c068a28`. The developer independently ran `git switch main`, `git pull --ff-only origin main`, `uv sync --locked` and `uv run --locked pytest -v` on Ubuntu; locked setup succeeded and 2 environment tests passed. Automatic closure of Issue #2 is not confirmed.
- **Commit:** `c068a28`.

## 2026-12-29 — feat(retrieval): implement authorized source scanner

- **Issue:** #4 — Authorized source discovery and file scanning, MOD-02; Ayman (Member 1).
- **Solution:** Configured editable setuptools src-layout packaging and implemented iterative depth-first metadata discovery for TXT/CSV/DOCX/PDF, separate internal records and path checks, recoverable failure reporting and regression tests. See [module design](architecture/MODULE_DESIGN.md#implemented-discovery-checkpoint--issue-4) and [decision log](decisions.md) for behavior, rationale and limitations.
- **Files:** `pyproject.toml`, `uv.lock`, `src/aether/__init__.py`, `src/aether/modules/__init__.py`, `src/aether/modules/retrieval/{__init__,models,path_safety,scanner}.py`, `tests/test_scanner.py`, `tests/test_path_safety.py`, `tests/test_scanner_windows.py`. Git reports 11 files changed, 811 insertions and 1 deletion.
- **Verified — Ubuntu:** The developer independently ran `uv run --locked pytest -v -rs` on native Ubuntu with Python 3.12.16, pytest 9.2.0 and pluggy 1.7.0: 33 collected, 32 passed, 0 failed, 1 skipped in 0.04s. The sole skip was `test_windows_junction_is_skipped_and_rejected_in_scan_roots`, reason `Requires native Windows junctions`. All Ubuntu symbolic link tests passed. The developer also verified staged whitespace checks and the implementation commit.
- **Verified — Git:** Author Ayman Binta Altaf Nondiny; commit date 2026-12-29 21:31:57 +0600. Implementation pushed successfully to `origin/feature/4-source-scanner`; the developer verified matching local/remote hashes and a clean Ubuntu tree. Local inspection for this documentation checkpoint also found HEAD and the remote-tracking branch at this hash. At that checkpoint, the merge into `main` was pending. See the PR #5 entry below.
- **Commit:** `7a038c9c792549a9a35d0d9e105fb59e4f14bc08` (`7a038c9`).

### Subsequent native Windows verification — same implementation commit

The commit message recorded native Windows verification as pending at commit time. The developer subsequently booted native Windows 11 and verified `7a038c9c792549a9a35d0d9e105fb59e4f14bc08` on `feature/4-source-scanner` in the separate clone `C:\Users\LOQ\Projects\DP-1-Project_Aether`. Terminal OS version: `10.0.26300.9457`. The clone was synchronized through GitHub; no source files or virtual environments were manually copied between operating systems.

Commands executed:

```powershell
uv sync --locked
uv run --locked python -c "import sys; print('Platform:', sys.platform); print('Python:', sys.version); print('Executable:', sys.executable)"
uv run --locked pytest -v -rs tests/test_scanner_windows.py
uv run --locked pytest -v -rs
```

Environment: `win32`, Python 3.12.16, AMD64, pytest 9.2.0, pluggy 1.7.0; native virtual environment executable under `.venv\Scripts\python.exe`.

| Run | Collected | Passed | Failed | Skipped | Time |
|---|---|---|---|---|---|
| Ubuntu full suite | 33 | 32 | 0 | 1 | 0.04s |
| Windows focused junction test | 1 | 1 | 0 | 0 | 0.68s |
| Windows full suite | 33 | 27 | 0 | 6 | 0.44s |

The native junction test verified exclusion of external junction contents, rejection of junction roots and junction ancestors, and preservation of the target document during cleanup. Native junction verification is complete for this tested configuration.

All six Windows skips encountered `WinError 1314: A required privilege is not held by the client` while creating symbolic links:

1. `test_is_redirected_detects_symbolic_link`
2. `test_skips_external_symbolic_links`
3. `test_rejects_symbolic_link_root`
4. `test_rejects_linked_root_ancestor`
5. `test_skips_broken_symbolic_link`
6. `test_revalidates_queued_directory[symlink]`

These are environment restrictions, neither passed tests nor implementation failures. Windows symbolic link behavior remains incompletely verified. Across the two operating systems, all 33 unique collected cases passed on at least one OS; this does not establish complete cross-platform security verification or 100% code coverage.

**Checkpoint state at the time:** Implementation and Ubuntu verification complete; native Windows junction verification complete, symbolic link limitation recorded. Implementation committed and pushed. Documentation checkpoint in progress; pull request, teammate review and merge pending. Document extraction is Member 1's upcoming work, not a completed implementation or an assumed new GitHub issue. This entry references the implementation commit; no documentation commit hash exists yet. The platform results above are developer-supplied verification evidence, not reruns during this documentation-only session.

## 2026-12-29 — docs(retrieval): record source scanner implementation and verification

- **Issue:** #4 — Authorized source discovery and file scanning.
- **Solution:** Recorded the scanner implementation, verification and limitations. The platform results above are anchored to the scanner implementation.
- **Files:** Updated the architecture, context, decisions, setup, handoff, journal and mission documentation under `docs/`.
- **Verified:** Git history records the documentation commit on the branch merged by PR #5.
- **Commit:** `5822a6bb41ab6876484691836739a0702e9f5e13`.

## 2026-12-29 — Merge pull request #5 from SayTas/feature/4-source-scanner

- **Issue:** #4 — Authorized source discovery and file scanning.
- **Solution:** Merged the scanner implementation `7a038c9` and documentation `5822a6b` into `main` through PR #5.
- **Files:** Integrated the scanner code, regression tests, packaging and documentation recorded above.
- **Verified:** Git history confirms the merge at `bddd9d9` and both earlier commits in its ancestry.
- **Commit:** `bddd9d9`.

## 2026-12-31 — feat(retrieval): add native document extraction

- **Issue:** #6 — Implement native document text extraction and extractor registry, MOD-02.
- **Solution:** Added stream-based TXT, CSV, DOCX and PDF strategies, a suffix registry, default service composition, immutable result records, stable error kinds, source revalidation and configurable extraction limits. PDF reports candidate pages for later OCR. See [module design](architecture/MODULE_DESIGN.md#implemented-extraction-checkpoint--issue-6) and [decision log](decisions.md).
- **Files:** Added `src/aether/modules/retrieval/extraction/` and extraction tests. Updated retrieval `models.py` and `scanner.py`, test fixtures, `pyproject.toml` and `uv.lock`. Git reports 26 files changed, 5,205 insertions and 3 deletions. Locked parser dependencies are python-docx 1.2.0, pypdf 7.4.2 and lxml 6.2.1.
- **Verified — Git:** Commit date 2026-12-31 00:32:48 +0600. Implementation pushed to `origin/feature/6-document-extraction`. The local branch and remote-tracking tip matched at this documentation checkpoint.
- **Commit:** `5f2b89571c246687ec5cb8a3c26ae4ef4974b59f` (`5f2b895`).

### Cross-platform verification — same implementation commit

Both platforms exercised `5f2b89571c246687ec5cb8a3c26ae4ef4974b59f` with Python 3.12.16. Ubuntu passed `uv lock --check --offline`. Native Windows 11 build `10.0.26300.9457` used `win32`, AMD64, a native Windows virtual environment and uv 0.14.0. On Windows, `uv sync --locked` succeeded and the locked parser dependencies installed successfully.

| Run | Collected | Passed | Failed | Skipped | Time |
|---|---|---|---|---|---|
| Ubuntu full suite | 238 | 231 | 0 | 7 | 1.22s |
| Native Windows full suite | 238 | 229 | 0 | 9 | 4.87s |
| Native Windows focused acceptance | 7 | 7 | 0 | 0 | 1.83s |

Ubuntu skipped the seven native Windows acceptance cases. All nine Windows skips were due to symbolic-link creation privilege restrictions, with one in `test_path_safety.py`, five in `test_scanner.py` and three in `test_source_validation.py`.

The focused Windows run passed these cases without elevation or Developer Mode:

1. Junction introduced into a source ancestor after discovery.
2. Junction used as an approved root.
3. Approved root beneath a junction.
4. Native sharing violation and retry after handle closure.
5. Pathname and open-handle metadata agreement.
6. Same-metadata wrong-handle rejection.
7. Existing scanner junction regression.

All 238 unique cases passed on at least one operating system. Both clones remained clean after verification. These are developer-supplied test results for the implementation commit.

**Checkpoint state at the time:** Implementation and cross-platform verification were complete. Documentation, pull request, teammate review, merge into `main` and Issue #6 closure were pending. The documentation and merge entries below supersede that checkpoint.


## 2026-12-31 — docs(retrieval): record native extraction implementation and verification

- **Issue:** #6 — Implement native document text extraction and extractor registry.
- **Solution:** Recorded the extraction implementation, rationale, limitations and developer verification at `5f2b895`.
- **Files:** Updated the architecture and development documentation under `docs/`.
- **Verified:** Git history records the documentation commit in the ancestry of the PR #7 merge.
- **Commit:** `5eac6da3c660837bc10c28d6bf2fd25034b56d7a`.

## 2026-12-31 — Merge pull request #7 from SayTas/feature/6-document-extraction

- **Issue:** #6 — Implement native document text extraction and extractor registry.
- **Solution:** Merged implementation `5f2b895` and documentation `5eac6da` into `main` through PR #7.
- **Files:** Integrated native extraction, its tests, parser dependency changes and the documentation checkpoint recorded above.
- **Verified:** Git history confirms the merge and both feature commits in its ancestry. The developer explicitly confirmed closure of Issue #6.
- **Commit:** `5f38b1c552f33749fb03ac620de4195289a2323b`.

## 2027-01-01 — feat(retrieval): implement structure-aware document chunking

- **Issue:** #8 — Implement structure-aware document chunking, MOD-02.
- **Solution:** Added a pure chunking facade, structure-aware grouping, whitespace-preferred splitting, source spans, typed outcomes and pre-materialization resource admission. See [module design](architecture/MODULE_DESIGN.md#implemented-chunking-checkpoint--issue-8) and [decisions.md](decisions.md).
- **Files:** Added `src/aether/modules/retrieval/chunking/{__init__,chunker,config,grouping,models,splitting}.py` and `tests/{test_chunker,test_chunking_config,test_chunking_integration,test_chunking_models}.py`. Updated `tests/conftest.py` and `tests/test_pdf_extractor.py` for shared PDF fixtures. Git reports 12 files changed, 2,386 insertions and 46 deletions. No new dependencies.
- **Verified — Git:** Commit date 2027-01-01 02:31:48 +0600. Based on `5f38b1c`. The developer pushed the implementation to `origin/feature/8-document-chunking` and verified matching local and remote hashes. Local Git inspection for this checkpoint confirmed HEAD and the remote-tracking tip at the same hash.
- **Commit:** `66a9219d99a38c54b44227e313aa7adfd6c39455`.

### Implementation and learning history

1. The developer learned the chunking concepts and implemented the feature incrementally with ChatGPT.
2. Initial tests covered configuration, models, the algorithm and discovery-to-chunking integration.
3. Codex assisted with a behavior-preserving refactor into facade, grouping and splitting modules.
4. A formal read-only review evaluated the architecture and correctness.
5. Hardening Batch 1 added the cumulative output budget and moved resource admission ahead of candidate text materialization.
6. Hardening Batch 2 made candidates immutable, shared PDF fixtures, added retained-block and whitespace regression coverage and documented internal contracts.
7. A final read-only readiness review preceded the commit.
8. The developer verified the reviewed implementation on Ubuntu, committed and pushed it, then fetched and verified the exact commit on native Windows.

The developer completed three submitted learning quizzes with scores of 4/4, 5/5 and 5/5, totaling 14/14.

### Developer terminal verification — implementation revision

The developer ran Ubuntu verification before committing the reviewed implementation that became `66a9219d99a38c54b44227e313aa7adfd6c39455`. Native Windows verification followed after fetching that exact commit.

| Environment | Run | Passed | Failed | Skipped | Time |
|---|---|---:|---:|---:|---:|
| Ubuntu | `uv run --locked pytest -q -rs` | 383 | 0 | 7 | 1.19s |
| Ubuntu | `uv run --locked pytest -q -rs --import-mode=importlib` | 383 | 0 | 7 | 1.18s |
| Native Windows | Focused chunking suite | 152 | 0 | 0 | 1.03s |
| Native Windows | Focused Windows extraction and scanner tests | 7 | 0 | 0 | 0.89s |
| Native Windows | Default full suite | 381 | 0 | 9 | 5.01s |
| Native Windows | Importlib full suite | 381 | 0 | 9 | 3.65s |

Native Windows version `10.0.26300.9457` used Python 3.12.16 (`win32`, AMD64), pytest 9.2.0 and pluggy 1.7.0. The native interpreter was `C:\Users\LOQ\Projects\DP-1-Project_Aether\.venv\Scripts\python.exe`. The developer reported successful `uv sync --locked` (11 packages checked), successful `uv lock --check --offline`, a clean Windows working tree and matching local and remote implementation hashes.

The seven Ubuntu skips require native Windows. The nine Windows skips reflect existing symbolic-link privilege restrictions, including WinError 1314. Both platforms collected 390 cases in each full run. All 390 passed on at least one operating system, and all 152 new Issue #8 cases passed on both. Reproduction commands are in [development setup](development-setup.md#structure-aware-chunking-verification--issue-8).

### Supplementary Codex review evidence

Codex reported differential comparisons during refactoring and supplementary bounded probes and allocation measurements during review. Those observations are separate from the developer-observed terminal runs above. The checkpoint records no exact probe or allocation figures.

**Checkpoint state:** Implementation committed, pushed and cross-platform verified. The local documentation checkpoint is prepared. Completing the documentation and pull request remains. Issue #8 is open and unmerged.
