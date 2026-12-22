'use client';

import React, { useCallback, useEffect, useState } from 'react';
import { Calendar, CheckCircle2, Edit3, Plus, RefreshCw, Users, XCircle } from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import {
  Button,
  ConfirmDialog,
  EmptyStatePanel,
  ErrorStatePanel,
  MetricStrip,
  PageHeader,
  SectionCard,
  SlideOverDrawer,
  StatusPill,
  TableSkeleton,
} from '../components/ui/EnterprisePrimitives';
import type { Booth, DailyAssignment, DailyPlannerView } from '../types';

function tomorrowIstDateString(): string {
  const now = new Date();
  const istMs = now.getTime() + 5.5 * 60 * 60 * 1000 + 24 * 60 * 60 * 1000;
  return new Date(istMs).toISOString().slice(0, 10);
}

const STATUS_TONE: Record<
  DailyAssignment['status'],
  'navy' | 'info' | 'gold' | 'emerald' | 'red'
> = {
  assigned: 'navy',
  accepted: 'info',
  in_progress: 'gold',
  completed: 'emerald',
  cancelled: 'red',
};

export function AssignmentPlannerPage() {
  const [selectedDate, setSelectedDate] = useState<string>(tomorrowIstDateString);
  const [planner, setPlanner] = useState<DailyPlannerView | null>(null);
  const [allBooths, setAllBooths] = useState<Booth[]>([]);
  const [allWorkers, setAllWorkers] = useState<
    Array<{ id: string; display_name: string; email: string }>
  >([]);

  const [boothId, setBoothId] = useState('');
  const [workerId, setWorkerId] = useState('');
  const [instruction, setInstruction] = useState('');

  const [editing, setEditing] = useState<DailyAssignment | null>(null);
  const [editWorkerId, setEditWorkerId] = useState('');
  const [editDate, setEditDate] = useState('');
  const [editInstruction, setEditInstruction] = useState('');

  const [cancelling, setCancelling] = useState<DailyAssignment | null>(null);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadPlanner = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [pl, bList, wList] = await Promise.all([
        apiRequest<DailyPlannerView>(`/assignments/daily?assignment_date=${selectedDate}`),
        apiRequest<Booth[]>('/booths'),
        apiRequest<Array<{ id: string; display_name: string; email: string }>>(
          '/assignments/field-workers'
        ),
      ]);
      setPlanner(pl);
      setAllBooths(bList.filter((b) => b.status === 'active'));
      setAllWorkers(wList);
      if (!boothId && bList.length > 0) setBoothId(bList[0].id);
      if (!workerId && wList.length > 0) setWorkerId(wList[0].id);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to load Assignment Planner.');
    } finally {
      setLoading(false);
    }
  }, [selectedDate, boothId, workerId]);

  useEffect(() => {
    loadPlanner();
  }, [loadPlanner]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!boothId || !workerId || busy) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await apiRequest<DailyAssignment>('/assignments/daily', {
        method: 'POST',
        headers: { 'Idempotency-Key': crypto.randomUUID() },
        body: JSON.stringify({
          assignment_date: selectedDate,
          booth_id: boothId,
          field_worker_id: workerId,
          instruction: instruction.trim() || null,
        }),
      });
      setInstruction('');
      setNotice(`Booth assigned for ${selectedDate}.`);
      await loadPlanner();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to create daily assignment.');
    } finally {
      setBusy(false);
    }
  };

  const handleSaveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing || busy) return;
    setBusy(true);
    setError(null);
    try {
      await apiRequest<DailyAssignment>(`/assignments/daily/${editing.id}`, {
        method: 'PATCH',
        body: JSON.stringify({
          assignment_date: editDate,
          field_worker_id: editWorkerId,
          instruction: editInstruction.trim(),
        }),
      });
      setEditing(null);
      setNotice('Daily assignment updated and recorded in the audit log.');
      await loadPlanner();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to update assignment.');
    } finally {
      setBusy(false);
    }
  };

  const handleConfirmCancel = async () => {
    if (!cancelling || busy) return;
    setBusy(true);
    setError(null);
    try {
      await apiRequest<DailyAssignment>(`/assignments/daily/${cancelling.id}/cancel`, {
        method: 'POST',
      });
      setCancelling(null);
      setNotice('Assignment cancelled and recorded in the audit log.');
      await loadPlanner();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to cancel assignment.');
    } finally {
      setBusy(false);
    }
  };

  const activeCount = planner?.assignments.filter((a) => a.status !== 'cancelled').length ?? 0;

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Company Admin · Survey Operations"
        title="Next-Day Booth Assignment Planner"
        subtitle="Allocate polling stations to active field surveyors for tomorrow (Asia/Kolkata) or any upcoming fieldwork date. Operational instructions must never include personal data."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex items-center gap-1.5 bg-white border border-mapu-border rounded-md px-2.5 h-9">
              <Calendar className="w-3.5 h-3.5 text-mapu-navy" />
              <input
                type="date"
                aria-label="Fieldwork Date"
                value={selectedDate}
                onChange={(e) => setSelectedDate(e.target.value)}
                className="text-xs font-mono font-semibold text-mapu-navy focus:outline-none"
              />
            </div>
            <Button
              variant="secondary"
              onClick={() => setSelectedDate(tomorrowIstDateString())}
            >
              Tomorrow (IST)
            </Button>
            <Button
              variant="primary"
              loading={loading}
              onClick={loadPlanner}
              leftIcon={<RefreshCw className="w-3.5 h-3.5" />}
            >
              Refresh
            </Button>
          </div>
        }
      />

      {error && <ErrorStatePanel message={error} onRetry={loadPlanner} />}
      {notice && (
        <div className="rounded-lg border border-mapu-success/30 bg-mapu-success-container px-4 py-2.5 text-xs font-semibold text-mapu-success flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{notice}</span>
        </div>
      )}

      {planner && (
        <MetricStrip
          items={[
            {
              label: 'Selected Date (IST)',
              value: planner.assignment_date,
              subtext:
                planner.assignment_date === planner.default_tomorrow_ist
                  ? 'Tomorrow (Default)'
                  : 'Custom date',
              tone: 'navy',
            },
            {
              label: 'Active Assignments',
              value: String(activeCount),
              subtext: `${planner.assignments.length} total incl. cancelled`,
              tone: 'emerald',
            },
            {
              label: 'Unassigned Booths',
              value: String(planner.unassigned_booths.length),
              subtext: `of ${planner.all_booths_count} active booths`,
              tone: planner.unassigned_booths.length > 0 ? 'gold' : 'emerald',
            },
            {
              label: 'Unassigned Surveyors',
              value: String(planner.unassigned_surveyors.length),
              subtext: `of ${planner.all_surveyors_count} active surveyors`,
              tone: 'navy',
            },
          ]}
        />
      )}

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-5 items-start">
        {/* Allocate Booth Form */}
        <SectionCard
          title="Allocate Booth to Surveyor"
          subtitle="Duplicate active allocations for the same booth, surveyor, and date are blocked."
        >
          <form onSubmit={handleCreate} className="space-y-3.5 text-xs">
            <div>
              <label htmlFor="pl-booth" className="block font-semibold text-mapu-navy mb-1">
                Booth
              </label>
              <select
                id="pl-booth"
                value={boothId}
                onChange={(e) => setBoothId(e.target.value)}
                required
                className="mapu-select w-full"
              >
                {allBooths.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.code} — {b.display_name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="pl-worker" className="block font-semibold text-mapu-navy mb-1">
                Assigned Surveyor
              </label>
              <select
                id="pl-worker"
                value={workerId}
                onChange={(e) => setWorkerId(e.target.value)}
                required
                className="mapu-select w-full"
              >
                {allWorkers.map((w) => (
                  <option key={w.id} value={w.id}>
                    {w.display_name} ({w.email})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="pl-inst" className="block font-semibold text-mapu-navy mb-1">
                Operational Instruction (No PII)
              </label>
              <textarea
                id="pl-inst"
                rows={3}
                maxLength={500}
                value={instruction}
                onChange={(e) => setInstruction(e.target.value)}
                placeholder="e.g. Inspect water supply & drainage infrastructure around booth perimeter."
                className="w-full rounded-md border border-mapu-border p-2.5 text-xs focus:border-mapu-navy focus:outline-none"
              />
            </div>

            <Button
              type="submit"
              variant="primary"
              loading={busy}
              disabled={!boothId || !workerId}
              leftIcon={<Plus className="w-3.5 h-3.5" />}
              className="w-full"
            >
              Save Next-Day Assignment
            </Button>
          </form>
        </SectionCard>

        {/* Daily Assignments Table */}
        <div className="xl:col-span-2 space-y-5">
          <SectionCard
            title={`Scheduled Assignments (${selectedDate})`}
            subtitle="Edit or cancel scheduled work. Historical and completed records remain preserved."
            noPadding
          >
            {loading && !planner ? (
              <TableSkeleton rows={5} cols={5} />
            ) : !planner || planner.assignments.length === 0 ? (
              <div className="p-6">
                <EmptyStatePanel
                  title="No assignments scheduled for this date"
                  description="Use the allocation form to assign polling stations to active field surveyors."
                />
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr>
                      <th className="mapu-table-th">Booth</th>
                      <th className="mapu-table-th">Surveyor</th>
                      <th className="mapu-table-th">Instruction</th>
                      <th className="mapu-table-th">Status</th>
                      <th className="mapu-table-th text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-mapu-border">
                    {planner.assignments.map((a) => (
                      <tr key={a.id} className="hover:bg-mapu-canvas/50">
                        <td className="mapu-table-td">
                          <div className="font-mono text-xs font-bold text-mapu-navy">
                            {a.booth_code}
                          </div>
                          <div className="text-[11px] text-mapu-muted truncate max-w-[200px]">
                            {a.booth_short}
                          </div>
                        </td>
                        <td className="mapu-table-td">
                          <div className="text-xs font-semibold text-mapu-navy">
                            {a.field_worker_name}
                          </div>
                          <div className="text-[11px] text-mapu-muted">{a.field_worker_email}</div>
                        </td>
                        <td className="mapu-table-td text-xs text-mapu-muted max-w-[220px]">
                          <span className="line-clamp-2">{a.instruction || '—'}</span>
                        </td>
                        <td className="mapu-table-td">
                          <StatusPill
                            label={a.status.replace(/_/g, ' ')}
                            tone={STATUS_TONE[a.status]}
                          />
                        </td>
                        <td className="mapu-table-td text-right whitespace-nowrap">
                          {a.status !== 'completed' && a.status !== 'cancelled' && (
                            <div className="inline-flex items-center gap-1.5">
                              <button
                                type="button"
                                onClick={() => {
                                  setEditing(a);
                                  setEditDate(a.assignment_date);
                                  setEditWorkerId(a.field_worker_id);
                                  setEditInstruction(a.instruction || '');
                                }}
                                className="px-2 py-1 rounded border border-mapu-border bg-white text-[11px] font-semibold text-mapu-navy hover:bg-mapu-tint inline-flex items-center gap-1"
                              >
                                <Edit3 className="w-3 h-3" />
                                <span>Edit</span>
                              </button>
                              <button
                                type="button"
                                onClick={() => setCancelling(a)}
                                className="px-2 py-1 rounded border border-mapu-red/30 bg-white text-[11px] font-semibold text-mapu-red hover:bg-red-50 inline-flex items-center gap-1"
                              >
                                <XCircle className="w-3 h-3" />
                                <span>Cancel</span>
                              </button>
                            </div>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </SectionCard>

          {planner && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <SectionCard
                title={`Unassigned Booths (${planner.unassigned_booths.length})`}
                subtitle={`Not yet scheduled for ${selectedDate}`}
              >
                <div className="max-h-52 overflow-y-auto space-y-1.5 text-xs">
                  {planner.unassigned_booths.map((b) => (
                    <div
                      key={b.id}
                      className="flex items-center justify-between gap-2 rounded border border-mapu-border px-2.5 py-1.5"
                    >
                      <span className="font-mono font-bold text-mapu-navy">{b.code}</span>
                      <span className="text-mapu-muted truncate flex-1">{b.booth_short}</span>
                    </div>
                  ))}
                </div>
              </SectionCard>

              <SectionCard
                title={`Unassigned Surveyors (${planner.unassigned_surveyors.length})`}
                subtitle="Active FIELD_WORKER accounts available"
              >
                <div className="max-h-52 overflow-y-auto space-y-1.5 text-xs">
                  {planner.unassigned_surveyors.length === 0 ? (
                    <p className="text-mapu-muted">All active surveyors are scheduled.</p>
                  ) : (
                    planner.unassigned_surveyors.map((w) => (
                      <div
                        key={w.id}
                        className="flex items-center gap-2 rounded border border-mapu-border px-2.5 py-1.5"
                      >
                        <Users className="w-3.5 h-3.5 text-mapu-navy shrink-0" />
                        <span className="font-semibold text-mapu-navy truncate">
                          {w.display_name}
                        </span>
                      </div>
                    ))
                  )}
                </div>
              </SectionCard>
            </div>
          )}
        </div>
      </div>

      {/* Edit Drawer */}
      <SlideOverDrawer
        open={Boolean(editing)}
        onClose={() => setEditing(null)}
        title={`Edit Assignment · ${editing?.booth_code || ''}`}
      >
        {editing && (
          <form onSubmit={handleSaveEdit} className="space-y-4 text-xs">
            <div>
              <label className="block font-semibold text-mapu-navy mb-1">Date</label>
              <input
                type="date"
                value={editDate}
                onChange={(e) => setEditDate(e.target.value)}
                required
                className="mapu-input"
              />
            </div>
            <div>
              <label className="block font-semibold text-mapu-navy mb-1">Surveyor</label>
              <select
                value={editWorkerId}
                onChange={(e) => setEditWorkerId(e.target.value)}
                className="mapu-select w-full"
              >
                {allWorkers.map((w) => (
                  <option key={w.id} value={w.id}>
                    {w.display_name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block font-semibold text-mapu-navy mb-1">
                Operational Instruction
              </label>
              <textarea
                rows={3}
                maxLength={500}
                value={editInstruction}
                onChange={(e) => setEditInstruction(e.target.value)}
                className="w-full rounded-md border border-mapu-border p-2.5 text-xs"
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="secondary" onClick={() => setEditing(null)}>
                Cancel
              </Button>
              <Button type="submit" variant="primary" loading={busy}>
                Save Changes
              </Button>
            </div>
          </form>
        )}
      </SlideOverDrawer>

      <ConfirmDialog
        open={Boolean(cancelling)}
        title="Cancel Daily Assignment?"
        description={`Cancel ${cancelling?.booth_code || ''} assigned to ${cancelling?.field_worker_name || ''} for ${cancelling?.assignment_date || ''}? The cancelled record will remain in the audit trail.`}
        confirmLabel="Confirm Cancel"
        destructive
        busy={busy}
        onConfirm={handleConfirmCancel}
        onCancel={() => setCancelling(null)}
      />
    </div>
  );
}
