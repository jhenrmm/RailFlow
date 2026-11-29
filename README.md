# Transito AI

Intelligent trip analysis with a React frontend and a FastAPI backend. Given an origin and a
destination, the backend computes the best route, fetches forecast weather along the corridor, and
produces a deterministic, explainable weather-disruption assessment. Route analysis never calls a
language model. An optional authenticated chatbot uses Ollama to explain route and weather facts
through a small allowlisted tool set.

## Monorepo layout

```
.
├── apps/
│   ├── backend/                # FastAPI service (Python)
│   │   ├── app/
│   │   │   ├── main.py         # FastAPI app entry point
│   │   │   ├── config.py       # Environment configuration
│   │   │   ├── database.py     # SQLAlchemy engine/session setup
│   │   │   ├── models.py       # ORM models
│   │   │   ├── schemas.py      # Pydantic request/response models
│   │   │   ├── routers/        # auth, analysis, history, chat
│   │   │   └── services/       # routing, weather, assessment, chat, security, ...
│   │   ├── migrations/         # Alembic migrations
│   │   ├── test/               # Backend unit and API tests
│   │   ├── Dockerfile
│   │   ├── pyproject.toml
│   │   ├── requirements.txt
│   │   └── .env.example
│   └── frontend/               # React + TypeScript + Vite + Tailwind SPA
│       ├── src/
│       │   ├── components/     # Layout, UI primitives, badges, icons
│       │   ├── pages/          # Overview, analyze, history, chat, auth
│       │   ├── auth/           # Session context
│       │   └── lib/            # Typed API client and formatters
│       ├── Dockerfile
│       └── nginx.conf          # Serves the SPA (keeps an optional /api proxy)
├── docker-compose.yml          # frontend + backend + postgres + ollama
└── .github/workflows/ci.yml    # backend quality checks and frontend build
```

## Features

- **Authentication** — JWT-based register/login/logout with scrypt password hashing and server-side
  token revocation.
- **Trip analysis** — distance, duration and five sample points along a route corridor via
  OpenRoute Service.
- **Weather context** — forecast conditions for the estimated arrival time at each sample point
  using Open-Meteo.
- **Deterministic assessment** — a versioned rules service classifies weather disruption
  (`none`, `minor`, `moderate`, `high`) with explicit evidence and limitations. It does not claim a
  traffic-delay probability.
- **History** — every analysis is stored per user with its assessment source/version; legacy
  model-generated rows stay clearly labelled as `legacy-ai`.
- **Chatbot (optional)** — authenticated `/chat` endpoint using Ollama with a fixed system prompt
  and allowlisted tools, including place-name weather lookup via Open-Meteo geocoding.
  Conversations are bounded, retained for a configurable period and deletable by their owner.
- **Frontend** — responsive dashboard, route analysis form with results, paginated history and a
  conversation-based chat UI.

## Tech stack

| Area | Technology |
| --- | --- |
| Frontend | React 19, TypeScript, Vite, Tailwind CSS 4, React Router |
| API | FastAPI + Uvicorn |
| Database | PostgreSQL (SQLAlchemy 2.0 + psycopg) |
| Authentication | PyJWT (HS256) + scrypt |
| Routing | [OpenRoute Service](https://openrouteservice.org) |
| Weather | [Open-Meteo](https://open-meteo.com) |
| Chat LLM (optional) | [Ollama](https://ollama.com) `/api/chat` |

## Requirements

- Python 3.11+
- PostgreSQL (running locally or via Docker Compose)
- Node.js 20.19+ / 22.12+ (24 recommended)
- An [OpenRoute API key](https://openrouteservice.org) (free tier available)
- Optional: Ollama with a model pulled (e.g. `ollama pull qwen3:4b`) for `/chat` only

## Local development

### 1. Backend

```bash
cd apps/backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env             # Windows: copy .env.example .env
# Edit .env: DATABASE_URL, OPENROUTE_API_KEY, JWT_SECRET_KEY

alembic upgrade head
uvicorn app.main:app --reload
```

The API is available at http://localhost:8000 with interactive docs at
http://localhost:8000/docs. `GET /health` is the liveness check and `GET /ready` checks the
database.

Run the backend checks:

```bash
cd apps/backend
pytest -q
ruff check .
ruff format --check .
mypy .
```

### 2. Frontend

In a second terminal:

```bash
cd apps/frontend
npm install
npm run dev
```

The frontend connects to the backend through `VITE_API_URL`. In development the variable is
optional and falls back to `http://localhost:8000`; in production it is required — set it to the
full backend URL (for example `https://railflow-o9rm.onrender.com`) in the frontend build, otherwise
requests fail with a clear configuration error. Never add `/api`: the backend routes have no such
prefix. The backend allows `http://localhost:5173` by default for CORS.

Open http://localhost:5173.

Production build:

```bash
cd apps/frontend
npm run build     # type-checks, then emits dist/
npm run preview
```

### 3. Docker Compose (all services)

Set `OPENROUTE_API_KEY` and `JWT_SECRET_KEY` in your environment, then from the repository root:

```bash
docker compose up --build
```

| Service | URL | Notes |
| --- | --- | --- |
| Frontend | http://localhost:3000 | nginx serves the SPA; `VITE_API_URL` is injected at build time (defaults to `http://localhost:8000`) |
| Backend | http://localhost:8000 | Interactive docs at `/docs` |
| PostgreSQL | localhost:5432 | Database `transito`, user/password `transito` |
| Ollama | http://localhost:11434 | Needed only for `/chat`; pull the configured model once |

### 4. Render (frontend + backend in separate services)

The `render.yaml` blueprint at the repository root deploys both services. Create a Blueprint from
it and fill in the `sync: false` variables in the Render dashboard:

| Service | Setting | Value |
| --- | --- | --- |
| backend | Root Directory | `apps/backend` |
| backend | Build Command | `pip install -r requirements.txt` |
| backend | Start Command | `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT` |
| backend | `DATABASE_URL` | `postgresql+psycopg://...` (not `postgres://...`) |
| backend | `OPENROUTE_API_KEY`, `JWT_SECRET_KEY` | same values as local development |
| backend | `ALLOWED_ORIGINS` | full frontend URL, e.g. `https://transito-frontend.onrender.com` |
| frontend | Root Directory | `apps/frontend` |
| frontend | Build Command | `npm ci && npm run build` |
| frontend | Publish Directory | `dist` |
| frontend | `VITE_API_URL` | full backend URL **without** `/api`, e.g. `https://transito-backend.onrender.com` |

The backend Root Directory is important: starting uvicorn from the repository root as
`uvicorn apps.backend.app.main:app` fails with `ModuleNotFoundError: No module named 'app'` because
the backend uses absolute imports. `VITE_*` variables are inlined during the Vite build, so after
changing `VITE_API_URL` you must rebuild/redeploy the frontend. Since the frontend calls a
different origin, `ALLOWED_ORIGINS` should contain the frontend URL; `https://*.onrender.com`
origins are accepted automatically when the variable is not set.

## API endpoints

### Auth

| Method | Path | Description |
| --- | --- | --- |
| `POST` | `/auth/register` | Register a new user, returns a JWT (`201`) |
| `POST` | `/auth/login` | Login, returns a JWT |
| `POST` | `/auth/logout` | Revoke the current token |

### Analysis

| Method | Path | Description |
| --- | --- | --- |
| `POST` | `/analyze/route` | Deterministic trip analysis. Body: `origin`, `destination` (`lat`/`lon`) and optional `profile`. Requires `Authorization: Bearer <token>` |

Supported `profile` values: `driving-car`, `driving-hgv`, `foot-walking`, `foot-hiking`,
`cycling-regular`, `cycling-road`, `cycling-mountain`, `cycling-electric`, and `wheelchair`.

The response contains the route summary, the five sampled forecast points, and a
`DeterministicAssessment` with `weather_disruption`, evidence, a recommendation,
`source: "rules"`, `version`, `forecast_source`, `forecast_times`, and `limitations`.
It never calls Ollama.

If the coordinates are outside the routable network (for example a point in the ocean), OpenRoute
returns `404` and the API responds with `400` and the detail `No route found between the given
coordinates`. Double-check the latitude/longitude pair in that case — the JSON body uses `lat`
then `lon`, while the upstream provider expects `lon,lat`.

#### What `weather_disruption` means

The level (`none`, `minor`, `moderate`, `high`) describes forecast weather's potential to disrupt
travel at the sampled corridor points. It is computed from WMO weather codes, precipitation, and
wind, with an exposure adjustment for walking/cycling/wheelchair profiles. Thresholds live in
`services/assessment.py` and are covered by unit tests.

It is **not** a traffic-delay probability, road-closure report, or authoritative safety
assessment: the service has no traffic observations and does not replace official warnings.
Changing a threshold requires a new `ASSESSMENT_VERSION` so stored results remain interpretable.

### Chat

| Method | Path | Description |
| --- | --- | --- |
| `POST` | `/chat` | Send `message` (and optional `conversation_id`) to the travel chatbot |
| `GET` | `/chat/conversations?limit=20` | List the caller's conversations |
| `GET` | `/chat/conversations/{id}` | Read one conversation owned by the caller |
| `DELETE` | `/chat/conversations/{id}` | Delete one conversation owned by the caller (`204`) |

Chat requires authentication, is rate-limited per user, and returns `503` when Ollama is
unavailable. The model can only call four allowlisted, schema-validated tools: `analyze_route`,
`get_weather_for_place` (geocodes a place name with Open-Meteo and returns its current forecast),
`get_saved_analysis` (scoped to the caller in the database query), and `compare_profiles`. Route
questions are directed to the Analyze route page; the assistant answers weather questions about
specific places. User and tool text is treated as untrusted data. Conversations are bounded by
message/tool/response limits and expired after `CHAT_RETENTION_DAYS`.

### History and operations

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/history?offset=0&limit=20` | Paginated past analyses for the current user, newest first |
| `GET` | `/health` | Liveness check |
| `GET` | `/ready` | Readiness check (includes a database `SELECT 1`) |

Each history entry includes `assessment_source` and `assessment_version`. Rows created by the
former LLM route analysis are returned with `assessment_source: "legacy-ai"`, a null deterministic
`assessment`, and their original payload under `legacy_analysis`; they are never relabelled as
deterministic results.

## Configuration

All backend settings are documented in [`apps/backend/.env.example`](apps/backend/.env.example).
The most important ones:

| Variable | Required | Description |
| --- | --- | --- |
| `DATABASE_URL` | yes | SQLAlchemy connection string |
| `OPENROUTE_API_KEY` | yes | OpenRoute API key |
| `JWT_SECRET_KEY` | yes | JWT signing secret; use a long random value |
| `ALLOWED_ORIGINS` | no | Comma-separated origins allowed to call the API (defaults to `http://localhost:5173`; `https://*.onrender.com` is always accepted) |
| `OLLAMA_URL` / `OLLAMA_MODEL` | no | Chat provider settings (defaults: `http://localhost:11434`, `qwen3:4b`) |

## License

[MIT](LICENSE)
