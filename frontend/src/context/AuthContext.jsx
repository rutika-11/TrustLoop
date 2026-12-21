import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { authApi } from '../api/endpoints';
import { getStoredTokens, setStoredTokens } from '../api/client';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  const loadSession = useCallback(async () => {
    const tokens = getStoredTokens();
    if (!tokens?.access_token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const profile = await authApi.getMe();
      setUser(profile);
    } catch {
      setStoredTokens(null);
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSession();
  }, [loadSession]);

  const register = async ({ fullName, email, password }) => {
    const data = await authApi.register({ full_name: fullName, email, password });
    setStoredTokens(data.tokens);
    setUser(data.user);
    return data.user;
  };

  const login = async ({ email, password }) => {
    const data = await authApi.login({ email, password });
    setStoredTokens(data.tokens);
    setUser(data.user);
    return data.user;
  };

  const logout = async () => {
    const tokens = getStoredTokens();
    try {
      await authApi.logout(tokens?.refresh_token);
    } catch {
      // Clear local session regardless of network failure
    }
    setStoredTokens(null);
    setUser(null);
  };

  const updateProfile = async (payload) => {
    const updated = await authApi.updateMe(payload);
    setUser(updated);
    return updated;
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        isAuthenticated: Boolean(user),
        register,
        login,
        logout,
        updateProfile,
        refreshUser: loadSession,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider.');
  return ctx;
}
