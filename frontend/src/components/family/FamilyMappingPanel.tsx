'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  CheckCircle2,
  ChevronDown,
  ChevronRight,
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
  FamilyTreeEdge,
  FamilyTreeNode,
} from '../../types';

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

function nodeToCandidate(node: FamilyTreeNode, parentName?: string): FamilyMapCandidate {
  return {
    elector_id: node.elector_id,
    full_name: node.full_name,
    relative_name: node.relative_name,
    relative_type: node.relative_type,
    gender: node.gender,
    age: node.age,
    serial_number: node.serial_number,
    booth_id: node.booth_id,
    booth_code: node.booth_code,
    booth_short: node.booth_short,
    house_no: node.house_no,
    section_name: node.section_name,
    short_address: node.short_address,
    proposed_relationship: node.proposed_relationship,
    relationship_label: node.relationship_label,
    evidence_category: node.evidence_category,
    evidence_explanation: node.evidence_explanation,
    match_reasons: [node.evidence_explanation],
    via_elector_id: node.depth > 1 && node.discovery_path.length >= 2
      ? node.discovery_path[node.discovery_path.length - 2]
      : null,
    via_name: parentName ?? null,
    already_submitted: node.already_submitted,
    is_different_booth: node.is_different_booth,
    verification_id: node.verification_id,
    verification_status: node.verification_status,
    confirmed_relationship: node.confirmed_relationship,
    verified_at: null,
  };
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
  const [maxNodes, setMaxNodes] = useState(200);
  const [collapsedNodes, setCollapsedNodes] = useState<Record<string, boolean>>({});
  const [collapsedSections, setCollapsedSections] = useState<Record<string, boolean>>({});

  const loadMap = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiRequest<FamilyMapResponse>(
        `/me/electors/${primaryElectorId}/family-map?max_depth=3&max_nodes=${maxNodes}`
      );
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load family relationship map.');
      setData(null);
    } finally {
      setLoading(false);
    }
  }, [primaryElectorId, maxNodes]);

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

  const treeIndex = useMemo(() => {
    if (!data?.tree) return null;
    const nodeById = new Map<string, FamilyTreeNode>();
    for (const n of data.tree.nodes) {
      nodeById.set(n.elector_id, n);
    }
    const childrenBySource = new Map<string, Array<{ edge: FamilyTreeEdge; node: FamilyTreeNode }>>();
    for (const edge of data.tree.edges) {
      const target = nodeById.get(edge.target_elector_id);
      if (!target || target.node_type === 'root' || target.node_type === 'household_resident') {
        continue;
      }
      // Attach each node at its primary discovery parent (depth === target.depth) so the
      // visual tree has a clean single-parent hierarchy without duplicating cards.
      if (target.depth === edge.discovery_depth) {
        const list = childrenBySource.get(edge.source_elector_id) ?? [];
        if (!list.some((item) => item.node.elector_id === target.elector_id)) {
          list.push({ edge, node: target });
          childrenBySource.set(edge.source_elector_id, list);
        }
      }
    }
    return { nodeById, childrenBySource };
  }, [data]);

  function toggleNodeCollapse(electorId: string) {
    setCollapsedNodes((prev) => ({ ...prev, [electorId]: !prev[electorId] }));
  }

  function toggleSection(key: string) {
    setCollapsedSections((prev) => ({ ...prev, [key]: !prev[key] }));
  }

  function renderCandidateCard(
    cand: FamilyMapCandidate,
    options?: { depth?: number; descendantCount?: number; onToggleDescendants?: () => void; collapsed?: boolean }
  ) {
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
              {options?.descendantCount ? (
                <button
                  type="button"
                  onClick={options.onToggleDescendants}
                  className="inline-flex items-center gap-0.5 rounded border border-mapu-border bg-mapu-canvas px-1.5 py-0.5 text-[10px] font-bold text-mapu-navy"
                >
                  {options.collapsed ? (
                    <ChevronRight className="w-3 h-3" />
                  ) : (
                    <ChevronDown className="w-3 h-3" />
                  )}
                  <span>{options.descendantCount}</span>
                </button>
              ) : null}
              <span className="text-xs font-bold text-mapu-navy truncate">{cand.full_name}</span>
              <span className="rounded-md bg-mapu-navy/10 px-1.5 py-0.5 text-[10px] font-semibold text-mapu-navy">
                {displayRel}
              </span>
              {options?.depth && options.depth > 1 ? (
                <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold text-slate-700">
                  Gen +{options.depth}
                </span>
              ) : null}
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

            {cand.relative_name && (
              <div className="text-[11px] text-slate-500 mt-0.5">
                Roll: {cand.relative_type ? `${cand.relative_type}: ` : ''}
                {cand.relative_name}
                {cand.section_name ? ` · ${cand.section_name}` : ''}
              </div>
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

  function renderTreeNode(node: FamilyTreeNode, parentName?: string, seenInPath = new Set<string>()) {
    if (seenInPath.has(node.elector_id)) return null;
    const nextSeen = new Set(seenInPath);
    nextSeen.add(node.elector_id);

    const children = (treeIndex?.childrenBySource.get(node.elector_id) ?? []).filter(
      (item) => !nextSeen.has(item.node.elector_id)
    );
    const collapsed = Boolean(collapsedNodes[node.elector_id]);
    const cand = nodeToCandidate(node, parentName);

    return (
      <div key={node.elector_id} className="space-y-2">
        {renderCandidateCard(cand, {
          depth: node.depth,
          descendantCount: children.length,
          collapsed,
          onToggleDescendants: () => toggleNodeCollapse(node.elector_id),
        })}
        {children.length > 0 && !collapsed && (
          <div className="ml-3 pl-3 border-l-2 border-mapu-navy/25 space-y-2">
            {children.map(({ node: childNode }) =>
              renderTreeNode(childNode, node.full_name, nextSeen)
            )}
          </div>
        )}
      </div>
    );
  }

  function renderTreeSection(
    key: string,
    title: string,
    nodes: FamilyTreeNode[],
    fallbackCandidates: FamilyMapCandidate[],
    forceCandidates = false
  ) {
    const useTree = Boolean(treeIndex) && !forceCandidates;
    const count = useTree ? nodes.length : fallbackCandidates.length;
    if (count === 0) return null;
    const isCollapsed = Boolean(collapsedSections[key]);
    return (
      <div className="pl-3 border-l-2 border-mapu-border space-y-2">
        <button
          type="button"
          onClick={() => toggleSection(key)}
          className="flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wide text-mapu-navy"
        >
          {isCollapsed ? (
            <ChevronRight className="w-3.5 h-3.5 text-mapu-muted" />
          ) : (
            <ChevronDown className="w-3.5 h-3.5 text-mapu-muted" />
          )}
          <GitBranch className="w-3 h-3 text-mapu-muted" />
          <span>
            {title} ({count})
          </span>
        </button>
        {!isCollapsed && (
          <div className="space-y-2">
            {useTree
              ? nodes.map((n) => renderTreeNode(n, data?.primary.full_name))
              : fallbackCandidates.map((c) => renderCandidateCard(c))}
          </div>
        )}
      </div>
    );
  }

  const level1Groups = useMemo(() => {
    if (!treeIndex || !data?.tree) return null;
    const direct = (treeIndex.childrenBySource.get(data.tree.root_elector_id) ?? []).map(
      (x) => x.node
    );
    return {
      spousesAndParents: direct.filter(
        (n) => n.node_type === 'spouse' || n.node_type === 'parent'
      ),
      children: direct.filter((n) => n.node_type === 'child'),
      siblings: direct.filter((n) => n.node_type === 'sibling'),
      extended: direct.filter((n) => n.node_type === 'extended'),
    };
  }, [treeIndex, data]);

  return (
    <div className="pt-3 border-t border-mapu-border space-y-3">
      <div className="flex items-center justify-between gap-2">
        <div>
          <h3 className="text-xs font-bold uppercase tracking-wide text-mapu-navy flex items-center gap-1.5">
            <Users className="w-3.5 h-3.5" />
            Multi-Generation Family Tree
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
          <span>Discovering multi-generation family tree across authorised booths…</span>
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
          {/* Summary counts */}
          <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-mapu-muted">
            <span className="inline-flex items-center gap-1 font-semibold text-mapu-navy">
              <CheckCircle2 className="w-3 h-3 text-emerald-600" />
              {data.total_candidates} discovered
            </span>
            {data.tree && (
              <>
                <span>· {data.tree.direct_relationship_count} direct</span>
                <span>· {data.tree.indirect_relationship_count} extended</span>
                <span>· {data.tree.household_resident_count} household</span>
              </>
            )}
            <span>· {data.authorized_booth_count} authorised booths</span>
            {data.cross_booth_count > 0 && (
              <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-bold text-amber-800">
                {data.cross_booth_count} cross-booth
              </span>
            )}
            {data.dismissed_count > 0 && <span>· {data.dismissed_count} dismissed</span>}
          </div>

          {data.authorized_booth_count <= 1 && (
            <div className="text-[11px] text-amber-800 bg-amber-50 border border-amber-200 rounded-lg px-2.5 py-1.5">
              Discovery coverage is currently restricted to {data.authorized_booth_count} authorised
              booth.
            </div>
          )}

          {/* Level 0: Root Primary Voter */}
          <div className="rounded-lg border-2 border-mapu-navy bg-mapu-navy/5 p-3">
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <div className="text-[10px] font-bold uppercase tracking-wider text-mapu-navy">
                  Level 0 · Primary Voter (Root)
                </div>
                <div className="text-sm font-bold text-mapu-navy truncate">
                  {data.primary.full_name}
                </div>
                <div className="text-[11px] text-mapu-muted mt-0.5">
                  {data.primary.booth_code} · Serial #{data.primary.serial_number}
                  {data.primary.house_no ? ` · H.No. ${data.primary.house_no}` : ''}
                  {data.primary.section_name ? ` · ${data.primary.section_name}` : ''}
                </div>
              </div>
              {data.tree && (
                <span className="shrink-0 rounded bg-mapu-navy text-white px-2 py-0.5 text-[10px] font-bold">
                  Depth {data.tree.discovery_depth}
                </span>
              )}
            </div>
          </div>

          {data.total_candidates === 0 ? (
            <div className="text-xs text-mapu-muted rounded-lg border border-dashed border-mapu-border p-3">
              No electoral-roll relationship or household matches found in your authorised booths.
              You can still add family members manually after starting the interview.
            </div>
          ) : (
            <div className="space-y-3">
              {level1Groups ? (
                <>
                  {renderTreeSection(
                    'spouses-parents',
                    'Spouse & Parents',
                    level1Groups.spousesAndParents,
                    [...data.possible_spouses, ...data.possible_parents]
                  )}
                  {renderTreeSection(
                    'children',
                    'Children & Descendants',
                    level1Groups.children,
                    data.possible_children
                  )}
                  {renderTreeSection(
                    'siblings',
                    'Siblings & Branch',
                    level1Groups.siblings,
                    []
                  )}
                  {renderTreeSection(
                    'extended',
                    'Other Connected Relatives',
                    level1Groups.extended,
                    data.other_supported_relationships
                  )}
                </>
              ) : (
                <>
                  {renderTreeSection(
                    'spouses',
                    'Possible Spouse',
                    [],
                    data.possible_spouses
                  )}
                  {renderTreeSection(
                    'parents',
                    'Possible Parents',
                    [],
                    data.possible_parents
                  )}
                  {renderTreeSection(
                    'children',
                    'Possible Children',
                    [],
                    data.possible_children
                  )}
                  {renderTreeSection(
                    'extended',
                    'Other Supported Relationships',
                    [],
                    data.other_supported_relationships
                  )}
                </>
              )}

              {renderTreeSection(
                'household',
                'Other Household Residents (Unverified)',
                [],
                data.household_residents,
                true
              )}
            </div>
          )}

          {data.has_more && maxNodes < 500 && (
            <div className="rounded-lg border border-amber-200 bg-amber-50 p-2.5 flex items-center justify-between gap-2 text-xs text-amber-900">
              <span>Safety limit reached ({maxNodes} nodes). More matches may exist.</span>
              <button
                type="button"
                onClick={() => setMaxNodes((prev) => Math.min(prev + 150, 500))}
                className="rounded-md bg-mapu-navy px-2.5 py-1 text-[11px] font-bold text-white shrink-0"
              >
                Load More
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
