# Aether — Development Environment Setup

## 1. Purpose

This guide describes how to reproduce the Aether Python development environment on Linux and Windows.

Aether targets Windows 11. Platform-independent components, including search and retrieval, can also be developed and tested on Linux.

## 2. Development Tools

| Tool | Requirement | Purpose |
|---|---|---|
| Git | Installed | Version control and team collaboration |
| Python | 3.12.x | Project runtime |
| uv | Installed | Python and dependency management |
| pytest | Managed by uv | Automated testing |
| SQLite FTS5 | Required | Full-text search |

The team agreed to use Python 3.12 and uv for GitHub Issue #2.

## 3. Install uv

### Linux — Bash

Download the official installer:

```bash
curl -LsSf https://astral.sh/uv/install.sh -o /tmp/uv-install.sh
```

Inspect the installer:

```bash
less /tmp/uv-install.sh
```

Execute it:

```bash
sh /tmp/uv-install.sh
```

### Windows — PowerShell

Install uv using Windows Package Manager:

```powershell
winget install --id astral-sh.uv -e
```

Reopen the terminal if uv is not immediately available.

### Verify Installation

```bash
uv --version
```

## 4. Clone the Repository

From your preferred development directory:

```bash
git clone https://github.com/SayTas/DP-1-Project_Aether.git
cd DP-1-Project_Aether
```

Issue #2 is available on `main` through PR #3 (`c068a28`). The Issue #4 scanner merged through PR #5 (`bddd9d9`). Issue #6 extraction merged through PR #7 (`5f38b1c`) and the developer confirmed closure. Issue #8 chunking verification is anchored to `66a9219` on `feature/8-document-chunking`. Check branch and working-tree state before selecting the task branch.

## 5. Set Up the Python Environment

The following commands apply to both Linux and Windows:

```bash
uv python install 3.12
uv sync --locked
```

uv creates a local virtual environment using the project's dependency configuration and lockfile. Setuptools discovers packages under `src/` and uv installs Aether as an editable package. At the Issue #6 implementation commit, `uv sync --locked` uses python-docx 1.2.0, pypdf 7.4.2 and lxml 6.2.1 from `uv.lock`.

Do not modify or replace the operating system's existing Python installation.

## 6. Verify the Environment

Check the project Python version:

```bash
uv run --locked python --version
```

The expected version is Python 3.12.x.

Run the environment smoke tests:

```bash
uv run --locked pytest -v tests/test_environment.py
```

Expected results:

- `test_python_version` passes.
- `test_sqlite_fts5_available` passes.
- Both tests complete successfully.

## 7. Dependency Management

Add a runtime dependency:

```bash
uv add PACKAGE_NAME
```

Add a development-only dependency:

```bash
uv add --dev PACKAGE_NAME
```

Review and commit changes to both `pyproject.toml` and `uv.lock`.

Coordinate changes to shared dependencies with affected teammates.

Do not manually edit `uv.lock` or use pip to manage project dependencies independently of uv.

## 8. Environment Files

| File or directory | Purpose | Tracked by Git |
|---|---|---|
| `pyproject.toml` | Project metadata and dependency requirements | Yes |
| `.python-version` | Default project Python version | Yes |
| `uv.lock` | Resolved dependency versions | Yes |
| `.gitignore` | Git exclusion rules | Yes |
| `tests/` | Automated tests | Yes |
| `.venv/` | Local virtual environment | No |
| `.pytest_cache/` | Local testing cache | No |
| `__pycache__/` | Python bytecode cache | No |

## 9. Developing Across Operating Systems

Maintain separate repository clones and virtual environments on Windows and Linux.

Synchronize committed source code through GitHub instead of sharing a physical virtual environment.

Before switching operating systems, commit and push the intended changes to the task branch.

After switching, enter the corresponding repository and task branch, check the working tree, and run:

```bash
git pull --ff-only
uv sync --locked
uv run --locked pytest -v
```

Follow [the team Git workflow](git-workflow.md) when managing branches, commits and pull requests.

## 10. Verification Record

| Environment | Verification | Status |
|---|---|---|
| Kali Linux | Initial Python environment and lockfile | Passed |
| Ubuntu Linux — LOQ | Locked setup and both smoke tests before the merge | 2 passed in 0.01–0.02s |
| Native Windows 11 | Locked setup and both smoke tests at `7df8719` on 2026-12-28 | 2 passed in 0.31s |

Both platforms used Python 3.12.16, uv 0.14.0 and pytest 9.2.0.

```bash
uv sync --locked
uv run --locked pytest -v
```

Locked setup succeeded and both `test_python_version` and `test_sqlite_fts5_available` passed. The Windows working tree remained clean.

After PR #3 merged at `c068a28`, the developer independently ran `git switch main`, `git pull --ff-only origin main`, `uv sync --locked` and `uv run --locked pytest -v` on Ubuntu: both environment tests passed.

For the Issue #4 regression suite at `7a038c9`, run `uv run --locked pytest -v -rs`; for native junction verification, run `uv run --locked pytest -v -rs tests/test_scanner_windows.py` on Windows. The recorded results are Ubuntu 32 passed / 1 skipped and Windows 27 passed / 6 skipped, with the focused Windows test passing. Windows symbolic link creation was restricted by WinError 1314; skips are neither passes nor implementation failures. See [journal.md](journal.md) for the complete evidence.

### Native extraction verification — Issue #6

At `5f2b89571c246687ec5cb8a3c26ae4ef4974b59f`, Python 3.12.16 was verified on Ubuntu and in a separate native Windows 11 virtual environment. To reproduce the full suite with skip reasons and check the lockfile offline from a prepared environment:

```bash
uv run --locked pytest -v -rs
uv lock --check --offline
```

On native Windows, run the acceptance files together:

```powershell
uv run --locked pytest -v -rs tests/test_extraction_windows.py tests/test_scanner_windows.py
```

Ubuntu passed the offline lock check and reported 231 passed and 7 Windows-only skips. Native Windows passed locked sync with uv 0.14.0, reported 229 passed and 9 symbolic-link privilege skips, and passed all seven focused acceptance cases without elevation or Developer Mode. Each full run collected 238 tests with zero failures. See [journal.md](journal.md) for build, timings and skip details.

### Structure-aware chunking verification — Issue #8

The verification record is anchored to `66a9219d99a38c54b44227e313aa7adfd6c39455`. Issue #8 uses the existing lockfile and adds no dependencies. From a prepared clone at that revision, use the locked setup, offline lock check and regression commands below.

```bash
uv sync --locked
uv lock --check --offline
uv run --locked pytest -q -rs
uv run --locked pytest -q -rs --import-mode=importlib
uv run --locked pytest -q -rs tests/test_chunker.py tests/test_chunking_config.py tests/test_chunking_integration.py tests/test_chunking_models.py
```

On native Windows, run the platform-specific files together:

```powershell
uv run --locked pytest -q -rs tests/test_extraction_windows.py tests/test_scanner_windows.py
```

Both full modes passed 383 cases on Ubuntu and 381 on native Windows. The seven Ubuntu skips require native Windows. The nine Windows skips reflect existing symbolic-link privilege restrictions, including WinError 1314. The focused runs on Windows passed 152 chunking cases and seven platform-specific cases. See [journal.md](journal.md) for exact developer-observed timings and environment details.

## 11. Related Documentation

- [Team Git workflow](git-workflow.md)
- [Decision log](decisions.md)
- [Change journal](journal.md)
- [Active missions](missions.md)
- [GitHub Issue #2](https://github.com/SayTas/DP-1-Project_Aether/issues/2)
