'use client';

import { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import {
  AlertCircle,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  FileEdit,
  Layers,
  MapPin,
  Plus,
  RefreshCw,
} from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useLocale } from '../i18n';
import { SurveyorMobileShell } from '../components/surveyor/SurveyorMobileShell';
import type { SurveyPhaseDetail, SurveyorDashboard } from '../types';

export function FieldWorkerHomePage() {
  const { user } = useAuth();
  const { t } = useLocale();

  const [dashboard, setDashboard] = useState<SurveyorDashboard | null>(null);
  const [phases, setPhases] = useState<SurveyPhaseDetail[]>([]);
  const [expandedPhaseId, setExpandedPhaseId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadWorkspace = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [dashRes, phaseRes] = await Promise.all([
        apiRequest<SurveyorDashboard>('/me/dashboard').catch(() => null),
        apiRequest<SurveyPhaseDetail[]>('/me/phases'),
      ]);
      setDashboard(dashRes);
      setPhases(phaseRes);
      if (phaseRes.length === 1) {
        setExpandedPhaseId(phaseRes[0].id);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('mobileSurvey.networkError'));
    } finally {
      setLoading(false);
    }
  }, [t]);

  useEffect(() => {
    void loadWorkspace();
  }, [loadWorkspace]);

  const totalPhaseBooths = phases.reduce((acc, p) => acc + p.total_booths, 0);
  const totalCompletedVoters = phases.reduce((acc, p) => acc + p.completed_unique_voters, 0);
  const totalElectors = phases.reduce((acc, p) => acc + p.total_electors, 0);

  return (
    <SurveyorMobileShell
      title={t('mobileSurvey.myDayHeading')}
      subtitle="Phase-Based Field Survey"
      alertCount={(dashboard?.draft_interviews || 0) + (dashboard?.failed_submissions_count || 0)}
      showTabNav
    >
      <div className="space-y-4">
        {/* Greeting Card */}
        <section className="bg-white rounded-xl border border-mapu-border p-4 shadow-xs flex items-center justify-between gap-2">
          <div className="min-w-0">
            <h1 className="text-[19px] font-bold text-mapu-navy truncate">
              {user?.display_name ? `Hello, ${user.display_name}` : t('mobileSurvey.myDayHeading')}
            </h1>
            <p className="text-xs text-mapu-muted mt-0.5">
              {phases.length > 0
                ? `${phases.length} active phase${phases.length === 1 ? '' : 's'} · ${totalPhaseBooths} booths`
                : 'No active fieldwork phase assigned yet.'}
            </p>
          </div>
          <button
            type="button"
            onClick={() => void loadWorkspace()}
            disabled={loading}
            aria-label="Refresh"
            className="survey-touch-target w-10 h-10 rounded-xl border border-mapu-border bg-mapu-canvas text-mapu-navy inline-flex items-center justify-center shrink-0"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </section>

        {error && (
          <div
            role="alert"
            className="rounded-xl border border-mapu-red/35 bg-red-50 p-3.5 flex items-start gap-2 text-xs text-mapu-red"
          >
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <div className="flex-1 space-y-1">
              <div>{error}</div>
              <button
                type="button"
                onClick={() => void loadWorkspace()}
                className="font-bold underline"
              >
                {t('mobileSurvey.retry')}
              </button>
            </div>
          </div>
        )}

        {/* Primary Action */}
        <div className="grid grid-cols-2 gap-2.5">
          <Link
            href="/field/family"
            className="survey-touch-target col-span-2 w-full inline-flex items-center justify-center gap-2 rounded-xl bg-mapu-navy px-4 py-3.5 text-[15px] font-bold text-white shadow-sm active:bg-mapu-deep transition-colors"
          >
            <Plus className="w-4 h-4 shrink-0" />
            <span>Start / Continue Family Survey</span>
          </Link>

          <Link
            href="/field/drafts"
            className="survey-touch-target rounded-xl border border-mapu-border bg-white px-3 py-2.5 flex items-center justify-center gap-2 text-xs font-semibold text-mapu-navy shadow-xs"
          >
            <FileEdit className="w-4 h-4 text-mapu-warning shrink-0" />
            <span className="truncate">Drafts ({dashboard?.draft_interviews ?? 0})</span>
          </Link>

          <Link
            href="/field/submissions"
            className="survey-touch-target rounded-xl border border-mapu-border bg-white px-3 py-2.5 flex items-center justify-center gap-2 text-xs font-semibold text-mapu-navy shadow-xs"
          >
            <CheckCircle2 className="w-4 h-4 text-mapu-success shrink-0" />
            <span className="truncate">Submissions</span>
          </Link>
        </div>

        {/* Phase Summary Strip */}
        <div className="bg-white rounded-xl border border-mapu-border shadow-xs grid grid-cols-3 divide-x divide-mapu-border text-center overflow-hidden">
          <div className="py-3 px-1.5">
            <div className="text-[10px] font-semibold uppercase tracking-wide text-mapu-muted">
              Active Phases
            </div>
            <div className="font-mono text-lg font-bold text-mapu-navy tabular-nums mt-0.5">
              {phases.length}
            </div>
          </div>
          <div className="py-3 px-1.5">
            <div className="text-[10px] font-semibold uppercase tracking-wide text-mapu-muted">
              Booths
            </div>
            <div className="font-mono text-lg font-bold text-mapu-navy tabular-nums mt-0.5">
              {totalPhaseBooths}
            </div>
          </div>
          <div className="py-3 px-1.5">
            <div className="text-[10px] font-semibold uppercase tracking-wide text-mapu-muted">
              Voters Done
            </div>
            <div className="font-mono text-lg font-bold text-emerald-700 tabular-nums mt-0.5">
              {totalCompletedVoters}/{totalElectors}
            </div>
          </div>
        </div>

        {(dashboard?.failed_submissions_count || 0) > 0 && (
          <Link
            href="/field/submissions"
            className="survey-touch-target flex items-center justify-between gap-2 rounded-xl border border-mapu-red/35 bg-red-50 px-3.5 py-3 text-xs font-semibold text-mapu-red"
          >
            <span className="inline-flex items-center gap-2 min-w-0">
              <AlertTriangle className="w-4 h-4 shrink-0" />
              <span className="truncate">
                {dashboard?.failed_submissions_count} {t('mobileSurvey.alertFailedRetry')}
              </span>
            </span>
            <ArrowRight className="w-4 h-4 shrink-0" />
          </Link>
        )}

        {/* My Active Phases */}
        <section className="space-y-2.5">
          <h2 className="text-[11px] font-bold uppercase tracking-[0.08em] text-mapu-muted px-0.5">
            My Active Phases ({phases.length})
          </h2>

          {loading ? (
            <div className="h-28 rounded-xl bg-white border border-mapu-border animate-pulse" />
          ) : phases.length === 0 ? (
            <div className="rounded-xl border border-mapu-border bg-white p-5 text-center space-y-2">
              <p className="text-sm font-semibold text-mapu-navy">No active phase assigned</p>
              <p className="text-xs text-mapu-muted">
                Ask your administrator to add you to an active Survey Phase.
              </p>
            </div>
          ) : (
            phases.map((phase) => {
              const isOpen = expandedPhaseId === phase.id;
              return (
                <div
                  key={phase.id}
                  className="bg-white rounded-xl border border-mapu-border shadow-xs overflow-hidden"
                >
                  <div className="p-4 space-y-3">
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <div className="flex items-center gap-1.5 text-xs font-mono font-bold text-mapu-navy">
                          <Layers className="w-3.5 h-3.5 shrink-0" />
                          <span>{phase.code}</span>
                        </div>
                        <div className="text-[15px] font-bold text-mapu-navy mt-0.5">
                          {phase.name}
                        </div>
                        <div className="text-xs text-mapu-muted mt-1">
                          Booths: {phase.booth_codes.join(', ') || 'None'}
                        </div>
                      </div>
                      <span className="shrink-0 rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 text-[10px] font-bold uppercase text-emerald-700">
                        {phase.status}
                      </span>
                    </div>

                    <div className="grid grid-cols-3 gap-2 text-center bg-mapu-canvas rounded-lg p-2 text-[11px]">
                      <div>
                        <div className="text-mapu-muted">Booths</div>
                        <div className="font-mono font-bold text-mapu-navy">
                          {phase.completed_booths}/{phase.total_booths} done
                        </div>
                      </div>
                      <div>
                        <div className="text-mapu-muted">Voters</div>
                        <div className="font-mono font-bold text-mapu-navy">
                          {phase.completed_unique_voters}/{phase.total_electors}
                        </div>
                      </div>
                      <div>
                        <div className="text-mapu-muted">Coverage</div>
                        <div className="font-mono font-bold text-emerald-700">
                          {phase.coverage_pct}%
                        </div>
                      </div>
                    </div>

                    <div className="grid grid-cols-2 gap-2">
                      <button
                        type="button"
                        onClick={() => setExpandedPhaseId(isOpen ? null : phase.id)}
                        className="survey-touch-target rounded-xl border border-mapu-border bg-white px-3 py-2 text-xs font-bold text-mapu-navy"
                      >
                        {isOpen ? 'Hide Booths' : 'Open Phase Workspace'}
                      </button>
                      <Link
                        href="/field/family"
                        className="survey-touch-target rounded-xl bg-mapu-navy px-3 py-2 text-xs font-bold text-white inline-flex items-center justify-center gap-1"
                      >
                        <span>Start Family Survey</span>
                        <ArrowRight className="w-3.5 h-3.5" />
                      </Link>
                    </div>
                  </div>

                  {isOpen && (
                    <div className="border-t border-mapu-border bg-mapu-canvas p-3 space-y-2">
                      {phase.booths.map((b) => (
                        <div
                          key={b.booth_id}
                          className="bg-white rounded-lg border border-mapu-border p-3 space-y-1"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-mono text-xs font-bold text-mapu-navy inline-flex items-center gap-1">
                              <MapPin className="w-3.5 h-3.5" />
                              {b.booth_code}
                            </span>
                            <span className="text-[10px] font-semibold uppercase text-mapu-muted">
                              {b.status.replace('_', ' ')}
                            </span>
                          </div>
                          <div className="text-xs text-mapu-text truncate">{b.booth_short}</div>
                          <div className="text-[11px] font-mono text-mapu-muted flex items-center justify-between">
                            <span>
                              {b.completed_unique_voters}/{b.total_electors} voters ({b.coverage_pct}
                              %)
                            </span>
                            <span>{b.family_submissions} families</span>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              );
            })
          )}
        </section>
      </div>
    </SurveyorMobileShell>
  );
}
