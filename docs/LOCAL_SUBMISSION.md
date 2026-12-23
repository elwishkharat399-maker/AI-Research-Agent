# Local SQLite fix and submission - 24 October 2026

## Confirmed cause

The active default database was `data/research.db` under this project. Neither the local .env nor the diagnostic process supplied DATABASE_PATH. The database had the Windows ReadOnly attribute (attributes 33 = ReadOnly + Archive). A direct SQLite write reproduced `SQLITE_READONLY` (code 8), while creating/writing/removing a temporary file in its parent directory succeeded. SQLite reported `query_only=0`, journal mode `delete`, and `quick_check=ok`.

The filesystem attribute was the demonstrated cause. There was no missing commit: Store.connect already uses SQLite's transaction context manager to commit successful operations, roll back exceptions, and close every connection. We did not determine what originally set the ReadOnly attribute.

## Repair and preservation

- Created and validated a SQLite backup at `data/backups/research-before-readonly-fix-20261024-152202.db`.
- Cleared only the database file's ReadOnly attribute. ACLs and the database location were left unchanged.
- Confirmed a rolled-back write now succeeds and the database bytes matched the pre-fix baseline before HTTP verification.
- Compared all 43 original session payloads after HTTP verification: all remained identical. There are now 44 sessions because the verification added one explicitly labelled demo report, left unsaved in history. No old rows/tables were deleted or reset.
- Kept .env and the configured LLM/research workflow unchanged. No UI files were edited.

## Small code changes

`backend/main.py` resolves DATABASE_PATH from the project root (or accepts an absolute path), defaults an unset/blank value to `data/research.db`, and logs the absolute path at startup.

`backend/services/store.py` normalizes its path, creates parent directories, and performs one real INSERT followed by rollback at startup. This tests both database and journal writability without retaining a probe row. Failure now includes the actual path and permission guidance; there is no fallback to another database. Existing transaction handling is retained.

`.env.example` documents path resolution and SQLite permissions. `tests/test_store.py` adds temporary-database regressions for initialization, commits, rollback, preservation, Windows ReadOnly behavior, startup failures, path resolution, and HTTP session persistence. `.gitignore` and `scripts/prepare_submission.py` exclude local state and secrets from the submission.

## Verification completed

- Targeted database/API tests: 32 passed.
- Complete Python/backend suite: 281 passed, with one upstream Starlette/httpx deprecation warning.
- Frontend unit tests: 13 passed.
- Connected browser tests: 20 passed, using isolated ports 8001/5174 and a separate database.
- Frontend production build: passed.
- Real local HTTP checks: health 200, config 200, session creation 201, short demo research completed, save/unsave 200, report download 200.
- Independent SQLite connection confirmed the completed session persisted and all 43 original session payloads were unchanged; integrity check remained `ok`.

An initial sandboxed pytest attempt could not create its temporary directory and encountered a read-only old cache. Tests were rerun successfully outside the sandbox with fresh project-local temporary directories and caching disabled. This was separate from the application's database fault.

Live paid-provider calls were not needed for this database fix. The short HTTP research check used the application's existing Demo mode, without changing the default/provider configuration. For live-provider acceptance, select Live in a new session and submit one short topic; provider credentials, quotas, and external availability still apply.

## Run the current checkout

From the project directory, use two terminals:

```powershell
.\.venv-local\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

```powershell
npm --prefix frontend run dev
```

Open http://localhost:5173. API documentation is at http://127.0.0.1:8000/docs. If the backend is already running on 8000, reuse it rather than launching another process. When both ports are free, `./start.ps1` or `.\.venv-local\Scripts\python.exe run.py` starts both servers together.

If the Windows ReadOnly attribute is accidentally reapplied, stop the backend, inspect the logged database path and back it up first. For this confirmed default database only:

```powershell
(Get-Item -LiteralPath '.\data\research.db').IsReadOnly = $false
```

The parent directory must also allow file creation/modification because SQLite creates journals next to the database. Do not delete the database or change DATABASE_PATH to hide a permissions problem.

## Prepare the submission ZIP

```powershell
.\.venv-local\Scripts\python.exe scripts\prepare_submission.py
```

The script creates a timestamped ZIP under `submission/`, prints its path and SHA256, checks CRCs, and writes regular writable file metadata instead of propagating Windows ReadOnly bits. It includes the current working source files, frontend lockfile, configuration templates, tests, scripts, and documentation. No commit or Git archive is required, so uncommitted fixes are included.

It excludes .env and local credentials, databases and backups, .git, virtual environments, node_modules, build outputs, caches, logs, temporary files, browser-test output, and older submission archives. It checks packaged content against local credential values without printing them. Your database/history and backup remain on this computer; they are not distributed in the ZIP. `.gitignore` alone does not filter a Windows Explorer ZIP, so use this script rather than compressing the entire project folder.

## Recipient setup after extraction

Extract the ZIP first. Open a terminal inside its `ai-research-agent` folder. Install Python 3.11+ and Node.js 22.12+, then:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path -LiteralPath '.env')) { Copy-Item -LiteralPath '.env.example' -Destination '.env' }
npm --prefix frontend ci
.\.venv\Scripts\python.exe run.py
```

Demo mode requires no provider credentials. A fresh writable `data/research.db` is created only in the recipient's extracted project, since private research history is intentionally not submitted. For live use, the recipient supplies their own credentials in .env. Never run the app directly inside the ZIP.
