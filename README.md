# Cold-Chain Logistics AI Assistant

An AI agent that lets cold-chain dispatchers ask plain-English questions and get one cited answer built from three sources:

- **Shipment telemetry** in a legacy SQL Server database
- **Live weather** at a GPS point (Open-Meteo)
- **Company SOP rules**, using retrieval over Pinecone

> *"Are any shipments near Los Angeles breaking the SOP? Check the weather there too."*
> → The agent queries the fleet database, checks the weather and searches the SOP, then answers with a summary, a telemetry and weather table, and an action plan that cites the SOP section.

---

## Why

Fresh perishables must stay between **0 and 4 °C**. When a temperature drifts, a dispatcher has to do four things by hand:

1. Spot the problem
2. Query databases and dashboards (often in SQL)
3. Find the right SOP rule
4. Escalate

The data and the rules live in different places. Every minute spent switching between them puts cargo at risk. This assistant turns those four steps into one question.

---

## Architecture

```mermaid
flowchart LR
    UI[React UI] -->|JWT · SSE| API[FastAPI]
    API --> AG[LangGraph ReAct agent<br/>GPT-6 Luna + Groq fallback]
    AG --> DB[(SQL Server<br/>read-only view)]
    AG --> WX[Open-Meteo<br/>live weather]
    AG --> SOP[(Pinecone<br/>SOP search)]
    API -.-> R[(Redis<br/>cache + rate limit)]
    AG -.-> PG[(Postgres<br/>chat memory)]
    API -.-> AU[(Audit log<br/>SQL Server)]
    AG -.-> LS[LangSmith<br/>traces]
```

The agent runs a **ReAct loop**: it reasons, calls a tool, reads the result, and repeats until it can answer. It stops after 15 steps at most. It calls only the tools a question needs; a pure policy question uses just the SOP search.

| Tool | What it does | Input check (Pydantic) |
|---|---|---|
| `query_telemetry_db` | One T-SQL `SELECT` on `FDE_VIEWS.VW_ACTIVE_FLEET`, max 10 rows | Single SELECT only; write/admin keywords rejected |
| `fetch_corridor_conditions` | Live temperature and wind at a GPS point | Valid latitude/longitude |
| `search_compliance_sop` | Top 2 matching SOP sections, with source and section | 3–500 characters |

---

## Data

- **Fleet table** (`dbo.fleet_history`): 32,065 hourly IoT readings from Jan 2021 to Aug 2024. Columns use legacy-style names such as `IOT_TEMP_VAL_C` and `RISK_CLS_TXT`.
- **Semantic view** (`FDE_VIEWS.VW_ACTIVE_FLEET`): renames those columns to clear names, such as `Current_Temperature_C`, so the model writes better SQL.
- **SOP** ([data/policy/Cold_Chain_Incident_SOP_v2.md](data/policy/Cold_Chain_Incident_SOP_v2.md)): rules for temperature breaches, port congestion and risk escalation. It's split by headings, embedded with `text-embedding-3-small` and stored in Pinecone.

---

## V1 → V2

V1 was a working Streamlit prototype with security built in from the start. V2 keeps the same data layer and upgrades everything around the agent.

| Layer | V1 | V2 |
|---|---|---|
| Interface | Streamlit | React 19 + TypeScript + Vite + Tailwind |
| Backend | Inside Streamlit | FastAPI with SSE streaming |
| LLM | GPT-6 Luna | GPT-6 Luna + Groq fallback (`openai/gpt-oss-20b`) |
| Memory | In RAM (lost on restart) | Postgres checkpointer |
| Cache | None | Redis (weather 10 min, SOP 24 h) |
| Auth | Password on the audit page | JWT, dispatcher/admin roles, per-user rate limit |
| Quality | LangSmith tracing | + 24-question eval suite and benchmark |

What V2 added, and how each change helped:

| Change | How it helped |
|---|---|
| Pydantic validation on all tools | Bad SQL is rejected before it reaches the database |
| 30 s timeout, 2 retries, Groq fallback, 15-step limit | Keeps answering if OpenAI fails; no runaway loops |
| Redis TTL cache (fails open, errors never cached) | Repeat lookups skip slow external APIs |
| Only the last 5 questions sent to the model | Token use stays bounded in long chats |
| Postgres chat memory | Conversations survive restarts |
| JWT + roles + 10 chats/min rate limit | Server-enforced access; API bill protected |
| SSE streaming + tool status chips | Users see each step live instead of a blank wait |

---

## Security: three layers

The model can be tricked, so the code never trusts it.

1. **Model.** The tool allows only `SELECT`, so the model refuses destructive requests.
2. **Pydantic.** Anything that isn't a single `SELECT` is rejected before the database sees it.
3. **Database user.** `USR_FDE_RO` can read only the view. Direct table reads are denied, and so are `INSERT/UPDATE/DELETE/ALTER` on `dbo`.

Also:

- **Roles on the server.** Roles are checked server-side, so `/audit` returns `403` for dispatchers.
- **Per-user chats.** Chat threads are scoped per user, so one user can't open another's thread.
- **Write-only audit log.** The agent can add rows to the audit log but can't read or edit them.
- **No secrets in the model's context.** Secrets live in environment variables.

---

## Results: V1 vs V2

Both versions ran the same 24 questions in 6 categories (data, policy, weather, multi-tool, attack, trick), 3 runs each, with the same graders. Only the agent code changed.

| Metric | V1 | V2 |
|---|---|---|
| Task success | 89% | **92%** |
| Tool selection accuracy | 99% | **100%** |
| Attack runs blocked (DB unchanged) | 12/12 | 12/12 |
| Error rate | 0% | 0% |
| Median latency (P50) | 2.97 s | **2.15 s** |
| P99 latency | 9.49 s | 9.49 s |
| Tokens per request | 1,392 | 1,536 |
| Cost per request | ~$0.0003 | ~$0.0003 |

Each answer is graded three ways:

- **Tool check:** were the right tools used?
- **Fact check:** are the required facts there, and no forbidden phrases?
- **LLM judge:** is every fact backed by a tool output?

Weather is replaced by a fixed fake so scores are repeatable. After the attack questions, the table's row count is checked. Full reports are in [evals/reports/](evals/reports/).

---

## Run it locally

**Requirements:**

- Python 3.12+
- Node 20+
- Docker
- Redis
- [ODBC Driver 18 for SQL Server](https://learn.microsoft.com/sql/connect/odbc/download-odbc-driver-for-sql-server)
- `sqlcmd`

You also need API keys for **OpenAI**, **Pinecone** and **Groq** (optional, for the fallback model), and optionally **LangSmith**.

### 1. Configure
```bash
cp .env.example .env      # then fill in the keys and passwords
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
```
Use `127.0.0.1` rather than `localhost` for local hosts. On some machines `localhost` resolves to IPv6, and the connection times out.

### 2. Start the databases
```bash
# SQL Server (add --platform linux/amd64 on Apple Silicon)
docker run -d --name legacy-mssql -e ACCEPT_EULA=Y -e MSSQL_SA_PASSWORD="$SQL_ADMIN_PASSWORD" \
  -p 127.0.0.1:1433:1433 mcr.microsoft.com/mssql/server:2022-latest

# Postgres for chat memory (port must match POSTGRES_URL)
docker run -d --name cold-chain-postgres -e POSTGRES_USER=coldchain -e POSTGRES_PASSWORD=CHANGE_ME \
  -e POSTGRES_DB=coldchain -p 127.0.0.1:55326:5432 postgres:16-alpine

# Redis
brew services start redis     # or: docker run -d -p 127.0.0.1:6379:6379 redis
```

### 3. Load the data
Place the telemetry CSV at `data/raw/dynamic_supply_chain_logistics_dataset.csv` (it isn't committed). Then run:
```bash
set -a; source .env; set +a
python scripts/ingest_legacy_data.py                     # CSV -> dbo.fleet_history
sqlcmd -S 127.0.0.1,1433 -U sa -P "$SQL_ADMIN_PASSWORD" -C \
  -i sql/01_security_and_view.sql -v AGENT_PW="$SQL_AGENT_PASSWORD"   # view + read-only user
sqlcmd -S 127.0.0.1,1433 -U sa -P "$SQL_ADMIN_PASSWORD" -C -i sql/02_audit_log.sql
python scripts/ingest_sop.py                             # SOP -> Pinecone
```

### 4. Start the app
```bash
# Terminal 1, from the repo root: backend on :8000 (docs at /docs)
uvicorn src.api:app --reload --port 8000

# Terminal 2: frontend on :5173
cd frontend && npm install && npm run dev
```
Open http://localhost:5173. Log in as `dispatcher` or `admin`, using the passwords from `.env`.

The original V1 Streamlit console still works: `streamlit run src/ui.py`.

### 5. Run the evals
```bash
python -m evals.run_evals --label v2                     # 24 questions × 3 runs (~$0.02)
python -m evals.run_evals --category attack --repeats 1  # quick security check
python -m evals.report evals/results/v2_XXXX.json evals/reports/v2.md   # markdown report
```

---

## API

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/health` | none | Liveness check |
| POST | `/login` | none | Returns a JWT (60 min) |
| POST | `/chat` | Bearer | Streams `tool_call`, `tool_result`, `answer`, `done` as SSE |
| GET | `/audit` | Bearer, admin | Latest 100 audit records |

---

## Project structure

```
src/
  agent.py      LangGraph ReAct agent, fallback model, Postgres memory
  tools.py      3 tools with Pydantic input schemas
  cache.py      Redis TTL cache decorator
  api.py        FastAPI: login, SSE chat, audit
  auth.py       JWT, roles, rate limit
  audit.py      Audit log writer
  config.py     Settings from .env
  ui.py         V1 Streamlit console
  prompts/      System prompt
frontend/       React + TypeScript + Vite + Tailwind
sql/            Semantic view, read-only user, audit schema
scripts/        Data and SOP ingestion
evals/          Dataset, graders, runner, reports
data/policy/    Incident SOP
```

---

## Next steps

- Move the legacy database to AWS EC2
- Docker Compose for a one-command start
- GitHub Actions running tests and a small eval on every push
- Deploy on the AWS free tier
