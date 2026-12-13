# Security check record

Last run: 2026-11-26. Python 3.12.10; FastAPI 0.165.0; pytest 9.2.0; Bandit 1.8.3; pip-audit 2.8.0; WeasyPrint 70.0; Node dependencies per `package-lock.json`.

- `pytest -q`: 9 passed. Covers score math, N/A, incomplete answers, signup/login, tenant isolation, role checks, assessment submission/review/PDF download, evidence type and hash checks, task ownership, and per-organisation catalogue overrides.
- `bandit -r app`: no issues identified (396 lines scanned).
- `pip-audit -r requirements.txt`: no known vulnerabilities found after dependency updates.
- `npm audit --omit=dev`: 0 vulnerabilities.
- `npm run build`: TypeScript check and Vite production bundle passed.
- `alembic upgrade head` and `python seed.py`: passed against a clean disposable SQLite database; seed created 27 controls, 1 synthetic organisation, 4 demo users, 1 approved sample assessment, and 6 sample records.
- Pytest reports one upstream Starlette deprecation warning because its TestClient currently uses the installed HTTPX compatibility path; test behavior passes.

The PostgreSQL Docker Compose stack was not launched in this Windows session. PostgreSQL 18 is installed and running on the host, but the compose services were verified only through configuration and the app's SQLite test suite.

Run from `backend/` to repeat the checks:

```text
pytest
bandit -r app
pip-audit -r requirements.txt
```

The default Docker Compose credentials and demo credentials are local-only examples and must be replaced before any shared deployment. The pip scanner initially flagged the earlier pinned JWT, multipart, Starlette, WeasyPrint, pytest, and transitive versions; the requirements were upgraded, python-jose was replaced by PyJWT, and the final audit reported no known vulnerabilities.

Container-stack verification was not possible on this host: Docker Desktop is absent and `wsl --status` reports that WSL is not installed. Enabling WSL requires Windows feature setup and a restart, which was not performed. The existing PostgreSQL service was left untouched; API integration tests used SQLite.
