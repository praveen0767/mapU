'use client';

import React, { useEffect, useMemo, useRef, useState } from 'react';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import {
  Check,
  ChevronDown,
  ChevronUp,
  Copy,
  ExternalLink,
  FileText,
  MapPin,
  Maximize2,
  Minimize2,
  RotateCcw,
  Send,
  ThumbsDown,
  ThumbsUp,
  Trash2,
  Wrench,
  X,
} from 'lucide-react';
import { apiRequest, ApiError } from '../../api/client';
import { useLocale } from '../../i18n';
import type { GappaChatResponse, GappaStatus, GappaUiAction } from '../../types';
import { GAPPA_STATES, GappaCharacter, type GappaCharacterState } from './GappaCharacter';
import { useGappa } from './GappaContext';

export function GappaDrawer() {
  const { open, setOpen, messages, addMessage, clearMessages, pageContext, updatePageContext } =
    useGappa();
  const { locale, t } = useLocale();
  const pathname = usePathname() || '/';
  const router = useRouter();
  const scrollRef = useRef<HTMLDivElement | null>(null);

  const [input, setInput] = useState('');
  const [inputFocused, setInputFocused] = useState(false);
  const [sending, setSending] = useState(false);
  const [status, setStatus] = useState<GappaStatus | null>(null);
  const [charState, setCharState] = useState<GappaCharacterState>('idle');
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [feedbackSent, setFeedbackSent] = useState<Record<string, boolean>>({});
  const [expandedEvidence, setExpandedEvidence] = useState<Record<string, boolean>>({});
  const [lastPrompt, setLastPrompt] = useState<string | null>(null);
  const [devanagariKonkani, setDevanagariKonkani] = useState(false);
  const [expanded, setExpanded] = useState(false);

  useEffect(() => {
    const seg = pathname.split('/')[1] || 'home';
    updatePageContext({ route: pathname, module: seg });
  }, [pathname, updatePageContext]);

  useEffect(() => {
    if (!open) return;
    apiRequest<GappaStatus>('/gappa/status')
      .then((st) => {
        setStatus(st);
        if (!sending) {
          setCharState(st.enabled ? 'idle' : 'error');
        }
      })
      .catch(() => {
        if (!sending) setCharState('error');
      });
  }, [open, sending]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, setOpen]);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, sending]);

  // Reflect real typing focus as listening state when idle/completed
  const displayState: GappaCharacterState = sending
    ? charState
    : charState === 'error'
      ? 'error'
      : inputFocused || input.trim().length > 0
        ? 'listening'
        : charState;

  const suggestions = useMemo(() => {
    if (pageContext.module === 'geospatial') {
      return [
        'How many polling stations are registered in Mandrem?',
        'What aggregate elector total is available for Mandrem?',
        'Explain the methodology for calculating operational coverage.',
        'Which booths have the lowest completion?',
      ];
    }
    if (pageContext.module === 'data-hub' || pageContext.module === 'data_hub') {
      return [
        'Which datasets are provisional?',
        'What are the outstanding data-quality issues?',
        'When was the last successful import?',
        'Which aggregate fields are missing?',
      ];
    }
    if (pageContext.module === 'governance') {
      return [
        'Show the governance and audit summary',
        'Which datasets are provisional?',
        'What are the outstanding data-quality issues?',
        t('gappa.suggestSuppression'),
      ];
    }
    return [
      t('gappa.suggestOverview'),
      'Explain the methodology for calculating operational coverage.',
      t('gappa.suggestCompare'),
      t('gappa.suggestSuppression'),
    ];
  }, [pageContext.module, t]);

  if (!open) return null;

  const sendMessage = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || sending) return;
    setLastPrompt(trimmed);
    setInput('');
    addMessage({ id: crypto.randomUUID(), role: 'user', content: trimmed });
    setSending(true);
    setCharState('thinking');

    // Step through real lifecycle stages cleanly while awaiting backend orchestration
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
      addMessage({
        id: crypto.randomUUID(),
        role: 'assistant',
        content: res.answer,
        response: res,
      });
      const isDegraded =
        res.data_status === 'denied' ||
        (res.provider_mode === 'deterministic_tools_only' && Boolean(status?.llm_provider_configured));
      setCharState(isDegraded ? 'error' : 'completed');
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
      // ignore clipboard errors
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
    if (action.action === 'open_report_preview') {
      router.push('/reports');
    } else if (action.action === 'highlight_geographic_unit') {
      router.push('/geospatial');
    }
  };

  const stateMeta = GAPPA_STATES[displayState];

  return (
    <>
      {/* Subtle non-crushing backdrop so dashboard never distorts */}
      <div
        className="fixed inset-0 z-30 bg-mapu-deep/25 backdrop-blur-[1px] transition-opacity"
        onClick={() => setOpen(false)}
        aria-hidden="true"
      />

      <aside
        aria-label={t('gappa.fullTitle')}
        className={`fixed inset-y-0 right-0 z-40 w-full ${
          expanded ? 'sm:w-[700px]' : 'sm:w-[440px]'
        } bg-white border-l border-mapu-border shadow-drawer flex flex-col transition-[width] duration-200`}
      >
        {/* Institutional Copilot Header with Live GAPPA Character */}
        <div className="bg-mapu-deep text-white px-4 py-3 flex items-center justify-between border-b border-white/10">
          <div className="flex items-center gap-2.5 min-w-0">
            <GappaCharacter size={36} state={displayState} />
            <div className="min-w-0">
              <div className="text-[13.5px] font-bold tracking-tight leading-tight truncate">
                {t('gappa.fullTitle')}
              </div>
              <div className="mt-0.5 inline-flex items-center gap-1.5 text-[10.5px] font-medium text-slate-300">
                <span className={`w-1.5 h-1.5 rounded-full ${stateMeta.dotClass}`} />
                <span className="truncate">{stateMeta.label}</span>
              </div>
            </div>
          </div>

          <div className="flex items-center gap-1 shrink-0">
            <Link
              href="/gappa"
              onClick={() => setOpen(false)}
              title="Open Full GAPPA Workspace"
              className="h-7 px-2 rounded-md bg-white/10 hover:bg-white/20 text-[11px] font-semibold text-mapu-gold inline-flex items-center gap-1 transition-colors"
            >
              <span className="hidden sm:inline">Workspace</span>
              <ExternalLink className="w-3 h-3" />
            </Link>
            <button
              type="button"
              onClick={() => setExpanded((v) => !v)}
              title={expanded ? t('gappa.collapseWorkspace') : t('gappa.expandWorkspace')}
              aria-label={expanded ? t('gappa.collapseWorkspace') : t('gappa.expandWorkspace')}
              className="hidden sm:inline-flex p-1.5 rounded-md hover:bg-white/10 text-slate-300"
            >
              {expanded ? <Minimize2 className="w-3.5 h-3.5" /> : <Maximize2 className="w-3.5 h-3.5" />}
            </button>
            <button
              type="button"
              onClick={() => {
                clearMessages();
                setCharState('idle');
              }}
              title={t('common.clear')}
              aria-label={t('common.clear')}
              className="p-1.5 rounded-md hover:bg-white/10 text-slate-300"
            >
              <Trash2 className="w-3.5 h-3.5" />
            </button>
            <button
              type="button"
              onClick={() => setOpen(false)}
              aria-label={t('common.close')}
              className="p-1.5 rounded-md hover:bg-white/10 text-slate-300"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Live Context & Devanagari Konkani Control Bar */}
        <div className="bg-mapu-tint/70 border-b border-mapu-border px-4 py-2 text-[11px] text-mapu-navy flex items-center justify-between gap-2">
          <span className="inline-flex items-center gap-1.5 truncate">
            <MapPin className="w-3 h-3 text-mapu-gold-text shrink-0" />
            <strong className="capitalize">{pageContext.module.replace(/_/g, ' ')}</strong>
            {pageContext.scope_label && (
              <span className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-white border border-mapu-navy/15 truncate">
                {pageContext.scope_label}
              </span>
            )}
          </span>
          <div className="flex items-center gap-2 shrink-0">
            {locale === 'kok' && (
              <label className="inline-flex items-center gap-1 cursor-pointer text-[10px] font-semibold">
                <input
                  type="checkbox"
                  checked={devanagariKonkani}
                  onChange={(e) => setDevanagariKonkani(e.target.checked)}
                  className="rounded border-mapu-navy text-mapu-navy"
                />
                <span>{t('gappa.devanagariToggle')}</span>
              </label>
            )}
            <span className="font-mono text-[10px] uppercase font-bold px-1.5 py-0.5 rounded bg-mapu-navy text-white">
              {locale}
            </span>
          </div>
        </div>

        {/* Truthful Backend Readiness Telemetry Strip */}
        {status && (
          <div className="bg-white border-b border-mapu-border px-3 py-2 grid grid-cols-3 gap-1.5 text-[10px]">
            <div className="rounded-md border border-mapu-border bg-mapu-canvas/60 px-2 py-1">
              <div className="text-mapu-muted font-semibold uppercase tracking-wider text-[9px]">
                {t('gappa.statusLlmLabel')}
              </div>
              <div className="font-mono font-bold text-mapu-navy truncate mt-0.5">
                {status.llm_provider_configured ? status.model : t('gappa.statusNotConfigured')}
              </div>
            </div>
            <div className="rounded-md border border-mapu-border bg-mapu-canvas/60 px-2 py-1">
              <div className="text-mapu-muted font-semibold uppercase tracking-wider text-[9px]">
                {t('gappa.statusQdrantLabel')}
              </div>
              <div className="font-mono font-bold text-mapu-navy truncate mt-0.5">
                {status.qdrant_reachable
                  ? t('gappa.statusHealthy')
                  : status.qdrant_configured
                    ? t('gappa.statusUnreachable')
                    : t('gappa.statusNotConfigured')}
              </div>
            </div>
            <div className="rounded-md border border-mapu-border bg-mapu-canvas/60 px-2 py-1">
              <div className="text-mapu-muted font-semibold uppercase tracking-wider text-[9px]">
                {t('gappa.statusRagLabel')}
              </div>
              <div className="font-mono font-bold text-mapu-navy truncate mt-0.5">
                {status.rag_operational
                  ? `${t('gappa.statusOperational')} (${status.qdrant_points_count})`
                  : t('gappa.statusDegraded')}
              </div>
            </div>
          </div>
        )}

        {/* Conversation Stream */}
        <div ref={scrollRef} className="flex-1 overflow-y-auto p-4 space-y-4 bg-mapu-canvas/60">
          {messages.length === 0 ? (
            <div className="space-y-4 pt-2">
              <div className="rounded-xl bg-white border border-mapu-border p-4 text-center space-y-2.5 shadow-xs">
                <div className="flex justify-center">
                  <GappaCharacter size={68} state={displayState} />
                </div>
                <div className="text-sm font-bold text-mapu-navy">GAPPA Intelligence Assistant</div>
                <p className="text-xs text-mapu-muted leading-relaxed">{t('gappa.welcome')}</p>
              </div>

              <div className="space-y-1.5">
                <div className="text-[10.5px] font-semibold uppercase tracking-wider text-mapu-muted px-0.5">
                  Suggested Authorised Queries
                </div>
                {suggestions.map((s) => (
                  <button
                    key={s}
                    type="button"
                    onClick={() => sendMessage(s)}
                    className="w-full text-left px-3.5 py-2.5 rounded-lg bg-white border border-mapu-border hover:border-mapu-navy hover:bg-mapu-tint/40 text-xs text-mapu-navy font-medium transition-colors shadow-xs"
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((msg) => {
              const evOpen = Boolean(expandedEvidence[msg.id]);
              return (
                <div
                  key={msg.id}
                  className={`flex flex-col gap-1.5 ${msg.role === 'user' ? 'items-end' : 'items-start'}`}
                >
                  <div
                    className={`max-w-[94%] rounded-xl px-3.5 py-3 text-xs leading-relaxed ${
                      msg.role === 'user'
                        ? 'bg-mapu-navy text-white shadow-xs'
                        : msg.error
                          ? 'bg-red-50 border border-mapu-red/30 text-mapu-red'
                          : 'bg-white border border-mapu-border text-mapu-text shadow-xs'
                    }`}
                  >
                    {msg.response?.summary && (
                      <div className="mb-2 pb-1.5 border-b border-mapu-border/70 flex items-center gap-1.5 text-[10px] font-mono text-mapu-muted">
                        <Wrench className="w-3 h-3 text-mapu-navy shrink-0" />
                        <span className="truncate">{msg.response.summary}</span>
                      </div>
                    )}

                    <p className="whitespace-pre-wrap">{msg.content}</p>

                    {msg.response &&
                      (msg.response.answer_basis ||
                        (msg.response.tool_trace && msg.response.tool_trace.length > 0)) && (
                        <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
                          {msg.response.answer_basis && (
                            <span className="inline-flex items-center px-2 py-0.5 rounded bg-mapu-tint border border-mapu-navy/15 text-[10px] font-bold text-mapu-navy">
                              {msg.response.answer_basis === 'postgresql'
                                ? t('gappa.basisPostgres')
                                : msg.response.answer_basis === 'qdrant'
                                  ? t('gappa.basisQdrant')
                                  : msg.response.answer_basis === 'postgresql+qdrant'
                                    ? t('gappa.basisHybrid')
                                    : t('gappa.basisModelOnly')}
                            </span>
                          )}
                        </div>
                      )}

                    {msg.response && msg.response.supporting_metrics.length > 0 && (
                      <div className="mt-3 pt-2.5 border-t border-mapu-border space-y-1.5">
                        <div className="text-[10px] font-bold uppercase tracking-wider text-mapu-muted">
                          {t('gappa.metrics')}
                        </div>
                        <div className="grid grid-cols-2 gap-1.5">
                          {msg.response.supporting_metrics.slice(0, 4).map((m) => (
                            <div
                              key={m.metric_id}
                              className="rounded-md border border-mapu-border bg-mapu-canvas/70 px-2 py-1.5"
                            >
                              <div className="text-[10px] text-mapu-muted truncate">{m.label}</div>
                              <div className="font-mono text-[11px] font-bold text-mapu-navy tabular-nums mt-0.5">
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

                    {msg.response && msg.response.evidence.length > 0 && (
                      <div className="mt-2.5 pt-2 border-t border-mapu-border space-y-1.5">
                        <button
                          type="button"
                          onClick={() =>
                            setExpandedEvidence((prev) => ({ ...prev, [msg.id]: !prev[msg.id] }))
                          }
                          className="w-full flex items-center justify-between text-[10px] font-bold uppercase tracking-wider text-mapu-navy hover:text-mapu-secondary"
                        >
                          <span className="inline-flex items-center gap-1">
                            <FileText className="w-3 h-3" />
                            <span>
                              {evOpen ? t('gappa.hideEvidence') : t('gappa.expandEvidence')} (
                              {msg.response.evidence.length})
                            </span>
                          </span>
                          {evOpen ? (
                            <ChevronUp className="w-3.5 h-3.5" />
                          ) : (
                            <ChevronDown className="w-3.5 h-3.5" />
                          )}
                        </button>

                        {!evOpen ? (
                          <div className="flex flex-wrap gap-1">
                            {msg.response.evidence.slice(0, 4).map((ev) => (
                              <code
                                key={ev.evidence_id}
                                className="px-1.5 py-0.5 rounded bg-mapu-tint text-[10px] text-mapu-navy truncate max-w-[180px]"
                              >
                                {ev.title}
                              </code>
                            ))}
                          </div>
                        ) : (
                          <div className="space-y-1.5">
                            {msg.response.evidence.map((ev) => (
                              <div
                                key={ev.evidence_id}
                                className="rounded-md border border-mapu-border bg-mapu-canvas/60 p-2 text-[10px] space-y-0.5"
                              >
                                <div className="font-semibold text-mapu-navy">{ev.title}</div>
                                {ev.section && <div className="text-mapu-muted">{ev.section}</div>}
                                {ev.source_path && (
                                  <div className="font-mono text-mapu-gold-text break-all">
                                    {ev.source_path}
                                  </div>
                                )}
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    )}

                    {msg.response && msg.response.ui_actions.length > 0 && (
                      <div className="mt-2.5 pt-2 border-t border-mapu-border flex flex-wrap gap-1.5">
                        {msg.response.ui_actions.map((act, idx) => (
                          <button
                            key={idx}
                            type="button"
                            onClick={() => handleUiAction(act)}
                            className="px-2.5 py-1 rounded-md bg-mapu-navy text-white text-[11px] font-semibold hover:bg-mapu-secondary"
                          >
                            {act.action.replace(/_/g, ' ')}
                          </button>
                        ))}
                      </div>
                    )}

                    {msg.role === 'assistant' && (
                      <div className="mt-2.5 pt-2 border-t border-mapu-border/70 flex items-center justify-between text-[11px] text-mapu-muted">
                        <div className="flex items-center gap-2">
                          {!msg.error && (
                            <button
                              type="button"
                              onClick={() => handleCopy(msg.id, msg.content)}
                              className="inline-flex items-center gap-1 hover:text-mapu-navy"
                            >
                              {copiedId === msg.id ? (
                                <Check className="w-3 h-3 text-mapu-success" />
                              ) : (
                                <Copy className="w-3 h-3" />
                              )}
                              <span>{copiedId === msg.id ? t('common.copied') : t('common.copy')}</span>
                            </button>
                          )}
                          {lastPrompt && (
                            <button
                              type="button"
                              onClick={() => sendMessage(lastPrompt)}
                              className="inline-flex items-center gap-1 hover:text-mapu-navy font-medium"
                            >
                              <RotateCcw className="w-3 h-3" />
                              <span>{t('common.retry')}</span>
                            </button>
                          )}
                        </div>
                        {!msg.error && (
                          <div className="flex items-center gap-1.5">
                            {feedbackSent[msg.id] ? (
                              <span className="text-mapu-success text-[10px]">
                                {t('gappa.feedbackThanks')}
                              </span>
                            ) : (
                              <>
                                <button
                                  type="button"
                                  onClick={() => handleFeedback(msg.id, 'helpful')}
                                  title={t('gappa.helpful')}
                                  aria-label={t('gappa.helpful')}
                                  className="p-1 hover:text-mapu-navy"
                                >
                                  <ThumbsUp className="w-3 h-3" />
                                </button>
                                <button
                                  type="button"
                                  onClick={() => handleFeedback(msg.id, 'not_helpful')}
                                  title={t('gappa.notHelpful')}
                                  aria-label={t('gappa.notHelpful')}
                                  className="p-1 hover:text-mapu-red"
                                >
                                  <ThumbsDown className="w-3 h-3" />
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
            <div className="rounded-xl bg-white border border-mapu-border p-3 text-xs text-mapu-navy flex items-center gap-2.5 shadow-xs">
              <GappaCharacter size={28} state={displayState} decorative />
              <div>
                <div className="font-semibold">{stateMeta.label}</div>
                <div className="text-[11px] text-mapu-muted">{stateMeta.description}</div>
              </div>
            </div>
          )}
        </div>

        {/* Composer */}
        <form
          onSubmit={handleSubmit}
          className="p-3 bg-white border-t border-mapu-border flex items-center gap-2 survey-safe-bottom"
        >
          <input
            type="text"
            aria-label={t('gappa.placeholder')}
            value={input}
            onFocus={() => setInputFocused(true)}
            onBlur={() => setInputFocused(false)}
            onChange={(e) => setInput(e.target.value)}
            placeholder={t('gappa.placeholder')}
            disabled={sending}
            className="mapu-input flex-1 h-10 text-xs"
          />
          <button
            type="submit"
            disabled={sending || !input.trim()}
            aria-label={t('gappa.send')}
            className="h-10 px-3.5 rounded-md bg-mapu-navy text-white text-xs font-semibold hover:bg-mapu-secondary disabled:opacity-50 inline-flex items-center gap-1.5 shrink-0"
          >
            <Send className="w-3.5 h-3.5" />
            <span>{t('gappa.send')}</span>
          </button>
        </form>
      </aside>
    </>
  );
}
