'use client';

import React, { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, Edit3, Plus, RefreshCw, Send, ShieldCheck } from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import { useAuth } from '../context/AuthContext';
import {
  Button,
  EmptyStatePanel,
  ErrorStatePanel,
  PageHeader,
  SectionCard,
  SlideOverDrawer,
  StatusPill,
  TableSkeleton,
} from '../components/ui/EnterprisePrimitives';
import type { Constituency, ResearchSummary } from '../types';

const STATUS_TONE: Record<ResearchSummary['status'], 'slate' | 'gold' | 'emerald' | 'navy'> = {
  draft: 'slate',
  in_review: 'gold',
  published: 'emerald',
  archived: 'navy',
};

export function ResearchSummariesPage() {
  const { user } = useAuth();
  const isAdmin = Boolean(user?.roles.includes('ADMIN'));

  const [summaries, setSummaries] = useState<ResearchSummary[]>([]);
  const [constituencies, setConstituencies] = useState<Constituency[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Authoring Drawer
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [title, setTitle] = useState('');
  const [constituencyId, setConstituencyId] = useState('');
  const [geographicScope, setGeographicScope] = useState('AC-01 Mandrem');
  const [reportingPeriod, setReportingPeriod] = useState('Dec 2026');
  const [preparationDate, setPreparationDate] = useState(() =>
    new Date().toISOString().slice(0, 10)
  );
  const [findings, setFindings] = useState('');
  const [methodology, setMethodology] = useState('');
  const [sourceReferences, setSourceReferences] = useState('');

  // Company Admin Review Drawer
  const [reviewTarget, setReviewTarget] = useState<ResearchSummary | null>(null);
  const [reviewNotes, setReviewNotes] = useState('');

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [list, consts] = await Promise.all([
        apiRequest<ResearchSummary[]>('/research-summaries'),
        apiRequest<Constituency[]>('/constituencies'),
      ]);
      setSummaries(list);
      setConstituencies(consts);
      if (!constituencyId && consts.length > 0) setConstituencyId(consts[0].id);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to load research summaries.');
    } finally {
      setLoading(false);
    }
  }, [constituencyId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const openNewDraft = () => {
    setEditingId(null);
    setTitle('');
    setGeographicScope('AC-01 Mandrem');
    setReportingPeriod('Dec 2026');
    setPreparationDate(new Date().toISOString().slice(0, 10));
    setFindings('');
    setMethodology('');
    setSourceReferences('');
    setDrawerOpen(true);
  };

  const openEditDraft = (s: ResearchSummary) => {
    setEditingId(s.id);
    setTitle(s.title);
    setConstituencyId(s.constituency_id || '');
    setGeographicScope(s.geographic_scope);
    setReportingPeriod(s.reporting_period);
    setPreparationDate(s.preparation_date);
    setFindings(s.findings);
    setMethodology(s.methodology);
    setSourceReferences(s.source_references);
    setDrawerOpen(true);
  };

  const handleSaveDraft = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const body = {
        title,
        constituency_id: constituencyId || null,
        geographic_scope: geographicScope,
        reporting_period: reportingPeriod,
        preparation_date: preparationDate,
        findings,
        methodology,
        source_references: sourceReferences,
      };
      if (editingId) {
        await apiRequest<ResearchSummary>(`/research-summaries/${editingId}`, {
          method: 'PATCH',
          body: JSON.stringify(body),
        });
        setNotice('Research summary draft updated.');
      } else {
        await apiRequest<ResearchSummary>('/research-summaries', {
          method: 'POST',
          body: JSON.stringify(body),
        });
        setNotice('Research summary draft created.');
      }
      setDrawerOpen(false);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to save research summary.');
    } finally {
      setBusy(false);
    }
  };

  const handleSubmitForReview = async (id: string) => {
    setBusy(true);
    setError(null);
    try {
      await apiRequest<ResearchSummary>(`/research-summaries/${id}/submit`, { method: 'POST' });
      setNotice('Summary submitted for Company Admin approval.');
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to submit for review.');
    } finally {
      setBusy(false);
    }
  };

  const handleReviewDecision = async (decision: 'approve_publish' | 'request_changes') => {
    if (!reviewTarget) return;
    setBusy(true);
    setError(null);
    try {
      await apiRequest<ResearchSummary>(`/research-summaries/${reviewTarget.id}/review`, {
        method: 'POST',
        body: JSON.stringify({
          decision,
          review_notes: reviewNotes.trim() || null,
        }),
      });
      setReviewTarget(null);
      setReviewNotes('');
      setNotice(
        decision === 'approve_publish'
          ? 'Summary approved and published to Candidate Portal.'
          : 'Summary returned to draft with review notes.'
      );
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to record review decision.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Researcher Authoring & Company Admin Approval"
        title="Research Summaries"
        subtitle="Create evidence-backed summaries on local infrastructure and public-service delivery. Summaries become visible in the Candidate Portal only after Company Admin approval."
        actions={
          <>
            <Button
              variant="secondary"
              loading={loading}
              onClick={loadData}
              leftIcon={<RefreshCw className="w-3.5 h-3.5" />}
            >
              Refresh
            </Button>
            <Button
              variant="primary"
              onClick={openNewDraft}
              leftIcon={<Plus className="w-3.5 h-3.5" />}
            >
              New Research Summary
            </Button>
          </>
        }
      />

      {error && <ErrorStatePanel message={error} onRetry={loadData} />}
      {notice && (
        <div className="rounded-lg border border-mapu-success/30 bg-mapu-success-container px-4 py-2.5 text-xs font-semibold text-mapu-success flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{notice}</span>
        </div>
      )}

      <SectionCard noPadding>
        {loading ? (
          <TableSkeleton rows={5} cols={5} />
        ) : summaries.length === 0 ? (
          <div className="p-6">
            <EmptyStatePanel
              title="No research summaries yet"
              description="Draft an evidence-backed summary for Company Admin review and publication."
              action={
                <Button variant="primary" size="sm" onClick={openNewDraft}>
                  Create First Draft
                </Button>
              }
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr>
                  <th className="mapu-table-th">Title &amp; Scope</th>
                  <th className="mapu-table-th">Period / Date</th>
                  <th className="mapu-table-th">Author</th>
                  <th className="mapu-table-th">Status</th>
                  <th className="mapu-table-th text-right">Workflow Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-mapu-border">
                {summaries.map((s) => (
                  <tr key={s.id} className="hover:bg-mapu-canvas/50">
                    <td className="mapu-table-td">
                      <div className="text-xs font-bold text-mapu-navy">{s.title}</div>
                      <div className="text-[11px] text-mapu-muted">{s.geographic_scope}</div>
                    </td>
                    <td className="mapu-table-td font-mono text-xs">
                      <div>{s.reporting_period}</div>
                      <div className="text-[10.5px] text-mapu-muted">{s.preparation_date}</div>
                    </td>
                    <td className="mapu-table-td text-xs text-mapu-muted">
                      {s.author_name || 'Researcher'}
                    </td>
                    <td className="mapu-table-td">
                      <StatusPill
                        label={s.status.replace(/_/g, ' ')}
                        tone={STATUS_TONE[s.status]}
                      />
                    </td>
                    <td className="mapu-table-td text-right whitespace-nowrap">
                      <div className="inline-flex items-center gap-1.5">
                        {(s.status === 'draft' || s.status === 'in_review') && (
                          <button
                            type="button"
                            onClick={() => openEditDraft(s)}
                            className="px-2.5 py-1 rounded border border-mapu-border bg-white text-[11px] font-semibold text-mapu-navy hover:bg-mapu-tint inline-flex items-center gap-1"
                          >
                            <Edit3 className="w-3 h-3" />
                            <span>Edit</span>
                          </button>
                        )}
                        {s.status === 'draft' && (
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() => handleSubmitForReview(s.id)}
                            className="px-2.5 py-1 rounded bg-mapu-navy text-white text-[11px] font-semibold hover:bg-mapu-secondary inline-flex items-center gap-1"
                          >
                            <Send className="w-3 h-3" />
                            <span>Submit</span>
                          </button>
                        )}
                        {isAdmin && (s.status === 'in_review' || s.status === 'draft') && (
                          <button
                            type="button"
                            onClick={() => {
                              setReviewTarget(s);
                              setReviewNotes(s.review_notes || '');
                            }}
                            className="px-2.5 py-1 rounded bg-mapu-success text-white text-[11px] font-semibold hover:opacity-90 inline-flex items-center gap-1"
                          >
                            <ShieldCheck className="w-3 h-3" />
                            <span>Review &amp; Publish</span>
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>

      {/* Authoring Drawer */}
      <SlideOverDrawer
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        title={editingId ? 'Edit Research Summary Draft' : 'New Research Summary Draft'}
        widthClass="max-w-xl"
      >
        <form onSubmit={handleSaveDraft} className="space-y-3.5 text-xs">
          <div>
            <label className="block font-semibold text-mapu-navy mb-1">Title</label>
            <input
              type="text"
              required
              minLength={3}
              maxLength={240}
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="mapu-input"
              placeholder="e.g. Mandrem Drinking Water & Road Infrastructure Summary"
            />
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block font-semibold text-mapu-navy mb-1">Constituency</label>
              <select
                value={constituencyId}
                onChange={(e) => setConstituencyId(e.target.value)}
                className="mapu-select w-full"
              >
                <option value="">All Scoped Constituencies</option>
                {constituencies.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.code} — {c.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block font-semibold text-mapu-navy mb-1">Geographic Scope</label>
              <input
                type="text"
                required
                value={geographicScope}
                onChange={(e) => setGeographicScope(e.target.value)}
                className="mapu-input"
              />
            </div>
            <div>
              <label className="block font-semibold text-mapu-navy mb-1">Reporting Period</label>
              <input
                type="text"
                required
                value={reportingPeriod}
                onChange={(e) => setReportingPeriod(e.target.value)}
                className="mapu-input"
              />
            </div>
            <div>
              <label className="block font-semibold text-mapu-navy mb-1">Preparation Date</label>
              <input
                type="date"
                required
                value={preparationDate}
                onChange={(e) => setPreparationDate(e.target.value)}
                className="mapu-input"
              />
            </div>
          </div>
          <div>
            <label className="block font-semibold text-mapu-navy mb-1">
              Findings (Non-Personal Service &amp; Infrastructure Evidence)
            </label>
            <textarea
              rows={4}
              required
              minLength={10}
              value={findings}
              onChange={(e) => setFindings(e.target.value)}
              className="w-full rounded-md border border-mapu-border p-2.5 text-xs"
            />
          </div>
          <div>
            <label className="block font-semibold text-mapu-navy mb-1">Methodology</label>
            <textarea
              rows={3}
              required
              minLength={5}
              value={methodology}
              onChange={(e) => setMethodology(e.target.value)}
              className="w-full rounded-md border border-mapu-border p-2.5 text-xs"
            />
          </div>
          <div>
            <label className="block font-semibold text-mapu-navy mb-1">Source References</label>
            <textarea
              rows={2}
              required
              minLength={3}
              value={sourceReferences}
              onChange={(e) => setSourceReferences(e.target.value)}
              className="w-full rounded-md border border-mapu-border p-2.5 text-xs"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" onClick={() => setDrawerOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" loading={busy}>
              Save Draft
            </Button>
          </div>
        </form>
      </SlideOverDrawer>

      {/* Company Admin Approval Drawer */}
      <SlideOverDrawer
        open={Boolean(reviewTarget)}
        onClose={() => setReviewTarget(null)}
        title="Company Admin Publication Review"
        subtitle={reviewTarget?.title}
      >
        {reviewTarget && (
          <div className="space-y-4 text-xs">
            <div className="rounded-md border border-mapu-border bg-mapu-canvas/60 p-3 space-y-1">
              <div className="font-bold text-mapu-navy">{reviewTarget.title}</div>
              <div className="text-mapu-muted">
                {reviewTarget.geographic_scope} · {reviewTarget.reporting_period}
              </div>
            </div>
            <div className="rounded-md border border-mapu-border p-3 whitespace-pre-wrap text-mapu-text">
              {reviewTarget.findings}
            </div>
            <div>
              <label className="block font-semibold text-mapu-navy mb-1">
                Review Notes (Internal Audit Only — Never Shown to Candidates)
              </label>
              <textarea
                rows={3}
                value={reviewNotes}
                onChange={(e) => setReviewNotes(e.target.value)}
                className="w-full rounded-md border border-mapu-border p-2.5 text-xs"
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button
                variant="secondary"
                loading={busy}
                onClick={() => handleReviewDecision('request_changes')}
              >
                Request Changes
              </Button>
              <Button
                variant="primary"
                loading={busy}
                onClick={() => handleReviewDecision('approve_publish')}
              >
                Approve &amp; Publish
              </Button>
            </div>
          </div>
        )}
      </SlideOverDrawer>
    </div>
  );
}
