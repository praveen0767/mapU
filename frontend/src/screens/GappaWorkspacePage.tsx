'use client';

import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useRouter } from 'next/navigation';
import {
  Activity,
  Check,
  Copy,
  Database,
  FileText,
  History,
  Layers,
  MapPin,
  MessageSquare,
  PanelRightClose,
  PanelRightOpen,
  Plus,
  RefreshCw,
  RotateCcw,
  Send,
  ShieldCheck,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
  Trash2,
  Wrench,
  X,
} from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import { useLocale } from '../i18n';
import {
  GAPPA_STATES,
  GAPPA_STATE_LIST,
  GappaCharacter,
  type GappaCharacterState,
} from '../components/gappa/GappaCharacter';
import { useGappa } from '../components/gappa/GappaContext';
import { StatusPill } from '../components/ui/EnterprisePrimitives';
import type {
  GappaChatResponse,
  GappaStatus,
  GappaUiAction,
  OpsMetricsOut,
} from '../types';

type RightTab = 'evidence' | 'diagnostics' | 'states';

export function GappaWorkspacePage() {
  const {
    sessions,
    activeSessionId,
    createSession,
    selectSession,
    deleteSession,
    messages,
    addMessage,
    clearMessages,
    pageContext,
    updatePageContext,
  } = useGappa();
  const { locale, t } = useLocale();
  const router = useRouter();
  const scrollRef = useRef<HTMLDivElement | null>(null);

  const [input, setInput] = useState('');
  const [inputFocused, setInputFocused] = useState(false);
  const [sending, setSending] = useState(false);
  const [charState, setCharState] = useState<GappaCharacterState>('idle');
  const [status, setStatus] = useState<GappaStatus | null>(null);
  const [opsMetrics, setOpsMetrics] = useState<OpsMetricsOut | null>(null);
  const [statusLoading, setStatusLoading] = useState(true);
  const [devanagariKonkani, setDevanagariKonkani] = useState(false);

  // Panels & selection
  const [rightPanelOpen, setRightPanelOpen] = useState(true);
  const [rightTab, setRightTab] = useState<RightTab>('evidence');
  const [mobileHistoryOpen, setMobileHistoryOpen] = useState(false);
  const [mobileEvidenceOpen, setMobileEvidenceOpen] = useState(false);
  const [selectedMsgId, setSelectedMsgId] = useState<string | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [feedbackSent, setFeedbackSent] = useState<Record<string, boolean>>({});
  const [lastPrompt, setLastPrompt] = useState<string | null>(null);
  const [previewState, setPreviewState] = useState<GappaCharacterState | null>(null);

  useEffect(() => {
    updatePageContext({ route: '/gappa', module: 'gappa' });
  }, [updatePageContext]);

  const loadDiagnostics = useCallback(async () => {
    setStatusLoading(true);
    try {
      const [st, ops] = await Promise.all([
        apiRequest<GappaStatus>('/gappa/status'),
        apiRequest<OpsMetricsOut>('/ops/metrics').catch(() => null),
      ]);
      setStatus(st);
      setOpsMetrics(ops);
      if (!sending) {
        setCharState(st.enabled ? 'idle' : 'error');
      }
    } catch {
      if (!sending) setCharState('error');
    } finally {
      setStatusLoading(false);
    }
  }, [sending]);

  useEffect(() => {
    loadDiagnostics();
  }, [loadDiagnostics]);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, sending]);

  const latestAssistantWithResponse = useMemo(() => {
    if (selectedMsgId) {
      const match = messages.find((m) => m.id === selectedMsgId && m.response);
      if (match) return match;
    }
    for (let i = messages.length - 1; i >= 0; i--) {
      if (messages[i].role === 'assistant' && messages[i].response) return messages[i];
    }
    return null;
  }, [messages, selectedMsgId]);

  const displayState: GappaCharacterState = previewState
    ? previewState
    : sending
      ? charState
      : charState === 'error'
        ? 'error'
        : inputFocused || input.trim().length > 0
          ? 'listening'
          : charState;

  const stateMeta = GAPPA_STATES[displayState];

  const suggestedPrompts = useMemo(
    () => [
      {
        title: 'Operational Coverage Methodology',
        prompt: 'Explain the methodology for calculating operational coverage.',
        tag: 'Qdrant RAG',
      },
      {
        title: 'Mandrem Booth Inventory',
        prompt: 'How many polling stations are registered in Mandrem and what is the aggregate elector total?',
        tag: 'PostgreSQL',
      },
      {
        title: 'Community Issues Summary',
        prompt: 'Summarise the top community issues reported in Mandrem survey submissions.',
        tag: 'Intelligence',
      },
      {
        title: 'Privacy & Suppression Rules',
        prompt: t('gappa.suggestSuppression'),
        tag: 'Governance',
      },
    ],
    [t]
  );

  const sendMessage = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || sending) return;
    setPreviewState(null);
    setLastPrompt(trimmed);
    setInput('');
    addMessage({ id: crypto.randomUUID(), role: 'user', content: trimmed });
    setSending(true);
    setCharState('thinking');

    const t1 = window.setTimeout(() => setCharState('retrieving'), 450);
    const t2 = window.setTimeout(() => setCharState('analysing'), 1350);

    try {
      const history = messages.slice(-6).map((m) => ({ role: m.role, content: m.content }));
      const outputMode =
        locale === 'kok' ? (devanagariKonkani ? 'kok_devanagari' : 'kok_romi') : locale;
      const res = await apiRequest<GappaChatResponse>('/gappa/chat', {
        method: 'POST',
        body: JSON.stringify({
          message: trimmed,
          language: locale,
          output_mode: outputMode,
          context: {
            route: pageContext.route,
            module: pageContext.module,
            constituency_id: pageContext.constituency_id || null,
            booth_id: pageContext.booth_id || null,
            survey_version_id: pageContext.survey_version_id || null,
            period_start: pageContext.period_start || null,
            period_end: pageContext.period_end || null,
          },
          history,
        }),
      });
      setCharState('responding');
      const assistantId = crypto.randomUUID();
      addMessage({
        id: assistantId,
        role: 'assistant',
        content: res.answer,
        response: res,
      });
      setSelectedMsgId(assistantId);
      setRightTab('evidence');
      const isDegraded =
        res.data_status === 'denied' ||
        (res.provider_mode === 'deterministic_tools_only' && Boolean(status?.llm_provider_configured));
      setCharState(isDegraded ? 'error' : 'completed');
      loadDiagnostics();
    } catch (err) {
      const code = err instanceof ApiError ? err.code : 'REQUEST_FAILED';
      setCharState('error');
      addMessage({
        id: crypto.randomUUID(),
        role: 'assistant',
        content:
          err instanceof ApiError
            ? err.message
            : 'GAPPA could not complete this request right now.',
        error: code,
      });
    } finally {
      window.clearTimeout(t1);
      window.clearTimeout(t2);
      setSending(false);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    sendMessage(input);
  };

  const handleCopy = async (id: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(id);
      setTimeout(() => setCopiedId(null), 1500);
    } catch {
      // ignore
    }
  };

  const handleFeedback = async (msgId: string, rating: 'helpful' | 'not_helpful') => {
    try {
      await apiRequest('/gappa/feedback', {
        method: 'POST',
        body: JSON.stringify({ rating, language: locale }),
      });
      setFeedbackSent((prev) => ({ ...prev, [msgId]: true }));
    } catch {
      // ignore
    }
  };

  const handleUiAction = (action: GappaUiAction) => {
    if (action.action === 'open_report_preview') router.push('/reports');
    else if (action.action === 'highlight_geographic_unit') router.push('/geospatial');
  };

  const renderHistoryList = (onPicked?: () => void) => (
    <div className="flex flex-col h-full">
      <div className="p-3 border-b border-mapu-border">
        <button
          type="button"
          onClick={() => {
            createSession();
            setSelectedMsgId(null);
            setCharState('idle');
            onPicked?.();
          }}
          className="w-full h-9 rounded-md bg-mapu-navy text-white text-xs font-semibold hover:bg-mapu-secondary inline-flex items-center justify-center gap-1.5 shadow-xs transition-colors"
        >
          <Plus className="w-3.5 h-3.5" />
          <span>New Conversation</span>
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-2 space-y-1">
        <div className="px-2 py-1 text-[10px] font-semibold uppercase tracking-[0.08em] text-mapu-muted">
          Recent Sessions ({sessions.length})
        </div>
        {sessions.map((s) => {
          const active = s.id === activeSessionId;
          return (
            <div
              key={s.id}
              className={`group flex items-center justify-between gap-1.5 rounded-md px-2.5 py-2 text-xs transition-colors ${
                active
                  ? 'bg-mapu-tint text-mapu-navy font-semibold'
                  : 'text-mapu-text hover:bg-mapu-canvas'
              }`}
            >
              <button
                type="button"
                onClick={() => {
                  selectSession(s.id);
                  setSelectedMsgId(null);
                  onPicked?.();
                }}
                className="flex-1 min-w-0 text-left flex items-center gap-2"
              >
                <MessageSquare className="w-3.5 h-3.5 text-mapu-muted shrink-0" />
                <div className="min-w-0">
                  <div className="truncate leading-snug">{s.title}</div>
                  <div className="text-[10px] text-mapu-muted font-mono">
                    {s.messages.length} msg{s.messages.length === 1 ? '' : 's'}
                  </div>
                </div>
              </button>
              {sessions.length > 1 && (
                <button
                  type="button"
                  onClick={() => deleteSession(s.id)}
                  aria-label="Delete session"
                  className="opacity-0 group-hover:opacity-100 focus:opacity-100 p-1 rounded text-mapu-muted hover:text-mapu-red"
                >
                  <Trash2 className="w-3 h-3" />
                </button>
              )}
            </div>
          );
        })}
      </div>

      {/* Live Infrastructure Footer inside Left Rail */}
      <div className="p-3 border-t border-mapu-border bg-mapu-canvas/60 space-y-1.5 text-[11px]">
        <div className="flex items-center justify-between">
          <span className="text-mapu-muted font-medium">Model</span>
          <span className="font-mono font-semibold text-mapu-navy truncate max-w-[130px]">
            {status?.llm_provider_configured ? status.model : 'Unavailable'}
          </span>
        </div>
        <div className="flex items-center justify-between">
          <span className="text-mapu-muted font-medium">Qdrant RAG</span>
          <span className="font-mono font-semibold text-mapu-success">
            {status?.rag_operational ? `${status.qdrant_points_count} vectors` : 'Degraded'}
          </span>
        </div>
        <div className="flex items-center justify-between">
          <span className="text-mapu-muted font-medium">Access Tier</span>
          <span className="font-mono text-[10px] font-bold text-mapu-gold-text uppercase">
            Admin / Research
          </span>
        </div>
      </div>
    </div>
  );

  const renderEvidenceContent = () => (
    <div className="flex flex-col h-full">
      <div className="px-3 pt-2.5 border-b border-mapu-border bg-white flex items-center gap-1">
        {(
          [
            { id: 'evidence', label: 'Evidence', icon: FileText },
            { id: 'diagnostics', label: 'Diagnostics', icon: Activity },
            { id: 'states', label: 'States (8)', icon: Sparkles },
          ] as const
        ).map((tItem) => {
          const Icon = tItem.icon;
          const active = rightTab === tItem.id;
          return (
            <button
              key={tItem.id}
              type="button"
              onClick={() => setRightTab(tItem.id)}
              className={`relative px-2.5 py-2 text-[11.5px] font-semibold inline-flex items-center gap-1.5 transition-colors ${
                active ? 'text-mapu-navy' : 'text-mapu-muted hover:text-mapu-navy'
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              <span>{tItem.label}</span>
              {active && <span className="absolute inset-x-1 bottom-0 h-[2px] bg-mapu-navy" />}
            </button>
          );
        })}
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {rightTab === 'evidence' && (
          <>
            {!latestAssistantWithResponse?.response ? (
              <div className="rounded-lg border border-dashed border-mapu-border-strong bg-mapu-canvas/50 p-5 text-center space-y-2">
                <Database className="w-6 h-6 text-mapu-muted mx-auto" />
                <div className="text-xs font-semibold text-mapu-navy">
                  No Active Query Evidence Yet
                </div>
                <p className="text-[11.5px] text-mapu-muted leading-relaxed">
                  Submit an authorised query to inspect real PostgreSQL tool executions, verified
                  aggregate metrics, and Qdrant document citations here.
                </p>
              </div>
            ) : (
              (() => {
                const resp = latestAssistantWithResponse.response!;
                return (
                  <div className="space-y-4 text-xs">
                    <div className="rounded-lg border border-mapu-border bg-mapu-canvas/60 p-3 space-y-1.5">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-[10px] font-bold uppercase tracking-wider text-mapu-muted">
                          Answer Provenance
                        </span>
                        <StatusPill
                          label={resp.data_status}
                          tone={resp.data_status === 'available' ? 'emerald' : 'gold'}
                        />
                      </div>
                      <div className="font-mono text-[11px] text-mapu-navy">
                        Basis: <strong>{resp.answer_basis || 'verified_tools'}</strong>
                      </div>
                      <div className="font-mono text-[10.5px] text-mapu-muted">
                        Model: {resp.model_used || resp.provider_mode} ·{' '}
                        {new Date(resp.generated_at).toLocaleTimeString()}
                      </div>
                    </div>

                    {/* Tool Execution Trace */}
                    {resp.tool_trace && resp.tool_trace.length > 0 && (
                      <div className="space-y-2">
                        <div className="text-[10.5px] font-bold uppercase tracking-wider text-mapu-muted">
                          Executed Backend Tools ({resp.tool_trace.length})
                        </div>
                        {resp.tool_trace.map((tr, i) => (
                          <div
                            key={`${tr.tool}-${i}`}
                            className="rounded-md border border-mapu-border bg-white p-2.5 space-y-1"
                          >
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-mono text-[11px] font-bold text-mapu-navy truncate">
                                {tr.tool}
                              </span>
                              <StatusPill
                                label={tr.status}
                                tone={tr.status === 'available' ? 'emerald' : 'gold'}
                              />
                            </div>
                            <div className="text-[10.5px] text-mapu-muted font-mono">
                              Source: {tr.source}
                              {tr.records_returned !== null && tr.records_returned !== undefined
                                ? ` · ${tr.records_returned} records`
                                : ''}
                            </div>
                          </div>
                        ))}
                      </div>
                    )}

                    {/* Citations & Source Documents */}
                    <div className="space-y-2">
                      <div className="text-[10.5px] font-bold uppercase tracking-wider text-mapu-muted">
                        Citations &amp; Sources ({resp.evidence.length})
                      </div>
                      {resp.evidence.length === 0 ? (
                        <p className="text-[11px] text-mapu-muted">
                          No external documents cited for this response.
                        </p>
                      ) : (
                        resp.evidence.map((ev) => (
                          <div
                            key={ev.evidence_id}
                            className="rounded-md border border-mapu-border bg-white p-3 space-y-1 shadow-xs"
                          >
                            <div className="flex items-start justify-between gap-2">
                              <span className="font-semibold text-mapu-navy leading-snug">
                                {ev.title}
                              </span>
                              <span className="px-1.5 py-0.5 rounded bg-mapu-tint text-[9.5px] font-mono text-mapu-navy shrink-0">
                                {ev.source_type.replace(/_/g, ' ')}
                              </span>
                            </div>
                            {ev.section && (
                              <div className="text-[11px] text-mapu-muted">{ev.section}</div>
                            )}
                            {ev.source_path && (
                              <div className="font-mono text-[10px] text-mapu-gold-text break-all">
                                {ev.source_path}
                              </div>
                            )}
                            <div className="font-mono text-[9.5px] text-mapu-subtle">
                              ID: {ev.evidence_id}
                            </div>
                          </div>
                        ))
                      )}
                    </div>

                    {resp.limitations.length > 0 && (
                      <div className="rounded-md border border-mapu-gold/50 bg-mapu-gold-container/60 p-3 text-[11px] text-mapu-gold-text space-y-1">
                        <div className="font-bold uppercase text-[10px]">Documented Limitations</div>
                        {resp.limitations.map((lim, idx) => (
                          <p key={idx} className="leading-relaxed">
                            {lim}
                          </p>
                        ))}
                      </div>
                    )}
                  </div>
                );
              })()
            )}
          </>
        )}

        {rightTab === 'diagnostics' && (
          <div className="space-y-4 text-xs">
            <div className="flex items-center justify-between">
              <span className="text-[10.5px] font-bold uppercase tracking-wider text-mapu-muted">
                Live Backend Telemetry
              </span>
              <button
                type="button"
                onClick={loadDiagnostics}
                disabled={statusLoading}
                className="inline-flex items-center gap-1 text-[11px] font-semibold text-mapu-navy hover:underline"
              >
                <RefreshCw className={`w-3 h-3 ${statusLoading ? 'animate-spin' : ''}`} />
                <span>Refresh</span>
              </button>
            </div>

            {status ? (
              <div className="rounded-lg border border-mapu-border divide-y divide-mapu-border bg-white overflow-hidden">
                {[
                  ['Provider', status.provider],
                  ['LLM Model', status.llm_provider_configured ? status.model : 'Not configured'],
                  ['Embedding Model', `${status.embedding_provider} / ${status.embedding_model}`],
                  ['Retrieval Backend', status.retrieval_backend],
                  ['Qdrant Collection', `${status.qdrant_collection} (${status.qdrant_points_count} pts)`],
                  ['RAG Status', status.rag_status],
                  ['Languages', status.supported_languages.join(', ').toUpperCase()],
                ].map(([k, v]) => (
                  <div key={k} className="px-3 py-2 flex items-center justify-between gap-2">
                    <span className="text-mapu-muted">{k}</span>
                    <span className="font-mono text-[11px] font-semibold text-mapu-navy text-right truncate max-w-[170px]">
                      {v}
                    </span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-mapu-muted">Unable to fetch GAPPA status.</p>
            )}

            {opsMetrics && (
              <div className="rounded-lg border border-mapu-border bg-white p-3.5 space-y-2.5">
                <div className="flex items-center justify-between">
                  <span className="text-[10.5px] font-bold uppercase tracking-wider text-mapu-muted">
                    Monthly Usage Ledger ({opsMetrics.gappa_budget.month})
                  </span>
                  <span className="font-mono text-[11px] font-bold text-mapu-navy">
                    {opsMetrics.gappa_budget.utilization_pct.toFixed(2)}%
                  </span>
                </div>
                <div className="h-2 w-full rounded-full bg-mapu-surface overflow-hidden">
                  <div
                    className="h-full rounded-full bg-mapu-navy"
                    style={{
                      width: `${Math.min(100, Math.max(2, opsMetrics.gappa_budget.utilization_pct))}%`,
                    }}
                  />
                </div>
                <div className="grid grid-cols-2 gap-2 text-[11px] font-mono">
                  <div className="rounded bg-mapu-canvas p-2 border border-mapu-border">
                    <div className="text-[9.5px] text-mapu-muted uppercase">Spent</div>
                    <div className="font-bold text-mapu-navy">
                      ₹{opsMetrics.gappa_budget.spent_inr.toFixed(2)}
                    </div>
                  </div>
                  <div className="rounded bg-mapu-canvas p-2 border border-mapu-border">
                    <div className="text-[9.5px] text-mapu-muted uppercase">Cap</div>
                    <div className="font-bold text-mapu-navy">
                      ₹{opsMetrics.gappa_budget.limit_inr.toFixed(2)}
                    </div>
                  </div>
                </div>
                <div className="text-[11px] text-mapu-muted flex items-center justify-between pt-1">
                  <span>GAPPA calls: {opsMetrics.metrics.gappa.count}</span>
                  <span>Avg: {opsMetrics.metrics.gappa.avg_latency_ms.toFixed(0)} ms</span>
                </div>
              </div>
            )}
          </div>
        )}

        {rightTab === 'states' && (
          <div className="space-y-3 text-xs">
            <div className="flex items-center justify-between gap-2">
              <div>
                <div className="font-bold text-mapu-navy">GAPPA Character States</div>
                <p className="text-[11px] text-mapu-muted">
                  Click any state to inspect its posture. Respects reduced-motion automatically.
                </p>
              </div>
              {previewState && (
                <button
                  type="button"
                  onClick={() => setPreviewState(null)}
                  className="text-[11px] font-semibold text-mapu-navy hover:underline shrink-0"
                >
                  Reset Live
                </button>
              )}
            </div>

            <div className="grid grid-cols-2 gap-2">
              {GAPPA_STATE_LIST.map((st) => {
                const m = GAPPA_STATES[st];
                const isSelected = previewState === st;
                return (
                  <button
                    key={st}
                    type="button"
                    onClick={() => setPreviewState(isSelected ? null : st)}
                    className={`rounded-lg border p-2.5 text-left transition-all space-y-1.5 ${
                      isSelected
                        ? 'border-mapu-navy bg-mapu-tint/60 shadow-xs'
                        : 'border-mapu-border bg-white hover:border-mapu-navy/40'
                    }`}
                  >
                    <div className="flex items-center justify-center py-1">
                      <GappaCharacter size={56} state={st} />
                    </div>
                    <div className="flex items-center gap-1.5">
                      <span className={`w-1.5 h-1.5 rounded-full shrink-0 ${m.dotClass}`} />
                      <span className="font-bold text-[11px] text-mapu-navy truncate">
                        {m.shortLabel}
                      </span>
                    </div>
                    <p className="text-[10px] text-mapu-muted leading-snug line-clamp-2">
                      {m.description}
                    </p>
                  </button>
                );
              })}
            </div>
          </div>
        )}
      </div>
    </div>
  );

  return (
    <div className="h-[calc(100dvh-60px)] flex bg-mapu-canvas overflow-hidden">
      {/* REGION 1 (Desktop): Conversation History Sidebar */}
      <aside
        aria-label="Conversation history"
        className="hidden lg:flex lg:flex-col w-64 shrink-0 bg-white border-r border-mapu-border"
      >
        {renderHistoryList()}
      </aside>

      {/* REGION 2: Main GAPPA Intelligence Conversation Area */}
      <section className="flex-1 flex flex-col min-w-0 bg-mapu-canvas">
        {/* Workspace Header */}
        <div className="h-14 px-3.5 sm:px-5 bg-white border-b border-mapu-border flex items-center justify-between gap-2 shrink-0">
          <div className="flex items-center gap-2.5 min-w-0">
            <button
              type="button"
              onClick={() => setMobileHistoryOpen(true)}
              aria-label="Open conversation history"
              className="lg:hidden w-8 h-8 inline-flex items-center justify-center rounded-md border border-mapu-border text-mapu-navy hover:bg-mapu-canvas shrink-0"
            >
              <History className="w-4 h-4" />
            </button>
            <GappaCharacter size={34} state={displayState} />
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <h1 className="text-sm font-bold text-mapu-navy truncate">GAPPA Intelligence</h1>
                <span
                  className={`hidden sm:inline-flex items-center gap-1 px-2 py-0.5 rounded-md border text-[10px] font-semibold ${stateMeta.badgeClass}`}
                >
                  <span className={`w-1.5 h-1.5 rounded-full ${stateMeta.dotClass}`} />
                  <span>{stateMeta.label}</span>
                </span>
              </div>
              <div className="text-[11px] text-mapu-muted truncate">
                Grounded in PostgreSQL Intelligence &amp; Qdrant Approved Corpus
              </div>
            </div>
          </div>

          <div className="flex items-center gap-1.5 shrink-0">
            {locale === 'kok' && (
              <label className="hidden sm:inline-flex items-center gap-1.5 px-2 py-1 rounded-md border border-mapu-border bg-mapu-canvas text-[11px] font-semibold text-mapu-navy cursor-pointer">
                <input
                  type="checkbox"
                  checked={devanagariKonkani}
                  onChange={(e) => setDevanagariKonkani(e.target.checked)}
                  className="rounded border-mapu-navy text-mapu-navy"
                />
                <span>{t('gappa.devanagariToggle')}</span>
              </label>
            )}

            <button
              type="button"
              onClick={() => {
                clearMessages();
                setSelectedMsgId(null);
                setCharState('idle');
              }}
              title="Clear current conversation"
              className="h-8 px-2.5 rounded-md border border-mapu-border bg-white text-xs font-medium text-mapu-muted hover:text-mapu-navy hover:bg-mapu-canvas inline-flex items-center gap-1"
            >
              <Trash2 className="w-3.5 h-3.5" />
              <span className="hidden md:inline">Clear</span>
            </button>

            <button
              type="button"
              onClick={() => setMobileEvidenceOpen(true)}
              className="xl:hidden h-8 px-2.5 rounded-md border border-mapu-border bg-white text-xs font-semibold text-mapu-navy inline-flex items-center gap-1"
            >
              <Layers className="w-3.5 h-3.5" />
              <span>Evidence</span>
            </button>

            <button
              type="button"
              onClick={() => setRightPanelOpen((v) => !v)}
              aria-label={rightPanelOpen ? 'Hide evidence panel' : 'Show evidence panel'}
              className="hidden xl:inline-flex h-8 px-2.5 rounded-md border border-mapu-border bg-white text-xs font-semibold text-mapu-navy hover:bg-mapu-canvas items-center gap-1.5"
            >
              {rightPanelOpen ? (
                <PanelRightClose className="w-3.5 h-3.5" />
              ) : (
                <PanelRightOpen className="w-3.5 h-3.5" />
              )}
              <span>Evidence</span>
            </button>
          </div>
        </div>

        {/* Main Scrollable Stream / Welcome View */}
        <div ref={scrollRef} className="flex-1 overflow-y-auto px-3.5 sm:px-6 py-5">
          <div className="max-w-3xl mx-auto space-y-5">
            {messages.length === 0 ? (
              <div className="py-4 sm:py-8 space-y-6">
                {/* Refined Institutional Welcome Card (Zero generic purple gradients) */}
                <div className="bg-white rounded-xl border border-mapu-border p-6 sm:p-7 shadow-xs text-center space-y-4">
                  <div className="flex justify-center">
                    <GappaCharacter size={96} state={displayState} />
                  </div>
                  <div className="space-y-1.5 max-w-lg mx-auto">
                    <div className="inline-flex items-center gap-1.5 text-[10.5px] font-semibold uppercase tracking-[0.12em] text-mapu-gold-text">
                      <ShieldCheck className="w-3.5 h-3.5" />
                      <span>Authorised Intelligence Copilot · Admin &amp; Researcher</span>
                    </div>
                    <h2 className="text-xl sm:text-2xl font-bold text-mapu-navy tracking-[-0.02em]">
                      Ask GAPPA about Mandrem operations &amp; research
                    </h2>
                    <p className="text-xs sm:text-[13.5px] text-mapu-muted leading-relaxed">
                      Every response is grounded exclusively in authorised PostgreSQL metrics,
                      verified aggregate elector summaries, and indexed methodology documents.
                    </p>
                  </div>

                  {/* Real Backend Capability Pills */}
                  <div className="flex flex-wrap items-center justify-center gap-2 pt-1">
                    <StatusPill
                      label={
                        status?.llm_provider_configured
                          ? `LLM: ${status.model}`
                          : 'LLM: Unavailable'
                      }
                      tone={status?.llm_provider_configured ? 'navy' : 'slate'}
                    />
                    <StatusPill
                      label={
                        status?.rag_operational
                          ? `Qdrant RAG: ${status.qdrant_points_count} vectors`
                          : 'Qdrant RAG: Degraded'
                      }
                      tone={status?.rag_operational ? 'emerald' : 'gold'}
                    />
                    <StatusPill
                      label={pageContext.scope_label || 'AC-01-MANDREM'}
                      tone="gold"
                    />
                  </div>
                </div>

                {/* Suggested Authorised Questions */}
                <div className="space-y-2.5">
                  <div className="text-[11px] font-semibold uppercase tracking-[0.08em] text-mapu-muted px-0.5">
                    Suggested Queries
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                    {suggestedPrompts.map((item) => (
                      <button
                        key={item.title}
                        type="button"
                        onClick={() => sendMessage(item.prompt)}
                        className="group text-left bg-white rounded-lg border border-mapu-border p-3.5 hover:border-mapu-navy hover:shadow-card transition-all space-y-1.5"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-bold text-mapu-navy">{item.title}</span>
                          <span className="px-1.5 py-0.5 rounded bg-mapu-tint text-[10px] font-mono font-semibold text-mapu-navy">
                            {item.tag}
                          </span>
                        </div>
                        <p className="text-xs text-mapu-muted leading-relaxed line-clamp-2">
                          {item.prompt}
                        </p>
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            ) : (
              messages.map((msg) => {
                const isSelected = latestAssistantWithResponse?.id === msg.id;
                return (
                  <div
                    key={msg.id}
                    className={`flex gap-3 ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
                  >
                    {msg.role === 'assistant' && (
                      <div className="hidden sm:block pt-0.5 shrink-0">
                        <GappaCharacter
                          size={30}
                          state={msg.error ? 'error' : 'completed'}
                          decorative
                        />
                      </div>
                    )}

                    <div
                      className={`max-w-full sm:max-w-[86%] rounded-xl px-3.5 sm:px-4 py-3.5 text-[13.5px] leading-relaxed ${
                        msg.role === 'user'
                          ? 'bg-mapu-navy text-white shadow-xs'
                          : msg.error
                            ? 'bg-red-50 border border-mapu-red/30 text-mapu-red'
                            : `bg-white border shadow-xs ${
                                isSelected ? 'border-mapu-navy/45' : 'border-mapu-border'
                              }`
                      }`}
                    >
                      {msg.response?.summary && (
                        <div className="mb-2.5 pb-2 border-b border-mapu-border/80 flex items-center justify-between gap-2 text-[11px] font-mono text-mapu-muted">
                          <span className="inline-flex items-center gap-1.5 truncate">
                            <Wrench className="w-3.5 h-3.5 text-mapu-navy shrink-0" />
                            <span className="truncate">{msg.response.summary}</span>
                          </span>
                          {msg.response.answer_basis && (
                            <span className="px-1.5 py-0.5 rounded bg-mapu-tint text-mapu-navy font-semibold text-[10px] shrink-0">
                              {msg.response.answer_basis}
                            </span>
                          )}
                        </div>
                      )}

                      <div className="whitespace-pre-wrap break-words">{msg.content}</div>

                      {/* Supporting Metrics Grid */}
                      {msg.response && msg.response.supporting_metrics.length > 0 && (
                        <div className="mt-3.5 pt-3 border-t border-mapu-border space-y-2">
                          <div className="text-[10.5px] font-bold uppercase tracking-wider text-mapu-muted">
                            Verified Metrics ({msg.response.supporting_metrics.length})
                          </div>
                          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                            {msg.response.supporting_metrics.map((m) => (
                              <div
                                key={m.metric_id}
                                className="rounded-lg border border-mapu-border bg-mapu-canvas/60 px-3 py-2"
                              >
                                <div className="text-[11px] text-mapu-muted truncate">{m.label}</div>
                                <div className="font-mono text-sm font-bold text-mapu-navy tabular-nums mt-0.5">
                                  {m.status === 'suppressed'
                                    ? t('common.suppressed')
                                    : m.value !== null
                                      ? m.unit === 'count'
                                        ? Number(m.value).toLocaleString()
                                        : `${m.value}% (${m.numerator}/${m.denominator})`
                                      : `${m.numerator ?? 0}/${m.denominator ?? 0}`}
                                </div>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* Inline Citations Strip (max 4 inline + overflow button opening Evidence Panel) */}
                      {msg.response && msg.response.evidence.length > 0 && (
                        <div className="mt-3 pt-2.5 border-t border-mapu-border flex flex-wrap items-center gap-1.5">
                          {msg.response.evidence.slice(0, 4).map((ev) => (
                            <button
                              key={ev.evidence_id}
                              type="button"
                              onClick={() => {
                                setSelectedMsgId(msg.id);
                                setRightTab('evidence');
                                setRightPanelOpen(true);
                                setMobileEvidenceOpen(true);
                              }}
                              className="inline-flex items-center gap-1 px-2 py-1 rounded-md bg-mapu-tint hover:bg-mapu-tint-strong border border-mapu-navy/15 text-[11px] font-medium text-mapu-navy max-w-full"
                            >
                              <FileText className="w-3 h-3 shrink-0" />
                              <span className="truncate max-w-[185px]">{ev.title}</span>
                            </button>
                          ))}
                          {msg.response.evidence.length > 4 && (
                            <button
                              type="button"
                              onClick={() => {
                                setSelectedMsgId(msg.id);
                                setRightTab('evidence');
                                setRightPanelOpen(true);
                                setMobileEvidenceOpen(true);
                              }}
                              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-mapu-navy text-white text-[11px] font-semibold hover:bg-mapu-secondary"
                            >
                              <span>+{msg.response.evidence.length - 4} more in Evidence →</span>
                            </button>
                          )}
                        </div>
                      )}

                      {/* Suggested Follow-Ups */}
                      {msg.response && msg.response.suggested_followups.length > 0 && (
                        <div className="mt-3 flex flex-wrap gap-1.5">
                          {msg.response.suggested_followups.slice(0, 3).map((fu, idx) => (
                            <button
                              key={idx}
                              type="button"
                              onClick={() => sendMessage(fu)}
                              className="px-2.5 py-1 rounded-full border border-mapu-border bg-mapu-canvas hover:border-mapu-navy text-[11px] font-medium text-mapu-navy transition-colors"
                            >
                              {fu}
                            </button>
                          ))}
                        </div>
                      )}

                      {/* UI Actions */}
                      {msg.response && msg.response.ui_actions.length > 0 && (
                        <div className="mt-3 flex flex-wrap gap-1.5">
                          {msg.response.ui_actions.map((act, idx) => (
                            <button
                              key={idx}
                              type="button"
                              onClick={() => handleUiAction(act)}
                              className="px-3 py-1.5 rounded-md bg-mapu-navy text-white text-xs font-semibold hover:bg-mapu-secondary"
                            >
                              {act.action.replace(/_/g, ' ')}
                            </button>
                          ))}
                        </div>
                      )}

                      {/* Footer Utility Actions */}
                      {msg.role === 'assistant' && (
                        <div className="mt-3 pt-2.5 border-t border-mapu-border/70 flex flex-wrap items-center justify-between gap-2 text-[11px] text-mapu-muted">
                          <div className="flex items-center gap-3">
                            {!msg.error && (
                              <button
                                type="button"
                                onClick={() => handleCopy(msg.id, msg.content)}
                                className="inline-flex items-center gap-1 hover:text-mapu-navy"
                              >
                                {copiedId === msg.id ? (
                                  <Check className="w-3.5 h-3.5 text-mapu-success" />
                                ) : (
                                  <Copy className="w-3.5 h-3.5" />
                                )}
                                <span>{copiedId === msg.id ? t('common.copied') : t('common.copy')}</span>
                              </button>
                            )}
                            {lastPrompt && (
                              <button
                                type="button"
                                onClick={() => sendMessage(lastPrompt)}
                                className="inline-flex items-center gap-1 hover:text-mapu-navy"
                              >
                                <RotateCcw className="w-3.5 h-3.5" />
                                <span>{t('common.retry')}</span>
                              </button>
                            )}
                            {msg.response && (
                              <button
                                type="button"
                                onClick={() => {
                                  setSelectedMsgId(msg.id);
                                  setRightTab('evidence');
                                  setRightPanelOpen(true);
                                  setMobileEvidenceOpen(true);
                                }}
                                className="inline-flex items-center gap-1 text-mapu-navy font-semibold hover:underline"
                              >
                                <MapPin className="w-3 h-3" />
                                <span>Inspect Evidence</span>
                              </button>
                            )}
                          </div>

                          {!msg.error && (
                            <div className="flex items-center gap-1.5">
                              {feedbackSent[msg.id] ? (
                                <span className="text-mapu-success text-[10.5px]">
                                  {t('gappa.feedbackThanks')}
                                </span>
                              ) : (
                                <>
                                  <button
                                    type="button"
                                    onClick={() => handleFeedback(msg.id, 'helpful')}
                                    aria-label={t('gappa.helpful')}
                                    className="p-1 hover:text-mapu-navy"
                                  >
                                    <ThumbsUp className="w-3.5 h-3.5" />
                                  </button>
                                  <button
                                    type="button"
                                    onClick={() => handleFeedback(msg.id, 'not_helpful')}
                                    aria-label={t('gappa.notHelpful')}
                                    className="p-1 hover:text-mapu-red"
                                  >
                                    <ThumbsDown className="w-3.5 h-3.5" />
                                  </button>
                                </>
                              )}
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  </div>
                );
              })
            )}

            {sending && (
              <div className="flex items-start gap-3">
                <GappaCharacter size={34} state={displayState} />
                <div className="rounded-xl bg-white border border-mapu-border px-4 py-3 shadow-xs space-y-1">
                  <div className="text-xs font-bold text-mapu-navy">{stateMeta.label}</div>
                  <div className="text-[11.5px] text-mapu-muted">{stateMeta.description}</div>
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Sticky Grounded Composer */}
        <div className="border-t border-mapu-border bg-white px-3.5 sm:px-6 py-3 shrink-0 survey-safe-bottom">
          <form onSubmit={handleSubmit} className="max-w-3xl mx-auto flex items-end gap-2">
            <div className="flex-1 min-w-0">
              <label htmlFor="gappa-workspace-input" className="sr-only">
                {t('gappa.placeholder')}
              </label>
              <textarea
                id="gappa-workspace-input"
                rows={1}
                value={input}
                onFocus={() => setInputFocused(true)}
                onBlur={() => setInputFocused(false)}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    sendMessage(input);
                  }
                }}
                placeholder={t('gappa.placeholder')}
                disabled={sending}
                className="w-full min-h-[44px] max-h-32 resize-none rounded-lg border border-mapu-border bg-mapu-canvas/50 px-3.5 py-2.5 text-sm text-mapu-text placeholder:text-mapu-subtle focus:bg-white focus:border-mapu-navy focus:outline-none focus:ring-2 focus:ring-mapu-navy/10"
              />
            </div>
            <button
              type="submit"
              disabled={sending || !input.trim()}
              aria-label={t('gappa.send')}
              className="h-11 px-4 rounded-lg bg-mapu-navy text-white text-xs font-semibold hover:bg-mapu-secondary active:bg-mapu-deep disabled:opacity-45 inline-flex items-center gap-1.5 shrink-0 shadow-xs transition-colors"
            >
              <Send className="w-4 h-4" />
              <span className="hidden sm:inline">{t('gappa.send')}</span>
            </button>
          </form>
        </div>
      </section>

      {/* REGION 3 (Desktop xl+): Collapsible Evidence, Diagnostics & Character States Panel */}
      {rightPanelOpen && (
        <aside
          aria-label="Evidence and diagnostics"
          className="hidden xl:flex xl:flex-col w-[356px] shrink-0 bg-white border-l border-mapu-border"
        >
          {renderEvidenceContent()}
        </aside>
      )}

      {/* Mobile Conversation History Drawer */}
      {mobileHistoryOpen && (
        <div className="lg:hidden fixed inset-0 z-50 flex" role="dialog" aria-modal="true" aria-label="Session history">
          <div
            className="fixed inset-0 bg-mapu-deep/50"
            onClick={() => setMobileHistoryOpen(false)}
          />
          <div className="relative z-10 w-72 max-w-[85vw] bg-white h-full shadow-elevated flex flex-col">
            <div className="px-4 py-3 border-b border-mapu-border flex items-center justify-between">
              <span className="text-xs font-bold text-mapu-navy">Conversation History</span>
              <button
                type="button"
                onClick={() => setMobileHistoryOpen(false)}
                aria-label="Close history"
                className="p-1.5 rounded text-mapu-muted hover:text-mapu-navy"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="flex-1 min-h-0">
              {renderHistoryList(() => setMobileHistoryOpen(false))}
            </div>
          </div>
        </div>
      )}

      {/* Mobile / Tablet Evidence Sheet */}
      {mobileEvidenceOpen && (
        <div className="xl:hidden fixed inset-0 z-50 flex justify-end" role="dialog" aria-modal="true" aria-label="Evidence panel">
          <div
            className="fixed inset-0 bg-mapu-deep/50"
            onClick={() => setMobileEvidenceOpen(false)}
          />
          <div className="relative z-10 w-full max-w-sm bg-white h-full shadow-drawer flex flex-col">
            <div className="px-4 py-3 border-b border-mapu-border flex items-center justify-between">
              <span className="text-xs font-bold text-mapu-navy">Evidence &amp; Diagnostics</span>
              <button
                type="button"
                onClick={() => setMobileEvidenceOpen(false)}
                aria-label="Close evidence panel"
                className="p-1.5 rounded text-mapu-muted hover:text-mapu-navy"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="flex-1 min-h-0">{renderEvidenceContent()}</div>
          </div>
        </div>
      )}
    </div>
  );
}
