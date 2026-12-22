'use client';

import React, { useCallback, useEffect, useState } from 'react';
import { apiRequest, ApiError } from '../api/client';
import { useLocale } from '../i18n';
import { KpiTile, PageHeader, TableSkeleton } from '../components/ui/EnterprisePrimitives';
import type {
  Assignment,
  Booth,
  FieldWorkerOption,
  HouseholdReference,
  SubmissionSummary,
} from '../types';

export function CoordinatorWorkspacePage() {
  const { t } = useLocale();
  const [booths, setBooths] = useState<Booth[]>([]);
  const [selectedBoothId, setSelectedBoothId] = useState('');
  const [references, setReferences] = useState<HouseholdReference[]>([]);
  const [assignments, setAssignments] = useState<Assignment[]>([]);
  const [workers, setWorkers] = useState<FieldWorkerOption[]>([]);
  const [submissions, setSubmissions] = useState<SubmissionSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const [genCount, setGenCount] = useState(3);
  const [assignRefId, setAssignRefId] = useState('');
  const [assignWorkerId, setAssignWorkerId] = useState('');

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const bRes = await apiRequest<Booth[]>('/booths');
      setBooths(bRes);
      const activeBooth = selectedBoothId || (bRes[0]?.id ?? '');
      if (!selectedBoothId && activeBooth) {
        setSelectedBoothId(activeBooth);
      }

      const [rRes, aRes, wRes, sRes] = await Promise.all([
        apiRequest<HouseholdReference[]>(
          activeBooth ? `/references?booth_id=${activeBooth}&limit=100` : '/references?limit=100'
        ),
        apiRequest<Assignment[]>(
          activeBooth ? `/assignments?booth_id=${activeBooth}&limit=100` : '/assignments?limit=100'
        ),
        apiRequest<FieldWorkerOption[]>(
          activeBooth ? `/assignments/field-workers?booth_id=${activeBooth}` : '/assignments/field-workers'
        ),
        apiRequest<SubmissionSummary[]>('/submissions?limit=50'),
      ]);
      setReferences(rRes);
      setAssignments(aRes);
      setWorkers(wRes);
      setSubmissions(sRes);
      const available = rRes.find((r) => r.status === 'available');
      setAssignRefId(available ? available.id : '');
      setAssignWorkerId(wRes[0]?.id ?? '');
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load coordinator workspace.');
    } finally {
      setLoading(false);
    }
  }, [selectedBoothId]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleGenerateRefs = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedBoothId) return;
    setError(null);
    setMessage(null);
    try {
      const created = await apiRequest<HouseholdReference[]>('/references', {
        method: 'POST',
        body: JSON.stringify({
          booth_id: selectedBoothId,
          count: genCount,
          is_synthetic: true,
        }),
      });
      setMessage(`Generated ${created.length} random operational household reference(s).`);
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to generate references.');
    }
  };

  const handleAssign = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!assignRefId || !assignWorkerId) return;
    setError(null);
    setMessage(null);
    try {
      await apiRequest('/assignments', {
        method: 'POST',
        body: JSON.stringify({
          household_reference_id: assignRefId,
          field_worker_id: assignWorkerId,
        }),
      });
      setMessage('Assignment created and scoped.');
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to assign reference.');
    }
  };

  const handleReassign = async (assignmentId: string, newWorkerId: string) => {
    if (!newWorkerId) return;
    setError(null);
    setMessage(null);
    try {
      await apiRequest(`/assignments/${assignmentId}/reassign`, {
        method: 'POST',
        body: JSON.stringify({ new_field_worker_id: newWorkerId }),
      });
      setMessage('Assignment reassigned.');
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Reassignment failed.');
    }
  };

  const availableRefs = references.filter((r) => r.status === 'available');

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Field Operations & Reference Distribution"
        title={t('coordinator.heading')}
        subtitle="Manage authorised booth references, assign field workers, and monitor submission progress."
        actions={
          <select
            value={selectedBoothId}
            onChange={(e) => setSelectedBoothId(e.target.value)}
            className="h-9 rounded-md border border-mapu-border bg-white px-3 text-xs font-semibold text-mapu-navy"
            aria-label="Filter by authorised booth"
          >
            {booths.map((b) => (
              <option key={b.id} value={b.id}>
                {b.code} — {b.display_name}
              </option>
            ))}
          </select>
        }
      />

      {error && (
        <div role="alert" className="rounded-lg border border-mapu-red/30 bg-red-50 p-3 text-sm text-mapu-red">
          {error}
        </div>
      )}
      {message && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">
          {message}
        </div>
      )}

      {/* Operational summary cards */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <KpiTile label="Unassigned References" value={availableRefs.length} accent="gold" />
        <KpiTile
          label="Active Assignments"
          value={
            assignments.filter((a) => ['assigned', 'pending', 'in_progress'].includes(a.status))
              .length
          }
          accent="navy"
        />
        <KpiTile
          label="Completed Workflows"
          value={assignments.filter((a) => a.status === 'completed').length}
          accent="emerald"
        />
        <KpiTile
          label="Declined Consent"
          value={assignments.filter((a) => a.status === 'declined').length}
          accent="slate"
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl border border-mapu-border p-5 space-y-3">
          <h2 className="text-base font-semibold text-mapu-navy">
            Generate Random Household References
          </h2>
          <p className="text-xs text-mapu-muted">
            Creates non-semantic operational handles only. No personal names, phone numbers, or
            addresses are stored.
          </p>
          <form onSubmit={handleGenerateRefs} className="flex gap-3 items-end">
            <div>
              <label className="block text-xs font-medium text-mapu-text">Quantity</label>
              <input
                type="number"
                min={1}
                max={50}
                value={genCount}
                onChange={(e) => setGenCount(Number(e.target.value))}
                className="mt-1 w-24 rounded-lg border border-mapu-border px-3 py-2 text-sm"
              />
            </div>
            <button
              type="submit"
              disabled={!selectedBoothId}
              className="px-4 py-2 rounded-lg bg-mapu-navy text-white text-sm font-semibold hover:bg-mapu-secondary disabled:opacity-50"
            >
              Generate References
            </button>
          </form>
        </div>

        <div className="bg-white rounded-xl border border-mapu-border p-5 space-y-3">
          <h2 className="text-base font-semibold text-mapu-navy">Assign Work to Field Worker</h2>
          <form onSubmit={handleAssign} className="space-y-3">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-mapu-text">
                  Available Reference
                </label>
                <select
                  value={assignRefId}
                  onChange={(e) => setAssignRefId(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-mapu-border px-3 py-2 text-sm"
                >
                  {availableRefs.length === 0 ? (
                    <option value="">No unassigned references</option>
                  ) : (
                    availableRefs.map((r) => (
                      <option key={r.id} value={r.id}>
                        {r.reference_code}
                      </option>
                    ))
                  )}
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-mapu-text">Field Worker</label>
                <select
                  value={assignWorkerId}
                  onChange={(e) => setAssignWorkerId(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-mapu-border px-3 py-2 text-sm"
                >
                  {workers.length === 0 ? (
                    <option value="">No scoped field workers</option>
                  ) : (
                    workers.map((w) => (
                      <option key={w.id} value={w.id}>
                        {w.display_name}
                      </option>
                    ))
                  )}
                </select>
              </div>
            </div>
            <button
              type="submit"
              disabled={!assignRefId || !assignWorkerId}
              className="px-4 py-2 rounded-lg bg-mapu-navy text-white text-sm font-semibold hover:bg-mapu-secondary disabled:opacity-50"
            >
              Assign Reference
            </button>
          </form>
        </div>
      </div>

      {loading ? (
        <TableSkeleton rows={5} cols={6} />
      ) : (
        <div className="bg-white rounded-xl border border-mapu-border overflow-hidden">
          <div className="px-5 py-3 border-b border-mapu-border">
            <h2 className="text-base font-semibold text-mapu-navy">
              Assignments ({assignments.length})
            </h2>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-mapu-canvas text-xs uppercase text-mapu-muted">
                <tr>
                  <th className="px-4 py-2.5">Reference</th>
                  <th className="px-4 py-2.5">Field Worker</th>
                  <th className="px-4 py-2.5">Status</th>
                  <th className="px-4 py-2.5">Consent</th>
                  <th className="px-4 py-2.5">Visits</th>
                  <th className="px-4 py-2.5 text-right">Reassign</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-mapu-border">
                {assignments.map((a) => (
                  <tr key={a.id}>
                    <td className="px-4 py-2.5 font-mono font-semibold text-mapu-navy">
                      {a.reference_code}
                    </td>
                    <td className="px-4 py-2.5">{a.field_worker_name || a.field_worker_id}</td>
                    <td className="px-4 py-2.5">
                      <span className="px-2 py-0.5 rounded bg-mapu-tint text-mapu-navy text-xs font-medium">
                        {a.status}
                      </span>
                    </td>
                    <td className="px-4 py-2.5 text-xs">{a.consent_outcome || 'pending'}</td>
                    <td className="px-4 py-2.5 text-xs">
                      V1: {a.visit1_status || '—'} · V2: {a.visit2_status || '—'}
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      {['assigned', 'pending'].includes(a.status) && !a.consent_outcome ? (
                        <select
                          defaultValue=""
                          onChange={(e) => handleReassign(a.id, e.target.value)}
                          className="rounded border border-mapu-border px-2 py-1 text-xs"
                          aria-label={`Reassign ${a.reference_code}`}
                        >
                          <option value="" disabled>
                            Reassign to...
                          </option>
                          {workers
                            .filter((w) => w.id !== a.field_worker_id)
                            .map((w) => (
                              <option key={w.id} value={w.id}>
                                {w.display_name}
                              </option>
                            ))}
                        </select>
                      ) : (
                        <span className="text-xs text-mapu-muted">—</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <div className="bg-white rounded-xl border border-mapu-border overflow-hidden">
        <div className="px-5 py-3 border-b border-mapu-border">
          <h2 className="text-base font-semibold text-mapu-navy">
            Recent Submissions Metadata ({submissions.length})
          </h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-mapu-canvas uppercase text-mapu-muted">
              <tr>
                <th className="px-4 py-2.5">Reference</th>
                <th className="px-4 py-2.5">Booth</th>
                <th className="px-4 py-2.5">Visit</th>
                <th className="px-4 py-2.5">Status</th>
                <th className="px-4 py-2.5">Last Saved</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-mapu-border">
              {submissions.map((s) => (
                <tr key={s.visit_id}>
                  <td className="px-4 py-2.5 font-mono font-semibold text-mapu-navy">
                    {s.reference_code}
                  </td>
                  <td className="px-4 py-2.5">{s.booth_code}</td>
                  <td className="px-4 py-2.5">Visit {s.visit_number}</td>
                  <td className="px-4 py-2.5">{s.status}</td>
                  <td className="px-4 py-2.5">{new Date(s.last_saved_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
