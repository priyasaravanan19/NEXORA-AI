"use client";

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import {
  AUTH_EXPIRED_EVENT,
  ApiError,
  authApi,
  clearAuthSession,
  getApiErrorMessage,
  getStoredAuthSession,
  saveAuthSession,
} from "@/lib/apiClient";
import { AuthUser } from "@/lib/types";

interface AuthContextValue {
  user: AuthUser | null;
  token: string | null;
  loading: boolean;
  sessionNotice: string | null;
  backendReachable: boolean;
  login: (username: string, password: string) => Promise<AuthUser>;
  logout: () => void;
  refreshUser: () => Promise<AuthUser | null>;
  clearSessionNotice: () => void;
  hasPermission: (permission: string) => boolean;
  hasAnyPermission: (permissions: string[]) => boolean;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [sessionNotice, setSessionNotice] = useState<string | null>(null);
  const [backendReachable, setBackendReachable] = useState(true);

  const hydrateFromBackend = useCallback(async (): Promise<AuthUser | null> => {
    const stored = getStoredAuthSession();
    if (!stored) {
      setUser(null);
      setToken(null);
      setLoading(false);
      return null;
    }

    try {
      const me = await authApi.me(stored.access_token);
      if (!me.authenticated || !me.user_id) {
        clearAuthSession();
        setUser(null);
        setToken(null);
        setSessionNotice("Your session could not be verified. Please sign in again.");
        setLoading(false);
        return null;
      }

      const authoritativeUser: AuthUser = {
        ...stored.user,
        user_id: me.user_id,
        role: me.role,
        permissions: me.permissions ?? [],
        auth_source: me.auth_source,
      };
      setUser(authoritativeUser);
      setToken(stored.access_token);
      setBackendReachable(true);
      setLoading(false);
      return authoritativeUser;
    } catch (err) {
      if (err instanceof ApiError && (err.status === 401 || err.status === 403)) {
        clearAuthSession();
        setUser(null);
        setToken(null);
        setSessionNotice(err.detail || "Your session has expired. Please sign in again.");
      } else {
        setBackendReachable(false);
        setUser(null);
        setToken(null);
        setSessionNotice(
          getApiErrorMessage(
            err,
            "Unable to verify session with backend server."
          )
        );
      }
      setLoading(false);
      return null;
    }
  }, []);

  useEffect(() => {
    let active = true;
    const init = async () => {
      await hydrateFromBackend();
      if (!active) return;
    };
    void init();

    const onExpired = (event: Event) => {
      const custom = event as CustomEvent<{ reason?: string }>;
      clearAuthSession();
      setUser(null);
      setToken(null);
      setSessionNotice(
        custom.detail?.reason || "Session expired or invalid. Please sign in again."
      );
    };

    window.addEventListener(AUTH_EXPIRED_EVENT, onExpired);
    return () => {
      active = false;
      window.removeEventListener(AUTH_EXPIRED_EVENT, onExpired);
    };
  }, [hydrateFromBackend]);

  const login = useCallback(
    async (username: string, password: string): Promise<AuthUser> => {
      const loginRes = await authApi.login(username, password);
      saveAuthSession(loginRes);

      // Re-verify immediately against /api/auth/me for server-authoritative claims
      const me = await authApi.me(loginRes.access_token);
      const authoritativeUser: AuthUser = {
        ...loginRes.user,
        user_id: me.user_id,
        role: me.role,
        permissions: me.permissions ?? [],
        auth_source: me.auth_source,
      };
      setUser(authoritativeUser);
      setToken(loginRes.access_token);
      setBackendReachable(true);
      setSessionNotice(null);
      return authoritativeUser;
    },
    []
  );

  const logout = useCallback(() => {
    clearAuthSession();
    setUser(null);
    setToken(null);
    setSessionNotice(null);
  }, []);

  const clearSessionNotice = useCallback(() => {
    setSessionNotice(null);
  }, []);

  const permissionSet = useMemo(
    () => new Set(user?.permissions ?? []),
    [user?.permissions]
  );

  const hasPermission = useCallback(
    (permission: string) => {
      if (!user) return false;
      return permissionSet.has(permission) || permissionSet.has("system:admin");
    },
    [permissionSet, user]
  );

  const hasAnyPermission = useCallback(
    (permissions: string[]) => {
      if (!user) return false;
      if (permissionSet.has("system:admin")) return true;
      return permissions.some((p) => permissionSet.has(p));
    },
    [permissionSet, user]
  );

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      token,
      loading,
      sessionNotice,
      backendReachable,
      login,
      logout,
      refreshUser: hydrateFromBackend,
      clearSessionNotice,
      hasPermission,
      hasAnyPermission,
    }),
    [
      backendReachable,
      clearSessionNotice,
      hasAnyPermission,
      hasPermission,
      hydrateFromBackend,
      loading,
      login,
      logout,
      sessionNotice,
      token,
      user,
    ]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside <AuthProvider>.");
  }
  return ctx;
}
