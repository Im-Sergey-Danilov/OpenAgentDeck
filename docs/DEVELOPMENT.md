# Development

```bash
docker compose up -d postgres redis
cd backend
uv venv && uv pip install -r pyproject.toml
export AUI_DATABASE_URL=postgresql+asyncpg://aui:aui@localhost:5432/aui   # expose the postgres port first
alembic upgrade head
uvicorn app.main:app --reload --port 8080

cd ../frontend
npm install
npm run dev                 # http://localhost:5173, proxies /api to :8080
```

New schema changes: `alembic revision --autogenerate -m "..."`.

## Tests

The suite starts the real app with a fake model server and a fake MCP server. It needs Postgres with pgvector and
Redis; it creates and wipes a database whose name must end in `_test`.

```bash
docker run -d --rm --name aui-test-pg -e POSTGRES_USER=aui -e POSTGRES_PASSWORD=aui -p 55432:5432 pgvector/pgvector:pg16
docker run -d --rm --name aui-test-redis -p 56379:6379 redis:7-alpine
cd backend && uv sync --group dev && uv run pytest -q
```

Other servers: set `AUI_TEST_DATABASE_URL` and `AUI_TEST_REDIS_URL`. CI (`.github/workflows/ci.yml`) runs the
tests, the frontend type check and build, and a Docker build.

## Translations

Interface texts are written in English and wrapped in `t('...')` (`frontend/src/lib/i18n`). German lives in
`de.ts`, keyed by the English text; a missing entry falls back to English. Users choose the language under
Settings → Account; admins set the default under General.

## Adding an integration

No code needed for in-house systems: Admin → Integrations → Add integration → **Custom API**, then import its
OpenAPI/Swagger spec (or describe endpoints by hand), describe what the system is, choose shared or per-user
credentials and who may use it.

For a reusable integration written in code:

1. Create `backend/app/services/connectors/<name>.py` with a `Connector` subclass: `kind`, `title`,
   `credential_fields` and a `tools()` method. Mark tools that change data with `writes=True` so they need approval.
2. Register it in `services/connectors/registry.py`.
3. In the admin panel, add an instance under **Integrations** and choose who can use it. Users enter their own keys
   under **Settings → Integrations**.

Connectors that also implement `MemorySource.fetch_memory()` (see `mail.py`, `zulip.py`) feed the memory engine automatically.

**MCP servers:** add an integration of type **MCP server** with its HTTP endpoint (Streamable HTTP transport).
Its tools appear automatically; tools the server does not mark read-only ask for approval (configurable).

## OpenAI-compatible API

Personal API keys (Settings → API keys) work with any OpenAI client at `<host>/api/v1`:
`GET /models`, `POST /chat/completions` (streaming supported, always returns `usage`), `POST /tokens/count`.
