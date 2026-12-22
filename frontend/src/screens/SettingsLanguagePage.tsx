'use client';

import { useEffect, useState } from 'react';
import { CheckCircle2, Globe, RefreshCw, ShieldAlert } from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { LOCALE_OPTIONS, useLocale, type SupportedLocale } from '../i18n';
import type { GappaStatus, ReadinessResponse } from '../types';
import { PageHeader } from '../components/ui/EnterprisePrimitives';

const PREF_COMPACT_KEY = 'mapu_pref_compact_tables';
const PREF_CONTRAST_KEY = 'mapu_pref_high_contrast';

export function SettingsLanguagePage() {
  const { locale, setLocale, t } = useLocale();
  const { user } = useAuth();

  const [compactTables, setCompactTables] = useState(false);
  const [highContrast, setHighContrast] = useState(false);

  useEffect(() => {
    try {
      setCompactTables(localStorage.getItem(PREF_COMPACT_KEY) === 'true');
      setHighContrast(localStorage.getItem(PREF_CONTRAST_KEY) === 'true');
    } catch {
      // ignore storage errors
    }
  }, []);

  const [readiness, setReadiness] = useState<ReadinessResponse | null>(null);
  const [gappaStatus, setGappaStatus] = useState<GappaStatus | null>(null);
  const [loadingDiag, setLoadingDiag] = useState(true);
  const [diagError, setDiagError] = useState<string | null>(null);

  const loadDiagnostics = async () => {
    setLoadingDiag(true);
    setDiagError(null);
    try {
      const [readyRes, gRes] = await Promise.all([
        fetch('/api/ready', { credentials: 'include' }).then((r) =>
          r.ok ? (r.json() as Promise<ReadinessResponse>) : null
        ),
        apiRequest<GappaStatus>('/gappa/status').catch(() => null),
      ]);
      setReadiness(readyRes);
      setGappaStatus(gRes);
    } catch {
      setDiagError('Unable to fetch live readiness status.');
    } finally {
      setLoadingDiag(false);
    }
  };

  useEffect(() => {
    loadDiagnostics();
  }, []);

  const toggleCompact = (next: boolean) => {
    setCompactTables(next);
    try {
      localStorage.setItem(PREF_COMPACT_KEY, String(next));
    } catch {
      // ignore storage errors
    }
  };

  const toggleContrast = (next: boolean) => {
    setHighContrast(next);
    try {
      localStorage.setItem(PREF_CONTRAST_KEY, String(next));
    } catch {
      // ignore storage errors
    }
  };

  return (
    <div className="space-y-6 max-w-4xl">
      <PageHeader
        eyebrow="Personalization & Runtime Diagnostics"
        title={t('settings.heading')}
        subtitle={t('settings.subheading')}
      />

      {/* Global Language Selection */}
      <section className="bg-white rounded-lg border border-mapu-border p-6 space-y-4">
        <div className="flex items-center gap-2 text-mapu-navy">
          <Globe className="w-4 h-4" />
          <h2 className="text-sm font-semibold">{t('settings.languageSection')}</h2>
        </div>
        <p className="text-xs text-mapu-muted leading-relaxed">{t('settings.languageHelp')}</p>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          {LOCALE_OPTIONS.map((opt) => {
            const active = locale === opt.code;
            return (
              <button
                key={opt.code}
                type="button"
                onClick={() => setLocale(opt.code as SupportedLocale)}
                className={`text-left p-4 rounded-lg border transition-colors ${
                  active
                    ? 'border-mapu-navy bg-mapu-tint ring-1 ring-mapu-navy'
                    : 'border-mapu-border bg-white hover:border-mapu-navy/60'
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="text-sm font-semibold text-mapu-navy">{opt.label}</span>
                  {active && <CheckCircle2 className="w-4 h-4 text-mapu-navy" />}
                </div>
                <div className="mt-1 font-mono text-[11px] uppercase text-mapu-muted">
                  {opt.code}
                </div>
              </button>
            );
          })}
        </div>
        <p className="text-[11px] text-mapu-muted italic">{t('settings.prefsLocalNote')}</p>
      </section>

      {/* Display & Accessibility */}
      <section className="bg-white rounded-lg border border-mapu-border p-6 space-y-3">
        <h2 className="text-sm font-semibold text-mapu-navy">
          {t('settings.accessibilitySection')}
        </h2>
        <label className="flex items-center gap-3 text-xs text-mapu-text cursor-pointer">
          <input
            type="checkbox"
            checked={compactTables}
            onChange={(e) => toggleCompact(e.target.checked)}
            className="rounded border-mapu-border text-mapu-navy"
          />
          <span>{t('settings.compactTables')}</span>
        </label>
        <label className="flex items-center gap-3 text-xs text-mapu-text cursor-pointer">
          <input
            type="checkbox"
            checked={highContrast}
            onChange={(e) => toggleContrast(e.target.checked)}
            className="rounded border-mapu-border text-mapu-navy"
          />
          <span>{t('settings.highContrastFocus')}</span>
        </label>
      </section>

      {/* Live Backend Diagnostics */}
      <section className="bg-white rounded-lg border border-mapu-border p-6 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-mapu-navy">
            {t('settings.diagnosticsSection')}
          </h2>
          <button
            type="button"
            onClick={loadDiagnostics}
            disabled={loadingDiag}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md border border-mapu-border text-xs font-semibold text-mapu-navy hover:bg-mapu-canvas"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            <span>{t('common.refresh')}</span>
          </button>
        </div>

        {diagError && (
          <div className="rounded-md bg-red-50 border border-mapu-red/30 p-3 text-xs text-mapu-red flex items-center gap-2">
            <ShieldAlert className="w-4 h-4 shrink-0" />
            <span>{diagError}</span>
          </div>
        )}

        {loadingDiag ? (
          <div className="text-xs text-mapu-muted">{t('common.loading')}</div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
            <div className="rounded-md border border-mapu-border p-3 bg-mapu-canvas">
              <div className="text-[11px] uppercase font-semibold text-mapu-muted">PostgreSQL</div>
              <div className="mt-1 font-mono font-bold text-mapu-navy">
                {readiness?.database || t('common.unavailable')}
              </div>
            </div>
            <div className="rounded-md border border-mapu-border p-3 bg-mapu-canvas">
              <div className="text-[11px] uppercase font-semibold text-mapu-muted">
                {t('gappa.statusLlmLabel')}
              </div>
              <div className="mt-1 font-mono font-bold text-mapu-navy">
                {gappaStatus?.llm_provider_configured
                  ? gappaStatus.provider
                  : t('gappa.statusNotConfigured')}
              </div>
            </div>
            <div className="rounded-md border border-mapu-border p-3 bg-mapu-canvas">
              <div className="text-[11px] uppercase font-semibold text-mapu-muted">
                {t('gappa.statusQdrantLabel')}
              </div>
              <div className="mt-1 font-mono font-bold text-mapu-navy">
                {gappaStatus?.qdrant_reachable
                  ? t('gappa.statusHealthy')
                  : gappaStatus?.qdrant_configured
                    ? t('gappa.statusUnreachable')
                    : t('gappa.statusNotConfigured')}
              </div>
            </div>
            <div className="rounded-md border border-mapu-border p-3 bg-mapu-canvas">
              <div className="text-[11px] uppercase font-semibold text-mapu-muted">
                {t('gappa.statusRagLabel')}
              </div>
              <div className="mt-1 font-mono font-bold text-mapu-navy">
                {gappaStatus?.rag_operational
                  ? `${t('gappa.statusOperational')} (${gappaStatus.qdrant_points_count})`
                  : gappaStatus?.rag_status || t('common.unavailable')}
              </div>
            </div>
          </div>
        )}

        {user && (
          <div className="pt-2 border-t border-mapu-border text-[11px] text-mapu-muted">
            Authenticated as <span className="font-mono text-mapu-navy">{user.email}</span> · Roles:{' '}
            <span className="font-mono text-mapu-navy">{user.roles.join(', ')}</span>
          </div>
        )}
      </section>
    </div>
  );
}
