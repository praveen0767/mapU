'use client';

import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import type { GappaChatResponse, GappaPageContext } from '../../types';

export interface GappaMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  response?: GappaChatResponse;
  error?: string;
  createdAt?: string;
}

export interface GappaSession {
  id: string;
  title: string;
  createdAt: string;
  updatedAt: string;
  messages: GappaMessage[];
}

interface GappaContextValue {
  open: boolean;
  setOpen: (v: boolean) => void;
  toggle: () => void;
  sessions: GappaSession[];
  activeSessionId: string;
  activeSession: GappaSession;
  createSession: () => void;
  selectSession: (id: string) => void;
  deleteSession: (id: string) => void;
  messages: GappaMessage[];
  addMessage: (msg: GappaMessage) => void;
  clearMessages: () => void;
  pageContext: GappaPageContext;
  updatePageContext: (patch: Partial<GappaPageContext>) => void;
}

const SESSIONS_STORAGE_KEY = 'mapu_gappa_sessions_v1';

function makeEmptySession(): GappaSession {
  const now = new Date().toISOString();
  return {
    id: `session-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
    title: 'New Intelligence Session',
    createdAt: now,
    updatedAt: now,
    messages: [],
  };
}

const GappaContext = createContext<GappaContextValue | undefined>(undefined);

export function GappaProvider({ children }: { children: React.ReactNode }) {
  const [open, setOpen] = useState(false);
  const [sessions, setSessions] = useState<GappaSession[]>(() => [makeEmptySession()]);
  const [activeSessionId, setActiveSessionId] = useState<string>(() => '');
  const [hydrated, setHydrated] = useState(false);
  const [pageContext, setPageContext] = useState<GappaPageContext>({
    route: '/command-centre',
    module: 'command_centre',
  });

  // Restore saved sessions client-side
  useEffect(() => {
    try {
      const raw = localStorage.getItem(SESSIONS_STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw) as GappaSession[];
        if (Array.isArray(parsed) && parsed.length > 0) {
          setSessions(parsed.slice(0, 20));
          setActiveSessionId(parsed[0].id);
          setHydrated(true);
          return;
        }
      }
    } catch {
      // ignore corrupted storage
    }
    setActiveSessionId((prev) => prev || sessions[0]?.id || '');
    setHydrated(true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!hydrated) return;
    try {
      localStorage.setItem(SESSIONS_STORAGE_KEY, JSON.stringify(sessions.slice(0, 20)));
    } catch {
      // ignore quota errors
    }
  }, [sessions, hydrated]);

  const activeSession = useMemo(() => {
    return sessions.find((s) => s.id === activeSessionId) || sessions[0] || makeEmptySession();
  }, [sessions, activeSessionId]);

  const toggle = useCallback(() => setOpen((prev) => !prev), []);

  const createSession = useCallback(() => {
    const fresh = makeEmptySession();
    setSessions((prev) => [fresh, ...prev].slice(0, 20));
    setActiveSessionId(fresh.id);
  }, []);

  const selectSession = useCallback((id: string) => {
    setActiveSessionId(id);
  }, []);

  const deleteSession = useCallback((id: string) => {
    setSessions((prev) => {
      const remaining = prev.filter((s) => s.id !== id);
      if (remaining.length === 0) {
        const fresh = makeEmptySession();
        setActiveSessionId(fresh.id);
        return [fresh];
      }
      setActiveSessionId((curr) => (curr === id ? remaining[0].id : curr));
      return remaining;
    });
  }, []);

  const addMessage = useCallback(
    (msg: GappaMessage) => {
      const enriched: GappaMessage = {
        ...msg,
        createdAt: msg.createdAt || new Date().toISOString(),
      };
      const targetId = activeSession.id;
      setSessions((prev) =>
        prev.map((s) => {
          if (s.id !== targetId) return s;
          const nextMsgs = [...s.messages, enriched];
          const firstUserMsg = nextMsgs.find((m) => m.role === 'user');
          const nextTitle =
            s.messages.length === 0 && firstUserMsg
              ? firstUserMsg.content.slice(0, 52)
              : s.title;
          return {
            ...s,
            title: nextTitle,
            updatedAt: new Date().toISOString(),
            messages: nextMsgs,
          };
        })
      );
    },
    [activeSession.id]
  );

  const clearMessages = useCallback(() => {
    const targetId = activeSession.id;
    setSessions((prev) =>
      prev.map((s) =>
        s.id === targetId
          ? {
              ...s,
              title: 'New Intelligence Session',
              updatedAt: new Date().toISOString(),
              messages: [],
            }
          : s
      )
    );
  }, [activeSession.id]);

  const updatePageContext = useCallback((patch: Partial<GappaPageContext>) => {
    setPageContext((prev) => ({ ...prev, ...patch }));
  }, []);

  return (
    <GappaContext.Provider
      value={{
        open,
        setOpen,
        toggle,
        sessions,
        activeSessionId: activeSession.id,
        activeSession,
        createSession,
        selectSession,
        deleteSession,
        messages: activeSession.messages,
        addMessage,
        clearMessages,
        pageContext,
        updatePageContext,
      }}
    >
      {children}
    </GappaContext.Provider>
  );
}

export function useGappa(): GappaContextValue {
  const ctx = useContext(GappaContext);
  if (!ctx) {
    throw new Error('useGappa must be used within GappaProvider');
  }
  return ctx;
}
