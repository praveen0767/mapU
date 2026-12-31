'use client';

import React, { useCallback, useEffect, useState } from 'react';
import {
  Calendar,
  CheckCircle2,
  Layers,
  PauseCircle,
  PlayCircle,
  Plus,
  RefreshCw,
  Users,
  XCircle,
} from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import {
  formatUserDirectoryError,
  loadAllEligibleSurveyors,
  type PaginatedUserItem,
  type PaginatedUserListOut,
} from '../lib/surveyorDirectory';
import {
  Button,
  EmptyStatePanel,
  ErrorStatePanel,
  MetricStrip,
  PageHeader,
  SectionCard,
  StatusPill,
  TableSkeleton,
} from '../components/ui/EnterprisePrimitives';
import type {
  Booth,
  Constituency,
  SurveyPhaseDetail,
  SurveyPhaseStatus,
  SurveyPhaseSummary,
} from '../types';

const PHASE_TONE: Record<SurveyPhaseStatus, 'navy' | 'info' | 'gold' | 'emerald' | 'red'> = {
  draft: 'navy',
  active: 'emerald',
  paused: 'gold',
  completed: 'info',
  cancelled: 'red',
};

export function AssignmentPlannerPage() {
  const [phases, setPhases] = useState<SurveyPhaseSummary[]>([]);
  const [selectedPhase, setSelectedPhase] = useState<SurveyPhaseDetail | null>(null);
  const [constituencies, setConstituencies] = useState<Constituency[]>([]);
  const [booths, setBooths] = useState<Booth[]>([]);
  const [workers, setWorkers] = useState<PaginatedUserItem[]>([]);
  const [workersLoading, setWorkersLoading] = useState(true);
  const [workersError, setWorkersError] = useState<string | null>(null);

  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Create Phase form
  const [showCreate, setShowCreate] = useState(false);
  const [code, setCode] = useState('');
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [constituencyId, setConstituencyId] = useState('');
  const [plannedStart, setPlannedStart] = useState('');
  const [targetCompletion, setTargetCompletion] = useState('');
  const [selectedBoothIds, setSelectedBoothIds] = useState<string[]>([]);
  const [selectedWorkerIds, setSelectedWorkerIds] = useState<string[]>([]);
  const [addSurveyorIds, setAddSurveyorIds] = useState<string[]>([]);
  const [editStartDate, setEditStartDate] = useState('');
  const [editTargetDate, setEditTargetDate] = useState('');

  const loadWorkers = useCallback(async () => {
    setWorkersLoading(true);
    setWorkersError(null);
    try {
      const eligible = await loadAllEligibleSurveyors((offset, limit) =>
        apiRequest<PaginatedUserListOut>(
          `/users?status=active&limit=${limit}&offset=${offset}`
        )
      );
      setWorkers(eligible);
    } catch (err) {
      setWorkers([]);
      setWorkersError(formatUserDirectoryError(err));
    } finally {
      setWorkersLoading(false);
    }
  }, []);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [phaseRows, constRows, boothRows] = await Promise.all([
        apiRequest<SurveyPhaseSummary[]>('/phases'),
        apiRequest<Constituency[]>('/constituencies'),
        apiRequest<Booth[]>('/booths?limit=200').catch(() => []),
      ]);
      setPhases(phaseRows);
      setConstituencies(constRows);
      if (constRows.length > 0 && !constituencyId) {
        setConstituencyId(constRows[0].id);
      }
      setBooths(boothRows);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load survey phases.');
    } finally {
      setLoading(false);
    }
  }, [constituencyId]);

  useEffect(() => {
    void loadData();
    void loadWorkers();
  }, [loadData, loadWorkers]);

  const syncSelectedPhase = (detail: SurveyPhaseDetail) => {
    setSelectedPhase(detail);
    setEditStartDate(detail.planned_start_date ?? '');
    setEditTargetDate(detail.target_completion_date ?? '');
  };

  const openPhase = async (phaseId: string) => {
    setBusy(true);
    setError(null);
    try {
      const detail = await apiRequest<SurveyPhaseDetail>(`/phases/${phaseId}`);
      syncSelectedPhase(detail);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load phase detail.');
    } finally {
      setBusy(false);
    }
  };

  const handleCreatePhase = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!code.trim() || !name.trim() || !constituencyId) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const created = await apiRequest<SurveyPhaseDetail>('/phases', {
        method: 'POST',
        body: JSON.stringify({
          code: code.trim(),
          name: name.trim(),
          description: description.trim() || null,
          constituency_id: constituencyId,
          planned_start_date: plannedStart || null,
          target_completion_date: targetCompletion || null,
          booth_ids: selectedBoothIds,
          field_worker_ids: selectedWorkerIds,
        }),
      });
      setNotice(`Phase ${created.code} created with ${created.total_booths} booths.`);
      setShowCreate(false);
      setCode('');
      setName('');
      setDescription('');
      setSelectedBoothIds([]);
      setSelectedWorkerIds([]);
      setSelectedPhase(created);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to create phase.');
    } finally {
      setBusy(false);
    }
  };

  const handlePhaseAction = async (
    phaseId: string,
    action: 'activate' | 'pause' | 'resume' | 'complete' | 'cancel'
  ) => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await apiRequest<SurveyPhaseDetail>(`/phases/${phaseId}/${action}`, {
        method: 'POST',
        body: JSON.stringify({}),
      });
      syncSelectedPhase(updated);
      setNotice(`Phase ${updated.code} is now ${updated.status}.`);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : `Failed to ${action} phase.`);
    } finally {
      setBusy(false);
    }
  };

  const handleFinalizeBooth = async (phaseId: string, boothId: string) => {
    setBusy(true);
    setError(null);
    try {
      const updated = await apiRequest<SurveyPhaseDetail>(
        `/phases/${phaseId}/booths/${boothId}/complete`,
        {
          method: 'POST',
          body: JSON.stringify({ reason: 'Finalized by administrator after coverage review.' }),
        }
      );
      setSelectedPhase(updated);
      setNotice('Booth marked completed.');
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to finalize booth.');
    } finally {
      setBusy(false);
    }
  };

  const toggleBooth = (bid: string) => {
    setSelectedBoothIds((prev) =>
      prev.includes(bid) ? prev.filter((id) => id !== bid) : [...prev, bid]
    );
  };

  const toggleWorker = (wid: string) => {
    setSelectedWorkerIds((prev) =>
      prev.includes(wid) ? prev.filter((id) => id !== wid) : [...prev, wid]
    );
  };

  const toggleAddSurveyor = (wid: string) => {
    setAddSurveyorIds((prev) =>
      prev.includes(wid) ? prev.filter((id) => id !== wid) : [...prev, wid]
    );
  };

  const handleAddSurveyors = async (phaseId: string) => {
    if (addSurveyorIds.length === 0) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await apiRequest<SurveyPhaseDetail>(`/phases/${phaseId}/surveyors`, {
        method: 'POST',
        body: JSON.stringify({ field_worker_ids: addSurveyorIds }),
      });
      syncSelectedPhase(updated);
      setAddSurveyorIds([]);
      setNotice('Surveyors added to phase.');
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to add surveyors to phase.');
    } finally {
      setBusy(false);
    }
  };

  const handleUpdateSchedule = async (phaseId: string) => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await apiRequest<SurveyPhaseDetail>(`/phases/${phaseId}/schedule`, {
        method: 'PATCH',
        body: JSON.stringify({
          planned_start_date: editStartDate || null,
          target_completion_date: editTargetDate || null,
        }),
      });
      syncSelectedPhase(updated);
      setNotice(
        `Updated timeline for ${updated.code}${
          updated.target_completion_date ? ` (target: ${updated.target_completion_date})` : ''
        }.`
      );
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to update phase timeline.');
    } finally {
      setBusy(false);
    }
  };

  const constituencyBooths = booths.filter(
    (b) => !constituencyId || b.constituency_id === constituencyId
  );

  const activeCount = phases.filter((p) => p.status === 'active').length;
  const totalPhaseBooths = phases.reduce((acc, p) => acc + p.total_booths, 0);
  const completedPhaseVoters = phases.reduce((acc, p) => acc + p.completed_unique_voters, 0);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Survey Phase Management"
        subtitle="Create multi-booth fieldwork phases and assign surveyors once across all booths in the phase. Historical daily assignments remain preserved for audit only."
        actions={
          <div className="flex items-center gap-2">
            <Button variant="secondary" onClick={() => void loadData()} disabled={loading}>
              <RefreshCw className="w-4 h-4" />
              Refresh
            </Button>
            <Button variant="primary" onClick={() => setShowCreate((v) => !v)}>
              <Plus className="w-4 h-4" />
              Create Phase
            </Button>
          </div>
        }
      />

      <MetricStrip
        items={[
          { label: 'Total Phases', value: phases.length },
          { label: 'Active Phases', value: activeCount },
          { label: 'Phase Booth Links', value: totalPhaseBooths },
          { label: 'Submitted Unique Voters', value: completedPhaseVoters },
        ]}
      />

      {error && <ErrorStatePanel message={error} onRetry={() => void loadData()} />}
      {notice && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800 flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{notice}</span>
        </div>
      )}

      {showCreate && (
        <SectionCard title="Create Fieldwork Phase">
          <form onSubmit={(e) => void handleCreatePhase(e)} className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">
                  Phase Code
                </label>
                <input
                  required
                  value={code}
                  onChange={(e) => setCode(e.target.value)}
                  placeholder="PHASE-01"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">
                  Phase Name
                </label>
                <input
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Mandrem Field Survey"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">
                  Constituency
                </label>
                <select
                  value={constituencyId}
                  onChange={(e) => {
                    setConstituencyId(e.target.value);
                    setSelectedBoothIds([]);
                  }}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                >
                  {constituencies.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.code} — {c.name}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">
                  Planned Start Date (optional)
                </label>
                <input
                  type="date"
                  value={plannedStart}
                  onChange={(e) => setPlannedStart(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">
                  Target Completion Date (optional)
                </label>
                <input
                  type="date"
                  value={targetCompletion}
                  onChange={(e) => setTargetCompletion(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">
                  Description (optional)
                </label>
                <input
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Multi-booth family survey phase"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </div>

            <div className="space-y-2">
              <div className="text-xs font-semibold text-slate-700">
                Select Booth Coverage ({selectedBoothIds.length} selected)
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-2 max-h-56 overflow-y-auto rounded-lg border border-slate-200 p-3">
                {constituencyBooths.map((b) => (
                  <label
                    key={b.id}
                    className="flex items-center gap-2 text-xs text-slate-800 cursor-pointer"
                  >
                    <input
                      type="checkbox"
                      checked={selectedBoothIds.includes(b.id)}
                      onChange={() => toggleBooth(b.id)}
                      className="rounded border-slate-300"
                    />
                    <span className="truncate font-mono">{b.code}</span>
                  </label>
                ))}
              </div>
            </div>

            <div className="space-y-2">
              <div className="flex items-center justify-between gap-2">
                <div className="text-xs font-semibold text-slate-700">
                  Assign Surveyors ({selectedWorkerIds.length} selected)
                </div>
                <button
                  type="button"
                  disabled={workersLoading}
                  onClick={() => void loadWorkers()}
                  className="text-xs font-semibold text-blue-700 hover:underline disabled:opacity-50"
                >
                  {workersLoading ? 'Loading…' : 'Refresh Surveyors'}
                </button>
              </div>
              {workersLoading ? (
                <div className="text-xs text-slate-500 py-2">Loading eligible field surveyors…</div>
              ) : workersError ? (
                <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800 flex items-center justify-between gap-2">
                  <span>{workersError}</span>
                  <button
                    type="button"
                    onClick={() => void loadWorkers()}
                    className="font-bold underline shrink-0"
                  >
                    Retry
                  </button>
                </div>
              ) : workers.length === 0 ? (
                <div className="text-xs text-slate-500 py-2">
                  No active field surveyors found.
                </div>
              ) : (
                <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-2 max-h-40 overflow-y-auto rounded-lg border border-slate-200 p-3">
                  {workers.map((w) => (
                    <label
                      key={w.id}
                      className="flex items-center gap-2 text-xs text-slate-800 cursor-pointer"
                    >
                      <input
                        type="checkbox"
                        checked={selectedWorkerIds.includes(w.id)}
                        onChange={() => toggleWorker(w.id)}
                        className="rounded border-slate-300"
                      />
                      <span className="truncate">
                        {w.display_name}
                        {(w.username || w.email) && (
                          <span className="text-slate-500"> ({w.username || w.email})</span>
                        )}
                      </span>
                    </label>
                  ))}
                </div>
              )}
            </div>

            <div className="flex items-center gap-2">
              <Button type="submit" variant="primary" disabled={busy}>
                {busy ? 'Creating…' : 'Create Phase'}
              </Button>
              <Button type="button" variant="secondary" onClick={() => setShowCreate(false)}>
                Cancel
              </Button>
            </div>
          </form>
        </SectionCard>
      )}

      <SectionCard title="Fieldwork Phases">
        {loading ? (
          <TableSkeleton rows={4} />
        ) : phases.length === 0 ? (
          <EmptyStatePanel
            title="No survey phases yet"
            description="Create a fieldwork phase to group booths (e.g. AC01-037 to AC01-041) and assign surveyors."
          />
        ) : (
          <div className="divide-y divide-slate-200">
            {phases.map((p) => (
              <div
                key={p.id}
                className="py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-2 flex-wrap">
                    <Layers className="w-4 h-4 text-slate-500" />
                    <span className="font-mono text-xs font-bold text-slate-900">{p.code}</span>
                    <span className="text-sm font-semibold text-slate-900">{p.name}</span>
                    <StatusPill tone={PHASE_TONE[p.status]} label={p.status} />
                  </div>
                  <div className="text-xs text-slate-500 mt-1">
                    {p.total_booths} booths ({p.booth_codes.join(', ') || 'none'}) ·{' '}
                    {p.active_surveyor_count} surveyors · {p.completed_unique_voters}/
                    {p.total_electors} voters ({p.coverage_pct}%)
                  </div>
                </div>
                <Button variant="secondary" onClick={() => void openPhase(p.id)}>
                  Manage Phase
                </Button>
              </div>
            ))}
          </div>
        )}
      </SectionCard>

      {selectedPhase && (
        <SectionCard
          title={`${selectedPhase.code} — ${selectedPhase.name}`}
          action={
            <div className="flex items-center gap-2 flex-wrap">
              {selectedPhase.status === 'draft' && (
                <Button
                  variant="primary"
                  disabled={busy}
                  onClick={() => void handlePhaseAction(selectedPhase.id, 'activate')}
                >
                  <PlayCircle className="w-4 h-4" /> Activate
                </Button>
              )}
              {selectedPhase.status === 'active' && (
                <Button
                  variant="secondary"
                  disabled={busy}
                  onClick={() => void handlePhaseAction(selectedPhase.id, 'pause')}
                >
                  <PauseCircle className="w-4 h-4" /> Pause
                </Button>
              )}
              {selectedPhase.status === 'paused' && (
                <Button
                  variant="primary"
                  disabled={busy}
                  onClick={() => void handlePhaseAction(selectedPhase.id, 'resume')}
                >
                  <PlayCircle className="w-4 h-4" /> Resume
                </Button>
              )}
              {(selectedPhase.status === 'active' || selectedPhase.status === 'paused') && (
                <Button
                  variant="secondary"
                  disabled={busy}
                  onClick={() => void handlePhaseAction(selectedPhase.id, 'complete')}
                >
                  <CheckCircle2 className="w-4 h-4" /> Complete Phase
                </Button>
              )}
              {selectedPhase.status !== 'completed' && selectedPhase.status !== 'cancelled' && (
                <Button
                  variant="secondary"
                  disabled={busy}
                  onClick={() => void handlePhaseAction(selectedPhase.id, 'cancel')}
                >
                  <XCircle className="w-4 h-4" /> Cancel
                </Button>
              )}
            </div>
          }
        >
          <div className="space-y-4">
            <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3 space-y-2.5">
              <div className="text-xs font-semibold text-slate-700 flex items-center gap-2">
                <Calendar className="w-4 h-4" />
                <span>Phase Timeline</span>
              </div>
              {selectedPhase.status !== 'completed' && selectedPhase.status !== 'cancelled' ? (
                <div className="flex flex-wrap items-end gap-3">
                  <div>
                    <label
                      htmlFor="phase-edit-start-date"
                      className="block text-[11px] font-medium text-slate-600 mb-1"
                    >
                      Planned Start Date
                    </label>
                    <input
                      id="phase-edit-start-date"
                      type="date"
                      value={editStartDate}
                      onChange={(e) => setEditStartDate(e.target.value)}
                      className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                    />
                  </div>
                  <div>
                    <label
                      htmlFor="phase-edit-target-date"
                      className="block text-[11px] font-medium text-slate-600 mb-1"
                    >
                      Target Completion Date
                    </label>
                    <input
                      id="phase-edit-target-date"
                      type="date"
                      value={editTargetDate}
                      onChange={(e) => setEditTargetDate(e.target.value)}
                      className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                    />
                  </div>
                  <Button
                    variant="secondary"
                    disabled={busy}
                    onClick={() => void handleUpdateSchedule(selectedPhase.id)}
                  >
                    Extend / Update Dates
                  </Button>
                </div>
              ) : (
                <div className="text-xs text-slate-600">
                  {selectedPhase.planned_start_date || 'Unset'} →{' '}
                  {selectedPhase.target_completion_date || 'Unset'}
                </div>
              )}
            </div>

            <div className="space-y-2">
              <div className="text-xs font-semibold text-slate-700 flex items-center gap-2">
                <Users className="w-4 h-4" />
                <span>Phase Surveyors ({selectedPhase.surveyors.length})</span>
              </div>
              {selectedPhase.surveyors.length === 0 ? (
                <div className="text-xs text-slate-500">No surveyors assigned to this phase yet.</div>
              ) : (
                <div className="flex flex-wrap gap-2">
                  {selectedPhase.surveyors.map((s) => (
                    <span
                      key={s.field_worker_id}
                      className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs ${
                        s.status === 'active'
                          ? 'border-emerald-200 bg-emerald-50 text-emerald-900'
                          : 'border-slate-200 bg-slate-50 text-slate-500'
                      }`}
                    >
                      <span className="font-semibold">{s.display_name}</span>
                      <span
                        className={`rounded px-1.5 py-0.5 text-[10px] font-bold uppercase ${
                          s.status === 'active'
                            ? 'bg-emerald-200/70 text-emerald-900'
                            : 'bg-slate-200 text-slate-700'
                        }`}
                      >
                        {s.status}
                      </span>
                    </span>
                  ))}
                </div>
              )}
            </div>

            {selectedPhase.status !== 'completed' && selectedPhase.status !== 'cancelled' && (
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 space-y-2.5">
                <div className="flex items-center justify-between gap-2 flex-wrap">
                  <span className="text-xs font-semibold text-slate-800">
                    Add Surveyors ({addSurveyorIds.length} selected)
                  </span>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      disabled={workersLoading}
                      onClick={() => void loadWorkers()}
                      className="text-xs font-semibold text-blue-700 hover:underline disabled:opacity-50"
                    >
                      {workersLoading ? 'Loading…' : 'Refresh'}
                    </button>
                    <Button
                      type="button"
                      disabled={busy || workersLoading || addSurveyorIds.length === 0}
                      onClick={() => void handleAddSurveyors(selectedPhase.id)}
                    >
                      Add Surveyors
                    </Button>
                  </div>
                </div>
                {workersLoading ? (
                  <div className="text-xs text-slate-500">Loading eligible field surveyors…</div>
                ) : workersError ? (
                  <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800 flex items-center justify-between gap-2">
                    <span>{workersError}</span>
                    <button
                      type="button"
                      onClick={() => void loadWorkers()}
                      className="font-bold underline shrink-0"
                    >
                      Retry
                    </button>
                  </div>
                ) : (() => {
                  const activeIds = new Set(
                    selectedPhase.surveyors
                      .filter((s) => s.status === 'active')
                      .map((s) => s.field_worker_id)
                  );
                  const availableWorkers = workers.filter((w) => !activeIds.has(w.id));
                  if (availableWorkers.length === 0) {
                    return (
                      <div className="text-xs text-slate-500">
                        {workers.length === 0
                          ? 'No active field surveyors found.'
                          : 'All active field surveyors are already assigned to this phase.'}
                      </div>
                    );
                  }
                  return (
                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2 max-h-44 overflow-y-auto">
                      {availableWorkers.map((w) => (
                        <label
                          key={w.id}
                          className="flex items-center gap-2 rounded-md border border-slate-200 bg-white px-2.5 py-1.5 text-xs cursor-pointer"
                        >
                          <input
                            type="checkbox"
                            checked={addSurveyorIds.includes(w.id)}
                            onChange={() => toggleAddSurveyor(w.id)}
                          />
                          <span className="truncate">
                            <span className="font-semibold text-slate-800">{w.display_name}</span>
                            {(w.username || w.email) && (
                              <span className="text-slate-500">
                                {' '}
                                ({w.username || w.email})
                              </span>
                            )}
                          </span>
                        </label>
                      ))}
                    </div>
                  );
                })()}
              </div>
            )}

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 text-slate-500 uppercase">
                    <th className="py-2 pr-3">Booth</th>
                    <th className="py-2 pr-3">Status</th>
                    <th className="py-2 pr-3">Coverage</th>
                    <th className="py-2 pr-3">Families</th>
                    <th className="py-2 pr-3">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {selectedPhase.booths.map((b) => (
                    <tr key={b.booth_id}>
                      <td className="py-2.5 pr-3 font-mono font-semibold">{b.booth_code}</td>
                      <td className="py-2.5 pr-3 capitalize">{b.status.replace('_', ' ')}</td>
                      <td className="py-2.5 pr-3 font-mono">
                        {b.completed_unique_voters}/{b.total_electors} ({b.coverage_pct}%)
                      </td>
                      <td className="py-2.5 pr-3 font-mono">{b.family_submissions}</td>
                      <td className="py-2.5 pr-3">
                        {b.status !== 'completed' &&
                          selectedPhase.status !== 'completed' &&
                          selectedPhase.status !== 'cancelled' && (
                            <button
                              type="button"
                              disabled={busy}
                              onClick={() =>
                                void handleFinalizeBooth(selectedPhase.id, b.booth_id)
                              }
                              className="text-xs font-semibold text-blue-700 hover:underline disabled:opacity-50"
                            >
                              Finalize Booth
                            </button>
                          )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </SectionCard>
      )}
    </div>
  );
}
