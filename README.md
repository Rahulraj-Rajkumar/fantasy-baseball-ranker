# Fantasy Baseball Rankings MVP

Modern fantasy baseball ranking app with a FastAPI backend and React frontend. It is optimized for low runtime overhead by precomputing derived data during ingestion and keeping ranking requests lightweight.

## 1) Architecture Overview

- Backend (`Python 3.12`, `FastAPI`, `SQLAlchemy 2.0`, `PostgreSQL`)
  - Ingestion pipeline runs on startup (seed), on-demand (`/api/admin/refresh`), and daily via APScheduler.
  - Data-source modules are behind interfaces:
    - `MLBStatsApiClient` (core player + stat feed from live MLB Stats API, with fixture fallback)
    - `BaseballReferenceScraper` (supplemental parser, rate-limited, cached, live scrape with fixture fallback)
  - Data is merged/cleaned in ingestion and persisted to a denormalized wide table for fast reads.
  - Ranking requests query eligible pools and compute normalization + weighted sums in memory.
  - Player-pool query responses are cached with an in-memory LRU keyed by season/window/playerType/filters.

- Frontend (`React`, `TypeScript`, `Vite`, `Tailwind`, shadcn-style UI primitives, `TanStack Query`)
  - Loads stat schema/presets from backend.
  - Lets users pick presets and adjust stat sliders.
  - Posts ranking request and renders sortable explainable results with row expansion.

- DevOps (`Docker`, `docker-compose`, `.env`)
  - Single-command local startup with Postgres + API + UI.

## 2) Exact Folder Structure

```text
.
├── .env.example
├── README.md
├── docker-compose.yml
├── backend
│   ├── Dockerfile
│   ├── alembic
│   │   ├── env.py
│   │   ├── script.py.mako
│   │   ├── sql
│   │   │   └── 0001_initial.sql
│   │   └── versions
│   │       └── 20260227_0001_initial.py
│   ├── alembic.ini
│   ├── app
│   │   ├── api
│   │   │   └── routes.py
│   │   ├── core
│   │   │   └── config.py
│   │   ├── db
│   │   │   ├── base.py
│   │   │   └── session.py
│   │   ├── ingestion
│   │   │   ├── bref_scraper.py
│   │   │   ├── cleaning.py
│   │   │   ├── fixtures
│   │   │   │   ├── bref_sample.html
│   │   │   │   └── mlb_sample_stats.json
│   │   │   ├── interfaces.py
│   │   │   ├── mlb_api_client.py
│   │   │   └── refresh_job.py
│   │   ├── main.py
│   │   ├── models
│   │   │   ├── __init__.py
│   │   │   ├── player.py
│   │   │   └── player_stats_wide.py
│   │   ├── schemas
│   │   │   ├── health.py
│   │   │   ├── rankings.py
│   │   │   └── stats_schema.py
│   │   ├── services
│   │   │   ├── normalization.py
│   │   │   ├── presets.py
│   │   │   ├── ranking.py
│   │   │   └── stats_schema_service.py
│   │   └── tests
│   │       ├── fixtures
│   │       │   └── ranking_records.json
│   │       ├── test_normalization.py
│   │       └── test_ranking.py
│   ├── pytest.ini
│   └── requirements.txt
└── frontend
    ├── Dockerfile
    ├── index.html
    ├── package.json
    ├── postcss.config.js
    ├── src
    │   ├── App.tsx
    │   ├── api
    │   │   ├── client.ts
    │   │   └── types.ts
    │   ├── components
    │   │   ├── rankings-table.tsx
    │   │   ├── stat-slider.tsx
    │   │   └── ui
    │   │       ├── alert.tsx
    │   │       ├── badge.tsx
    │   │       ├── button.tsx
    │   │       ├── card.tsx
    │   │       ├── input.tsx
    │   │       ├── select.tsx
    │   │       ├── skeleton.tsx
    │   │       ├── slider.tsx
    │   │       └── table.tsx
    │   ├── lib
    │   │   └── utils.ts
    │   ├── main.tsx
    │   ├── pages
    │   │   └── rankings-page.tsx
    │   └── styles
    │       └── globals.css
    ├── tailwind.config.ts
    ├── tsconfig.json
    ├── tsconfig.node.json
    └── vite.config.ts
```

## 3) Alembic Migration SQL

- Alembic revision: `backend/alembic/versions/20260227_0001_initial.py`
- Plain SQL copy: `backend/alembic/sql/0001_initial.sql`

## 4) API Endpoints

- `GET /health`
- `GET /api/stats/schema`
- `POST /api/rankings`
- `POST /api/admin/refresh` (dev-only via `ENABLE_ADMIN_REFRESH=true`)

## 5) Local Run (Docker)

1. Create env file:

```bash
cp .env.example .env
```

Ensure these are enabled for live ingestion:

```bash
MLB_USE_LIVE_API=true
BREF_USE_LIVE_SCRAPE=true
```

2. Start stack:

```bash
docker compose up --build
```

3. Open UI:

- [http://localhost:5173](http://localhost:5173)

4. Backend API:

- [http://localhost:8000/health](http://localhost:8000/health)

5. Trigger an on-demand live refresh:

```bash
curl -X POST http://localhost:8000/api/admin/refresh
```

## 6) Example API Request

```bash
curl -X POST http://localhost:8000/api/rankings \
  -H "Content-Type: application/json" \
  -d '{
    "playerType": "hitters",
    "season": 2025,
    "timeWindow": "season",
    "filters": {
      "positions": ["OF", "SS"],
      "teams": ["SEA", "KC"],
      "minPA": 100,
      "minIP": 0
    },
    "normalization": "zscore",
    "weights": {
      "HR": 2.0,
      "SB": 3.0,
      "AVG": 1.5,
      "K%": 0.5
    }
  }'
```

## 7) Tests (Offline Unit Tests)

```bash
docker compose run --rm backend pytest
```

Covers:
- z-score and min-max normalization
- inverse-stat behavior
- deterministic ranking output
- missing-stat neutral handling/reporting
