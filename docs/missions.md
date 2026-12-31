# Aether — Active Missions

Use these checklists to track work. A mission can pause while we investigate a bug or consider an idea. Record the resume point in [handoff.md](handoff.md) and keep completion claims tied to tests or commits.

Each mission can record status, owner, blocker, verification, and commit hash when available. Keep completed milestones for reference and mark superseded work with a link to the newer decision.

## Mission — Development documentation

**Status** — In progress. **Owner** — Irfan for the reported local setup.

- [x] Clone the GitHub repository on Irfan's Windows PC.
- [x] Check Git status and inventory. The reported main branch was clean and only README.md was tracked.
- [x] Draft and revise the seven starter documents against the LazyCow originals.
- [x] Create the docs/setup branch, place the files in doc/, and review them.
- [ ] Confirm where the team can find the shared Final Build v1.5 copy.
- [x] Commit the reviewed docs as b548e14.
- [ ] Push docs/setup for team review.
- [ ] Agree on boot generation and post-commit journal stubs before adding that tooling.

**Verification** — Confirm docs/setup, seven expected doc/ paths, working-tree status and the actual commit after review.

## Mission — Command UI and desktop integration

**Status** — Browser prototype verified. Desktop integration planned.

- [x] Verify the Command prototype in Helium via the preview URL and push the UI baseline as `161e1e8`.
- [ ] Test the existing Command page inside a PySide6 desktop window. Check typing, wallpaper selection and glass controls.
- [ ] Design the movable Aether icon, typed command field, progress state and animated result card.
- [ ] Connect the result card to verified outputs. For spreadsheet tasks, plan a compact preview with Open in Excel, Save workbook and Save as routine actions.
- [ ] Offer routine review after a completed, reusable workflow. Let the user choose which inputs to supply again next time.

## Mission — First Windows workflow

**Status** — Planned. **Owners** — Confirm with the team.

**Goal** — Find a CSV by its contents, convert it into a new XLSX, open it in Calc and independently verify the workbook by Week 8. Confirm implementation order and owners with the team before the first coding batch.

- [ ] Use a small synthetic CSV with a distinctive phrase and an identifier such as 00127.
- [ ] Find the intended file in an approved folder and show the matching text. Test two similar matches.
- [ ] Convert the selected CSV and open the newly saved file in Calc.
- [ ] Verify the workbook separately from whether Calc opens it. Check expected cells, numeric types and the leading-zero identifier.
- [ ] Check the missing-app and existing-output cases. Report which steps succeeded and preserve existing files.

**Verification** — Reopen the output independently, compare expected values and identifiers, and check the exact workbook shown in Calc.

## Mission — Windows desktop adapter tests

**Status** — Planned. **Source** — Windows-Use research and the v1.5 execution contract.

- [ ] With two Notepad windows open, close the intended window after it is identified. Aether should leave the other window untouched and explain the stop.
- [ ] Try a dialog that stays open and a control that cannot be identified. Check bounded retries and a clear explanation of what remains.
- [ ] Run a clean Windows setup check with a teammate. Start the app and complete a small supported task.

The desktop cases were informed by the public [Windows-Use releases](https://github.com/Jeomon/Windows-Use/releases) and [fresh-install issue](https://github.com/Jeomon/Windows-Use/issues/11). These are proposed Aether tests. Windows-Use runtime behavior was not tested by this team in this review.


## Mission — Documentation hygiene

**Status** — Recurring.

- [ ] Update the handoff and mission state at checkpoints and after verified commits.
- [ ] Resolve pending journal stubs using the commit diff and test evidence.
- [ ] Consider archiving the journal at roughly 500 lines and the decision log at roughly 200 entries. Keep older records searchable.
- [ ] Check generated boot size once the boot tooling exists. Use the thresholds in [voice.md](voice.md).

## Mission — Shared Python development environment

**Status** — Merged through PR #3 at `c068a28`; post-merge Ubuntu verification complete. **Owner** — Ayman (Member 1 — Search & Retrieval).

**Issue** — [GitHub #2](https://github.com/SayTas/DP-1-Project_Aether/issues/2).

**Branch** — `feature/2-python-environment`.

**Goal** — Establish a reproducible Python development environment using uv and Python 3.12 across Linux and Windows.

- [x] Create the Python project configuration.
- [x] Configure Python version requirements.
- [x] Configure Git exclusions.
- [x] Generate the dependency lockfile.
- [x] Commit and push the initial environment configuration.
- [x] Reproduce the environment on a second Linux machine.
- [x] Add pytest as a development dependency.
- [x] Verify Python 3.12 through an automated smoke test.
- [x] Verify SQLite FTS5 availability through an automated smoke test.
- [x] Verify the environment using locked dependencies.
- [x] Write the development setup guide and link the documentation from the root README.
- [x] Commit and push the tests and setup documentation.
- [x] Reproduce the locked environment on native Windows 11.
- [x] Pass both environment smoke tests on Windows.
- [x] Confirm team agreement on Python 3.12 and uv.
- [x] Update the handoff and journal with verification evidence.
- [x] Integrate `origin/main` into the feature branch.
- [x] Submit PR #3; merged into `main` at `c068a28`.
- [x] Independently update merged `main` on Ubuntu and repeat locked setup and both environment tests.

Automatic closure of Issue #2 and separate review approval details are not confirmed by the available evidence.

**Verification** — Python 3.12.16, uv 0.14.0 and pytest 9.2.0. Before the merge, `uv sync --locked` succeeded and `uv run --locked pytest -v` reported two passing tests on Ubuntu (Lenovo LOQ, 0.01–0.02s) and native Windows 11 (0.31s).

**Commits** — `77e0774` (initial configuration), `7df8719` (smoke tests and setup documentation), `c068a28` (PR #3 merge). Post-merge Ubuntu commands and evidence are in [journal.md](journal.md).


## Mission — Authorized source discovery and scanning

**Status** — Implementation and documentation merged into `main` through PR #5 at `bddd9d9`.

**Owner** — Ayman (Member 1 — MOD-02 Search & Retrieval).

**Issue** — [GitHub #4](https://github.com/SayTas/DP-1-Project_Aether/issues/4). **Branch** — `feature/4-source-scanner`. **Implementation** — `7a038c9`. **Documentation** — `5822a6b`.

- [x] Implement metadata-only discovery, validation and recoverable failure reporting.
- [x] Separate internal models, path checks and traversal; configure editable src-layout packaging.
- [x] Complete automated regression tests and independent Ubuntu verification.
- [x] Verify native Windows junction behavior in the separate Windows clone.
- [x] Record the Windows symbolic link privilege limitation.
- [x] Commit and push the implementation; verify matching local and remote hashes.
- [x] Record the scanner documentation checkpoint.
- [x] Submit PR #5 and merge into `main` at `bddd9d9`.

**Verification** — Ubuntu: 32 passed, 1 skipped; Windows: 27 passed, 6 skipped, plus focused junction run: 1 passed. No failures. See [journal.md](journal.md) for exact environments, commands and skip reasons, and [module design](architecture/MODULE_DESIGN.md#implemented-discovery-checkpoint--issue-4) for remaining boundaries.

## Mission — Native document text extraction and extractor registry

**Status** — Implementation and documentation merged into `main` through PR #7 at `5f38b1c552f33749fb03ac620de4195289a2323b`. Developer confirmed Issue #6 closed.

**Owner** — Ayman (Member 1 — MOD-02 Search & Retrieval).

**Issue** — [GitHub #6](https://github.com/SayTas/DP-1-Project_Aether/issues/6). **Branch** — `feature/6-document-extraction`. **Implementation** — `5f2b895` (pushed).

- [x] Implement native TXT, CSV, DOCX and PDF extraction, registry and default service composition.
- [x] Validate source boundaries and freshness, centralize stream ownership, and report classified failures and PDF OCR candidate locations.
- [x] Verify the implementation on Ubuntu and native Windows, including the focused Windows acceptance cases.
- [x] Record implementation details, verification evidence and limitations in the documentation.
- [x] Submit PR #7 and merge into `main`.
- [x] Confirm Issue #6 closure with the developer.

**Verification** — Each platform collected 238 tests with zero failures. Ubuntu reported 231 passed and 7 Windows-only skips. Native Windows reported 229 passed and 9 symbolic-link privilege skips, with all seven acceptance cases passing in a focused run. All 238 unique cases passed on at least one operating system. See [journal.md](journal.md) for the full record.

## Mission — Structure-aware document chunking

**Status** — Implemented, committed, pushed and cross-platform verified. Documentation checkpoint prepared locally. Pull-request completion remains. Issue #8 is open and unmerged.

**Owner** — Ayman (Member 1 — MOD-02 Search & Retrieval).

**Issue** — [GitHub #8](https://github.com/SayTas/DP-1-Project_Aether/issues/8). **Branch** — `feature/8-document-chunking`. **Base** — `5f38b1c`. **Implementation** — `66a9219d99a38c54b44227e313aa7adfd6c39455` (pushed).

- [x] Implement structural grouping, overlap-aware splitting, source spans and typed outcomes.
- [x] Refactor the facade, grouping and splitting boundaries and complete both hardening batches and readiness review.
- [x] Commit and push the implementation and verify matching local and remote hashes.
- [x] Verify the implementation on Ubuntu and native Windows.
- [x] Record implementation details, verification and limitations in the local documentation.
- [ ] Complete the documentation checkpoint through the team Git workflow.
- [ ] Complete the Issue #8 pull request, merge and issue closure.

**Verification** — Both modes collected 390 cases per OS. Ubuntu reported 383 passed and 7 skipped in each mode. Native Windows reported 381 passed and 9 skipped in each mode. All 152 new cases passed on both systems. See [journal.md](journal.md) for the developer's exact evidence.

**Upcoming retrieval work** — Proposed next milestone is a persistent source catalog and revision tracking, followed by SQLite FTS5 lexical indexing and incremental refresh.
