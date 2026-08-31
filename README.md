# 📈 API Pulse: Monitoring Platform

A real-time, distributed API uptime and latency monitoring platform. Features an asynchronous concurrent polling engine, historical timeseries health logging, and an interactive React dashboard.

## 🏗️ Architecture & Tech Stack

- **Frontend (React + Tailwind CSS):** Real-time monitoring dashboard featuring live polling indicators, endpoint status cards (UP, DOWN, DEGRADED), and latency timeseries charts.
- **Backend Core & Polling Engine (FastAPI):** High-throughput REST gateway with a concurrent `asyncio` background worker performing non-blocking HTTP pings to calculate exact uptime percentages.
- **Persistent Storage (PostgreSQL 16):** Robust relational database managing user accounts, target endpoints, and extensive historical health check logs.
- **Infrastructure:** Fully containerized multi-tier architecture using **Docker** and Docker Compose for seamless local deployment.

## 🚀 How to Run (Local Deployment)

Launch the entire microservices stack with a single command:

`docker-compose up --build -d`

- **Frontend Dashboard:** http://localhost:3000
- **Backend API (Swagger Docs):** http://localhost:8000/docs
