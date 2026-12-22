'use client';

import React, { useCallback, useDeferredValue, useEffect, useMemo, useState } from 'react';
import {
  Activity,
  ArrowUpDown,
  Check,
  CheckCircle2,
  Columns3,
  Database,
  Lock,
  MapPin,
  Plus,
  RefreshCw,
  Search,
  Shield,
  ShieldAlert,
  UserCheck,
  UserPlus,
  UserX,
} from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import { useLocale } from '../i18n';
import type {
  Booth,
  Constituency,
  OpsMetricsOut,
  ReadinessResponse,
  RoleCode,
  SurveyVersionSummary,
  UserAccount,
  UserListOut,
} from '../types';
import { AccountDetailDrawer } from '../components/admin/AccountDetailDrawer';
import { CreateAccountWizard } from '../components/admin/CreateAccountWizard';
import {
  ConfirmDialog,
  KpiTile,
  PageHeader,
  SlideOverDrawer,
  StatusPill,
  TableSkeleton,
} from '../components/ui/EnterprisePrimitives';

const ALL_ROLES: RoleCode[] = ['ADMIN', 'RESEARCHER', 'COORDINATOR', 'FIELD_WORKER', 'AUDITOR'];

const PERMISSION_MATRIX: Array<{
  role: RoleCode;
  read: string;
  write: string;
  adminScope: string;
  geoBoundary: string;
}> = [
  {
    role: 'ADMIN',
    read: 'Users, Roles, Scopes, Registry, Intelligence, Audit',
    write: 'Accounts, Role Grants, Geo Scopes, Registry, Surveys',
    adminScope: 'Full governance & health telemetry',
    geoBoundary: 'Explicitly assigned constituency/booth scopes',
  },
  {
    role: 'RESEARCHER',
    read: 'Published/Draft Surveys, Intelligence, Geospatial, Reports',
    write: 'Questionnaire Drafts, Validation, Publication, XLSX Exports',
    adminScope: 'None (zero user/RBAC writes)',
    geoBoundary: 'Assigned constituency/booth scopes (N=10 suppressed)',
  },
  {
    role: 'COORDINATOR',
    read: 'Scoped References, Assignments, Submission Metadata',
    write: 'Random Reference Generation, Worker Assignments, Reassign',
    adminScope: 'None (zero raw answer visibility)',
    geoBoundary: 'Assigned booths only',
  },
  {
    role: 'FIELD_WORKER',
    read: 'Own Assigned References, Published Surveys, Own Submissions',
    write: 'Voluntary Consent, Visit 1 & Visit 2 Drafts/Submissions',
    adminScope: 'None (zero Intelligence/Report access)',
    geoBoundary: 'Assigned booth references only',
  },
  {
    role: 'AUDITOR',
    read: 'Append-Only Audit Trail, Submission Metadata, Ops Metrics',
    write: 'None (strict read-only oversight)',
    adminScope: 'Governance inspection only',
    geoBoundary: 'Scoped metadata only (zero raw answers)',
  },
];

type AdminTab = 'users' | 'access' | 'geography' | 'health';
type SortField = 'display_name' | 'status' | 'updated_at' | 'created_at';

export function AdminWorkspacePage() {
  const { t } = useLocale();
  const [tab, setTab] = useState<AdminTab>('users');
  const [readiness, setReadiness] = useState<ReadinessResponse | null>(null);
  const [opsMetrics, setOpsMetrics] = useState<OpsMetricsOut | null>(null);
  const [users, setUsers] = useState<UserAccount[]>([]);
  const [constituencies, setConstituencies] = useState<Constituency[]>([]);
  const [booths, setBooths] = useState<Booth[]>([]);
  const [surveys, setSurveys] = useState<SurveyVersionSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  // Accounts table controls
  const [userSearch, setUserSearch] = useState('');
  const deferredUserSearch = useDeferredValue(userSearch);
  const [roleFilter, setRoleFilter] = useState<string>('ALL');
  const [statusFilter, setStatusFilter] = useState<string>('ALL');
  const [sortField, setSortField] = useState<SortField>('updated_at');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [showColMenu, setShowColMenu] = useState(false);
  const [visibleCols, setVisibleCols] = useState({
    roles: true,
    status: true,
    created: true,
    updated: true,
  });

  // Drawers & modals
  const [createWizardOpen, setCreateWizardOpen] = useState(false);
  const [selectedUserId, setSelectedUserId] = useState<string | null>(null);
  const [confirmToggleUser, setConfirmToggleUser] = useState<UserAccount | null>(null);
  const [togglingStatus, setTogglingStatus] = useState(false);

  // Registry search & drawers
  const [registrySearch, setRegistrySearch] = useState('');
  const deferredRegistrySearch = useDeferredValue(registrySearch);
  const [selectedConstituencyFilter, setSelectedConstituencyFilter] = useState<string>('ALL');
  const [geoDrawerMode, setGeoDrawerMode] = useState<'constituency' | 'booth' | null>(null);
  const [cCode, setCCode] = useState('');
  const [cName, setCName] = useState('');
  const [bConstituencyId, setBConstituencyId] = useState('');
  const [bCode, setBCode] = useState('');
  const [bName, setBName] = useState('');

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [uRes, cRes, bRes, sRes, opsRes, readyRes] = await Promise.all([
        apiRequest<UserListOut>('/users?limit=100'),
        apiRequest<Constituency[]>('/constituencies'),
        apiRequest<Booth[]>('/booths'),
        apiRequest<SurveyVersionSummary[]>('/questionnaires').catch(() => [] as SurveyVersionSummary[]),
        apiRequest<OpsMetricsOut>('/ops/metrics').catch(() => null),
        fetch('/api/ready', { credentials: 'include' })
          .then((r) => (r.ok ? (r.json() as Promise<ReadinessResponse>) : null))
          .catch(() => null),
      ]);
      setUsers(uRes.items);
      setConstituencies(cRes);
      setBooths(bRes);
      setSurveys(sRes);
      setOpsMetrics(opsRes);
      setReadiness(readyRes);
      if (!bConstituencyId && cRes.length > 0) {
        setBConstituencyId(cRes[0].id);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load admin workspace.');
    } finally {
      setLoading(false);
    }
  }, [bConstituencyId]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const activeUsersCount = useMemo(
    () => users.filter((u) => u.status === 'active').length,
    [users]
  );
  const inactiveUsersCount = users.length - activeUsersCount;
  const activePct = users.length > 0 ? (activeUsersCount / users.length) * 100 : null;

  const publishedSurveysCount = useMemo(
    () => surveys.filter((s) => s.status === 'published').length,
    [surveys]
  );
  const draftSurveysCount = useMemo(
    () => surveys.filter((s) => s.status === 'draft' || s.status === 'in_review').length,
    [surveys]
  );

  // Filtered, sorted, paginated users
  const filteredUsers = useMemo(() => {
    const q = deferredUserSearch.trim().toLowerCase();
    const list = users.filter((u) => {
      if (roleFilter !== 'ALL' && !u.roles.includes(roleFilter as RoleCode)) return false;
      if (statusFilter !== 'ALL' && u.status !== statusFilter) return false;
      if (q && !u.display_name.toLowerCase().includes(q) && !u.email.toLowerCase().includes(q)) {
        return false;
      }
      return true;
    });
    return [...list].sort((a, b) => {
      const av = String(a[sortField] || '');
      const bv = String(b[sortField] || '');
      return sortDir === 'asc' ? av.localeCompare(bv) : bv.localeCompare(av);
    });
  }, [users, deferredUserSearch, roleFilter, statusFilter, sortField, sortDir]);

  const totalPages = Math.max(1, Math.ceil(filteredUsers.length / pageSize));
  const safePage = Math.min(page, totalPages);
  const pagedUsers = useMemo(
    () => filteredUsers.slice((safePage - 1) * pageSize, safePage * pageSize),
    [filteredUsers, safePage, pageSize]
  );

  const selectedUser = useMemo(
    () => users.find((u) => u.id === selectedUserId) || null,
    [users, selectedUserId]
  );

  // Registry filtering & duplicate check
  const filteredBooths = useMemo(() => {
    const q = deferredRegistrySearch.trim().toLowerCase();
    return booths.filter((b) => {
      if (selectedConstituencyFilter !== 'ALL' && b.constituency_id !== selectedConstituencyFilter) {
        return false;
      }
      if (q && !b.code.toLowerCase().includes(q) && !b.display_name.toLowerCase().includes(q)) {
        return false;
      }
      return true;
    });
  }, [booths, deferredRegistrySearch, selectedConstituencyFilter]);

  const duplicateBoothCodes = useMemo(() => {
    const seen = new Set<string>();
    const dupes = new Set<string>();
    for (const b of booths) {
      const key = `${b.constituency_id}:${b.code}`;
      if (seen.has(key)) dupes.add(b.code);
      seen.add(key);
    }
    return dupes.size;
  }, [booths]);

  const toggleSort = (field: SortField) => {
    if (sortField === field) {
      setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortField(field);
      setSortDir('asc');
    }
  };

  const handleConfirmToggleStatus = async () => {
    if (!confirmToggleUser) return;
    setTogglingStatus(true);
    setError(null);
    setMessage(null);
    try {
      const action = confirmToggleUser.status === 'active' ? 'deactivate' : 'activate';
      await apiRequest<UserAccount>(`/users/${confirmToggleUser.id}/${action}`, {
        method: 'POST',
      });
      setMessage(`Account ${confirmToggleUser.email} ${action}d.`);
      setConfirmToggleUser(null);
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to update account status.');
    } finally {
      setTogglingStatus(false);
    }
  };

  const handleCreateConstituency = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest('/constituencies', {
        method: 'POST',
        body: JSON.stringify({ code: cCode, name: cName, status: 'active' }),
      });
      setCCode('');
      setCName('');
      setGeoDrawerMode(null);
      setMessage('Constituency added to PostgreSQL registry.');
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to create constituency.');
    }
  };

  const handleCreateBooth = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest('/booths', {
        method: 'POST',
        body: JSON.stringify({
          constituency_id: bConstituencyId,
          code: bCode,
          display_name: bName,
          status: 'active',
        }),
      });
      setBCode('');
      setBName('');
      setGeoDrawerMode(null);
      setMessage('Booth record added to registry.');
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to create booth.');
    }
  };

  const budgetSpent = Number(opsMetrics?.gappa_budget?.spent_inr ?? 0);
  const budgetLimit = Number(opsMetrics?.gappa_budget?.limit_inr ?? 420);
  const budgetPct = budgetLimit > 0 ? Math.min(100, (budgetSpent / budgetLimit) * 100) : 0;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Platform Governance & Identity"
        title={t('admin.heading')}
        subtitle="Manage authorised operator accounts, five-role RBAC scopes, verified constituency/booth registry, and live infrastructure health."
        actions={
          <>
            <button
              type="button"
              onClick={loadAll}
              disabled={loading}
              className="h-9 inline-flex items-center gap-1.5 px-3 rounded-md border border-mapu-border bg-white text-xs font-semibold text-mapu-navy hover:bg-mapu-canvas disabled:opacity-50"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
              <span>{t('common.refresh')}</span>
            </button>
            <button
              type="button"
              onClick={() => setCreateWizardOpen(true)}
              className="h-9 inline-flex items-center gap-1.5 px-3.5 rounded-md bg-mapu-navy text-white text-xs font-semibold hover:bg-mapu-secondary shadow-xs"
            >
              <UserPlus className="w-3.5 h-3.5" />
              <span>{t('admin.addAccount')}</span>
            </button>
          </>
        }
      />

      {/* Executive System Summary Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <KpiTile
          label={t('admin.totalAccounts')}
          value={users.length}
          subtext={`${activeUsersCount} active · ${inactiveUsersCount} inactive`}
          ringPct={activePct}
          ringColor="#0B1F49"
          accent="navy"
        />
        <KpiTile
          label={t('admin.verifiedBooths')}
          value={booths.length}
          subtext={`${constituencies.length} constituency(ies) · ${duplicateBoothCodes} duplicate codes`}
          badge={
            <StatusPill
              label={duplicateBoothCodes === 0 ? 'Verified' : 'Check'}
              tone={duplicateBoothCodes === 0 ? 'emerald' : 'gold'}
            />
          }
          accent="gold"
        />
        <KpiTile
          label={t('nav.questionnaires')}
          value={`${publishedSurveysCount} / ${surveys.length}`}
          subtext={`${publishedSurveysCount} published · ${draftSurveysCount} draft/review`}
          accent="slate"
        />
        <KpiTile
          label={t('admin.platformHealth')}
          value={readiness?.status === 'ready' ? 'Operational' : t('common.unavailable')}
          subtext={`PG: ${readiness?.database || '—'} · Qdrant: ${readiness?.dependencies?.qdrant?.points_count ?? 0} vec · ${opsMetrics?.metrics?.http?.avg_latency_ms ?? 0}ms`}
          badge={
            <StatusPill
              label={readiness?.dependencies?.qdrant?.rag_operational ? 'RAG Live' : 'Degraded'}
              tone={readiness?.dependencies?.qdrant?.rag_operational ? 'emerald' : 'gold'}
            />
          }
          accent="emerald"
        />
      </div>

      {/* Segmented Workspace Navigation */}
      <div className="border-b border-mapu-border flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-1" role="tablist">
          {(
            [
              ['users', t('admin.tabUsers'), users.length],
              ['access', t('admin.tabAccess'), ALL_ROLES.length],
              ['geography', t('admin.tabGeography'), booths.length],
              ['health', t('admin.tabHealth'), null],
            ] as const
          ).map(([key, label, count]) => (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={tab === key}
              onClick={() => setTab(key)}
              className={`inline-flex items-center gap-2 px-4 py-2.5 text-xs font-semibold border-b-2 transition-colors ${
                tab === key
                  ? 'border-mapu-navy text-mapu-navy'
                  : 'border-transparent text-mapu-muted hover:text-mapu-navy'
              }`}
            >
              <span>{label}</span>
              {count !== null && (
                <span
                  className={`font-mono text-[10px] px-1.5 py-0.5 rounded ${
                    tab === key
                      ? 'bg-mapu-tint text-mapu-navy'
                      : 'bg-mapu-surface text-mapu-muted'
                  }`}
                >
                  {count}
                </span>
              )}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-md border border-mapu-red/30 bg-red-50 px-4 py-3 text-xs text-mapu-red flex items-center gap-2"
        >
          <ShieldAlert className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}
      {message && (
        <div className="rounded-md border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs text-emerald-800 flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 shrink-0" />
            <span>{message}</span>
          </div>
          <button
            type="button"
            onClick={() => setMessage(null)}
            className="text-[11px] font-semibold hover:underline"
          >
            Dismiss
          </button>
        </div>
      )}

      {loading && <TableSkeleton rows={6} cols={5} />}

      {/* TAB 1: FULL-WIDTH USER ACCOUNTS COMMAND TABLE */}
      {!loading && tab === 'users' && (
        <div className="mapu-panel overflow-hidden">
          {/* Toolbar */}
          <div className="p-3.5 border-b border-mapu-border flex flex-wrap items-center justify-between gap-3 bg-mapu-canvas/40">
            <div className="flex flex-wrap items-center gap-2 flex-1 min-w-[240px]">
              <div className="relative flex-1 max-w-xs">
                <Search className="w-3.5 h-3.5 text-mapu-muted absolute left-2.5 top-1/2 -translate-y-1/2" />
                <input
                  type="search"
                  value={userSearch}
                  onChange={(e) => {
                    setUserSearch(e.target.value);
                    setPage(1);
                  }}
                  placeholder={t('admin.searchAccounts')}
                  className="w-full h-8 rounded-md border border-mapu-border bg-white pl-8 pr-3 text-xs focus:border-mapu-navy focus:outline-none"
                />
              </div>
              <select
                aria-label="Filter by role"
                value={roleFilter}
                onChange={(e) => {
                  setRoleFilter(e.target.value);
                  setPage(1);
                }}
                className="h-8 rounded-md border border-mapu-border bg-white px-2.5 text-xs text-mapu-text"
              >
                <option value="ALL">{t('admin.allRoles')}</option>
                {ALL_ROLES.map((r) => (
                  <option key={r} value={r}>
                    {r}
                  </option>
                ))}
              </select>
              <select
                aria-label="Filter by status"
                value={statusFilter}
                onChange={(e) => {
                  setStatusFilter(e.target.value);
                  setPage(1);
                }}
                className="h-8 rounded-md border border-mapu-border bg-white px-2.5 text-xs text-mapu-text"
              >
                <option value="ALL">{t('admin.allStatuses')}</option>
                <option value="active">Active</option>
                <option value="deactivated">Deactivated</option>
                <option value="pending">Pending</option>
              </select>
            </div>

            <div className="flex items-center gap-2">
              <span className="text-[11px] font-mono text-mapu-muted">
                {filteredUsers.length} of {users.length}
              </span>
              <div className="relative">
                <button
                  type="button"
                  onClick={() => setShowColMenu((prev) => !prev)}
                  className="h-8 inline-flex items-center gap-1.5 px-2.5 rounded-md border border-mapu-border bg-white text-xs font-medium text-mapu-text hover:bg-mapu-canvas"
                >
                  <Columns3 className="w-3.5 h-3.5 text-mapu-muted" />
                  <span>Columns</span>
                </button>
                {showColMenu && (
                  <div className="absolute right-0 mt-1.5 w-44 bg-white rounded-md border border-mapu-border shadow-elevated p-2 space-y-1 z-20 text-xs">
                    {(
                      [
                        ['roles', 'Roles'],
                        ['status', 'Account Status'],
                        ['created', 'Created Date'],
                        ['updated', 'Last Updated'],
                      ] as const
                    ).map(([colKey, colLabel]) => (
                      <label
                        key={colKey}
                        className="flex items-center gap-2 px-2 py-1 rounded hover:bg-mapu-canvas cursor-pointer"
                      >
                        <input
                          type="checkbox"
                          checked={visibleCols[colKey]}
                          onChange={(e) =>
                            setVisibleCols((prev) => ({ ...prev, [colKey]: e.target.checked }))
                          }
                        />
                        <span>{colLabel}</span>
                      </label>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* Full-Width Enterprise Data Table */}
          {pagedUsers.length === 0 ? (
            <div className="p-12 text-center space-y-2">
              <div className="text-sm font-semibold text-mapu-navy">No matching accounts</div>
              <p className="text-xs text-mapu-muted">
                Adjust search or role/status filters, or provision a new authorised account.
              </p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead className="sticky top-0 z-10">
                  <tr>
                    <th className="mapu-table-th">
                      <button
                        type="button"
                        onClick={() => toggleSort('display_name')}
                        className="inline-flex items-center gap-1 hover:text-mapu-navy"
                      >
                        <span>User</span>
                        <ArrowUpDown className="w-3 h-3" />
                      </button>
                    </th>
                    {visibleCols.roles && <th className="mapu-table-th">Roles</th>}
                    {visibleCols.status && (
                      <th className="mapu-table-th">
                        <button
                          type="button"
                          onClick={() => toggleSort('status')}
                          className="inline-flex items-center gap-1 hover:text-mapu-navy"
                        >
                          <span>Status</span>
                          <ArrowUpDown className="w-3 h-3" />
                        </button>
                      </th>
                    )}
                    {visibleCols.created && (
                      <th className="mapu-table-th">
                        <button
                          type="button"
                          onClick={() => toggleSort('created_at')}
                          className="inline-flex items-center gap-1 hover:text-mapu-navy"
                        >
                          <span>Created</span>
                          <ArrowUpDown className="w-3 h-3" />
                        </button>
                      </th>
                    )}
                    {visibleCols.updated && (
                      <th className="mapu-table-th">
                        <button
                          type="button"
                          onClick={() => toggleSort('updated_at')}
                          className="inline-flex items-center gap-1 hover:text-mapu-navy"
                        >
                          <span>Last Updated</span>
                          <ArrowUpDown className="w-3 h-3" />
                        </button>
                      </th>
                    )}
                    <th className="mapu-table-th text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-mapu-border">
                  {pagedUsers.map((u) => (
                    <tr
                      key={u.id}
                      onClick={() => setSelectedUserId(u.id)}
                      className="hover:bg-mapu-tint/35 transition-colors cursor-pointer"
                    >
                      <td className="mapu-table-td">
                        <div className="flex items-center gap-3 min-w-[200px]">
                          <div className="w-8 h-8 rounded-md bg-mapu-navy text-mapu-gold font-mono text-[11px] font-bold flex items-center justify-center shrink-0 uppercase">
                            {u.display_name.slice(0, 2)}
                          </div>
                          <div className="min-w-0">
                            <div className="font-semibold text-mapu-navy truncate">
                              {u.display_name}
                            </div>
                            <div className="text-[11px] font-mono text-mapu-muted truncate">
                              {u.email}
                            </div>
                          </div>
                        </div>
                      </td>
                      {visibleCols.roles && (
                        <td className="mapu-table-td">
                          <div className="flex flex-wrap gap-1">
                            {u.roles.length === 0 ? (
                              <span className="text-xs text-mapu-muted italic">Unassigned</span>
                            ) : (
                              u.roles.map((r) => (
                                <StatusPill key={r} label={r} tone="navy" showDot={false} />
                              ))
                            )}
                          </div>
                        </td>
                      )}
                      {visibleCols.status && (
                        <td className="mapu-table-td">
                          <StatusPill
                            label={u.status}
                            tone={
                              u.status === 'active'
                                ? 'emerald'
                                : u.status === 'pending'
                                  ? 'gold'
                                  : 'slate'
                            }
                          />
                        </td>
                      )}
                      {visibleCols.created && (
                        <td className="mapu-table-td font-mono text-xs text-mapu-muted whitespace-nowrap">
                          {new Date(u.created_at).toLocaleDateString()}
                        </td>
                      )}
                      {visibleCols.updated && (
                        <td className="mapu-table-td font-mono text-xs text-mapu-muted whitespace-nowrap">
                          {new Date(u.updated_at).toLocaleString()}
                        </td>
                      )}
                      <td
                        className="mapu-table-td text-right whitespace-nowrap"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <div className="inline-flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => setSelectedUserId(u.id)}
                            className="px-2.5 py-1 rounded border border-mapu-border bg-white text-xs font-semibold text-mapu-navy hover:bg-mapu-tint"
                          >
                            Manage
                          </button>
                          <button
                            type="button"
                            onClick={() => setConfirmToggleUser(u)}
                            title={u.status === 'active' ? 'Deactivate account' : 'Activate account'}
                            className={`p-1.5 rounded border transition-colors ${
                              u.status === 'active'
                                ? 'border-mapu-border text-mapu-muted hover:text-mapu-red hover:border-mapu-red/30 hover:bg-red-50'
                                : 'border-mapu-border text-mapu-muted hover:text-emerald-700 hover:border-emerald-300 hover:bg-emerald-50'
                            }`}
                          >
                            {u.status === 'active' ? (
                              <UserX className="w-3.5 h-3.5" />
                            ) : (
                              <UserCheck className="w-3.5 h-3.5" />
                            )}
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* Pagination Footer */}
          <div className="px-4 py-3 border-t border-mapu-border bg-mapu-canvas/40 flex flex-wrap items-center justify-between gap-3 text-xs text-mapu-muted">
            <div className="flex items-center gap-2">
              <span>Rows per page:</span>
              <select
                value={pageSize}
                onChange={(e) => {
                  setPageSize(Number(e.target.value));
                  setPage(1);
                }}
                className="rounded border border-mapu-border bg-white px-2 py-1 text-xs text-mapu-text"
              >
                <option value={10}>10</option>
                <option value={25}>25</option>
                <option value={50}>50</option>
              </select>
            </div>
            <div className="flex items-center gap-3">
              <span className="font-mono">
                Page {safePage} of {totalPages}
              </span>
              <div className="flex items-center gap-1">
                <button
                  type="button"
                  disabled={safePage <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  className="px-2.5 py-1 rounded border border-mapu-border bg-white text-mapu-navy font-semibold disabled:opacity-40"
                >
                  Prev
                </button>
                <button
                  type="button"
                  disabled={safePage >= totalPages}
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  className="px-2.5 py-1 rounded border border-mapu-border bg-white text-mapu-navy font-semibold disabled:opacity-40"
                >
                  Next
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: FIVE-ROLE RBAC CAPABILITY & GEOGRAPHIC PERMISSION MATRIX */}
      {!loading && tab === 'access' && (
        <div className="space-y-4">
          <div className="mapu-panel overflow-hidden">
            <div className="px-5 py-4 border-b border-mapu-border flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <Shield className="w-4 h-4 text-mapu-navy" />
                <h2 className="text-sm font-bold text-mapu-navy">{t('admin.permissionMatrix')}</h2>
              </div>
              <span className="text-xs text-mapu-muted">
                Click any account in the User Accounts tab to grant or revoke individual roles and
                geographic scopes.
              </span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr>
                    <th className="mapu-table-th">Approved Role</th>
                    <th className="mapu-table-th">Active Holders</th>
                    <th className="mapu-table-th">Read Capabilities</th>
                    <th className="mapu-table-th">Write Capabilities</th>
                    <th className="mapu-table-th">Geographic Boundary</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-mapu-border">
                  {PERMISSION_MATRIX.map((row) => {
                    const count = users.filter((u) => u.roles.includes(row.role)).length;
                    return (
                      <tr key={row.role} className="hover:bg-mapu-canvas/50">
                        <td className="mapu-table-td whitespace-nowrap">
                          <StatusPill label={row.role} tone="navy" showDot={false} />
                        </td>
                        <td className="mapu-table-td font-mono font-bold text-mapu-navy">
                          {count}
                        </td>
                        <td className="mapu-table-td text-xs">{row.read}</td>
                        <td className="mapu-table-td text-xs">{row.write}</td>
                        <td className="mapu-table-td text-xs text-mapu-muted">{row.geoBoundary}</td>
                      </tr>
                    );
                  })}
                  <tr className="bg-mapu-gold-container/40">
                    <td className="mapu-table-td whitespace-nowrap">
                      <StatusPill label="CADRE (PROPOSED)" tone="gold" showDot={false} />
                    </td>
                    <td className="mapu-table-td font-mono text-mapu-gold-text">0</td>
                    <td className="mapu-table-td text-xs text-mapu-gold-text" colSpan={3}>
                      <span className="inline-flex items-center gap-1.5">
                        <Lock className="w-3.5 h-3.5 shrink-0" />
                        {t('admin.cadreProposedNote')}
                      </span>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* TAB 3: CONSTITUENCY & VERIFIED 48-BOOTH REGISTRY */}
      {!loading && tab === 'geography' && (
        <div className="space-y-4">
          {/* Constituency Summary Cards */}
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {constituencies.map((c) => {
              const count = booths.filter((b) => b.constituency_id === c.id).length;
              const active = selectedConstituencyFilter === c.id;
              return (
                <button
                  key={c.id}
                  type="button"
                  onClick={() =>
                    setSelectedConstituencyFilter(active ? 'ALL' : c.id)
                  }
                  className={`text-left mapu-panel p-4 transition-all ${
                    active ? 'ring-2 ring-mapu-navy border-mapu-navy bg-mapu-tint/30' : 'hover:border-mapu-navy/60'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs font-bold text-mapu-navy">{c.code}</span>
                    <StatusPill label={`${count} booths`} tone="emerald" />
                  </div>
                  <div className="mt-1.5 text-sm font-semibold text-mapu-text">{c.name}</div>
                  <div className="mt-1 text-[11px] text-mapu-muted truncate">
                    {c.source_reference || 'Registered operational constituency'}
                  </div>
                </button>
              );
            })}
          </div>

          {/* Full-Width Verified Booth Directory */}
          <div className="mapu-panel overflow-hidden">
            <div className="p-3.5 border-b border-mapu-border flex flex-wrap items-center justify-between gap-3 bg-mapu-canvas/40">
              <div className="flex flex-wrap items-center gap-2 flex-1 min-w-[240px]">
                <div className="relative flex-1 max-w-sm">
                  <Search className="w-3.5 h-3.5 text-mapu-muted absolute left-2.5 top-1/2 -translate-y-1/2" />
                  <input
                    type="search"
                    value={registrySearch}
                    onChange={(e) => setRegistrySearch(e.target.value)}
                    placeholder={t('admin.registrySearch')}
                    className="w-full h-8 rounded-md border border-mapu-border bg-white pl-8 pr-3 text-xs focus:border-mapu-navy focus:outline-none"
                  />
                </div>
                <span className="text-[11px] font-mono text-mapu-muted">
                  Showing {filteredBooths.length} / {booths.length} verified booths
                </span>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setGeoDrawerMode('constituency')}
                  className="h-8 inline-flex items-center gap-1.5 px-3 rounded-md border border-mapu-border bg-white text-xs font-semibold text-mapu-navy hover:bg-mapu-canvas"
                >
                  <Plus className="w-3.5 h-3.5" />
                  <span>Add Constituency</span>
                </button>
                <button
                  type="button"
                  onClick={() => setGeoDrawerMode('booth')}
                  className="h-8 inline-flex items-center gap-1.5 px-3 rounded-md bg-mapu-navy text-white text-xs font-semibold hover:bg-mapu-secondary"
                >
                  <Plus className="w-3.5 h-3.5" />
                  <span>Add Booth</span>
                </button>
              </div>
            </div>

            <div className="overflow-x-auto max-h-[520px] overflow-y-auto">
              <table className="w-full text-left border-collapse">
                <thead className="sticky top-0 z-10">
                  <tr>
                    <th className="mapu-table-th">Booth Code</th>
                    <th className="mapu-table-th">Official Polling-Station Name</th>
                    <th className="mapu-table-th">Constituency</th>
                    <th className="mapu-table-th">Provenance</th>
                    <th className="mapu-table-th">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-mapu-border">
                  {filteredBooths.map((b) => {
                    const c = constituencies.find((x) => x.id === b.constituency_id);
                    return (
                      <tr key={b.id} className="hover:bg-mapu-canvas/60">
                        <td className="mapu-table-td font-mono font-bold text-mapu-navy whitespace-nowrap">
                          <span className="inline-flex items-center gap-1.5">
                            <MapPin className="w-3.5 h-3.5 text-mapu-gold-text" />
                            {b.code}
                          </span>
                        </td>
                        <td className="mapu-table-td font-medium">{b.display_name}</td>
                        <td className="mapu-table-td font-mono text-xs text-mapu-muted whitespace-nowrap">
                          {c?.code || '—'}
                        </td>
                        <td className="mapu-table-td text-[11px] text-mapu-muted max-w-xs truncate">
                          {b.source_reference || 'Verified registry entry'}
                        </td>
                        <td className="mapu-table-td whitespace-nowrap">
                          <StatusPill
                            label={b.status}
                            tone={b.status === 'active' ? 'emerald' : 'slate'}
                          />
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* TAB 4: SYSTEM HEALTH & OPERATIONAL TELEMETRY */}
      {!loading && tab === 'health' && (
        <div className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="mapu-panel p-5 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-semibold uppercase tracking-wider text-mapu-muted">
                  PostgreSQL 17
                </span>
                <StatusPill
                  label={readiness?.database === 'ok' ? 'Healthy' : 'Degraded'}
                  tone={readiness?.database === 'ok' ? 'emerald' : 'red'}
                />
              </div>
              <div className="text-xl font-bold font-mono text-mapu-navy">
                Pool: {String(opsMetrics?.database_pool?.checkedout ?? 0)} active
              </div>
              <div className="text-[11px] text-mapu-muted">
                Environment: {readiness?.dependencies?.config?.environment || 'local_deploy'}
              </div>
            </div>

            <div className="mapu-panel p-5 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-semibold uppercase tracking-wider text-mapu-muted">
                  {t('gappa.statusQdrantLabel')}
                </span>
                <StatusPill
                  label={readiness?.dependencies?.qdrant?.rag_operational ? 'Operational' : 'Degraded'}
                  tone={readiness?.dependencies?.qdrant?.rag_operational ? 'emerald' : 'gold'}
                />
              </div>
              <div className="text-xl font-bold font-mono text-mapu-navy tabular-nums">
                {readiness?.dependencies?.qdrant?.points_count ?? 0} vectors
              </div>
              <div className="text-[11px] text-mapu-muted">
                Status: {readiness?.dependencies?.qdrant?.rag_status || '—'}
              </div>
            </div>

            <div className="mapu-panel p-5 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-semibold uppercase tracking-wider text-mapu-muted">
                  GAPPA Monthly Budget
                </span>
                <StatusPill
                  label={readiness?.dependencies?.ai_provider?.provider || 'unconfigured'}
                  tone={readiness?.dependencies?.ai_provider?.llm_configured ? 'navy' : 'gold'}
                />
              </div>
              <div className="text-xl font-bold font-mono text-mapu-navy tabular-nums">
                ₹{budgetSpent.toFixed(2)} <span className="text-xs font-normal text-mapu-muted">/ ₹{budgetLimit}</span>
              </div>
              <div className="w-full h-1.5 rounded-full bg-mapu-surface overflow-hidden">
                <div
                  className="h-full bg-mapu-navy rounded-full transition-all"
                  style={{ width: `${budgetPct}%` }}
                />
              </div>
            </div>

            <div className="mapu-panel p-5 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-semibold uppercase tracking-wider text-mapu-muted">
                  API Telemetry
                </span>
                <Activity className="w-4 h-4 text-mapu-navy" />
              </div>
              <div className="text-xl font-bold font-mono text-mapu-navy tabular-nums">
                {opsMetrics?.metrics?.http?.avg_latency_ms ?? 0} ms
              </div>
              <div className="text-[11px] text-mapu-muted">
                Requests: {opsMetrics?.metrics?.http?.count ?? 0} · Errors:{' '}
                {opsMetrics?.metrics?.http?.errors ?? 0} · Exports:{' '}
                {opsMetrics?.metrics?.xlsx_export?.count ?? 0}
              </div>
            </div>
          </div>

          <div className="mapu-panel p-5 flex flex-wrap items-center justify-between gap-4 text-xs">
            <div className="flex items-start gap-2.5">
              <Database className="w-4 h-4 text-mapu-navy shrink-0 mt-0.5" />
              <div>
                <div className="font-semibold text-mapu-navy">Backup &amp; Recovery Governance</div>
                <p className="text-mapu-muted mt-0.5">
                  Automated backup telemetry endpoint is not configured in this local simulation;
                  manual PostgreSQL backups are managed via <code>scripts/backup-postgres.ps1</code>.
                </p>
              </div>
            </div>
            <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-mapu-canvas border border-mapu-border font-mono text-[11px] text-mapu-muted">
              <Check className="w-3 h-3 text-emerald-600" />
              Zero secrets exposed in UI
            </span>
          </div>
        </div>
      )}

      {/* Drawers & Confirmation Dialogs */}
      <CreateAccountWizard
        open={createWizardOpen}
        onClose={() => setCreateWizardOpen(false)}
        constituencies={constituencies}
        booths={booths}
        onCreated={async (created) => {
          setMessage(`Account ${created.email} provisioned successfully.`);
          await loadAll();
        }}
      />

      <AccountDetailDrawer
        user={selectedUser}
        onClose={() => setSelectedUserId(null)}
        constituencies={constituencies}
        booths={booths}
        onMutated={async (msg) => {
          setMessage(msg);
          await loadAll();
        }}
      />

      <ConfirmDialog
        open={Boolean(confirmToggleUser)}
        title={
          confirmToggleUser?.status === 'active'
            ? t('admin.confirmDeactivateTitle')
            : 'Activate Account?'
        }
        description={
          confirmToggleUser?.status === 'active'
            ? t('admin.confirmDeactivateBody')
            : `Restore active access for ${confirmToggleUser?.email || ''}?`
        }
        confirmLabel={
          confirmToggleUser?.status === 'active' ? 'Deactivate Account' : 'Activate Account'
        }
        destructive={confirmToggleUser?.status === 'active'}
        busy={togglingStatus}
        onCancel={() => setConfirmToggleUser(null)}
        onConfirm={handleConfirmToggleStatus}
      />

      {/* Contextual Slide-Over Drawer for Adding Constituency or Booth */}
      <SlideOverDrawer
        open={geoDrawerMode !== null}
        onClose={() => setGeoDrawerMode(null)}
        title={geoDrawerMode === 'constituency' ? 'Register Constituency' : 'Register Polling Booth'}
        subtitle="Non-personal geographic hierarchy record stored in PostgreSQL"
        widthClass="max-w-md"
      >
        {geoDrawerMode === 'constituency' ? (
          <form onSubmit={handleCreateConstituency} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-mapu-text">Constituency Code</label>
              <input
                type="text"
                required
                placeholder="e.g. AC-02-PERNEM"
                value={cCode}
                onChange={(e) => setCCode(e.target.value)}
                className="mt-1.5 w-full rounded-md border border-mapu-border px-3 py-2 text-sm font-mono"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-mapu-text">Official Name</label>
              <input
                type="text"
                required
                placeholder="e.g. 2 - Pernem"
                value={cName}
                onChange={(e) => setCName(e.target.value)}
                className="mt-1.5 w-full rounded-md border border-mapu-border px-3 py-2 text-sm"
              />
            </div>
            <button
              type="submit"
              className="w-full py-2.5 rounded-md bg-mapu-navy text-white text-xs font-semibold hover:bg-mapu-secondary"
            >
              Save Constituency
            </button>
          </form>
        ) : (
          <form onSubmit={handleCreateBooth} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-mapu-text">Constituency</label>
              <select
                value={bConstituencyId}
                onChange={(e) => setBConstituencyId(e.target.value)}
                required
                className="mt-1.5 w-full rounded-md border border-mapu-border bg-white px-3 py-2 text-xs"
              >
                {constituencies.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.code} — {c.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-mapu-text">Booth Code</label>
              <input
                type="text"
                required
                placeholder="e.g. AC01-049"
                value={bCode}
                onChange={(e) => setBCode(e.target.value)}
                className="mt-1.5 w-full rounded-md border border-mapu-border px-3 py-2 text-sm font-mono"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-mapu-text">
                Official Polling-Station Name
              </label>
              <input
                type="text"
                required
                placeholder="Government Primary School..."
                value={bName}
                onChange={(e) => setBName(e.target.value)}
                className="mt-1.5 w-full rounded-md border border-mapu-border px-3 py-2 text-sm"
              />
            </div>
            <button
              type="submit"
              className="w-full py-2.5 rounded-md bg-mapu-navy text-white text-xs font-semibold hover:bg-mapu-secondary"
            >
              Save Booth
            </button>
          </form>
        )}
      </SlideOverDrawer>
    </div>
  );
}
