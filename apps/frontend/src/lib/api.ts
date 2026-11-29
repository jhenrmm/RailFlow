import type {
  ChatRequest,
  ChatResponse,
  ConversationDetail,
  ConversationSummary,
  HistoryEntry,
  LoginRequest,
  RegisterRequest,
  RouteAnalysisRequest,
  RouteAnalysisResponse,
  TokenResponse,
  User,
} from "../types";

// VITE_API_URL é a URL do backend. Em desenvolvimento, usa localhost:8000 quando
// a variável não está definida; em produção ela é obrigatória (mesmo padrão do StudyLink).
const configuredBase = import.meta.env.VITE_API_URL as string | undefined;
const API_BASE_URL = (
  configuredBase?.trim() || (import.meta.env.DEV ? "http://localhost:8000" : "")
).replace(/\/+$/, "");

const TOKEN_KEY = "transito.token";
const USER_KEY = "transito.user";

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function getStoredUser(): User | null {
  try {
    const raw = localStorage.getItem(USER_KEY);
    return raw ? (JSON.parse(raw) as User) : null;
  } catch {
    return null;
  }
}

export function setSession(token: string, user: User): void {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearSession(): void {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  if (!API_BASE_URL) {
    throw new ApiError(0, "Backend não configurado: defina VITE_API_URL no deploy do frontend.");
  }

  const headers = new Headers(init.headers);
  const token = getStoredToken();

  if (init.body !== undefined && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, { ...init, headers });
  } catch {
    throw new ApiError(0, "Could not reach the API. Check that the backend is running.");
  }

  if (!response.ok) {
    let detail = response.statusText || "Request failed";
    try {
      const payload: unknown = await response.json();
      if (payload && typeof payload === "object" && "detail" in payload) {
        const value = (payload as { detail: unknown }).detail;
        detail = typeof value === "string" ? value : JSON.stringify(value);
      }
    } catch {
      // Keep the status text when the error body is not JSON.
    }
    throw new ApiError(response.status, detail);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

function jsonBody(method: string, body: unknown): RequestInit {
  return { method, body: JSON.stringify(body) };
}

export const api = {
  health: () => request<{ status: string }>("/health"),
  register: (body: RegisterRequest) =>
    request<TokenResponse>("/auth/register", jsonBody("POST", body)),
  login: (body: LoginRequest) => request<TokenResponse>("/auth/login", jsonBody("POST", body)),
  logout: () => request<void>("/auth/logout", { method: "POST" }),
  analyze: (body: RouteAnalysisRequest) =>
    request<RouteAnalysisResponse>("/analyze/route", jsonBody("POST", body)),
  history: (offset = 0, limit = 10) =>
    request<HistoryEntry[]>(`/history?offset=${offset}&limit=${limit}`),
  listConversations: (limit = 50) =>
    request<ConversationSummary[]>(`/chat/conversations?limit=${limit}`),
  getConversation: (id: number) => request<ConversationDetail>(`/chat/conversations/${id}`),
  deleteConversation: (id: number) =>
    request<void>(`/chat/conversations/${id}`, { method: "DELETE" }),
  sendChat: (body: ChatRequest) => request<ChatResponse>("/chat", jsonBody("POST", body)),
};

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    return error.message;
  }
  if (error instanceof Error) {
    return error.message;
  }
  return "Something went wrong. Please try again.";
}
