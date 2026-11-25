import { createContext, useContext, useMemo, useState, type ReactNode } from "react";

import {
  api,
  clearSession,
  getStoredToken,
  getStoredUser,
  setSession,
} from "../lib/api";
import type { TokenResponse, User } from "../types";

interface AuthContextValue {
  user: User | null;
  token: string | null;
  isAuthenticated: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() => {
    const stored = getStoredToken();
    if (stored && !getStoredUser()) {
      clearSession();
      return null;
    }
    return stored;
  });
  const [user, setUser] = useState<User | null>(() => getStoredUser());

  const applySession = (data: TokenResponse) => {
    setSession(data.access_token, data.user);
    setToken(data.access_token);
    setUser(data.user);
  };

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      token,
      isAuthenticated: Boolean(token && user),
      login: async (email, password) => {
        applySession(await api.login({ email, password }));
      },
      register: async (email, password) => {
        applySession(await api.register({ email, password }));
      },
      logout: async () => {
        try {
          await api.logout();
        } finally {
          clearSession();
          setToken(null);
          setUser(null);
        }
      },
    }),
    [token, user],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return context;
}
