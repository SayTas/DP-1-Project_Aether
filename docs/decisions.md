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
- **Status** — Implemented and merged through PR #5 at `bddd9d9`. Issue #6 supersedes the scanner-local extension list by sharing `NativeDocumentFormat` with extractor composition.
- **Issue / commit** — #4 / `7a038c9`.


## 2026-12-31 · Separate extraction strategies, registry and service

- **Decision** — Use a stream-based `Extractor` Protocol for format-specific parsing, an explicit registry for normalized suffix lookup, and an `ExtractionService` for validation, stream ownership and dispatch. The default composition shares one immutable `ExtractionLimits` across the service and strategies.
- **Supersedes** — The scanner-local format policy from the Issue #4 decision. Discovery and default extractor composition now share `NativeDocumentFormat`.
- **Alternatives considered** — A format switch in the coordinator, extractor-owned pathname opens, and separate limit configurations. These comparison points explain the implemented design.
- **Why** — Separating Strategy, Registry and Service isolates parser changes from routing and source checks. One handle lets the service bracket parsing with pathname and handle checks, close the file on exit and discard results from a stale source. Shared inclusive budgets keep input and parser-specific limits configurable through one composition argument.
- **Consequence** — Caller-established authorization remains a precondition and MOD-06 integration is deferred. Checks mitigate filesystem races. The limits are provisional engineering defaults. Parser process isolation remains deferred.
- **Status / issue / commit** — Implemented and cross-platform verified for #6 at `5f2b895`. PR #7 merged at `5f38b1c` and the developer confirmed Issue #6 closed. See [module design](architecture/MODULE_DESIGN.md#implemented-extraction-checkpoint--issue-6) and [journal.md](journal.md).

## 2026-12-31 · Preserve extraction outcomes and parser diagnostics

- **Decision** — Return immutable result records with stable error categories, separate diagnostic names and messages, and explicit extractor versions. Report PDF OCR candidate pages separately from extracted blocks. Keep usable results from other PDF pages after a classified page-level failure, and discard document output on document-wide resource failure or stale-source rejection.
- **Alternatives considered** — Exposing parser exception names as the outcome contract, a single success flag, and applying the same failure scope to every PDF resource limit.
- **Why** — Stable kinds let callers handle outcomes independently of parser exception classes. A strategy version identifies the behavior that was attempted, including a dispatched failure. OCR candidate locations preserve evidence for a later recognition stage. Page-scoped failures preserve independent page results, while crossing a document budget invalidates the accumulated output.
- **Consequence** — OCR candidates indicate invoked image content on pages without usable native text. Recognition is a later step. Callers inspect `ocr_locations` even when the overall result is `failed`. Pre-dispatch results have no extractor version. See [module design](architecture/MODULE_DESIGN.md#implemented-extraction-checkpoint--issue-6) for status precedence.
- **Status / issue / commit** — Implemented and cross-platform verified for #6 at `5f2b895`. PR #7 merged at `5f38b1c` and the developer confirmed Issue #6 closed.


## 2027-01-01 · Separate chunking coordination, grouping and splitting

- **Decision** — Use `chunk_document` as a functional Facade and Python generators as Iterator implementations. Keep dependencies flowing from `chunker` to `grouping` to `splitting`, with shared configuration and model contracts. Construct results explicitly as typed `ChunkingResult` values.
- **Alternatives considered** — A combined routine or separate Strategy, Factory, Builder, inheritance and stateful iterator layers. These are checkpoint design comparisons.
- **Why** — Outcome mapping and resource admission can evolve independently of structural grouping and whitespace boundary selection. Generators preserve extraction order and let admission stop at the first rejected candidate.
- **Consequence** — Grouping owns pending blocks and yields frozen, slotted candidates with immutable block tuples and known lengths. Splitting yields overlapping source spans within oversized blocks. Effective configuration and source context remain explicit. Alternative policies are future design work. See [design patterns](architecture/DESIGN_PATTERNS.md#implemented-chunking-patterns--issue-8).
- **Status / issue / commit** — Implemented and verified on Ubuntu and native Windows for #8 at `66a9219`, pushed and awaiting pull-request completion.

## 2027-01-01 · Admit chunk candidates before materializing text

- **Decision** — Enforce inclusive chunk count and cumulative Unicode code-point budgets before constructing chunk text. Account for inserted separators and repeated overlap. Prefer the count-limit diagnostic when both limits would reject a candidate.
- **Alternatives considered** — A count-only guard, or calculating cumulative output after joining or slicing candidate text.
- **Why** — A count-only guard cannot express a cumulative output limit. Known candidate lengths permit early rejection before allocating rejected text.
- **Consequence** — Rejection returns `FAILED` / `RESOURCE_LIMIT` at the rejected candidate location, clears all chunks and preserves extraction context. `chunker-v1` versions grouping and splitting behavior, while the effective configuration records resource policy. The defaults are provisional engineering safeguards. A hard process-memory ceiling and product memory targets remain separate concerns. See [module design](architecture/MODULE_DESIGN.md#implemented-chunking-checkpoint--issue-8).
- **Status / issue / commit** — Implemented and cross-platform verified for #8 at `66a9219`. See [journal.md](journal.md) for the test record.
