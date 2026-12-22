'use client';

import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { apiRequest } from '../api/client';
import type { LoginResponse, Principal, SessionOut } from '../types';

interface AuthContextValue {
  user: Principal | null;
  mfaRequired: boolean;
  loading: boolean;
  login: (email: string, password: string) => Promise<LoginResponse>;
  verifyMfa: (code: string) => Promise<Principal>;
  logout: () => Promise<void>;
  refreshSession: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<Principal | null>(null);
  const [mfaRequired, setMfaRequired] = useState(false);
  const [loading, setLoading] = useState(true);

  const refreshSession = useCallback(async () => {
    try {
      const sess = await apiRequest<SessionOut>('/auth/session');
      setUser(sess.user);
      setMfaRequired(!sess.mfa_verified);
    } catch {
      setUser(null);
      setMfaRequired(false);
    }
  }, []);

  useEffect(() => {
    refreshSession().finally(() => setLoading(false));
  }, [refreshSession]);

  const login = async (email: string, password: string): Promise<LoginResponse> => {
    const res = await apiRequest<LoginResponse>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
    setUser(res.user);
    setMfaRequired(res.mfa_required);
    return res;
  };

  const verifyMfa = async (code: string): Promise<Principal> => {
    const res = await apiRequest<SessionOut>('/auth/mfa', {
      method: 'POST',
      body: JSON.stringify({ code }),
    });
    setUser(res.user);
    setMfaRequired(false);
    return res.user;
  };

  const logout = async () => {
    try {
      await apiRequest('/auth/logout', { method: 'POST' });
    } catch {
      // ignore errors during logout
    } finally {
      setUser(null);
      setMfaRequired(false);
    }
  };

  return (
    <AuthContext.Provider
      value={{ user, mfaRequired, loading, login, verifyMfa, logout, refreshSession }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used within AuthProvider');
  }
  return ctx;
}
