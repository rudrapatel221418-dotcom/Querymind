# QueryMind – Intelligent Database Copilot with Self-Correcting AI Agents

## 1. Project Overview

**QueryMind** is an AI-powered natural-language-to-SQL database assistant built with Python, FastAPI, Streamlit, MySQL, SQLGlot, and Google Gemini. It allows non-technical business users to ask questions in plain English, automatically converts them into validated read-only MySQL queries, self-corrects recoverable SQL errors, executes them safely, explains both the SQL and results in simple English, and generates interactive Plotly visualizations.

---

## 2. Problem Statement

Non-technical business employees often depend on software developers or database analysts for routine data retrieval because they do not know SQL. This creates reporting bottlenecks and slows down data-driven decision-making. Giving LLMs direct database access without strict guardrails, however, introduces severe risks such as accidental data deletion, SQL injection, and hallucinated analytics.

---

## 3. Project Objectives

- Enable natural-language querying over a relational MySQL database.
- Automatically discover database tables, columns, primary keys, and foreign-key relationships.
- Enforce strict read-only SQL security using SQLGlot AST parsing, RBAC permissions, and a read-only MySQL account.
- Recover from fixable SQL errors automatically using a bounded (max 2 retries) self-correcting AI agent.
- Provide plain-English SQL explanations, grounded result summaries, and automatic Plotly visualizations.
- Maintain multi-turn conversation memory, persistent query audit logs, and usage analytics.

---

## 4. Key Features

- **Schema-Aware Text-to-SQL**: Keyword + 1-hop foreign-key schema retrieval powered by SQLAlchemy Inspector and Google Gemini.
- **Self-Correcting SQL Agent**: Captures recoverable SQL errors and re-prompts Gemini (max 2 retries), always re-validating with SQLGlot.
- **Defense-in-Depth Security**: SQLGlot AST validation (single `SELECT` only, blocks DDL/DML/multi-statements/dangerous functions), table & column RBAC, row limits, query timeouts, and a dedicated read-only MySQL user.
- **Plain-English Explanations**: Separate SQL explanation and Pandas-grounded result summary (with PII redaction).
- **Interactive Analytics & UI**: Streamlit dashboard with SQL preview/approval mode, KPI cards, auto-selected Plotly charts, schema explorer, history, and usage analytics.
- **Dockerized Deployment**: Multi-container `docker-compose.yml` for MySQL, FastAPI, and Streamlit.

---

## 5. Technology Stack

| Layer | Technology |
| :--- | :--- |
| **Language** | Python 3.13 |
| **LLM Provider** | Google GenAI Python SDK (`gemini-3.5-flash-lite` configurable via `.env`; optional Groq backup) |
| **Backend API** | FastAPI + Uvicorn + Pydantic |
| **Frontend UI** | Streamlit + HTTPX |
| **SQL Validation** | SQLGlot (MySQL AST parsing) |
| **Database & ORM** | MySQL 8.0 + SQLAlchemy + PyMySQL |
| **Data & Charts** | Pandas + Plotly |
| **Testing & Config** | Pytest, python-dotenv |
| **Deployment** | Docker & Docker Compose |

---

## 6. System Architecture

```mermaid
flowchart LR
    User["User (Browser)"] --> UI["Streamlit Frontend (:8501)"]
    UI -->|"HTTP + Bearer Token"| API["FastAPI Backend (:8000)"]
    API --> Auth["Auth & RBAC"]
    API --> Schema["SchemaManager (SQLAlchemy Inspector)"]
    API --> Agent["Self-Correcting AI Agent (Gemini)"]
    Agent --> Validator["SQLGlot AST Validator"]
    Validator --> Executor["Read-Only QueryExecutor"]
    Executor --> BizDB[("querymind_db (Read-Only)")]
    API --> AppDB[("querymind_app (History & Analytics)")]
```

---

## 7. Folder Structure

```text
querymind/
├── .env.example                 # Environment variable template
├── .gitignore                   # Git exclusions (.env, .venv, caches)
├── .dockerignore                # Docker build context exclusions
├── Dockerfile.backend           # FastAPI container definition
├── Dockerfile.frontend          # Streamlit container definition
├── docker-compose.yml           # Multi-service orchestration
├── pytest.ini                   # Pytest configuration
├── requirements.txt             # Python dependencies
├── README.md                    # Project documentation
├── database/
│   ├── schema.sql               # Business DB schema (8 tables)
│   └── sample_data.sql          # Sample 2025 business dataset
├── app/
│   ├── main.py                  # FastAPI entry point, CORS, Request-ID, handlers
│   ├── config.py                # Environment configuration loader
│   ├── api/                     # Route handlers, Pydantic schemas, auth deps
│   ├── ai/                      # Gemini & Groq clients, prompts, SQL generator, self-corrector, explainer
│   ├── database/                # DB config, dual engines, ORM models, schema extractor, executor
│   ├── security/                # Auth handler, RBAC, SQLGlot validator
│   ├── services/                # Query orchestration, persistent history, analytics
│   └── utils/                   # Custom exceptions
├── frontend/
│   ├── app.py                   # Streamlit entry point & sidebar navigation
│   ├── api_client.py            # HTTPX client for FastAPI
│   ├── chart_helper.py          # Pandas + Plotly auto-charting & KPIs
│   └── views/                   # Login, Chat Dashboard, Schema Explorer, History, Settings
├── scripts/                     # Setup, DB init, and live evaluation scripts
└── tests/                       # Automated Pytest unit & integration tests
```

---

## 8. Installation Instructions

```powershell
git clone <your-repo-url>
cd querymind
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

---

## 9. Environment Configuration

Copy `.env.example` to `.env` and fill in your credentials (never commit `.env`):

```powershell
Copy-Item .env.example .env
```

Key variables:
- `GEMINI_API_KEY`: Your Google AI Studio Gemini API key
- `GEMINI_MODEL`: e.g., `gemini-3.5-flash-lite`
- `BIZ_DB_NAME`, `BIZ_DB_USER`, `BIZ_DB_PASSWORD`: Read-only business DB (`querymind_db`)
- `APP_DB_NAME`, `APP_DB_USER`, `APP_DB_PASSWORD`: Application metadata DB (`querymind_app`)
- `AUTH_SECRET_KEY`: Strong random secret in production

---

## 10. Database Setup

1. Import the business database:
   ```powershell
   mysql -u root -p -e "SOURCE database/schema.sql;"
   mysql -u root -p -e "SOURCE database/sample_data.sql;"
   ```
2. Create the dedicated read-only user (`querymind_readonly`) for `querymind_db` and metadata user (`querymind_admin`) for `querymind_app`.
3. Initialize metadata tables:
   ```powershell
   python scripts/init_app_db.py
   ```

---

## 11. Application Execution (Local)

**Terminal 1 – Backend (FastAPI):**
```powershell
uvicorn app.main:app --reload
```
**Terminal 2 – Frontend (Streamlit):**
```powershell
streamlit run frontend/app.py
```
- **Streamlit UI**: http://localhost:8501
- **Swagger API Docs**: http://127.0.0.1:8000/docs

---

## 12. API Documentation

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/auth/register` | Register a new user (`viewer` / `analyst`) |
| `POST` | `/auth/login` | Authenticate and obtain Bearer token |
| `POST` | `/auth/logout` | Revoke active Bearer token |
| `GET` | `/health` | Service & MySQL health check |
| `GET` | `/schema` | Permitted schema metadata for current user |
| `POST` | `/query` | Full NL → SQL → Validate → Execute → Explain pipeline |
| `POST` | `/generate` | Generate & validate SQL preview without executing |
| `POST` | `/validate` | Validate SQL with SQLGlot + RBAC |
| `POST` | `/execute` | Execute approved SQL on read-only DB |
| `POST` | `/explain` | Explain SQL or query results |
| `GET` | `/history` | User query audit history |
| `GET/POST` | `/conversations` | List or create conversations |
| `GET` | `/analytics` | Query usage and performance metrics |

---

## 13. Testing Instructions

Run the complete automated test suite (73 unit & integration tests):
```powershell
python -m pytest -v
```
Run the live accuracy & security benchmark:
```powershell
python scripts/run_phase15_eval.py
```

---

## 14. Docker Deployment

```powershell
# Build and start MySQL, FastAPI, and Streamlit
docker compose up --build -d

# View logs
docker compose logs -f

# Stop containers
docker compose down
```

---

## 15. Screenshots

*(Add screenshots of your running QueryMind UI here for your internship report:)*
- `docs/screenshots/login.png` — Login Screen
- `docs/screenshots/chat_dashboard.png` — AI Chat, SQL Preview, and Plotly Chart
- `docs/screenshots/schema_explorer.png` — Database Schema Explorer
- `docs/screenshots/analytics.png` — Usage Analytics & Audit History

---

## 16. Future Enhancements

- Persist registered users and revoked tokens in `querymind_app` MySQL tables.
- Add semantic/vector schema retrieval for enterprise databases with 100+ tables.
- Support PostgreSQL and SQL Server dialects via SQLGlot.
- Add CSV/Excel report export and scheduled email digests.
