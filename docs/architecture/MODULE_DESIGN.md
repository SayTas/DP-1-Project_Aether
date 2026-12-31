# Aether — Module Design

> Revision 0.1 | Proposed for team review | SWE 4506 — Design Project I

Companion to [ARCHITECTURE.md](ARCHITECTURE.md) and [DESIGN_PATTERNS.md](DESIGN_PATTERNS.md). This document defines logical module boundaries, responsibilities, interfaces and verification obligations. It describes target design and separately labels the implemented Issue #4, Issue #6 and Issue #8 checkpoints. The team has selected the Python `src/` layout for development.

## 1. Module map

Aether is one deployable application. The application coordinator orchestrates use cases; functional modules own their logic and data. Hexagonal ports isolate external technology, and the execution microkernel dispatches registered capabilities. Internal calls are ordinary Python calls unless a worker or external protocol boundary requires otherwise.

```mermaid
flowchart TB
    U[User / authorized MCP client] --> M1[MOD-01 Presentation and interaction]
    M1 --> A[Application coordinator]
    A --> M2[MOD-02 Retrieval]
    A --> M3[MOD-03 Planning]
    A --> M4[MOD-04 Routines]
    A --> M5[MOD-05 Execution runtime]
    M3 -. reads catalog .-> M7[MOD-07 Capability management]
    M4 -. reads catalog .-> M7
    M2 --> M6[MOD-06 Security]
    M5 --> M6
    M5 --> M7
    M5 --> M8[MOD-08 History and recovery]
    M5 --> P[Capability port]
    P --> M9[MOD-09 Integration and capability packs]
    M2 --> R[Retrieval ports]
    M3 --> L[Model port]
    M4 --> D[Repository ports]
    M6 --> D
    M8 --> D
    R --> M9
    L --> M9
    D --> S[Persistence adapters]
```

Arrows represent calls or information access, not source import direction. The coordinator submits fresh plans and bound routines to the same runtime. A search-only request can return directly through authorized retrieval. A search step in a workflow goes through the common runtime and a registered search handler. Model output, search results and MCP messages cannot grant authority.

## 2. Module inventory

| ID | Module | Primary package | Owned responsibility | Primary requirement family |
|---|---|---|---|---|
| MOD-01 | Presentation and interaction | `adapters/inbound/` | CLI, desktop UI, MCP request/response mapping | FR_87–93, FR_94–96, FR_102 |
| MOD-02 | Retrieval | `modules/retrieval/` | Indexing, ranking, evidence and selection | FR_6–13, FR_125 (joint) |
| MOD-03 | Planning | `modules/planning/` | Intent, typed proposals, clarification, bounded replanning | FR_14–19, FR_125 (joint) |
| MOD-04 | Routines | `modules/routines/` | Authoring, versions, parameters, compatibility and replay preparation | FR_68–79, FR_101 (joint) |
| MOD-05 | Execution runtime | `core/runtime/` | Validate, schedule, authorize via security, dispatch and verify | FR_20–27, FR_95–100 (joint) |
| MOD-06 | Security | `core/security/` | Grants, approval, privacy and effect policy | FR_1–5, FR_21–25, FR_90–92, FR_103 (joint) |
| MOD-07 | Capability management | `core/capabilities/` | Schemas, registration, readiness and compatible routing | FR_80–86 |
| MOD-08 | History and recovery | `core/runtime/` and repository ports | Intent journal, evidence, snapshots, reconciliation | FR_26–27, FR_97–103 |
| MOD-09 | Integration | `adapters/outbound/`, `extensions/` | Actual technology calls and operation-specific verification | FR_28–67, FR_87–89 (joint), FR_104–124, FR_126–129 |

This is a family-level allocation, not exhaustive traceability. FR_46 is superseded by the expanded extraction obligation; it is not a separate active implementation task. FR_127 covers live spreadsheet writing; FR_128 and FR_129 are distinct pilots. Source classification and provisional priority do not select a release. The application coordinator and persistence infrastructure are supporting components, not additional business-module IDs.

## 3. Module specifications

Interface signatures below are illustrative Python-style contracts outside the implemented MOD-02 checkpoints. Each module exposes a small public interface (for example `service.py` or a package export); callers do not import private helpers or directly edit another module's tables. Resource references and caller context must be resolved and checked by trusted code, not accepted as authority from clients.

### MOD-01 — Presentation and interaction

- **Owns:** input normalization, displaying clarification and approval prompts, progress/results, cancellation requests, scoped MCP request mapping.
- **Does not own:** permissions decisions, execution dispatch, verified status or database access.
- **Public interactions:** `submit_task(request, caller)`, `search(query, caller)`, `run_routine(id, bindings, caller)`, `cancel_run(run_id, caller)` through application input ports; subscribe to authorized progress events.
- **Components:** CLI controller, desktop controller/view model, MCP server adapter, event presenter. PySide6 is the intended desktop toolkit; CLI first.
- **Dependencies:** application input ports and event contracts only; the local approval UI collects decisions for MOD-06. MCP status/cancel is caller-scoped and external proposals require local authorization. Duplicate request keys return the original run; conflicting reuse is rejected.
- **Data ownership:** transient presentation state, no authoritative execution state.
- **Verification:** denied external request cannot dispatch; local approval required where applicable; UI shows partial/uncertain results accurately; cancellation does not imply rollback; UI remains responsive during background work.

### MOD-02 — Retrieval

- **Owns:** authorized source discovery, extraction status, source revisions, chunks, lexical/vector indexes, ranking, evidence and candidate selection support.
- **Does not own:** grants, planning or arbitrary file mutations.
- **Public interface:** `index(scope, context)`, `refresh(source_ref, context)`, `search(query, scope, context) -> SearchResult`, `resolve_candidate(candidate_id, context) -> SourceRef`.
- **Components:** source scanner, versioned extractors, index manager, keyword and semantic strategies, hybrid ranker, evidence builder.
- **Dependencies:** MOD-06 authorization; extraction, OCR, embedding and index repository ports. Candidate IDs are not permission tokens.
- **Data ownership:** documents, chunks, OCR regions, extraction revisions and index manifest. Keep text/vector revisions consistent, exclude revoked sources immediately, mark disconnected sources unavailable rather than deleted.
- **Technical direction:** SQLite FTS5/BM25, multilingual E5-small, NumPy cosine, reciprocal rank fusion, local Tesseract. Index supported TXT/CSV/DOCX/PDF/PNG/JPEG and local HTML where supported; use OCR on pages without usable native text. Return locations, status and evidence, not just filenames. General pictorial search is outside the contract.
- **Verification:** native and OCR retrieval fixtures, ambiguous candidate handling, revoked scopes, changed/deleted/disconnected sources, encrypted/corrupt inputs and rank/evidence evaluation. Consequential low-confidence OCR requires confirmation; Bengali support remains an evaluation question.

#### Implemented discovery checkpoint — Issue #4

The scanner implementation at `7a038c9` merged through PR #5 at `bddd9d9`. The discovery package at that checkpoint was:

```text
src/aether/modules/retrieval/
├── __init__.py
├── models.py
├── path_safety.py
└── scanner.py
```

| File | Implemented responsibility |
|---|---|
| `models.py` | Internal discovery dataclasses: `FileRecord`, `ScanError`, `ScanResult` |
| `path_safety.py` | Filesystem path checks and validation helpers |
| `scanner.py` | Traversal, discovery coordination, format filtering, metadata collection and error reporting |

Public discovery entry point:

```python
from aether.modules.retrieval.scanner import scan_directory

# Implemented signature (body omitted):
def scan_directory(directory: Path) -> ScanResult:
    ...
```

The scanner recursively discovers files through iterative depth-first traversal. TXT, CSV, DOCX and PDF extensions match case-insensitively. `FileRecord` contains an absolute resolved `path`, normalized `extension`, `size_bytes` and nanosecond modification timestamp `modified_ns`. `ScanError` holds `path`, `error_type` and `message`; each `ScanResult` has independent `files` and `errors` lists.

Root validation rejects explicit parent traversal, linked roots and linked root ancestors, missing roots and non-directory roots. Discovery excludes symbolic links and conservatively rejects Windows reparse-point flags visible in metadata. Resolved paths are checked against the root and for location changes. Queued directories are revalidated before enumeration, including an explicit directory type check. Recoverable entry and directory failures are reported while discovery continues elsewhere; invalid roots raise rather than producing a successful empty scan. Automated regression tests cover discovery, metadata, boundary checks, queued-path changes, recovery and result independence; exact platform evidence is in [journal.md](../journal.md).

**Scope and remaining limitations**

- The caller must establish authorization before scanning. MOD-06 authorization, grants, revocation and resource identity integration remain future work. A path, `FileRecord` or `ScanResult` does not confer authorization; these internal structures do not replace shared `SourceRef`, `SearchResult` or authorization contracts.
- Path-based checks are not a complete production security boundary. TOCTOU races remain possible: concurrent path replacement can occur between validation and use. Hard links, mount points and filesystem aliases require further policy and identity considerations.
- Python Windows `lstat` behavior varies across reparse-point categories. Cloud-backed and redirected folders need representative testing. Native junction verification passed for the tested Windows configuration; Windows symbolic link tests were skipped because of privilege restrictions, so their Windows behavior is not fully verified.
- Future index refresh must distinguish intentionally skipped entries, inaccessible sources and confirmed deletions. Absence from one scan is not sufficient proof of deletion; the current result is not a deletion inventory.
- Issue #4 is metadata-only discovery. Issue #6 adds native extraction and Issue #8 adds structure-aware chunking. The broader retrieval interfaces above remain target design.

#### Implemented extraction checkpoint — Issue #6

Issue #6 implemented native extraction in `src/aether/modules/retrieval/extraction/` at `5f2b895`. It merged through PR #7 at `5f38b1c` and the developer confirmed closure. The scanner and default extractor composition share the `NativeDocumentFormat` suffixes in retrieval's `models.py`.

| File | Implemented interface or responsibility |
|---|---|
| `base.py` | `Extractor` Protocol with a read-only `version: str` property and `extract(source: FileRecord, stream: BinaryIO) -> ExtractionResult`. Strategies receive a validated, seekable binary stream positioned at its start and leave it open. |
| `registry.py` | `ExtractorRegistry.register(extension, extractor)`, `get(extension) -> Extractor \| None` and `extensions: frozenset[str]`. Registration lowercases the suffix and rejects duplicates and values without a leading dot followed by at least one character. Lookup is case-insensitive. |
| `composition.py` | `create_default_registry(limits=DEFAULT_LIMITS) -> ExtractorRegistry` creates a fresh registry with the four built-ins. `create_default_service(limits=DEFAULT_LIMITS) -> ExtractionService` shares the same limits instance across the service and strategies. |
| `service.py` | `ExtractionService(registry, limits=DEFAULT_LIMITS)` and `extract(source: FileRecord, approved_root: Path) -> ExtractionResult`. Owns validation, file opening and closing, input budget enforcement and strategy dispatch. |
| `source_validation.py` | Root and source boundary checks, discovery metadata validation, and pathname and handle freshness checks. |
| `models.py`, `limits.py` | Immutable result records, status and error enums, configurable budgets and output accounting. |

**Source validation and stream ownership**

The caller establishes authorization for `approved_root`. The service validates the root and its ancestors using the shared path checks, requires an absolute source path without `..`, checks source ancestors for symbolic links and visible Windows reparse-point flags, and requires the resolved path to stay within the root and match the recorded path. The source must be a regular file with a suffix matching its record and the same size and nanosecond modification time as at discovery. Validation precedes registry lookup. A valid source with no registered extractor returns `unsupported` before opening the file.

For a registered suffix, the service opens the source once in binary read mode. Before dispatch it checks handle metadata against the initial pathname observation, revalidates the pathname against both observations and checks input bytes. After the strategy returns, it compares handle metadata again and repeats pathname validation before accepting the result. These checks compare file type, redirection, size, `mtime_ns` and device/inode identity when both compared observations have a nonzero inode. A detected change or failed pathname revalidation during extraction yields `stale_source` and discards the strategy result, including its text and OCR candidates. The service closes the handle on exit. TXT and CSV detach their text wrappers, and DOCX rewinds the same stream after preflight.

**Format conventions**

| Format and version | Retained blocks and locations |
|---|---|
| TXT · `txt-v1` | UTF-8 with optional BOM. One-based physical lines, including skipped lines in the count. Whitespace-only lines are skipped. Line terminators are removed and other whitespace is preserved. |
| CSV · `csv-v1` | Comma-delimited UTF-8 with optional BOM using strict `csv.reader`. One-based logical records count headers and skipped records. Quoted line breaks stay within their record. Rows with only blank or whitespace-only cells are skipped. Cell values remain strings. |
| DOCX · `docx-v1` | Supported top-level body paragraphs and tables in document order. Paragraphs, tables and each table's rows have separate one-based numbering, including skipped items. Whitespace-only paragraphs and rows are skipped. Merged cell values can repeat across layout-grid positions according to python-docx. |
| PDF · `pdf-v2` | Native pypdf text as one block per page with non-whitespace text, using one-based page positions. Textless pages can yield OCR candidate locations. Encrypted PDFs are outside supported extraction. |

CSV and DOCX rows retain a tuple of cell strings and a text representation joined with ` | `. DOCX preflight checks ZIP member count and declared uncompressed sizes, then opens each member to validate its local header and detect unsupported ZIP features before parsing. Preflight reads no member payload and writes no files. A missing document body or recognized invalid package, XML or row structure fails extraction.

PDF processing checks the page's `/Contents` before extraction. It accepts an absent entry, null, a stream or an array of streams within the parser's limit. For a page without usable native text, the OCR candidate scan looks for inline images or image XObjects invoked by a `Do` operation, including those reached through invoked Form XObjects. Unused image resources do not qualify. The iterative traversal uses a form's resource dictionary if the form defines one, otherwise the page's resources. It tracks forms on the active path to reject cycles while permitting repeated invocations, and stops at the first qualifying image without decoding image pixels. A classified page error is recorded with its location and later pages are still processed.

**Results and failure semantics**

`ExtractionResult` contains `source`, `status`, optional `extractor_version`, and tuples of `blocks`, `ocr_locations` and `errors`. It and the nested result records are frozen dataclasses. Each `TextBlock` carries `text`, a `SourceLocation(kind, number, table_number=None)` and optional tuple `cells`. Location kinds are `line`, `row`, `paragraph`, `table_row` and `page`. Each `ExtractionError` has a stable `kind` plus the diagnostic `error_type`, `message` and optional `location`.

Stable kinds are `malformed_document`, `encryption`, `unsupported_encryption`, `unsupported_archive`, `resource_limit`, `filesystem`, `invalid_encoding`, `source_validation`, `stale_source` and `unsupported_format`. For example, invalid UTF-8 in TXT or CSV is `invalid_encoding`, a CSV parser field-size failure is `resource_limit`, and a recognized unsupported DOCX ZIP feature is `unsupported_archive`. A filesystem I/O error is classified as `filesystem` unless it prevents pathname revalidation during extraction, in which case the service reports `stale_source`. Unrecognized parser exceptions can propagate.

| Condition | Status |
|---|---|
| Valid source with no registered strategy | `unsupported` |
| Document-level failure, including stale source or document-wide budget exhaustion | `failed`, with text and OCR candidates discarded |
| Native blocks and no errors or OCR candidates | `success` within the supported native scope |
| PDF native blocks with page errors or OCR candidates | `partial` |
| PDF without native blocks and with errors, even if candidates exist | `failed` |
| PDF without native blocks or errors, with OCR candidates | `needs_ocr` |
| No native blocks, OCR candidates or errors | `empty` |

OCR candidates can remain actionable on `needs_ocr`, `partial` and page-level `failed` results. The version is absent before dispatch and identifies the strategy that ran after dispatch, including when the service rejects its result.

**Provisional resource limits**

`ExtractionLimits` is frozen and accepts nonnegative integers. Limits are inclusive. The output character budget counts Unicode code points in both the joined row text and its separate cell strings, including separators in the joined text.

| Scope | Setting | Default |
|---|---|---|
| Document input | `max_input_bytes` | 50 MiB |
| Document output | `max_output_characters`, `max_blocks` | 5,000,000 characters, 100,000 blocks |
| PDF document | `max_pdf_pages` | 1,000 pages |
| DOCX ZIP | `max_docx_members`, `max_docx_member_bytes`, `max_docx_total_bytes` | 10,000 members, 64 MiB declared uncompressed per member, 256 MiB declared uncompressed total |
| PDF OCR scan per textless page | `max_pdf_ocr_form_depth`, `max_pdf_ocr_form_invocations`, `max_pdf_ocr_operations` | 32 nested forms, 1,000 form invocations, 100,000 inspected operations |

Document-wide application limits fail the extraction and clear output. PDF OCR traversal limits apply per page, so this kind of failure preserves results from independent pages. Parser limits can also surface as `resource_limit`, according to where they are encountered. The values are engineering defaults pending formal requirements.

**Scope and remaining limitations**

- Caller-established authorization is required. MOD-06 integration remains future work.
- Filesystem checks mitigate races without making observation and access atomic. Discovery stores size and modification time, which can miss a same-metadata replacement before extraction-time identity observations.
- Resource budgets do not guarantee hard parser memory or runtime limits. Parser process isolation is deferred.
- OCR candidate detection establishes invoked image content on a textless page. Whether the image contains recognizable text remains unknown.
- Native extraction covers the format conventions above. Issue #8 adds chunking in the checkpoint below. Comprehensive element extraction, OCR execution, persistent indexing, incremental refresh, embeddings, ranking and candidate selection remain future work.

See [decisions.md](../decisions.md) for rationale and [journal.md](../journal.md) for verification.

#### Implemented chunking checkpoint — Issue #8

Commit `66a9219d99a38c54b44227e313aa7adfd6c39455` implements the chunker on `feature/8-document-chunking`. Issue #8 remains open and unmerged.

| File under `src/aether/modules/retrieval/chunking/` | Implemented responsibility |
|---|---|
| `__init__.py` | Package marker |
| `chunker.py` | Functional Facade for extraction outcome mapping, resource admission, ordinal assignment and explicit typed result construction |
| `config.py` | Frozen, validated `ChunkingConfig` and `DEFAULT_CONFIG` |
| `grouping.py` | Structural compatibility, pending-block management and construction of frozen, slotted `ChunkCandidate` values with block tuples and known lengths |
| `models.py` | Frozen chunk, span, error and result records and the status and error-kind enums |
| `splitting.py` | Generator for whitespace-preferred boundaries, overlap and source spans within an oversized block |

The public entry point lives in `retrieval/chunking/chunker.py`.

```python
def chunk_document(
    extraction: ExtractionResult,
    config: ChunkingConfig = DEFAULT_CONFIG,
) -> ChunkingResult:
    ...
```

The function is a pure, filesystem-independent transformation of native extraction results, with immutable configuration and result contracts under correctly typed internal inputs. The pipeline depends on `chunker → grouping → splitting`, with configuration and models as shared foundations. See [design patterns](DESIGN_PATTERNS.md#implemented-chunking-patterns--issue-8).

**Grouping, splitting and provenance**

- Chunks follow extraction order with deterministic zero-based ordinals. Consecutive retained TXT lines or DOCX paragraphs of the same kind can share a chunk when their combined length including newline separators fits. CSV rows, DOCX table rows and PDF pages are independent. Empty block text is ignored.
- Oversized blocks split within their own source location. For a non-final fragment, splitting scans backward from the hard boundary for a position just after whitespace. The earliest allowed position is the fragment start plus the greater of `overlap_characters + 1` and `max_characters // 2`. If the scan finds no whitespace, it uses the hard boundary. The final fragment ends at the block end. Configurable overlap applies only between fragments of the same block. Each step advances and the spans cover the entire non-empty block.
- Spans are half-open Unicode code-point offsets into the extracted block text. A split chunk is exactly its indicated slice. Reconstruct a grouped chunk by joining its ordered slices with one newline between blocks. Inserted separators have no spans.

**Outcomes and context**

| Condition | Chunking outcome |
|---|---|
| Extraction is `SUCCESS` or `PARTIAL`, yields at least one candidate and all candidates pass admission | `SUCCESS`, including native text from a partial result |
| Extraction is `EMPTY`, or eligible extraction yields no chunks | `EMPTY` |
| Extraction is `NEEDS_OCR`, `UNSUPPORTED` or `FAILED` | `SKIPPED` |
| A candidate exceeds a document-level chunking budget | `FAILED` with `RESOURCE_LIMIT`, the rejected candidate's location and zero chunks |

Every result retains the source record, extraction status, extraction errors, OCR candidate locations, extractor version, chunker version and effective configuration. The chunker version `chunker-v1` identifies grouping and splitting behavior. The effective configuration records the resource policy.

**Provisional resource limits**

| Setting | Default |
|---|---:|
| `max_characters` | 800 |
| `overlap_characters` | 100 |
| `max_chunks` | `20_000` |
| `max_output_characters` | `10_000_000` |

All four values must be plain integers. Size, count and total output limits must be positive. Overlap must be nonnegative and strictly smaller than the per-chunk size. Character budgets count Unicode code points. Cumulative output includes inserted separators and repeated overlap. The count and cumulative output budgets are inclusive.

Admission uses the candidate's known length before any rejected text is joined or sliced. If both limits reject the same candidate, the count-limit diagnostic takes precedence. On rejection the facade stops at that candidate, discards accumulated chunks and retains extraction context. A grouped candidate reports its first block's location. These defaults are provisional engineering safeguards. Product-level memory targets remain open, and the logical budgets impose no hard process-memory ceiling.

**Scope and remaining limitations**

- Character sizing gives no embedding-token guarantee. Splits can bisect Unicode grapheme clusters and can emit whitespace-only fragments.
- Grouping follows retained extraction blocks. Omitted physical structures such as blank TXT lines or blank DOCX tables may leave neighboring retained blocks eligible to group.
- Built-in producers supply coherent extraction results with unique retained source locations. The chunker trusts those contracts. Comprehensive runtime validation of custom or deserialized producers is deferred to their input boundary.
- CSV header enrichment and retrieval-quality evaluation remain future work. Source catalog, persistence, indexing, incremental refresh, OCR execution, embeddings, ranking and production authorization are outside Issue #8. Candidate IDs, source paths and chunk metadata convey no authorization.
- The proposed next milestone is a persistent source catalog and revision tracking, followed by SQLite FTS5 lexical indexing and incremental refresh.

See [journal.md](../journal.md#2027-01-01--featretrieval-implement-structure-aware-document-chunking) for implementation history and developer verification.

### MOD-03 — Planning

- **Owns:** interpreting intent, preparing relevant catalog context, generating typed workflow proposals and requesting clarification or bounded replanning.
- **Does not own:** direct Windows actions, grants, approval, arithmetic, conversion or success claims.
- **Public interface:** `propose(intent, observations, catalog_view) -> PlanProposal`, `replan(plan, observation, remaining_budget) -> PlanProposal`.
- **Components:** intent interpreter, context builder, model gateway, schema parser, clarification policy, replanning coordinator.
- **Dependencies:** model port, read-only capability catalog, scoped retrieval through application coordination. Local model primary; external planning only through explicit approved abstract/public fields, with private binding local.
- **Data ownership:** transient proposal/context; accepted workflow versions belong to routine storage, actual run snapshots to history.
- **Verification:** valid/invalid JSON, unknown capability, missing parameters, ambiguity, held-out combinations, bounded replan, private-marker tests and no direct dispatch. Benchmark model candidates before selection. Conditional summaries must be evidence-backed or fall back to attributed excerpts.

### MOD-04 — Routines

- **Owns:** card-based or verified-history authoring, typed inputs, drafts, versions, compatibility, test requests and replay preparation.
- **Does not own:** independent executor, automatic grants, automatic execution based on similarity.
- **Public interface:** `create_draft(source)`, `bind(version_id, inputs, context) -> WorkflowPlan`, `save_version(draft)`, `request_test(version_id, bindings)`, `list_routines()`; edits produce a new version and invalidate relevant test eligibility.
- **Components:** routine manager, builder, parameter binder, version manager, compatibility checker and preference resolver.
- **Dependencies:** routine repository port, catalog view, application test/replay use cases. All actual test and replay runs use MOD-05 with fresh checks.
- **Data ownership:** routine definitions, versions, parameter schemas and test references; approved scoped preferences through their designated repository. Immutable run snapshots stay with MOD-08. Deletion/retention details remain open.
- **Verification:** compatible planner-free replay, incompatible blocked replay, parameter type failures, disabled/missing capabilities, revoked grants, edited routine requiring retest; offline replay only when dependencies are offline-compatible.

### MOD-05 — Execution runtime

- **Owns:** workflow compilation, dependency ordering, target resolution coordination, eligibility checks, intent recording, dispatch, independent postcondition evaluation, cancellation and bounded retry coordination.
- **Does not own:** concrete app libraries, AI-generated authority, UI rendering or unconditional fallback.
- **Public interface:** `submit(plan, context) -> RunRef`, `advance(run_id)`, `request_cancel(run_id, context)`, `get_status(run_id, context) -> RunStatus`.
- **Components:** validator, scheduler, executor, target resolver, verifier, lifecycle state machine and foreground ownership controller.
- **Dependencies:** MOD-06 authorization, MOD-07 resolver, MOD-08 journal/reconciliation, capability port, progress event sink. Optional replan requests return through application coordination, avoiding a runtime-to-planner import cycle.
- **Data ownership:** transient execution coordination; durable run/step records owned by MOD-08. One run owns foreground automation at a time.
- **Verification:** unknown IDs, invalid schemas and dependency references, denied/stale approval, changed targets, collisions, cancellation, verified partial results and uncertain effects. Initial configurable limits: eight mutating operations per fresh task, two recovery attempts per failed step; visible deadlines. Every dispatch is revalidated; unsafe recovery stops or asks the user.

### MOD-06 — Security

- **Owns:** distinct read/write grants, authorized app/network scopes, effect policy, approval decisions, revocation and disclosure rules.
- **Does not own:** planning, actual external operation or release selection.
- **Public interface:** `authorize_access(resource, effect, context)`, `evaluate_action(bound_action, context) -> Decision`, `record_local_approval(action_digest, decision, expiry)`, `revoke(grant_id)`.
- **Components:** grant service, canonical resource resolver policy, approval manager, network/disclosure policy, file protection and capture policy.
- **Dependencies:** grant/approval repository and resource identity observation ports. Actual filesystem/window/network observations come from adapters.
- **Data ownership:** grants, approvals, policy settings. Approval binds run/step, operation and adapter version, normalized arguments, resolved resources, effects and relevant versions; change or expiry invalidates it.
- **Verification:** denied access before read or effect, revoked index/routine handles, changed approval digest, path/junction and redirect cases, collision protection, external disclosure markers. Run as standard user; hand off elevation/password dialogs. New outputs default; sole approved backed-up in-place exception is `file.find_replace`. This is not a sandbox guarantee for arbitrary subprocesses.

### MOD-07 — Capability management

- **Owns:** unique stable capability IDs, versioned schemas, effect declarations, handler/verifier bindings, dependency probes, readiness and tested alternative routing.
- **Does not own:** execution authority or guarantee of support from registration alone.
- **Public interface:** `register(definition, handler)`, `describe(id)`, `list_catalog(context)`, `resolve(id, requested_outcome)`, `probe(id)`.
- **Components:** registry, manifest loader, readiness service and route resolver. Bootstrap registers reviewed first-party packs explicitly. No arbitrary downloaded plugin code.
- **Dependencies:** capability contract and readiness probes; no concrete pack imports in core.
- **Data ownership:** catalog metadata and enabled-pack configuration. States: Ready, Available to enable, Dependency missing, Unsupported. Enabling a pack grants no extra permission.
- **Verification:** duplicate/unknown ID rejection, schema/handler mismatch, unavailable dependencies, compatible route selection, no silent substitution, independent extension exercise without executor changes. Recheck readiness before dispatch.

### MOD-08 — History and recovery

- **Owns:** durable intent, step outcomes, evidence, run snapshots, reconciliation and retention operations.
- **Does not own:** arbitrary retry decisions or unverified success.
- **Public interface:** `record_intent(bound_action, key)`, `record_outcome(step, evidence)`, `load_run(run_id)`, `find_uncertain_steps()`, `reconcile(step, observation) -> ReconciliationResult`.
- **Components:** journal service, recovery coordinator, snapshot store, evidence redactor and history query service.
- **Dependencies:** journal repository, current-state observation contracts, MOD-06 scope checks for history access/removal. Runtime decides whether a bounded retry is eligible after reconciliation.
- **Data ownership:** runs, step records, immutable workflow snapshots, execution events and bounded redacted evidence. Exact retention policy pending.
- **Verification:** crash before dispatch, after dispatch, after external success before journal commit; no false success or duplicate effect; caller-scoped history; routine edits do not alter previous snapshots. SQLite cannot atomically commit an external click/save with a DB transaction.

### MOD-09 — Integration and capability packs

- **Owns:** technology-specific operations, capability handlers, independent operation-specific observation, dependency probes and structured errors.
- **Does not own:** global policy, AI intent interpretation or bypass routes.
- **Public contracts:** capability `execute(bound_action) -> ActionObservation`, `verify(bound_action, observation) -> VerificationEvidence`, `probe() -> Readiness`; specialized model, OCR, embedding, repository and browser ports as needed.
- **Components:** desktop/UIA, Office COM/UIA, document/spreadsheet, browser, terminal, settings, OCR/embedding, model and MCP client adapters; reviewed extension packs. A small handler can itself be the adapter.
- **Dependencies:** inward-facing ports/shared models and concrete external libraries. Packs compose adapters; core never imports packs.
- **Data ownership:** external artifacts belong to the user's authorized destination; transient worker/app handles and isolated profiles belong to adapters, not durable business records.
- **Verification:** format round trips and typed identifiers, document provenance, independent app identity, target/focus checks, Office absent/fallback tests, isolated conversion profiles, timeouts and dependency probes. COM runs on a dedicated STA worker; fallback only after reconciliation and only when equivalent. UIA/DOM first, fresh OCR label targeting when supported; no universal UI coverage. MCP host/client and server use scoped common runtime contracts; third-party host is separately evaluated.

## 4. Shared contracts and ownership

| Contract | Producer / owner | Consumer | Essential fields (proposed) |
|---|---|---|---|
| UserIntent | Application / planning | Planner, routine binding | Goal, constraints, selected references |
| WorkflowPlan | Planning or routines | Runtime | Version, step IDs, capability IDs, arguments, dependencies, expected effects |
| BoundAction | Runtime | Security, capability handler | Resolved target identities, normalized args, operation/adapter version, effect |
| CapabilityDefinition | Registry | Planner, routine builder, runtime | ID, version, schemas, readiness, effect, execute/verify bindings |
| ApprovalDecision | Security | Runtime | Digest, local actor, decision, scope, expiry |
| VerificationEvidence | Handler/verifier | Runtime, journal | Observed postcondition, target/output identity, evidence locator, status |
| RunTrace | History | Runtime, authorized presentation | Run and step IDs, snapshot, events, outcomes, evidence |
| SearchResult | Retrieval | Application, planning | Source ID/revision, locator, relevance, extraction status |

Use Pydantic for serialized schemas as proposed in v1.5. Keep untrusted proposal data distinct from resolved/authorized runtime objects. Schema validity alone never confers authorization.

## 5. Dependency and data ownership rules

```mermaid
flowchart LR
    UI[Inbound adapters] --> API[Application input ports]
    APP[Application use cases] --> API
    APP --> MOD[Functional modules and core]
    MOD --> PORT[Outbound ports and shared models]
    AD[Concrete adapters] --> PORT
    PACK[Capability packs] --> PORT
    PACK --> AD
    BOOT[Bootstrap] --> APP
    BOOT --> AD
    BOOT --> PACK
```

Arrows here denote source-code dependencies. `bootstrap.py` is the composition root; it constructs dependencies and registers handlers. Contracts must not import concrete implementations. Avoid circular dependencies; use explicit injection rather than a global service locator. One SQLite database is acceptable, with module-owned repositories and migrations; no cross-module writes to private tables.

| Logical data group | Owner | Illustrative records |
|---|---|---|
| Retrieval | MOD-02 | Sources, chunks, OCR regions, index manifest |
| Routine | MOD-04 | Definitions, versions, typed inputs, preferences |
| Security | MOD-06 | Grants, approval digests, policy settings |
| Catalog | MOD-07 | Pack configuration and catalog metadata |
| History | MOD-08 | Run snapshots, steps, events, evidence |

Keep private runtime data outside Git, for example under `%LOCALAPPDATA%/Aether/`. Store credentials in an appropriate secure credential store. Database schema and retention periods remain separate design decisions.

## 6. Example: find, convert and open a CSV

```mermaid
sequenceDiagram
    actor U as User
    participant A as Application
    participant P as Planner
    participant R as Runtime
    participant C as Registry
    participant S as Security
    participant J as Journal
    participant H as Capability handler
    U->>A: Find expenses CSV and open converted workbook
    A->>P: Propose workflow using catalog and permitted context
    P-->>A: Typed plan
    A->>R: Submit plan
    loop Each eligible step (search, convert, open)
        R->>C: Resolve operation and readiness
        R->>S: Resolve/check current access and applicable approval
        alt Eligible and approved where required
            R->>J: Persist intent
            R->>H: Execute bound action
            H-->>R: Observation
            R->>H: Verify expected postcondition
            H-->>R: Evidence or uncertainty
            R->>J: Persist outcome
        else Blocked or ambiguous
            R-->>A: Wait, clarify or report blocked
        end
    end
    R-->>A: Actual outcomes and evidence
    A-->>U: Verified result or partial/failed/uncertain outcome
```

The loop is schematic: dependent steps do not run after an unmet prerequisite. An uncertain effect must be reconciled before retry or fallback. The local approval UI interaction is omitted for readability. Search results may require explicit source choice. Conversion and opening are separate outcomes.

## 7. Directory mapping

```text
src/aether/
├── main.py
├── bootstrap.py
├── application/             # Coordinator, use cases, facade
├── core/
│   ├── models/              # Shared typed data contracts
│   ├── runtime/             # MOD-05, MOD-08
│   ├── security/            # MOD-06
│   └── capabilities/        # MOD-07
├── ports/
│   ├── inbound/
│   └── outbound/
├── modules/
│   ├── retrieval/           # MOD-02
│   ├── planning/            # MOD-03
│   └── routines/            # MOD-04
├── adapters/
│   ├── inbound/             # MOD-01: cli, desktop_ui, mcp_server
│   └── outbound/            # MOD-09: technology and persistence adapters
└── extensions/              # Registered capability packs
tests/                       # unit, contract, integration, acceptance, fixtures
```

`tests/` is at repository root, not under `src/aether/`. Create packages incrementally; do not generate empty layers merely to match the target tree.

## 8. Initial integration and acceptance

| Slice | Deliverable | Evidence |
|---|---|---|
| Foundation | Shared schemas, registry, security, runtime, journal, CLI; deterministic fixture planner | Unknown operation rejected; denied write has no effect; intent before dispatch |
| First capability | CSV-to-XLSX plus scoped search work in parallel | Reopen workbook, preserve leading zeros, prevent formula injection and collisions |
| Extension exercise | PDF-to-DOCX through same contract | Native text/page provenance; no runtime rewrite |
| Local planning | Local model port and find/choose/convert/open workflow | Valid plan, separate conversion/open evidence, failure attribution |
| Reuse | Typed versioned routines and tested replay | No fresh planner call for compatible replay, incompatible runs blocked |
| Expansion | UI, additional packs and MCP subject to agreed scope | Contract, integration and Windows acceptance evidence per operation |

Follow unit, contract, integration and acceptance tests. Mandatory authorization and verification are present from the first executable slice. Preserve actual failures and unsupported configurations. The v1.5 target is a complete Windows workflow by Week 8; these slices are not a new schedule or frozen release scope.

## 9. Open decisions and references

- Exact method signatures, model schemas, DB migrations, process boundaries and individual module owners require team review.
- Model selection, hardware budgets, supported app versions, OCR thresholds, retention, routine deletion and spreadsheet export policies require evaluation or stakeholder decision.
- `src/` is the accepted development layout; any course-specific submission packaging remains a separate question.
- Basis: Aether Requirements Baseline Draft 1.1 (simplified working copy), [ARCHITECTURE.md](ARCHITECTURE.md), Aether AI Development Context v1.5 (command lifecycle, retrieval, capability contracts, adapter rules and local integration).
- Implementation evidence is recorded in the Issue #4 discovery, Issue #6 extraction and Issue #8 chunking checkpoints above. The broader integration and acceptance plan remains proposed. Update this document when contracts or ownership change; record rationale and affected requirements/tests.
