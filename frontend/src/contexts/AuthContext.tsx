import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react';
import { ApiClientError } from '../services/apiClient';
import {
  fetchCurrentUser,
  logoutGitHub,
  startGitHubLogin,
  type GitHubProfile,
} from '../services/authService';

interface AuthContextValue {
  user: GitHubProfile | null;
  loading: boolean;
  logout: () => Promise<void>;
  login: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<GitHubProfile | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    void fetchCurrentUser()
      .then((result) => {
        if (active) setUser(result.authenticated ? result.user : null);
      })
      .catch((error) => {
        if (active && error instanceof ApiClientError && error.status === 401) {
          setUser(null);
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const login = useCallback(() => startGitHubLogin(), []);

  const logout = useCallback(async () => {
    await logoutGitHub();
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider value={{ user, loading, logout, login }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error('useAuth must be used within AuthProvider');
  return value;
}
