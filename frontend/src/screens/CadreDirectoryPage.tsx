'use client';

import React, { useCallback, useEffect, useState } from 'react';
import {
  ChevronLeft,
  ChevronRight,
  Download,
  RefreshCw,
  Search,
  ShieldCheck,
  Users,
} from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import { CadreWhatsAppLink } from '../components/cadres/CadreWhatsAppLink';
import { CadreDirectoryMapPanel } from '../components/geospatial/CadreDirectoryMapPanel';
import {
  KpiTile,
  PageHeader,
  StatusPill,
  TableSkeleton,
} from '../components/ui/EnterprisePrimitives';
import type { CadreDirectory, CadreMember } from '../types';

const PAGE_SIZE = 50;

function cadreInitials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return '?';
  if (parts.length === 1) return parts[0].slice(0, 1).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

interface CadreDirectoryPageProps {
  portal?: 'admin' | 'candidate';
}

export function CadreDirectoryPage({ portal = 'admin' }: CadreDirectoryPageProps = {}) {
  const isCandidatePortal = portal === 'candidate';
  const [directory, setDirectory] = useState<CadreDirectory | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<ApiError | null>(null);

  const [searchInput, setSearchInput] = useState('');
  const [searchQuery, setSearchQuery] = useState('');
  const [village, setVillage] = useState('all');
  const [boothId, setBoothId] = useState('');
  const [page, setPage] = useState(0);
  const [constituencyId, setConstituencyId] = useState<string | null>(null);

  const loadCadres = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const p = new URLSearchParams();
      if (searchQuery.trim()) p.set('q', searchQuery.trim());
      if (village && village !== 'all') p.set('village', village);
      if (boothId) p.set('booth_id', boothId);
      p.set('limit', String(PAGE_SIZE));
      p.set('offset', String(page * PAGE_SIZE));
      const res = await apiRequest<CadreDirectory>(`/cadres?${p.toString()}`);
      setDirectory(res);
      if (res.items.length > 0) {
        setConstituencyId(res.items[0].constituency_id);
      }
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err
          : new ApiError(0, 'UNEXPECTED_ERROR', 'Unable to load party cadre directory.')
      );
    } finally {
      setLoading(false);
    }
  }, [searchQuery, village, boothId, page]);

  useEffect(() => {
    loadCadres();
  }, [loadCadres]);

  const exportParams = new URLSearchParams();
  if (searchQuery.trim()) exportParams.set('q', searchQuery.trim());
  if (village && village !== 'all') exportParams.set('village', village);
  if (boothId) exportParams.set('booth_id', boothId);
  const exportUrl = `/api/v1/cadres/export.csv${exportParams.toString() ? `?${exportParams.toString()}` : ''}`;

  const totalPages = directory ? Math.max(1, Math.ceil(directory.total / PAGE_SIZE)) : 1;
  const rangeStart = directory && directory.total > 0 ? page * PAGE_SIZE + 1 : 0;
  const rangeEnd = directory
    ? Math.min(page * PAGE_SIZE + directory.items.length, directory.total)
    : 0;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow={
          isCandidatePortal
            ? 'Candidate Portal · Party Organisation'
            : 'Admin & Political Researcher · Restricted Directory'
        }
        title="Party Cadre Directory"
        subtitle={
          isCandidatePortal
            ? 'Party cadre members mapped to villages and polling booths across your authorised constituency. Search, filter, and export the directory for constituency coordination.'
            : 'Verified party cadre members organised by Village and Booth for internal coordination (Admin and Political Researcher access only).'
        }
        actions={
          <>
            <a
              href={exportUrl}
              className="h-9 inline-flex items-center gap-1.5 px-3 rounded-md border border-mapu-border bg-white text-xs font-semibold text-mapu-navy hover:bg-mapu-canvas"
            >
              <Download className="w-3.5 h-3.5" />
              <span>Export CSV</span>
            </a>
            <button
              type="button"
              onClick={loadCadres}
              disabled={loading}
              className="h-9 inline-flex items-center gap-1.5 px-3.5 rounded-md bg-mapu-navy text-xs font-semibold text-white hover:bg-mapu-secondary disabled:opacity-50"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
              <span>Refresh</span>
            </button>
          </>
        }
      />

      {isCandidatePortal && (
        <div className="rounded-lg border border-mapu-navy/15 bg-mapu-tint/60 px-3.5 py-2.5 text-[11.5px] text-mapu-navy flex items-start gap-2">
          <ShieldCheck className="w-4 h-4 shrink-0 mt-0.5" />
          <span>
            Read-only directory scoped to your authorised constituency. Contact details are shown
            for party cadre coordination only. Click a phone number to open WhatsApp with a
            pre-filled message.
          </span>
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-mapu-red/30 bg-red-50 px-4 py-3 text-xs text-mapu-red"
        >
          <div>
            <p className="font-semibold">Cadre directory could not be loaded.</p>
            <p className="mt-1">{error.message}</p>
            <p className="mt-1 font-mono text-[10px]">
              {error.code}
              {error.requestId ? ` · Request ID ${error.requestId}` : ''}
            </p>
          </div>
          <button
            type="button"
            onClick={loadCadres}
            disabled={loading}
            className="h-8 rounded border border-mapu-red/30 bg-white px-3 font-semibold disabled:opacity-50"
          >
            {loading ? 'Retrying…' : 'Try again'}
          </button>
        </div>
      )}

      {/* Summary KPIs */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <KpiTile
          label="Matching Cadres"
          value={directory?.total ?? 0}
          subtext="Party cadre members in current filter"
          accent="navy"
        />
        <KpiTile
          label="Villages Covered"
          value={directory?.villages.length ?? 0}
          subtext={directory?.villages.join(', ') || '—'}
          accent="gold"
        />
        <KpiTile
          label="Booths Covered"
          value={directory?.booths.length ?? 0}
          subtext={
            isCandidatePortal
              ? 'Mapped within your authorised constituency'
              : 'Mapped to official Mandrem booths'
          }
          accent="emerald"
        />
      </div>

      {/* Cadre Geospatial Presence Map */}
      <CadreDirectoryMapPanel
        constituencyId={constituencyId}
        selectedBoothId={boothId || null}
        onSelectBooth={(nextBoothId) => {
          setBoothId(nextBoothId || '');
          setPage(0);
        }}
        directoryLoading={loading && !directory}
      />

      {/* Filter & Table Panel */}
      <section className="mapu-panel overflow-hidden">
        <div className="p-4 border-b border-mapu-border space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Users className="w-4 h-4 text-mapu-navy" />
              <div>
                <h2 className="text-sm font-bold text-mapu-navy">
                  Cadre Roster ({directory?.total ?? 0})
                </h2>
                <p className="text-[11px] text-mapu-muted">
                  Name · Village · Phone / WhatsApp · Booth — click a phone number to open
                  WhatsApp with a pre-filled message.
                </p>
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                setPage(0);
                setSearchQuery(searchInput);
              }}
              className="flex items-center gap-1.5 flex-1 min-w-[220px] max-w-md"
            >
              <div className="relative flex-1">
                <Search className="w-3.5 h-3.5 text-mapu-muted absolute left-2.5 top-1/2 -translate-y-1/2" />
                <input
                  type="search"
                  value={searchInput}
                  onChange={(e) => setSearchInput(e.target.value)}
                  placeholder="Search by name, village, phone, or booth..."
                  className="h-9 w-full rounded-md border border-mapu-border bg-white pl-8 pr-3 text-xs text-mapu-text"
                />
              </div>
              <button
                type="submit"
                className="h-9 px-3 rounded-md bg-mapu-navy text-xs font-semibold text-white hover:bg-mapu-secondary"
              >
                Search
              </button>
            </form>

            <select
              aria-label="Filter by village"
              value={village}
              onChange={(e) => {
                setVillage(e.target.value);
                setPage(0);
              }}
              className="h-9 rounded-md border border-mapu-border bg-white px-2.5 text-xs text-mapu-text"
            >
              <option value="all">All Villages</option>
              {(directory?.villages ?? []).map((v) => (
                <option key={v} value={v}>
                  {v}
                </option>
              ))}
            </select>

            <select
              aria-label="Filter by booth"
              value={boothId}
              onChange={(e) => {
                setBoothId(e.target.value);
                setPage(0);
              }}
              className="h-9 rounded-md border border-mapu-border bg-white px-2.5 text-xs text-mapu-text max-w-[280px]"
            >
              <option value="">All Booths</option>
              {(directory?.booths ?? []).map((b) => (
                <option key={b.id} value={b.id}>
                  {b.label}
                </option>
              ))}
            </select>

            {(searchQuery || village !== 'all' || boothId) && (
              <button
                type="button"
                onClick={() => {
                  setSearchInput('');
                  setSearchQuery('');
                  setVillage('all');
                  setBoothId('');
                  setPage(0);
                }}
                className="h-9 px-2.5 rounded-md border border-mapu-border text-xs font-medium text-mapu-muted hover:text-mapu-navy"
              >
                Reset
              </button>
            )}
          </div>
        </div>

        {loading && !directory ? (
          <div className="p-4">
            <TableSkeleton rows={8} cols={5} />
          </div>
        ) : error ? null : !directory || directory.items.length === 0 ? (
          <div className="p-10 text-center text-xs text-mapu-muted">
            {isCandidatePortal && !searchQuery && village === 'all' && !boothId
              ? 'No party cadre records are available for your authorised constituency yet.'
              : 'No party cadre members match the current filters.'}
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="bg-mapu-canvas/80 border-b border-mapu-border text-[11px] font-semibold uppercase tracking-wide text-mapu-muted">
                  <th className="py-2.5 px-3 whitespace-nowrap">#</th>
                  <th className="py-2.5 px-3 whitespace-nowrap">Name</th>
                  <th className="py-2.5 px-3 whitespace-nowrap">Village</th>
                  <th className="py-2.5 px-3 whitespace-nowrap">Phone / WhatsApp</th>
                  <th className="py-2.5 px-3">Booth</th>
                </tr>
              </thead>
              <tbody
                className={`divide-y divide-mapu-border transition-opacity ${
                  loading ? 'opacity-60' : ''
                }`}
              >
                {directory.items.map((cm: CadreMember) => (
                  <tr
                    key={cm.id}
                    className="odd:bg-white even:bg-mapu-canvas/35 hover:bg-mapu-tint/50 transition-colors"
                  >
                    <td className="py-2.5 px-3 font-mono text-mapu-muted whitespace-nowrap">
                      {cm.serial_number}
                    </td>
                    <td className="py-2.5 px-3 whitespace-nowrap">
                      <div className="flex items-center gap-2.5">
                        <span
                          className="w-7 h-7 rounded-full bg-mapu-tint border border-mapu-navy/15 text-mapu-navy text-[10.5px] font-bold inline-flex items-center justify-center shrink-0"
                          aria-hidden="true"
                        >
                          {cadreInitials(cm.full_name)}
                        </span>
                        <span className="font-semibold text-mapu-navy">{cm.full_name}</span>
                      </div>
                    </td>
                    <td className="py-2.5 px-3 whitespace-nowrap">
                      <StatusPill label={cm.village} tone="navy" showDot={false} />
                    </td>
                    <td className="py-2.5 px-3 font-mono whitespace-nowrap">
                      <CadreWhatsAppLink
                        cadre={cm}
                        className="inline-flex items-center gap-1.5 text-mapu-text hover:text-emerald-800 hover:underline"
                        iconClassName="w-3 h-3 text-emerald-600"
                      />
                    </td>
                    <td className="py-2.5 px-3 max-w-[300px]">
                      <div
                        className="font-medium text-mapu-text truncate"
                        title={`${cm.booth_code} (Booth #${cm.booth_number}) — ${cm.booth_name}`}
                      >
                        {cm.booth_short}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {directory && directory.total > 0 && (
          <div className="px-4 py-3 border-t border-mapu-border bg-mapu-canvas/40 flex items-center justify-between text-xs text-mapu-muted">
            <span>
              Showing {rangeStart}–{rangeEnd} of {directory.total} cadres · Page {page + 1} of{' '}
              {totalPages}
            </span>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                disabled={page === 0}
                onClick={() => setPage((p) => Math.max(0, p - 1))}
                className="h-8 px-2.5 inline-flex items-center gap-1 rounded border border-mapu-border bg-white text-mapu-navy disabled:opacity-40"
              >
                <ChevronLeft className="w-3.5 h-3.5" />
                <span>Prev</span>
              </button>
              <button
                type="button"
                disabled={page + 1 >= totalPages}
                onClick={() => setPage((p) => p + 1)}
                className="h-8 px-2.5 inline-flex items-center gap-1 rounded border border-mapu-border bg-white text-mapu-navy disabled:opacity-40"
              >
                <span>Next</span>
                <ChevronRight className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
