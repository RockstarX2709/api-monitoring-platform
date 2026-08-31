# API Pulse - Real-Time API Monitoring Platform ⚡🩺

A production-grade, distributed API uptime and latency monitoring platform featuring an **asynchronous concurrent polling engine**, **PostgreSQL historical timeseries persistence**, **incident alert lifecycle management**, and a **real-time React + Tailwind CSS dashboard**.

---

## 🏛️ System Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           REACT DASHBOARD (PORT 3000)                       │
│  • Top KPI Widgets (Global Uptime %, Average Response Latency ms, Incidents)│
│  • Service Cards with Status Indicators (Green UP, Red DOWN, Amber DEGRADED)│
│  • Interactive Timeseries Latency Area Charts (Past 24 Hours)               │
│  • Recent Health Check Logs Stream & Manual Instant Ping Trigger            │
│  • Incident & Outage Feed (Start Timestamp, Duration, Root Cause)          │
└──────────────────────────────────────▲──────────────────────────────────────┘
                                       │ REST API + JWT Authentication
┌──────────────────────────────────────▼──────────────────────────────────────┐
│                            FASTAPI BACKEND CORE                             │
│  • JWT Authentication & 1-Click Demo SRE Login (Bcrypt + OAuth2)            │
│  • Target Monitor Endpoint CRUD & Manual Check Controllers                  │
│  • Historical Latency & Uptime Timeseries Aggregation Services              │
└──────────────────┬──────────────────────────────────────┬───────────────────┘
                   │                                      │
                   ▼                                      ▼
┌──────────────────────────────────────┐┌─────────────────────────────────────┐
│    CONCURRENT ASYNC POLLING ENGINE   ││        POSTGRESQL 16 DATABASE       │
│ • Asyncio Worker (60s Intervals)     ││ • users                             │
│ • httpx.AsyncClient with Microsecond ││ • monitor_endpoints                 │
│   Precision Latency Timing           ││ • health_check_logs (Timeseries)    │
│ • Incident Alert Lifecycle Manager   ││ • incident_alerts                   │
└──────────────────┬───────────────────┘└─────────────────────────────────────┘
                   │
                   ▼ (Concurrent HTTP Pings)
┌─────────────────────────────────────────────────────────────────────────────┐
│          TARGET HTTP / REST / GRAPHQL ENDPOINTS ACROSS THE INTERNET         │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 🚀 Key Features

1. **Concurrent AsyncIO Polling Engine**:
   - Continuous non-blocking asynchronous worker loop pinging endpoints every 60 seconds (or custom interval).
   - High concurrency using `asyncio.gather` bounded by a configurable concurrency semaphore (e.g. 25 concurrent requests).
   - Microsecond-precision response latency timing (`time.perf_counter()`).
   - Evaluates expected HTTP status codes, timeout limits, and connection errors.

2. **Automated Incident Lifecycle**:
   - Detects state transitions (`UP` ➔ `DOWN`, `UP` ➔ `DEGRADED`, `DOWN` ➔ `UP`).
   - Automatically logs outage incidents with error diagnostics and auto-resolves them upon service recovery.

3. **PostgreSQL Timeseries & Aggregations**:
   - Stores granular health check logs with timestamps, latencies, status codes, and error diagnostics.
   - Calculates rolling 24-hour uptime percentage and min/avg/max latency statistics.

4. **Modern React & Tailwind CSS Dashboard**:
   - Real-time KPI summaries: Global Uptime, Average Latency, Monitored Targets, Active Incidents.
   - Live endpoint cards with Green/Amber/Red status badges and 24h uptime progress bars.
   - Modal with interactive SVG latency area charts and tabular logs.
   - 1-Click manual "Ping Now" action for immediate feedback.

5. **Docker Compose Containerization**:
   - Multi-container orchestration: `backend` (FastAPI), `frontend` (Nginx), and `db` (PostgreSQL 16).

---

## 🛠️ Quick Start (Docker Compose)

```bash
# 1. Clone repository & copy environment configuration
cp .env.example .env

# 2. Spin up Backend, Frontend, and PostgreSQL
docker-compose up --build
```

- **React Dashboard UI**: [http://localhost:3000](http://localhost:3000)
- **FastAPI OpenAPI Swagger Docs**: [http://localhost:8000/docs](http://localhost:8000/docs)
- **Health Check**: [http://localhost:8000/health](http://localhost:8000/health)

---

## 💻 Local Development Setup (Without Docker)

### 1. Run FastAPI Backend
```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Run automated tests
pytest -v

# Start FastAPI server
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### 2. Run React Frontend
```bash
cd frontend
npm install
npm run dev
```
Open [http://localhost:3000](http://localhost:3000).

---

## 🧪 Automated Testing

```bash
cd backend
pytest -v
```

**Test Coverage**:
- `test_auth_flows`: User registration, login, and 1-click Demo SRE account.
- `test_endpoint_crud`: Target URL registration, listing, detail with latency timeseries, manual check, and deletion.
- `test_analytics_and_alerts`: Dashboard summary calculations and incident alert retrieval.
- `test_check_endpoint_health`: Live HTTP ping execution, microsecond latency calculation, and 24h uptime calculation.
- `test_incident_alert_lifecycle`: Transition from UP to DOWN, incident alert generation, and resolution.
