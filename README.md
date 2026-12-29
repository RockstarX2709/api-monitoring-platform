# API Pulse — Production-Grade API Monitoring & Observability Platform

API Pulse is a full-stack API availability, latency forensics, and incident observability platform built with **FastAPI**, **asyncio**, **SQLAlchemy 2.0**, **PostgreSQL**, **WebSockets**, **React**, **TypeScript**, and **Recharts**.

It monitors HTTP/HTTPS services concurrently with bounded async concurrency, DNS-rebinding-safe SSRF protection, per-endpoint timing breakdowns (DNS, TCP connect, TTFB, total duration), failure classification, transient-only exponential backoff with jitter, circuit breakers, deduplicated incident lifecycles, and real-time WebSocket dashboard streaming.

---

## Key Features

- **Concurrent Async Monitoring Engine**
  - Individualized per-endpoint scheduling (`next_check_at`) using a 1-second scheduler tick.
  - Persistent pooled `httpx.AsyncClient` connections with keep-alive reuse and bounded concurrency (`asyncio.Semaphore`).
  - Per-endpoint `asyncio.Lock` preventing overlapping checks for the same service.
  - Granular timing breakdown: DNS resolution, TCP connect, Time-To-First-Byte (TTFB), and total request duration.
  - Graceful shutdown draining in-flight probes before closing HTTP pools and database connections.
- **Reliability Engineering**
  - Failure classification (`DNS_FAILURE`, `CONNECTION_ERROR`, `TLS_ERROR`, `TIMEOUT`, `HTTP_4XX`, `HTTP_5XX`, `UNEXPECTED_STATUS`, `SSRF_BLOCKED`, `REDIRECT_LIMIT`).
  - Smart retry policy: retries only transient errors (`TIMEOUT`, `CONNECTION_ERROR`, `HTTP_5XX`) using exponential backoff with randomized jitter; skips retries on permanent `4xx`, TLS, or SSRF errors.
  - Per-endpoint Circuit Breaker (`CLOSED` → `OPEN` → `HALF_OPEN`) to avoid hammering persistently failing dependencies.
  - Configurable failure thresholds, recovery thresholds, and alert cooldown windows to prevent alert storms.
- **Security & SSRF Defense**
  - Strict tenant isolation: every endpoint, log, incident, notification, and WebSocket stream is scoped to its owning `user_id`.
  - Multi-layer SSRF protection: URL scheme/userinfo checks, private/loopback/link-local/CGNAT/IPv6-ULA IP blocking, cloud metadata blocking (`169.254.169.254`, `metadata.google.internal`), safe manual redirect hop re-validation, and a custom `SsrfSafeNetworkBackend` that pins the validated IP on `connect_tcp` to defeat DNS rebinding.
  - `bcrypt` password hashing, JWT authentication, sliding-window rate limiting (`429` + `Retry-After`), security headers, and log secret redaction.
- **Real-Time Observability & Incident Management**
  - Authenticated per-user WebSocket (`/api/v1/ws`) broadcasting live `check_result`, `incident_created`, `incident_updated`, and `worker_health` events.
  - Full incident lifecycle (`OPEN` → `ACKNOWLEDGED` → `RESOLVED`) with deduplication, failure counts, duration tracking, and automated recovery detection.
  - Multi-channel notifications (`IN_APP`, async SMTP `EMAIL`, SSRF-validated `WEBHOOK`) with delivery logs.
- **8-Page SaaS Frontend**
  - Dashboard, Monitored APIs, Add/Edit API, Endpoint Details, Incident Management, Analytics, Notification Settings, and Account Settings.

---

## Architecture

```mermaid
flowchart LR
    UI["React + TypeScript + Recharts UI"] -->|REST + JWT| API["FastAPI API Layer"]
    UI -->|WS /api/v1/ws| WSM["WebSocket Manager"]

    API --> MW["Security & Rate-Limit Middleware"]
    MW --> REPO["Repository Layer (Tenant-Isolated)"]
    REPO --> DB[("PostgreSQL 16 / SQLite")]

    POLLER["Async Polling Engine (Bounded Semaphore + Per-Endpoint Locks)"] --> SSRF["SSRF-Safe Transport (Pinned IP + Manual Redirects)"]
    SSRF -->|HTTP/HTTPS Probes| TARGETS["Monitored Target APIs"]
    POLLER --> INC["Incident & Notification Service"]
    INC --> SMTP["Async SMTP / Webhooks"]
    POLLER --> WSM
    POLLER --> DB
```

---

## Database ER Diagram

```mermaid
erDiagram
    users ||--o| user_preferences : has
    users ||--o{ monitor_endpoints : owns
    users ||--o{ incidents : owns
    users ||--o{ notification_logs : receives
    monitor_endpoints ||--o| monitoring_configs : configured_by
    monitor_endpoints ||--o{ health_check_logs : records
    monitor_endpoints ||--o{ incidents : triggers
    incidents ||--o{ notification_logs : generates

    users {
        string id PK
        string email UK
        string hashed_password
        string full_name
        boolean is_active
    }
    monitor_endpoints {
        string id PK
        string user_id FK
        string name
        string url
        string http_method
        int check_interval_seconds
        enum current_status
        enum circuit_state
        datetime next_check_at
        float uptime_percentage_24h
    }
    monitoring_configs {
        string id PK
        string endpoint_id FK
        int failure_threshold
        int recovery_threshold
        int max_retries
        int circuit_breaker_threshold
        int alert_cooldown_seconds
    }
    health_check_logs {
        string id PK
        string endpoint_id FK
        datetime timestamp
        int status_code
        float response_time_ms
        float dns_time_ms
        float connect_time_ms
        float ttfb_ms
        boolean is_success
        enum failure_category
    }
    incidents {
        string id PK
        string endpoint_id FK
        string user_id FK
        enum status
        enum severity
        int failure_count
        datetime started_at
        datetime acknowledged_at
        datetime resolved_at
        float duration_seconds
    }
```

---

## Monitoring Engine Workflow

```mermaid
flowchart TD
    TICK["Scheduler Tick (1s)"] --> DUE["Query due active endpoints (next_check_at <= now)"]
    DUE --> LOCK{"Per-endpoint Lock free?"}
    LOCK -- No --> SKIP1["Skip overlapping check"]
    LOCK -- Yes --> CB{"Circuit State OPEN & cooldown active?"}
    CB -- Yes --> SKIP2["Skip probe, advance next_check_at"]
    CB -- No --> ATTEMPT["HTTP Probe via SsrfSafeNetworkBackend"]
    ATTEMPT --> CLASSIFY{"Success or Failure Category?"}
    CLASSIFY -- Transient 5xx/Timeout/Conn --> RETRY{"Attempts <= max_retries?"}
    RETRY -- Yes --> BACKOFF["Exponential Backoff + Jitter"] --> ATTEMPT
    RETRY -- No --> PERSIST["Persist HealthCheckLog & Update Endpoint"]
    CLASSIFY -- Success / Permanent Error --> PERSIST
    PERSIST --> INC["Evaluate Incident Lifecycle & Notifications"]
    INC --> WS["Push Live WebSocket Event"]
```

---

## Incident Lifecycle

```mermaid
stateDiagram-v2
    [*] --> OPEN : Consecutive failures >= failure_threshold
    OPEN --> OPEN : Repeated failure (deduplicated, failure_count++)
    OPEN --> ACKNOWLEDGED : Engineer acknowledges incident
    ACKNOWLEDGED --> ACKNOWLEDGED : Repeated failure (deduplicated)
    OPEN --> RESOLVED : Consecutive successes >= recovery_threshold
    ACKNOWLEDGED --> RESOLVED : Consecutive successes >= recovery_threshold
    OPEN --> RESOLVED : Manual resolution
    ACKNOWLEDGED --> RESOLVED : Manual resolution
    RESOLVED --> [*]
```

---

## Technology Stack

| Layer | Technology | Rationale |
|---|---|---|
| Backend API | FastAPI + Pydantic v2 | Async request handling, OpenAPI docs, strict schema validation |
| Monitoring Worker | `asyncio` + `httpx` + `httpcore` | High-concurrency non-blocking HTTP probes, connection pooling, trace timing hooks |
| Database & Migrations | PostgreSQL 16 + SQLAlchemy 2.0 + Alembic | Relational integrity, composite timeseries indexes, schema migrations |
| Security | `bcrypt`, `python-jose`, `ipaddress`, custom `AnyIOBackend` | Strong hashing, stateless JWT, DNS-rebinding-safe SSRF prevention |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, Recharts | Responsive SPA with real-time charts and WebSocket updates |
| Infrastructure & CI | Docker, Docker Compose, Nginx, GitHub Actions | Reproducible containerized deployment and automated lint/type/test/build checks |

### Architectural Trade-Offs

- **Modular Monolith over Microservices:** Keeping the API server and `PollingEngine` in a single FastAPI lifespan process eliminates cross-service serialization and Redis broker overhead for single-node deployments while keeping `repositories/` and `services/` decoupled enough to extract the poller into a standalone worker later if horizontal sharding is needed.
- **No Mandatory Redis:** Rate limiting (`SlidingWindowRateLimiter`), per-endpoint mutexes (`asyncio.Lock`), and WebSocket fanout (`WebSocketManager`) run in-memory with zero external coordination latency. The trade-off is single-replica worker state; scaling to multiple backend replicas would require swapping those three components to Redis-backed implementations.
- **Time-Window Cap + Retention Pruning:** `AnalyticsRepository` caps raw timeseries points per chart query (`max_points=500`) and `PollingEngine` periodically prunes logs older than `DATA_RETENTION_DAYS` (default `30`), avoiding unbounded memory usage on long-running instances.

---

## API Documentation

Interactive Swagger/OpenAPI docs are served at `GET /docs` when running the backend.

| Area | Endpoints |
|---|---|
| Health | `GET /health`, `GET /health/ready` |
| Auth | `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `POST /api/v1/auth/demo`, `GET /api/v1/auth/me`, `PATCH /api/v1/auth/me`, `POST /api/v1/auth/change-password` |
| Endpoints | `POST /api/v1/endpoints`, `GET /api/v1/endpoints`, `GET /api/v1/endpoints/{id}`, `GET /api/v1/endpoints/{id}/logs`, `PUT /api/v1/endpoints/{id}`, `DELETE /api/v1/endpoints/{id}`, `POST /api/v1/endpoints/{id}/check` |
| Incidents | `GET /api/v1/incidents`, `POST /api/v1/incidents/{id}/acknowledge`, `POST /api/v1/incidents/{id}/resolve` |
| Analytics | `GET /api/v1/analytics/summary`, `GET /api/v1/analytics/overview`, `GET /api/v1/analytics/worker-health` |
| Notifications | `GET /api/v1/notifications/preferences`, `PUT /api/v1/notifications/preferences`, `GET /api/v1/notifications/logs`, `POST /api/v1/notifications/test` |
| Real-Time | `WS /api/v1/ws?token=<jwt>` |

---

## Screenshots

### Dashboard
![Dashboard](docs/screenshots/dashboard.png)

### Monitored APIs
![Monitored APIs](docs/screenshots/endpoints.png)

### Endpoint Details & Timing Breakdown
![Endpoint Details](docs/screenshots/endpoint_details.png)

### Incident Management
![Incident Management](docs/screenshots/incidents.png)

### Fleet Analytics
![Analytics](docs/screenshots/analytics.png)

---

## Setup & Installation

### 1. Environment Variables

Copy `.env.example` to `.env` and set a strong `JWT_SECRET` and database credentials:

```bash
cp .env.example .env
```

Key variables:
- `DATABASE_URL`: `postgresql+asyncpg://user:pass@host:5432/db` (or `sqlite+aiosqlite:///./monitoring.db` for local dev)
- `JWT_SECRET`: Required in `ENVIRONMENT=production` (rejected if left as a default placeholder)
- `ALLOW_PRIVATE_MONITORING_URLS`: Keep `false` in production to enforce SSRF protection against private/loopback ranges
- `POLLER_CONCURRENCY_LIMIT`: Maximum concurrent outbound HTTP checks (default `50`)
- `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`: Optional SMTP credentials for email alerting

### 2. Docker Compose (Recommended)

```bash
cp .env.example .env
# Edit .env with strong JWT_SECRET and POSTGRES_PASSWORD
docker compose up --build -d
```

- **Frontend:** http://localhost:3000
- **Backend Swagger Docs:** http://localhost:8000/docs

### 3. Local Development

**Backend:**
```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**Frontend:**
```bash
cd frontend
npm install
npm run dev
```

---

## Testing & Verification

```bash
# Backend lint, type checking, and test suite (45 unit & integration tests, no external internet required)
cd backend
ruff check app
mypy app
pytest -v --cov=app --cov-report=term-missing

# Frontend lint and production build
cd ../frontend
npm run lint
npm run build
```

---

## Benchmarking

Run the reproducible polling throughput benchmark against an in-process async HTTP/1.1 target server:

```bash
cd backend
.venv/bin/python benchmarks/benchmark_poller.py --endpoints 100 --rounds 3 --concurrency 50
```

Measured local results (`100` endpoints × `3` rounds = `300` checks, concurrency `50`, SQLite persistence):
- **Wall Time:** `2.401 s`
- **Throughput:** `124.96 checks/sec`
- **Average Latency:** `4.84 ms`
- **P50 / P95 / P99 Latency:** `1.63 ms` / `17.94 ms` / `49.52 ms`
- **Memory Delta:** `+10.69 MB` RSS (`80.38 MB` → `91.06 MB`)

---

## Known Limitations

- **Single-Instance In-Memory Coordination:** Rate limiting, per-endpoint locks, and WebSocket connection registries are stored in-process; running multiple backend replicas requires backing these with Redis.
- **No Built-In Multi-Region Probe Agents:** Checks originate from the backend worker host rather than geographically distributed probe nodes.
- **Docker Daemon Verification:** `docker compose config --quiet` passed, while live `docker compose up` could not be executed in an environment without a running Docker daemon.
