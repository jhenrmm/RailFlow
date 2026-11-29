import os
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

# Open-Meteo (clima, sem chave)
OPEN_METEO_URL = os.getenv("OPEN_METEO_URL", "https://api.open-meteo.com/v1/forecast")
WEATHER_TIMEOUT = float(os.getenv("WEATHER_TIMEOUT", "10"))

# Open-Meteo geocoding (place names to coordinates, no key)
GEOCODING_URL = os.getenv("GEOCODING_URL", "https://geocoding-api.open-meteo.com/v1/search")
GEOCODING_TIMEOUT = float(os.getenv("GEOCODING_TIMEOUT", "10"))

# OpenRoute (rotas)
OPENROUTE_API_KEY = os.getenv("OPENROUTE_API_KEY")
OPENROUTE_ROUTING_URL = os.getenv(
    "OPENROUTE_ROUTING_URL",
    "https://api.heigit.org/openrouteservice/v2/directions",
)
OPENROUTE_TIMEOUT = float(os.getenv("OPENROUTE_TIMEOUT", "10"))

# Ollama local
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen3:4b")
OLLAMA_TIMEOUT = float(os.getenv("OLLAMA_TIMEOUT", "60"))

# Chatbot boundaries
CHAT_MAX_MESSAGE_CHARS = int(os.getenv("CHAT_MAX_MESSAGE_CHARS", "4000"))
CHAT_MAX_RESPONSE_CHARS = int(os.getenv("CHAT_MAX_RESPONSE_CHARS", "8000"))
CHAT_MAX_HISTORY_MESSAGES = int(os.getenv("CHAT_MAX_HISTORY_MESSAGES", "20"))
CHAT_MAX_TOOL_CALLS = int(os.getenv("CHAT_MAX_TOOL_CALLS", "3"))
CHAT_MAX_TOOL_RESULT_CHARS = int(os.getenv("CHAT_MAX_TOOL_RESULT_CHARS", "6000"))
CHAT_RETENTION_DAYS = int(os.getenv("CHAT_RETENTION_DAYS", "30"))
CHAT_RATE_LIMIT_REQUESTS = int(os.getenv("CHAT_RATE_LIMIT_REQUESTS", "20"))
CHAT_RATE_LIMIT_WINDOW_SECONDS = int(os.getenv("CHAT_RATE_LIMIT_WINDOW_SECONDS", "60"))

# Outbound HTTP
HTTP_RETRY_ATTEMPTS = int(os.getenv("HTTP_RETRY_ATTEMPTS", "3"))
HTTP_RETRY_BACKOFF_SECONDS = float(os.getenv("HTTP_RETRY_BACKOFF_SECONDS", "0.25"))
HTTP_MAX_CONNECTIONS = int(os.getenv("HTTP_MAX_CONNECTIONS", "20"))

# JWT
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "60"))

# HTTP/API behaviour
# Origens permitidas a chamar a API. Por padrão aceita o dev server do Vite;
# em produção, defina ALLOWED_ORIGINS com a URL do frontend (separadas por vírgula).
ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",")
    if origin.strip()
]
RATE_LIMIT_ATTEMPTS = int(os.getenv("RATE_LIMIT_ATTEMPTS", "5"))
RATE_LIMIT_WINDOW_SECONDS = int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "60"))


@lru_cache
def validate_settings() -> None:
    """Fail early with actionable messages rather than during a request."""
    missing = [
        name
        for name, value in {
            "DATABASE_URL": DATABASE_URL,
            "OPENROUTE_API_KEY": OPENROUTE_API_KEY,
            "JWT_SECRET_KEY": JWT_SECRET_KEY,
        }.items()
        if not value
    ]
    if missing:
        raise RuntimeError("Missing required environment variables: " + ", ".join(missing))
    if HTTP_RETRY_ATTEMPTS < 1:
        raise RuntimeError("HTTP_RETRY_ATTEMPTS must be at least 1")
    if HTTP_RETRY_BACKOFF_SECONDS < 0:
        raise RuntimeError("HTTP_RETRY_BACKOFF_SECONDS must not be negative")
    if HTTP_MAX_CONNECTIONS < 1:
        raise RuntimeError("HTTP_MAX_CONNECTIONS must be at least 1")
    if CHAT_MAX_TOOL_CALLS < 1:
        raise RuntimeError("CHAT_MAX_TOOL_CALLS must be at least 1")
    if CHAT_MAX_MESSAGE_CHARS < 1 or CHAT_MAX_RESPONSE_CHARS < 1:
        raise RuntimeError("Chat message and response limits must be positive")
    if CHAT_MAX_HISTORY_MESSAGES < 0:
        raise RuntimeError("CHAT_MAX_HISTORY_MESSAGES must not be negative")
    if CHAT_RETENTION_DAYS < 1:
        raise RuntimeError("CHAT_RETENTION_DAYS must be at least 1")
    if CHAT_RATE_LIMIT_REQUESTS < 1 or CHAT_RATE_LIMIT_WINDOW_SECONDS < 1:
        raise RuntimeError("Chat rate-limit settings must be positive")
