# Aether — Decision Log

Append decisions in date order. Preserve old entries to keep the rationale for choices and reversals visible. When a decision changes, add a new entry with a **Supersedes** reference and mark the earlier entry's status. Update the design baseline when the team agrees to change release scope.

## Entry format

Use a dated title and record **Decision**, **Alternatives considered**, **Why**, **Consequence**, and **Status**. Include affected paths, a mission or test, and a commit when available. Capture why a rejected or failed approach was set aside so a new session can make an informed choice if conditions change.

## 2026-11-26 · Use Final Build v1.5 for scope and design

- **Decision** — Use the Final Build Guide v1.5 as the agreed authority. Use the derived guides for explanation and the SRS for traceability after checking it against the baseline.
- **Drafting rationale** — Resolve conflicts case by case using the derived guides and SRS. That could give the same question different answers.
- **Why** — The team designated the comprehensive build guide as authoritative and flagged possible SRS drift.
- **Consequence** — Log conflicts and confirm scope changes with the team. See the copy verification item in [handoff.md](handoff.md).

- **Status** — Active.

## 2026-11-26 · Keep development records in doc/

- **Decision** — Keep architecture, decisions, missions, handoff, commit history and team working guidance in seven small Markdown files beside the root README.
- **Drafting rationale** — Keep session state in chat or in one omnibus document. Both make it harder to locate a particular decision or commit.
- **Why** — A teammate can resume interrupted work and trace a verified change back to its rationale and commit.
- **Consequence** — Update the file that owns each fact. Keep the handoff brief. Review the source documents before wiring the boot generator and journal hook.
- **Status** — Active. Tooling is pending.

## 2026-12-28 · Standardize on Python 3.12 and uv

- **Decision** — Use Python 3.12.x and uv for Aether's shared Python development environment.
- **Alternatives considered** — System Python with pip and manually managed virtual environments.
- **Why** — Reproducible dependency management, isolated environments, consistent development tooling and cross-platform support.
- **Consequence** — Track `pyproject.toml`, `.python-version` and `uv.lock`. Keep virtual environments local and use `uv sync --locked` for reproducible setup.
- **Affected paths** — `pyproject.toml`, `.python-version`, `uv.lock`, `.gitignore`, `docs/development-setup.md`.
- **Verification** — The initial environment was created on Kali Linux. Locked setup and both smoke tests passed on Ubuntu and on native Windows 11 (2026-12-28 at `7df8719`).
- **Status** — Active. Team agreement confirmed by Ayman.
- **Issue** — #2.
- **Commit** — `77e0774` (initial configuration).


## 2026-12-29 · Separate discovery coordination, records and path checks

- **Decision** — Implement Issue #4 in `src/aether/modules/retrieval/` using `scanner.py` for discovery coordination, `models.py` for internal dataclasses and `path_safety.py` for filesystem validation. Use setuptools src-layout discovery and editable installation. Keep the format policy in `scanner.py` while it has one consumer.
- **Alternatives considered** — For this checkpoint assessment: retaining the combined scanner or adding traversal Strategy, Factory, Repository and inheritance layers. This comparison explains the implemented structure; it does not assert a separate historical team deliberation.
- **Why** — Single Responsibility Principle and Separation of Concerns isolate reasons to change. DRY centralizes repeated path checks. Function composition and guard clauses preserve KISS and YAGNI for one traversal implementation, supporting high cohesion and low coupling without speculative abstractions.
- **Consequence** — The final scanner has 104 lines, with 31 in `models.py` and 70 in `path_safety.py`; reduced scanner length alone does not prove quality. Internal `FileRecord`, `ScanError` and `ScanResult` do not replace shared `SourceRef`, `SearchResult` or authorization contracts. Caller authorization remains required; MOD-06 integration and resource identity policy are future work. See [module design](architecture/MODULE_DESIGN.md#implemented-discovery-checkpoint--issue-4) for scope and security limitations.
- **Verification** — Automated regression evidence at `7a038c9`: Ubuntu 32 passed / 1 skipped; native Windows 27 passed / 6 symbolic link privilege skips, with the focused junction test passing. See [journal.md](journal.md) for exact commands and limitations.
- **Status** — Implemented on `feature/4-source-scanner`, committed and pushed; pull request, teammate review and merge pending. This records the implemented local decision, not new agreement on shared contracts.
- **Issue / commit** — #4 / `7a038c9`.
