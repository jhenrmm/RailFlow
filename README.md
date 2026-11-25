# Transito AI

Intelligent trip analysis API built with **FastAPI**. Given an origin and a destination, it computes the best route, fetches forecast weather along the corridor, and produces a deterministic, explainable weather-disruption assessment. Route analysis never calls a language model. An optional authenticated chatbot uses Ollama to explain route and weather facts through a small allowlisted tool set.

## Features

- **Authentication** — JWT-based register/login/logout with scrypt password hashing and server-side token revocation.
- **Trip analysis** — computes distance, duration and samples five points along a route corridor via OpenRoute Service.
- **Weather context** — fetches forecast conditions for the estimated arrival time at each sample point using Open-Meteo.
- **Deterministic assessment** — a versioned rules service classifies weather disruption (`none`, `minor`, `moderate`, `high`) with explicit evidence and limitations. It does not claim a traffic-delay probability.
- **History** — every analysis is stored per user with its assessment source/version; legacy model-generated rows stay clearly labelled as `legacy-ai`.
- **Chatbot (optional)** — an authenticated `/chat` endpoint calls Ollama with a fixed system prompt and allowlisted tools. Conversation history is bounded, retained for a configurable period, and deletable by its owner.
- **Interactive docs** — automatic OpenAPI docs served at `/docs`.

## Tech stack

| Component | Technology |
| --- | --- |
| API framework | [FastAPI](https://fastapi.tiangolo.com) + Uvicorn |
| Database | PostgreSQL (SQLAlchemy 2.0 + psycopg) |
| Authentication | PyJWT (HS256) + scrypt |
| Routing | [OpenRoute Service](https://openrouteservice.org) |
| Weather | [Open-Meteo](https://open-meteo.com) |
| Chat LLM (optional) | [Ollama](https://ollama.com) `/api/chat` |

## Project structure

```
.
├── main.py                 # FastAPI app entry point
├── config.py               # Environment configuration
├── database.py             # SQLAlchemy engine/session setup
├── models.py               # ORM models (users, analyses, chat, revoked tokens)
├── schemas.py              # Pydantic request/response models
├── routers/
│   ├── auth.py             # /auth endpoints
│   ├── analysis.py         # /analyze/route endpoint (deterministic)
│   ├── history.py          # /history endpoint
│   └── chat.py             # /chat endpoints
├── services/
│   ├── security.py         # password hashing, JWTs, token revocation
│   ├── routing.py          # OpenRoute integration
│   ├── weather.py          # Open-Meteo integration
│   ├── geo.py              # corridor sampling
│   ├── assessment.py       # versioned deterministic weather rules
│   ├── trips.py            # deterministic route+weather orchestration
│   ├── http.py             # shared HTTP client and retries
│   ├── chat.py             # bounded conversation orchestration
│   ├── chat_tools.py       # allowlisted, validated chat tools
│   └── llm/                # chat provider boundary (Ollama)
└── test/                   # unit and API tests
```

## Requirements

- Python 3.11+
- PostgreSQL (running locally)
- An [OpenRoute API key](https://openrouteservice.org) (free tier available)
- Optional: [Ollama](https://ollama.com) with a model pulled (e.g. `ollama pull qwen3:4b`) for `/chat` only

## Getting started

### 1. Clone and set up the environment

```bash
git clone <your-repo-url>
cd transito
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux
pip install -r requirements.txt
```

### 2. Configure environment variables

```bash
copy .env.example .env      # Windows
# cp .env.example .env      # macOS/Linux
```

Edit `.env` at minimum:

```ini
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/railflow
OPENROUTE_API_KEY=your-openroute-key-here
JWT_SECRET_KEY=replace-with-a-long-random-secret
```

### 3. Apply database migrations

```bash
alembic upgrade head
```

### 4. Run the API

```bash
uvicorn main:app --reload
```

Open http://localhost:8000/docs for the interactive Swagger UI.

Use `GET /health` for a liveness check and `GET /ready` for a readiness check.

### Run with Docker

Set `OPENROUTE_API_KEY` and `JWT_SECRET_KEY` in your environment, then run:

```bash
docker compose up --build
```

The Compose setup starts the API, PostgreSQL, and Ollama. Ollama is only needed for
`/chat`; `/analyze/route` works without it. Pull the configured model inside the Ollama
container before using the chatbot.

### 5. Run automated tests

```bash
pytest
```

The test suite mocks external services, so it does not require Ollama, OpenRoute, or an internet connection.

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

Supported `profile` values: `driving-car`, `driving-hgv`, `foot-walking`, `foot-hiking`, `cycling-regular`, `cycling-road`, `cycling-mountain`, `cycling-electric`, and `wheelchair`.

Example request:

```bash
curl -X POST http://localhost:8000/analyze/route \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <token>" \
  -d '{
    "origin":       {"lat": -23.5213, "lon": -46.1967},
    "destination":  {"lat": -23.5213, "lon": -46.2254},
    "profile": "driving-car"
  }'
```

The response contains the route summary, the five sampled forecast points, and a
`DeterministicAssessment` with `weather_disruption`, evidence, a recommendation,
`source: "rules"`, `version`, `forecast_source`, `forecast_times`, and `limitations`.
It never calls Ollama.

#### What `weather_disruption` means

The level (`none`, `minor`, `moderate`, `high`) describes forecast weather's potential
to disrupt travel at the sampled corridor points. It is computed from WMO weather codes,
precipitation, and wind, with an exposure adjustment for walking/cycling/wheelchair
profiles. Thresholds live in `services/assessment.py` and are covered by unit tests.

It is **not** a traffic-delay probability, road-closure report, or authoritative safety
assessment: the service has no traffic observations and does not replace official
warnings. Changing a threshold requires a new `ASSESSMENT_VERSION` so stored results
remain interpretable.

### Chat

| Method | Path | Description |
| --- | --- | --- |
| `POST` | `/chat` | Send `message` (and optional `conversation_id`) to the travel chatbot |
| `GET` | `/chat/conversations?limit=20` | List the caller's conversations |
| `GET` | `/chat/conversations/{id}` | Read one conversation owned by the caller |
| `DELETE` | `/chat/conversations/{id}` | Delete one conversation owned by the caller (`204`) |

Chat requires authentication, is rate-limited per user, and returns `503` when Ollama is
unavailable. The model can only call three allowlisted, schema-validated tools:
`analyze_route`, `get_saved_analysis` (scoped to the caller in the database query), and
`compare_profiles`. User and tool text is treated as untrusted data. Conversations are
bounded by message/tool/response limits and expired after `CHAT_RETENTION_DAYS`.

### History

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/history?offset=0&limit=20` | Paginated past analyses for the current user, newest first |
| `GET` | `/health` | Liveness check |
| `GET` | `/ready` | Readiness check (includes a database `SELECT 1`) |

Each history entry includes `assessment_source` and `assessment_version`. Rows created by
the former LLM route analysis are returned with `assessment_source: "legacy-ai"`, a null
deterministic `assessment`, and their original payload under `legacy_analysis`; they are
never relabelled as deterministic results.

## Environment variables

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `DATABASE_URL` | yes | — | SQLAlchemy connection string |
| `OPENROUTE_API_KEY` | yes | — | OpenRoute API key |
| `OPENROUTE_ROUTING_URL` | no | OpenRoute directions v2 | Routing base URL |
| `OPENROUTE_TIMEOUT` | no | `10` | Routing request timeout (s) |
| `OPEN_METEO_URL` | no | Open-Meteo forecast | Weather API URL |
| `WEATHER_TIMEOUT` | no | `10` | Weather request timeout (s) |
| `OLLAMA_URL` | no | `http://localhost:11434` | Ollama base URL (chat only) |
| `OLLAMA_MODEL` | no | `qwen3:4b` | Ollama model name (chat only) |
| `OLLAMA_TIMEOUT` | no | `60` | Ollama request timeout (s) |
| `CHAT_MAX_MESSAGE_CHARS` | no | `4000` | Maximum user message length |
| `CHAT_MAX_RESPONSE_CHARS` | no | `8000` | Maximum stored/returned assistant response |
| `CHAT_MAX_HISTORY_MESSAGES` | no | `20` | Prior messages included in a chat prompt |
| `CHAT_MAX_TOOL_CALLS` | no | `3` | Tool calls permitted per chat turn |
| `CHAT_MAX_TOOL_RESULT_CHARS` | no | `6000` | Maximum serialized tool result |
| `CHAT_RETENTION_DAYS` | no | `30` | Age after which conversations are purged |
| `CHAT_RATE_LIMIT_REQUESTS` | no | `20` | Chat requests permitted per user window |
| `CHAT_RATE_LIMIT_WINDOW_SECONDS` | no | `60` | Chat rate-limit window |
| `HTTP_RETRY_ATTEMPTS` | no | `3` | Attempts for transient upstream failures |
| `HTTP_RETRY_BACKOFF_SECONDS` | no | `0.25` | Initial retry delay; increases exponentially |
| `HTTP_MAX_CONNECTIONS` | no | `20` | Maximum pooled upstream HTTP connections |
| `JWT_SECRET_KEY` | yes | — | JWT signing secret; use a long random value |
| `JWT_ALGORITHM` | no | `HS256` | JWT signing algorithm |
| `JWT_EXPIRE_MINUTES` | no | `60` | Access token lifetime |
| `ALLOWED_ORIGINS` | no | — | Comma-separated browser origins permitted by CORS |
| `RATE_LIMIT_ATTEMPTS` | no | `5` | Login/register attempts permitted per window and IP |
| `RATE_LIMIT_WINDOW_SECONDS` | no | `60` | Login/register rate-limit window |

## License

[MIT](LICENSE)
