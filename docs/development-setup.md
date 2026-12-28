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

To test Issue #2 before it merges into `main`, switch to the feature branch in the new clone before setting up Python.

```bash
git switch feature/2-python-environment
```

## 5. Set Up the Python Environment

The following commands apply to both Linux and Windows:

```bash
uv python install 3.12
uv sync --locked
```

uv creates a local virtual environment using the project's dependency configuration and lockfile.

Do not modify or replace the operating system's existing Python installation.

## 6. Verify the Environment

Check the project Python version:

```bash
uv run --locked python --version
```

The expected version is Python 3.12.x.

Run the environment smoke tests:

```bash
uv run --locked pytest -v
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

Final Ubuntu verification is pending after the current merge of `origin/main` into the feature branch.

## 11. Related Documentation

- [Team Git workflow](git-workflow.md)
- [Decision log](decisions.md)
- [Change journal](journal.md)
- [Active missions](missions.md)
- [GitHub Issue #2](https://github.com/SayTas/DP-1-Project_Aether/issues/2)
