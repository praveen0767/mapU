'use client';

import { useCallback, useEffect, useState } from 'react';
import {
  CheckCircle2,
  GitBranch,
  Loader2,
  RefreshCw,
  ShieldCheck,
  UserCheck,
  UserPlus,
  Users,
  X,
} from 'lucide-react';
import { apiRequest } from '../../api/client';
import type {
  ConfirmedRelationshipType,
  EvidenceCategory,
  FamilyMapCandidate,
  FamilyMapResponse,
} from '@/types';

const RELATIONSHIP_OPTIONS: { value: ConfirmedRelationshipType; label: string }[] = [
  { value: 'father', label: 'Father' },
  { value: 'mother', label: 'Mother' },
  { value: 'husband', label: 'Husband' },
  { value: 'wife', label: 'Wife' },
  { value: 'son', label: 'Son' },
  { value: 'daughter', label: 'Daughter' },
  { value: 'brother', label: 'Brother' },
  { value: 'sister', label: 'Sister' },
  { value: 'other_relative', label: 'Other relative' },
  { value: 'unrelated_household_member', label: 'Unrelated household member' },
  { value: 'not_sure', label: 'Not sure' },
];

const EVIDENCE_STYLES: Record<EvidenceCategory, { label: string; cls: string }> = {
  STRONG_SOURCE_MATCH: {
    label: 'Strong Source Match',
    cls: 'bg-sky-50 text-sky-800 border-sky-200',
  },
  SUPPORTED_HOUSEHOLD_MATCH: {
    label: 'Supported Household Match',
    cls: 'bg-indigo-50 text-indigo-800 border-indigo-200',
  },
  POSSIBLE_MATCH: {
    label: 'Possible Match',
    cls: 'bg-amber-50 text-amber-800 border-amber-200',
  },
  UNVERIFIED_HOUSEHOLD_MEMBER: {
    label: 'Unverified Household',
    cls: 'bg-slate-50 text-slate-700 border-slate-200',
  },
};

function defaultConfirmType(proposed: string): ConfirmedRelationshipType {
  const valid: ConfirmedRelationshipType[] = [
    'father',
    'mother',
    'husband',
    'wife',
    'son',
    'daughter',
    'brother',
    'sister',
  ];
  if (valid.includes(proposed as ConfirmedRelationshipType)) {
    return proposed as ConfirmedRelationshipType;
  }
  if (proposed === 'household_member') return 'unrelated_household_member';
  return 'other_relative';
}

interface Props {
  primaryElectorId: string;
  stagedIds: string[];
  onStageCandidate: (cand: FamilyMapCandidate, relationshipLabel: string) => void;
}

export function FamilyMappingPanel({
  primaryElectorId,
  stagedIds,
  onStageCandidate,
}: Props) {
  const [data, setData] = useState<FamilyMapResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [selectedRel, setSelectedRel] = useState<ConfirmedRelationshipType>('other_relative');

  const loadMap = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiRequest<FamilyMapResponse>(
        `/me/electors/${primaryElectorId}/family-map?limit_per_group=20`
      );
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load family relationship map.');
      setData(null);
    } finally {
      setLoading(false);
    }
  }, [primaryElectorId]);

  useEffect(() => {
    void loadMap();
  }, [loadMap]);

  async function handleVerify(
    cand: FamilyMapCandidate,
    action: 'confirm' | 'correct' | 'dismiss',
    confirmedRel?: ConfirmedRelationshipType
  ) {
    setBusyId(cand.elector_id);
    setError(null);
    try {
      await apiRequest(`/me/electors/${primaryElectorId}/relationships/verify`, {
        method: 'POST',
        body: JSON.stringify({
          candidate_elector_id: cand.elector_id,
          action,
          proposed_relationship: cand.proposed_relationship,
          confirmed_relationship:
            action === 'dismiss'
              ? null
              : (confirmedRel ?? defaultConfirmType(cand.proposed_relationship)),
          evidence_category: cand.evidence_category,
          evidence_source: 'electoral_roll',
        }),
      });
      setEditingId(null);
      await loadMap();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to save relationship verification.');
    } finally {
      setBusyId(null);
    }
  }

  function renderCandidateCard(cand: FamilyMapCandidate) {
    const ev = EVIDENCE_STYLES[cand.evidence_category] ?? EVIDENCE_STYLES.POSSIBLE_MATCH;
    const isStaged = stagedIds.includes(cand.elector_id);
    const isBusy = busyId === cand.elector_id;
    const isVerified =
      cand.verification_status === 'confirmed' || cand.verification_status === 'corrected';
    const displayRel = cand.confirmed_relationship
      ? RELATIONSHIP_OPTIONS.find((o) => o.value === cand.confirmed_relationship)?.label ??
        cand.confirmed_relationship
      : cand.relationship_label;

    return (
      <div
        key={cand.elector_id}
        className={`rounded-lg border p-3 space-y-2 ${
          isVerified
            ? 'border-emerald-300 bg-emerald-50/40'
            : 'border-mapu-border bg-white'
        }`}
      >
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="text-xs font-bold text-mapu-navy truncate">{cand.full_name}</span>
              <span className="rounded-md bg-mapu-navy/10 px-1.5 py-0.5 text-[10px] font-semibold text-mapu-navy">
                {displayRel}
              </span>
              {isVerified && (
                <span className="inline-flex items-center gap-0.5 rounded-md bg-emerald-100 px-1.5 py-0.5 text-[10px] font-bold text-emerald-800 border border-emerald-200">
                  <ShieldCheck className="w-3 h-3" />
                  {cand.verification_status === 'corrected' ? 'Corrected' : 'Confirmed'}
                </span>
              )}
              {cand.already_submitted && (
                <span className="rounded-md bg-rose-50 border border-rose-200 px-1.5 py-0.5 text-[10px] font-semibold text-rose-700">
                  Already Interviewed
                </span>
              )}
            </div>

            <div className="text-[11px] text-mapu-muted mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5">
              <span className="font-semibold text-mapu-navy">{cand.booth_code}</span>
              <span>· Serial #{cand.serial_number}</span>
              {cand.house_no && <span>· H.No. {cand.house_no}</span>}
              {cand.gender && <span>· {cand.gender}</span>}
              {cand.age != null && <span>· Age {cand.age}</span>}
              {cand.is_different_booth && (
                <span className="rounded bg-amber-100 px-1 py-0.5 text-[10px] font-bold text-amber-800">
                  Different Booth
                </span>
              )}
            </div>

            {cand.section_name && (
              <div className="text-[11px] text-slate-600 mt-0.5">{cand.section_name}</div>
            )}

            <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
              <span className={`rounded border px-1.5 py-0.5 text-[10px] font-semibold ${ev.cls}`}>
                {ev.label}
              </span>
              {cand.via_name && (
                <span className="text-[10px] text-slate-500">via {cand.via_name}</span>
              )}
            </div>

            <div className="text-[11px] text-slate-600 mt-1">{cand.evidence_explanation}</div>
          </div>
        </div>

        {editingId === cand.elector_id && (
          <div className="flex flex-wrap items-center gap-2 rounded-lg border border-mapu-border bg-mapu-canvas p-2">
            <select
              value={selectedRel}
              onChange={(e) => setSelectedRel(e.target.value as ConfirmedRelationshipType)}
              className="flex-1 min-w-[140px] rounded-md border border-mapu-border bg-white px-2 py-1 text-xs text-mapu-navy"
            >
              {RELATIONSHIP_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
            <button
              type="button"
              disabled={isBusy}
              onClick={() => void handleVerify(cand, 'correct', selectedRel)}
              className="rounded-md bg-mapu-navy px-2.5 py-1 text-[11px] font-bold text-white disabled:opacity-50"
            >
              Save
            </button>
            <button
              type="button"
              onClick={() => setEditingId(null)}
              className="rounded-md border border-mapu-border bg-white px-2 py-1 text-[11px] font-semibold text-mapu-muted"
            >
              Cancel
            </button>
          </div>
        )}

        <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
          <button
            type="button"
            disabled={isStaged || cand.already_submitted}
            onClick={() => onStageCandidate(cand, displayRel)}
            className="inline-flex items-center gap-1 rounded-lg bg-mapu-navy px-2.5 py-1.5 text-[11px] font-bold text-white disabled:opacity-50"
          >
            <UserPlus className="w-3 h-3" />
            {isStaged ? 'Added (consent pending)' : 'Add to Interview'}
          </button>

          {!isVerified && (
            <button
              type="button"
              disabled={isBusy}
              onClick={() =>
                void handleVerify(cand, 'confirm', defaultConfirmType(cand.proposed_relationship))
              }
              className="inline-flex items-center gap-1 rounded-lg border border-emerald-300 bg-white px-2.5 py-1.5 text-[11px] font-semibold text-emerald-800 hover:bg-emerald-50 disabled:opacity-50"
            >
              <UserCheck className="w-3 h-3" />
              Confirm
            </button>
          )}

          <button
            type="button"
            disabled={isBusy}
            onClick={() => {
              setSelectedRel(
                cand.confirmed_relationship ?? defaultConfirmType(cand.proposed_relationship)
              );
              setEditingId(cand.elector_id);
            }}
            className="rounded-lg border border-mapu-border bg-white px-2.5 py-1.5 text-[11px] font-semibold text-mapu-navy hover:bg-mapu-canvas disabled:opacity-50"
          >
            Change Relationship
          </button>

          <button
            type="button"
            disabled={isBusy}
            onClick={() => void handleVerify(cand, 'dismiss')}
            className="inline-flex items-center gap-1 rounded-lg border border-mapu-border bg-white px-2 py-1.5 text-[11px] font-semibold text-mapu-muted hover:text-rose-700 disabled:opacity-50"
          >
            <X className="w-3 h-3" />
            Dismiss
          </button>
        </div>
      </div>
    );
  }

  function renderBranch(title: string, items: FamilyMapCandidate[], emptyHint?: string) {
    if (items.length === 0 && !emptyHint) return null;
    return (
      <div className="pl-3 border-l-2 border-mapu-border space-y-2">
        <div className="flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wide text-mapu-navy">
          <GitBranch className="w-3 h-3 text-mapu-muted" />
          <span>
            {title} ({items.length})
          </span>
        </div>
        {items.length === 0 ? (
          <div className="text-[11px] text-mapu-muted pl-1">{emptyHint}</div>
        ) : (
          <div className="space-y-2">{items.map(renderCandidateCard)}</div>
        )}
      </div>
    );
  }

  return (
    <div className="pt-3 border-t border-mapu-border space-y-3">
      <div className="flex items-center justify-between gap-2">
        <div>
          <h3 className="text-xs font-bold uppercase tracking-wide text-mapu-navy flex items-center gap-1.5">
            <Users className="w-3.5 h-3.5" />
            Family Mapping
          </h3>
          <p className="text-[11px] text-mapu-muted mt-0.5">
            Relationship verification is separate from survey consent. Each added person must
            independently consent.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void loadMap()}
          disabled={loading}
          className="inline-flex items-center gap-1 rounded-lg border border-mapu-border bg-white px-2 py-1 text-[11px] font-semibold text-mapu-navy disabled:opacity-50"
        >
          <RefreshCw className={`w-3 h-3 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      {loading && (
        <div className="flex items-center gap-2 text-xs text-mapu-muted py-1">
          <Loader2 className="w-3.5 h-3.5 animate-spin" />
          <span>Mapping possible family relationships across authorised booths…</span>
        </div>
      )}

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800 flex items-center justify-between gap-2">
          <span>{error}</span>
          <button type="button" onClick={() => void loadMap()} className="font-bold underline">
            Retry
          </button>
        </div>
      )}

      {data && !loading && (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center gap-2 text-[11px] text-mapu-muted">
            <span className="inline-flex items-center gap-1 font-semibold text-mapu-navy">
              <CheckCircle2 className="w-3 h-3 text-emerald-600" />
              {data.total_candidates} candidates found
            </span>
            <span>· {data.authorized_booth_count} authorised booths</span>
            {data.cross_booth_count > 0 && (
              <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-bold text-amber-800">
                {data.cross_booth_count} cross-booth
              </span>
            )}
            {data.dismissed_count > 0 && <span>· {data.dismissed_count} dismissed</span>}
          </div>

          {data.total_candidates === 0 ? (
            <div className="text-xs text-mapu-muted rounded-lg border border-dashed border-mapu-border p-3">
              No electoral-roll relationship or household matches found in your authorised booths.
              You can still add family members manually after starting the interview.
            </div>
          ) : (
            <div className="space-y-3">
              {renderBranch('Possible Spouse', data.possible_spouses)}
              {renderBranch('Possible Children', data.possible_children)}
              {renderBranch('Possible Parents', data.possible_parents)}
              {renderBranch(
                'Other Supported Relationships',
                data.other_supported_relationships
              )}
              {renderBranch('Other Household Residents (Unverified)', data.household_residents)}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
