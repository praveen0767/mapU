'use client';

import { useCallback, useDeferredValue, useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import {
  ArrowUpDown,
  BarChart3,
  ChevronLeft,
  ChevronRight,
  Download,
  MapPin,
  RefreshCw,
  Search,
  Users,
} from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import { GappaCharacter } from '../components/gappa/GappaCharacter';
import { useGappa } from '../components/gappa/GappaContext';
import { useLocale } from '../i18n';
import {
  Button,
  DataQualityBadge,
  EmptyStatePanel,
  ErrorStatePanel,
  MetricStrip,
  PageHeader,
  PaginationBar,
  SearchField,
  SlideOverDrawer,
  StatusPill,
  TableSkeleton,
} from '../components/ui/EnterprisePrimitives';
import type {
  BoothElectorList,
  BoothRegistryItem,
  BoothRegistryResponse,
  CommunityIssuesResponse,
  Constituency,
  OperationalCoverageResponse,
} from '../types';

type SortCol = 'code' | 'display_name' | 'elector_count';

export function BoothRegistryPage() {
  const { t } = useLocale();
  const { updatePageContext, setOpen: setGappaOpen } = useGappa();

  const [constituencies, setConstituencies] = useState<Constituency[]>([]);
  const [constituencyId, setConstituencyId] = useState('');
  const [search, setSearch] = useState('');
  const deferredSearch = useDeferredValue(search);
  const [statusFilter, setStatusFilter] = useState('');
  const [verificationFilter, setVerificationFilter] = useState('');
  const [sortCol, setSortCol] = useState<SortCol>('code');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('asc');
  const [offset, setOffset] = useState(0);
  const [registry, setRegistry] = useState<BoothRegistryResponse | null>(null);
  const [selectedBooth, setSelectedBooth] = useState<BoothRegistryItem | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Selected Booth: Voter List + Survey Intelligence
  const [electorList, setElectorList] = useState<BoothElectorList | null>(null);
  const [electorSearch, setElectorSearch] = useState('');
  const [electorPage, setElectorPage] = useState(0);
  const [electorLoading, setElectorLoading] = useState(false);
  const [boothCoverage, setBoothCoverage] = useState<OperationalCoverageResponse | null>(null);
  const [boothIssues, setBoothIssues] = useState<CommunityIssuesResponse | null>(null);

  useEffect(() => {
    apiRequest<Constituency[]>('/constituencies')
      .then((cRes) => {
        setConstituencies(cRes);
        const mandrem = cRes.find((c) => c.code.toUpperCase().startsWith('AC-01'));
        if (mandrem) setConstituencyId(mandrem.id);
      })
      .catch(() => {
        // handled by registry fetch
      });
  }, []);

  const loadRegistry = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams({ limit: '25', offset: String(offset) });
      if (constituencyId) params.set('constituency_id', constituencyId);
      if (deferredSearch.trim()) params.set('q', deferredSearch.trim());
      if (statusFilter) params.set('status', statusFilter);
      if (verificationFilter) params.set('verification', verificationFilter);
      const res = await apiRequest<BoothRegistryResponse>(
        `/intelligence/booth-registry?${params.toString()}`
      );
      setRegistry(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to load booth registry.');
    } finally {
      setLoading(false);
    }
  }, [constituencyId, deferredSearch, statusFilter, verificationFilter, offset]);

  useEffect(() => {
    loadRegistry();
  }, [loadRegistry]);

  useEffect(() => {
    const activeConst = constituencies.find((c) => c.id === constituencyId);
    updatePageContext({
      route: '/booths',
      module: 'booths',
      constituency_id: constituencyId || null,
      booth_id: selectedBooth?.booth_id || null,
      scope_label: selectedBooth?.code || activeConst?.code || null,
    });
  }, [constituencyId, constituencies, selectedBooth, updatePageContext]);

  useEffect(() => {
    if (!selectedBooth) {
      setElectorList(null);
      setBoothCoverage(null);
      setBoothIssues(null);
      return;
    }
    setElectorLoading(true);
    const p = new URLSearchParams({ limit: '15', offset: String(electorPage * 15) });
    if (electorSearch.trim()) p.set('q', electorSearch.trim());
    Promise.all([
      apiRequest<BoothElectorList>(`/booths/${selectedBooth.booth_id}/electors?${p.toString()}`).catch(() => null),
      apiRequest<OperationalCoverageResponse>(
        `/intelligence/operational-coverage?booth_id=${selectedBooth.booth_id}`
      ).catch(() => null),
      apiRequest<CommunityIssuesResponse>(
        `/intelligence/community-issues?booth_id=${selectedBooth.booth_id}`
      ).catch(() => null),
    ])
      .then(([elRes, covRes, issRes]) => {
        setElectorList(elRes);
        setBoothCoverage(covRes);
        setBoothIssues(issRes);
      })
      .finally(() => setElectorLoading(false));
  }, [selectedBooth, electorPage, electorSearch]);

  const sortedItems = useMemo(() => {
    const list = [...(registry?.items || [])];
    list.sort((a, b) => {
      let cmp = 0;
      if (sortCol === 'elector_count') {
        cmp = (a.elector_count ?? 0) - (b.elector_count ?? 0);
      } else if (sortCol === 'display_name') {
        cmp = (a.booth_short || a.display_name).localeCompare(b.booth_short || b.display_name);
      } else {
        cmp = a.code.localeCompare(b.code);
      }
      return sortDir === 'asc' ? cmp : -cmp;
    });
    return list;
  }, [registry, sortCol, sortDir]);

  const toggleSort = (col: SortCol) => {
    if (sortCol === col) {
      setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortCol(col);
      setSortDir(col === 'elector_count' ? 'desc' : 'asc');
    }
  };

  const handleExportCsv = () => {
    if (!sortedItems.length) return;
    const headers = [
      'Booth Code',
      'Short Booth Address',
      'Official Polling Station',
      'Constituency',
      'Electors',
      'Verification',
      'Coordinates',
      'Status',
    ];
    const escapeCell = (v: string | number) => `"${String(v).replace(/"/g, '""')}"`;
    const rows = sortedItems.map((b) =>
      [
        b.code,
        b.booth_short || b.display_name,
        b.display_name,
        b.constituency_code,
        b.elector_count ?? 0,
        b.verification_status,
        b.coordinate_status,
        b.status,
      ]
        .map(escapeCell)
        .join(',')
    );
    const csv = [headers.join(','), ...rows].join('\n');
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `mapu-booth-registry-page-${Math.floor(offset / 25) + 1}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const openBooth = (b: BoothRegistryItem) => {
    setElectorPage(0);
    setElectorSearch('');
    setSelectedBooth(b);
  };

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Authoritative Polling-Station Directory"
        title={t('nav.boothRegistry')}
        subtitle="Server-paginated, source-attributed polling-station registry from PostgreSQL with verified elector totals and booth-level intelligence drill-down."
        actions={
          <>
            <Button
              variant="secondary"
              onClick={handleExportCsv}
              disabled={!sortedItems.length}
              leftIcon={<Download className="w-3.5 h-3.5" />}
            >
              Export CSV
            </Button>
            <Link href="/geospatial" className="mapu-btn-secondary">
              <MapPin className="w-3.5 h-3.5" />
              <span>Map Explorer</span>
            </Link>
            <Button
              variant="primary"
              loading={loading}
              onClick={loadRegistry}
              leftIcon={<RefreshCw className="w-3.5 h-3.5" />}
            >
              {t('common.refresh')}
            </Button>
          </>
        }
      />

      {error && <ErrorStatePanel message={error} onRetry={loadRegistry} />}

      {/* Compact Hairline-Separated Summary Strip */}
      <MetricStrip
        items={[
          {
            label: 'Total Registered Booths',
            value: String(registry?.summary.total ?? 0),
            subtext: `${registry?.summary.active ?? 0} active stations`,
            tone: 'navy',
          },
          {
            label: 'Source-Referenced',
            value: String(registry?.summary.with_source_reference ?? 0),
            subtext: `${registry?.summary.without_source_reference ?? 0} unreferenced`,
            tone: 'emerald',
          },
          {
            label: 'Verified GPS Registry',
            value:
              (registry?.summary.with_verified_coordinates ?? 0) > 0
                ? String(registry?.summary.with_verified_coordinates)
                : t('common.unavailable'),
            subtext: `${registry?.summary.without_verified_coordinates ?? 0} awaiting GPS sync`,
            tone: (registry?.summary.with_verified_coordinates ?? 0) > 0 ? 'emerald' : 'gold',
          },
          {
            label: 'Booth-Level Electors',
            value:
              (registry?.summary.total_electors ?? 0) > 0
                ? (registry?.summary.total_electors ?? 0).toLocaleString()
                : t('common.unavailable'),
            subtext:
              (registry?.summary.total_electors ?? 0) > 0
                ? 'Loaded in PostgreSQL'
                : 'Constituency aggregate only',
            tone: (registry?.summary.total_electors ?? 0) > 0 ? 'emerald' : 'slate',
          },
          {
            label: 'Page Scope',
            value: `${sortedItems.length} shown`,
            subtext: `of ${registry?.total ?? 0} matching booths`,
            tone: 'navy',
          },
        ]}
      />

      {/* Filter Toolbar + Responsive Registry Table / Mobile List */}
      <section className="mapu-panel overflow-hidden">
        <div className="px-4 py-3 border-b border-mapu-border bg-white flex flex-col lg:flex-row lg:items-center justify-between gap-2.5">
          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label={t('common.constituency')}
              value={constituencyId}
              onChange={(e) => {
                setOffset(0);
                setConstituencyId(e.target.value);
              }}
              className="mapu-select h-8 text-xs font-semibold text-mapu-navy"
            >
              <option value="">{t('common.allAuthorised')}</option>
              {constituencies.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.code} — {c.name}
                </option>
              ))}
            </select>

            <select
              aria-label="Verification filter"
              value={verificationFilter}
              onChange={(e) => {
                setOffset(0);
                setVerificationFilter(e.target.value);
              }}
              className="mapu-select h-8 text-xs"
            >
              <option value="">All verification states</option>
              <option value="source_referenced">Source referenced</option>
              <option value="unreferenced">Unreferenced</option>
            </select>

            <select
              aria-label="Status filter"
              value={statusFilter}
              onChange={(e) => {
                setOffset(0);
                setStatusFilter(e.target.value);
              }}
              className="mapu-select h-8 text-xs"
            >
              <option value="">All statuses</option>
              <option value="active">Active</option>
              <option value="inactive">Inactive</option>
            </select>
          </div>

          <SearchField
            value={search}
            onChange={(v) => {
              setOffset(0);
              setSearch(v);
            }}
            placeholder={t('admin.registrySearch')}
            ariaLabel="Search booth code or polling station"
            className="w-full lg:w-72"
          />
        </div>

        {loading && !registry ? (
          <TableSkeleton rows={8} cols={6} />
        ) : sortedItems.length === 0 ? (
          <div className="p-6">
            <EmptyStatePanel
              title="No matching polling stations"
              description="Adjust your constituency filter or search query to inspect registered booths."
              action={
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => {
                    setSearch('');
                    setStatusFilter('');
                    setVerificationFilter('');
                    setOffset(0);
                  }}
                >
                  Clear filters
                </Button>
              }
            />
          </div>
        ) : (
          <>
            {/* Desktop Sticky-Header Table */}
            <div className="hidden md:block overflow-x-auto max-h-[640px]">
              <table className="w-full text-left border-collapse">
                <thead className="sticky top-0 z-10">
                  <tr>
                    <th className="mapu-table-th">
                      <button
                        type="button"
                        onClick={() => toggleSort('code')}
                        className="inline-flex items-center gap-1 hover:text-mapu-navy uppercase"
                      >
                        <span>Booth Code</span>
                        <ArrowUpDown className="w-3 h-3" />
                      </button>
                    </th>
                    <th className="mapu-table-th">
                      <button
                        type="button"
                        onClick={() => toggleSort('display_name')}
                        className="inline-flex items-center gap-1 hover:text-mapu-navy uppercase"
                      >
                        <span>Short Booth Address</span>
                        <ArrowUpDown className="w-3 h-3" />
                      </button>
                    </th>
                    <th className="mapu-table-th text-right">
                      <button
                        type="button"
                        onClick={() => toggleSort('elector_count')}
                        className="inline-flex items-center gap-1 hover:text-mapu-navy uppercase"
                      >
                        <span>Electors</span>
                        <ArrowUpDown className="w-3 h-3" />
                      </button>
                    </th>
                    <th className="mapu-table-th">Constituency</th>
                    <th className="mapu-table-th">Verification</th>
                    <th className="mapu-table-th">Coordinates</th>
                    <th className="mapu-table-th">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-mapu-border">
                  {sortedItems.map((b) => (
                    <tr
                      key={b.booth_id}
                      onClick={() => openBooth(b)}
                      tabIndex={0}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter' || e.key === ' ') {
                          e.preventDefault();
                          openBooth(b);
                        }
                      }}
                      className="hover:bg-mapu-tint/45 cursor-pointer transition-colors focus-visible:bg-mapu-tint/60 focus-visible:outline-none"
                    >
                      <td className="mapu-table-td font-mono text-xs font-bold text-mapu-navy">
                        {b.code}
                      </td>
                      <td className="mapu-table-td text-[13px] font-medium text-mapu-text max-w-[320px]">
                        <div className="truncate" title={b.display_name}>
                          {b.booth_short || b.display_name}
                        </div>
                      </td>
                      <td className="mapu-table-td text-right font-mono text-xs font-bold text-mapu-navy tabular-nums">
                        {(b.elector_count ?? 0).toLocaleString()}
                      </td>
                      <td className="mapu-table-td font-mono text-[11.5px] text-mapu-muted">
                        {b.constituency_code}
                      </td>
                      <td className="mapu-table-td">
                        <DataQualityBadge
                          state={
                            b.verification_status === 'source_referenced'
                              ? 'source_referenced'
                              : 'unverified'
                          }
                        />
                      </td>
                      <td className="mapu-table-td">
                        <DataQualityBadge state={b.coordinate_status} />
                      </td>
                      <td className="mapu-table-td">
                        <StatusPill
                          label={b.status}
                          tone={b.status === 'active' ? 'emerald' : 'slate'}
                        />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Mobile Structured Card List (zero sideways scrolling) */}
            <div className="md:hidden divide-y divide-mapu-border">
              {sortedItems.map((b) => (
                <button
                  key={b.booth_id}
                  type="button"
                  onClick={() => openBooth(b)}
                  className="w-full text-left p-4 space-y-2 hover:bg-mapu-canvas/60 active:bg-mapu-tint/50 transition-colors"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs font-bold text-mapu-navy">{b.code}</span>
                    <StatusPill
                      label={b.status}
                      tone={b.status === 'active' ? 'emerald' : 'slate'}
                    />
                  </div>
                  <div className="text-[13.5px] font-medium text-mapu-text leading-snug break-words">
                    {b.booth_short || b.display_name}
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-[11px] text-mapu-muted">
                    <span className="font-mono font-semibold text-mapu-navy tabular-nums">
                      {(b.elector_count ?? 0).toLocaleString()} electors
                    </span>
                    <div className="flex items-center gap-1.5">
                      <DataQualityBadge
                        state={
                          b.verification_status === 'source_referenced'
                            ? 'source_referenced'
                            : 'unverified'
                        }
                      />
                    </div>
                  </div>
                </button>
              ))}
            </div>
          </>
        )}

        {registry && (
          <PaginationBar
            total={registry.total}
            limit={25}
            offset={offset}
            onChangeOffset={setOffset}
            itemLabel="booths"
          />
        )}
      </section>

      {/* Booth Detail SlideOverDrawer */}
      <SlideOverDrawer
        open={Boolean(selectedBooth)}
        onClose={() => setSelectedBooth(null)}
        title={selectedBooth?.code || ''}
        subtitle={selectedBooth?.display_name}
        footer={
          selectedBooth && (
            <Button
              variant="primary"
              onClick={() => {
                setSelectedBooth(null);
                setGappaOpen(true);
              }}
              leftIcon={<GappaCharacter size={18} state="idle" decorative />}
            >
              {t('geospatial.askGappaBooth')}
            </Button>
          )
        }
      >
        {selectedBooth && (
          <div className="space-y-5 text-xs">
            <div className="flex flex-wrap gap-2">
              <DataQualityBadge
                state={
                  selectedBooth.verification_status === 'source_referenced'
                    ? 'source_referenced'
                    : 'unverified'
                }
              />
              <DataQualityBadge
                state={selectedBooth.coordinate_status}
                label={
                  selectedBooth.coordinate_status === 'verified'
                    ? 'Coordinates Verified'
                    : 'Coordinates Unavailable'
                }
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              {[
                ['Booth Code', selectedBooth.code],
                ['Constituency', selectedBooth.constituency_code],
                ['Electors Loaded', String((selectedBooth.elector_count ?? 0).toLocaleString())],
                ['Status', selectedBooth.status],
              ].map(([k, v]) => (
                <div key={k} className="rounded-md border border-mapu-border bg-mapu-canvas/50 p-2.5">
                  <div className="text-[10px] font-semibold uppercase tracking-wide text-mapu-muted">
                    {k}
                  </div>
                  <div className="font-mono text-xs font-semibold text-mapu-navy mt-0.5">{v}</div>
                </div>
              ))}
              <div className="sm:col-span-2 rounded-md border border-mapu-border bg-mapu-canvas/50 p-2.5">
                <div className="text-[10px] font-semibold uppercase tracking-wide text-mapu-muted">
                  Short Booth Address
                </div>
                <div className="text-xs font-medium text-mapu-navy mt-0.5 break-words">
                  {selectedBooth.booth_short || selectedBooth.display_name}
                </div>
              </div>
              <div className="sm:col-span-2 rounded-md border border-mapu-border bg-mapu-canvas/50 p-2.5">
                <div className="text-[10px] font-semibold uppercase tracking-wide text-mapu-muted">
                  Official Polling Station
                </div>
                <div className="text-xs text-mapu-text mt-0.5 break-words">
                  {selectedBooth.display_name}
                </div>
              </div>
            </div>

            {/* Survey Intelligence Section */}
            <div className="rounded-lg border border-mapu-border p-3.5 space-y-2.5 bg-white">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-1.5 font-bold uppercase tracking-wide text-mapu-navy text-[11px]">
                  <BarChart3 className="w-3.5 h-3.5" />
                  <span>Survey Intelligence ({selectedBooth.code})</span>
                </div>
                <Link
                  href="/intelligence"
                  className="text-[11px] font-semibold text-mapu-navy hover:underline"
                >
                  Full Dashboard →
                </Link>
              </div>
              {boothCoverage && boothCoverage.summary_metrics.length > 0 ? (
                <div className="grid grid-cols-2 gap-2">
                  {boothCoverage.summary_metrics.slice(0, 4).map((m) => (
                    <div
                      key={m.metric_id}
                      className="rounded-md border border-mapu-border bg-mapu-canvas/50 p-2.5"
                    >
                      <div className="text-[10px] text-mapu-muted truncate" title={m.definition}>
                        {m.metric_id.replace(/_/g, ' ')}
                      </div>
                      <div className="font-mono font-bold text-mapu-navy mt-0.5 tabular-nums">
                        {m.suppressed
                          ? 'Suppressed'
                          : m.ratio !== null
                            ? `${(m.ratio * 100).toFixed(1)}% (${m.numerator}/${m.denominator})`
                            : m.numerator !== null
                              ? String(m.numerator)
                              : 'N/A'}
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-mapu-muted">
                  No completed survey intelligence metrics recorded for {selectedBooth.code} yet.
                </p>
              )}

              {boothIssues && boothIssues.items.length > 0 && (
                <div className="space-y-1.5 pt-2 border-t border-mapu-border">
                  <div className="text-[10px] font-semibold uppercase text-mapu-muted">
                    Top Community Issues
                  </div>
                  {boothIssues.items.slice(0, 1).map((q) => (
                    <div key={q.question_id} className="space-y-1">
                      <div className="font-medium text-mapu-text">{q.prompt_text}</div>
                      {q.categories
                        .filter((c) => !c.suppressed && (c.count ?? 0) > 0)
                        .slice(0, 3)
                        .map((c) => (
                          <div
                            key={c.category_code}
                            className="flex items-center justify-between text-[11px]"
                          >
                            <span>{c.category_label}</span>
                            <span className="font-mono font-bold text-mapu-navy">
                              {c.count} ({c.share !== null ? `${(c.share * 100).toFixed(0)}%` : '—'})
                            </span>
                          </div>
                        ))}
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Booth Voter List (Name + Short Address) */}
            <div className="rounded-lg border border-mapu-border p-3.5 space-y-2.5 bg-white">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-1.5 font-bold uppercase tracking-wide text-mapu-navy text-[11px]">
                  <Users className="w-3.5 h-3.5" />
                  <span>
                    Voter List (
                    {electorList?.total_electors?.toLocaleString() ??
                      selectedBooth.elector_count ??
                      0}
                    )
                  </span>
                </div>
                <Link
                  href={`/admin/operations/booths/${selectedBooth.booth_id}`}
                  className="text-[11px] font-semibold text-mapu-navy hover:underline"
                >
                  Operations View →
                </Link>
              </div>

              <div className="relative">
                <Search className="w-3.5 h-3.5 text-mapu-muted absolute left-2.5 top-1/2 -translate-y-1/2" />
                <input
                  type="search"
                  value={electorSearch}
                  onChange={(e) => {
                    setElectorPage(0);
                    setElectorSearch(e.target.value);
                  }}
                  placeholder="Search voter name or address..."
                  className="w-full h-8 pl-8 pr-2.5 rounded-md border border-mapu-border text-xs focus:border-mapu-navy focus:outline-none"
                />
              </div>

              {electorLoading && !electorList ? (
                <p className="text-mapu-muted">Loading voter list...</p>
              ) : !electorList || electorList.items.length === 0 ? (
                <p className="text-mapu-muted">No matching voters in this booth.</p>
              ) : (
                <>
                  <div className="divide-y divide-mapu-border border border-mapu-border rounded-md overflow-hidden">
                    {electorList.items.map((el) => (
                      <div key={el.elector_id} className="p-2.5 flex items-start justify-between gap-2 bg-white">
                        <div className="min-w-0">
                          <div className="font-semibold text-mapu-navy truncate">
                            #{el.serial_number} · {el.full_name}
                          </div>
                          <div className="text-[11px] text-mapu-muted truncate" title={el.address}>
                            {el.short_address}
                          </div>
                        </div>
                        <StatusPill
                          label={el.checkin_status.replace(/_/g, ' ')}
                          tone={
                            el.checkin_status === 'completed' ||
                            el.checkin_status === 'visit_2_completed'
                              ? 'emerald'
                              : 'slate'
                          }
                        />
                      </div>
                    ))}
                  </div>
                  <div className="flex items-center justify-between text-[11px] text-mapu-muted pt-1">
                    <span className="font-mono">
                      Page {electorPage + 1} of {Math.max(1, Math.ceil(electorList.total / 15))}
                    </span>
                    <div className="flex gap-1.5">
                      <button
                        type="button"
                        disabled={electorPage === 0}
                        onClick={() => setElectorPage((p) => Math.max(0, p - 1))}
                        className="px-2 py-1 rounded border border-mapu-border bg-white text-mapu-navy disabled:opacity-40 inline-flex items-center gap-0.5"
                      >
                        <ChevronLeft className="w-3 h-3" />
                        <span>Prev</span>
                      </button>
                      <button
                        type="button"
                        disabled={(electorPage + 1) * 15 >= electorList.total}
                        onClick={() => setElectorPage((p) => p + 1)}
                        className="px-2 py-1 rounded border border-mapu-border bg-white text-mapu-navy disabled:opacity-40 inline-flex items-center gap-0.5"
                      >
                        <span>Next</span>
                        <ChevronRight className="w-3 h-3" />
                      </button>
                    </div>
                  </div>
                </>
              )}
            </div>
          </div>
        )}
      </SlideOverDrawer>
    </div>
  );
}
