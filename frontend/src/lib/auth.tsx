import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import {
  getMe,
  getSavedIds,
  login as apiLogin,
  register as apiRegister,
  type User,
} from "../api/client";
import { TOKEN_KEY } from "./authToken";

type AuthState = {
  token: string | null;
  user: User | null;
  savedIds: Set<string>;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, displayName?: string) => Promise<void>;
  logout: () => void;
  refreshUser: () => Promise<void>;
  refreshSaved: () => Promise<void>;
  setSaved: (eventId: string, saved: boolean) => void;
};

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem(TOKEN_KEY));
  const [user, setUser] = useState<User | null>(null);
  const [savedIds, setSavedIds] = useState<Set<string>>(new Set());
  const [loading, setLoading] = useState(Boolean(localStorage.getItem(TOKEN_KEY)));

  const logout = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY);
    setToken(null);
    setUser(null);
    setSavedIds(new Set());
  }, []);

  const refreshUser = useCallback(async () => {
    if (!localStorage.getItem(TOKEN_KEY)) {
      setUser(null);
      return;
    }
    try {
      setUser(await getMe());
    } catch {
      logout();
    }
  }, [logout]);

  const refreshSaved = useCallback(async () => {
    if (!localStorage.getItem(TOKEN_KEY)) {
      setSavedIds(new Set());
      return;
    }
    try {
      setSavedIds(new Set(await getSavedIds()));
    } catch {
      setSavedIds(new Set());
    }
  }, []);

  useEffect(() => {
    if (!token) {
      setLoading(false);
      return;
    }
    let cancelled = false;
    (async () => {
      setLoading(true);
      try {
        const [me, ids] = await Promise.all([getMe(), getSavedIds()]);
        if (!cancelled) {
          setUser(me);
          setSavedIds(new Set(ids));
        }
      } catch {
        if (!cancelled) logout();
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [token, logout]);

  const acceptToken = async (accessToken: string) => {
    localStorage.setItem(TOKEN_KEY, accessToken);
    setToken(accessToken);
    const [me, ids] = await Promise.all([getMe(), getSavedIds()]);
    setUser(me);
    setSavedIds(new Set(ids));
  };

  const value = useMemo<AuthState>(
    () => ({
      token,
      user,
      savedIds,
      loading,
      login: async (email, password) => {
        const { access_token } = await apiLogin(email, password);
        await acceptToken(access_token);
      },
      register: async (email, password, displayName) => {
        const { access_token } = await apiRegister(email, password, displayName);
        await acceptToken(access_token);
      },
      logout,
      refreshUser,
      refreshSaved,
      setSaved: (eventId, saved) => {
        setSavedIds((prev) => {
          const next = new Set(prev);
          if (saved) next.add(eventId);
          else next.delete(eventId);
          return next;
        });
      },
    }),
    [token, user, savedIds, loading, logout, refreshUser, refreshSaved],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
