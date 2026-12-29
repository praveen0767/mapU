'use client';

import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  ChevronLeft,
  ChevronRight,
  Download,
  MapPin,
  MessageCircle,
  Phone,
  RefreshCw,
  Search,
  ShieldCheck,
  Users,
  X,
} from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import { CadreDirectoryMapPanel } from '../components/geospatial/CadreDirectoryMapPanel';
import { StatusPill, TableSkeleton } from '../components/ui/EnterprisePrimitives';
import { buildCadreWhatsAppUrl } from '../lib/cadreWhatsApp';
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
  const [selectedCadre, setSelectedCadre] = useState<CadreMember | null>(null);
  const [locatedBoothCode, setLocatedBoothCode] = useState<string | null>(null);
  const [constituencyId, setConstituencyId] = useState<string | null>(null);
  const [rightTab, setRightTab] = useState<'map' | 'booths'>('map');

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
    void loadCadres();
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

  const boothGroups = useMemo(() => {
    if (!directory) return [];
    const map = new Map<
      string,
      { booth_code: string; booth_id: string | null; booth_short: string; members: CadreMember[] }
    >();
    for (const item of directory.items) {
      const key = item.booth_code || 'Unmapped';
      const existing = map.get(key);
      if (existing) {
        existing.members.push(item);
      } else {
        map.set(key, {
          booth_code: key,
          booth_id: item.booth_id ?? null,
          booth_short: item.booth_short || key,
          members: [item],
        });
      }
    }
    return Array.from(map.values()).sort((a, b) => a.booth_code.localeCompare(b.booth_code));
  }, [directory]);

  const selectedCadreWhatsAppUrl = selectedCadre ? buildCadreWhatsAppUrl(selectedCadre) : null;

  const handleLocateBooth = (boothCode: string) => {
    setLocatedBoothCode(boothCode);
    setRightTab('booths');
    setSelectedCadre(null);
  };

  return (
    <div className="xl:h-[calc(100vh-88px)] xl:overflow-hidden flex flex-col gap-3">
      {/* Glassmorphic Command Header */}
      <header className="shrink-0 rounded-xl border border-mapu-border bg-white/85 backdrop-blur-md px-4 py-2.5 shadow-xs flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3 min-w-0">
          <div className="w-9 h-9 rounded-lg bg-mapu-navy text-white flex items-center justify-center shrink-0">
            <Users className="w-4 h-4" />
          </div>
          <div className="min-w-0">
            <div className="text-[10px] font-bold uppercase tracking-wider text-mapu-muted">
              {isCandidatePortal
                ? 'Candidate Portal · Party Organisation'
                : 'Admin & Political Researcher · Restricted Directory'}
            </div>
            <h1 className="text-base font-bold text-mapu-navy truncate">Party Cadre Directory</h1>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {directory && (
            <div className="hidden md:flex items-center gap-1.5 text-xs">
              <span className="rounded-lg border border-mapu-border bg-mapu-canvas px-2.5 py-1 font-semibold text-mapu-navy">
                {directory.total} Cadres
              </span>
              <span className="rounded-lg border border-mapu-border bg-mapu-canvas px-2.5 py-1 font-semibold text-mapu-navy">
                {directory.villages.length} Villages
              </span>
              <span className="rounded-lg border border-mapu-border bg-mapu-canvas px-2.5 py-1 font-semibold text-mapu-navy">
                {directory.booths.length} Booths
              </span>
            </div>
          )}
          <a
            href={exportUrl}
            className="inline-flex items-center gap-1.5 rounded-lg border border-mapu-border bg-white px-3 py-1.5 text-xs font-semibold text-mapu-navy hover:bg-mapu-canvas transition-colors"
          >
            <Download className="w-3.5 h-3.5" />
            Export CSV
          </a>
          <button
            type="button"
            onClick={() => void loadCadres()}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-lg bg-mapu-navy px-3 py-1.5 text-xs font-semibold text-white hover:bg-mapu-navy/90 disabled:opacity-50 transition-colors"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>
      </header>

      {error && (
        <div
          role="alert"
          className="shrink-0 rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs text-rose-800 flex items-center justify-between gap-2"
        >
          <span>{error.message}</span>
          <button type="button" onClick={() => void loadCadres()} className="font-bold underline">
            Retry
          </button>
        </div>
      )}

      {/* Split-Screen Command Body */}
      <div className="flex-1 min-h-0 grid grid-cols-1 xl:grid-cols-[420px_1fr] gap-3">
        {/* Left: Compact Scrollable Cadre Side Panel */}
        <aside className="flex flex-col min-h-[460px] xl:min-h-0 rounded-xl border border-mapu-border bg-white/95 backdrop-blur-md shadow-xs overflow-hidden">
          <div className="p-3 border-b border-mapu-border space-y-2 bg-mapu-canvas/60">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                setPage(0);
                setSearchQuery(searchInput);
              }}
              className="flex items-center gap-1.5"
            >
              <div className="relative flex-1">
                <Search className="w-3.5 h-3.5 text-mapu-muted absolute left-2.5 top-1/2 -translate-y-1/2" />
                <input
                  type="search"
                  value={searchInput}
                  onChange={(e) => setSearchInput(e.target.value)}
                  placeholder="Search name, phone, booth…"
                  className="w-full rounded-lg border border-mapu-border bg-white pl-8 pr-2.5 py-1.5 text-xs text-mapu-navy focus:border-mapu-navy focus:outline-none"
                />
              </div>
              <button
                type="submit"
                className="rounded-lg bg-mapu-navy px-3 py-1.5 text-xs font-semibold text-white"
              >
                Go
              </button>
            </form>

            <div className="grid grid-cols-2 gap-1.5">
              <select
                value={village}
                onChange={(e) => {
                  setPage(0);
                  setVillage(e.target.value);
                }}
                className="rounded-lg border border-mapu-border bg-white px-2 py-1.5 text-xs text-mapu-navy"
              >
                <option value="all">All Villages</option>
                {directory?.villages.map((v) => (
                  <option key={v} value={v}>
                    {v}
                  </option>
                ))}
              </select>

              <select
                value={boothId}
                onChange={(e) => {
                  setPage(0);
                  setBoothId(e.target.value);
                }}
                className="rounded-lg border border-mapu-border bg-white px-2 py-1.5 text-xs text-mapu-navy"
              >
                <option value="">All Booths</option>
                {directory?.booths.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="flex-1 min-h-0 overflow-y-auto divide-y divide-mapu-border">
            {loading && !directory ? (
              <div className="p-3">
                <TableSkeleton rows={6} />
              </div>
            ) : !directory || directory.items.length === 0 ? (
              <div className="p-6 text-center text-xs text-mapu-muted">
                No cadre members match the current filter.
              </div>
            ) : (
              directory.items.map((member) => {
                const isSelected = selectedCadre?.id === member.id;
                const whatsAppUrl = buildCadreWhatsAppUrl(member);
                return (
                  <div
                    key={member.id}
                    onClick={() => setSelectedCadre(member)}
                    className={`p-2.5 flex items-center justify-between gap-2 cursor-pointer transition-colors ${
                      isSelected ? 'bg-mapu-navy/5' : 'hover:bg-mapu-canvas/70'
                    }`}
                  >
                    <div className="flex items-center gap-2.5 min-w-0">
                      <div className="w-8 h-8 rounded-full bg-mapu-navy/10 text-mapu-navy text-xs font-bold flex items-center justify-center shrink-0">
                        {cadreInitials(member.full_name)}
                      </div>
                      <div className="min-w-0">
                        <div className="text-xs font-bold text-mapu-navy truncate">
                          {member.full_name}
                        </div>
                        <div className="text-[11px] text-mapu-muted truncate">
                          {member.village} ·{' '}
                          <span className="font-mono font-semibold text-mapu-navy">
                            {member.booth_code || 'Unmapped'}
                          </span>
                        </div>
                      </div>
                    </div>

                    <div
                      className="flex items-center gap-1 shrink-0"
                      onClick={(e) => e.stopPropagation()}
                    >
                      <StatusPill tone="emerald" label="Active" />
                      {member.phone_number && whatsAppUrl && (
                        <a
                          href={whatsAppUrl}
                          target="_blank"
                          rel="noopener noreferrer"
                          title={`WhatsApp ${member.full_name} (${member.phone_number})`}
                          aria-label={`Send WhatsApp message to ${member.full_name} at ${member.phone_number}`}
                          className="p-1.5 rounded-lg border border-mapu-border bg-white text-emerald-700 hover:bg-emerald-50"
                        >
                          <MessageCircle className="w-3.5 h-3.5" />
                        </a>
                      )}
                      {member.booth_code && (
                        <button
                          type="button"
                          title={`Locate ${member.booth_code}`}
                          onClick={() => handleLocateBooth(member.booth_code)}
                          className="p-1.5 rounded-lg border border-mapu-border bg-white text-mapu-navy hover:bg-mapu-canvas"
                        >
                          <MapPin className="w-3.5 h-3.5" />
                        </button>
                      )}
                    </div>
                  </div>
                );
              })
            )}
          </div>

          {/* Pagination Footer */}
          <div className="p-2.5 border-t border-mapu-border bg-mapu-canvas/60 flex items-center justify-between text-[11px] text-mapu-muted">
            <span>
              {rangeStart}–{rangeEnd} of {directory?.total ?? 0}
            </span>
            <div className="flex items-center gap-1">
              <button
                type="button"
                disabled={page === 0}
                onClick={() => setPage((p) => Math.max(0, p - 1))}
                className="p-1 rounded border border-mapu-border bg-white disabled:opacity-40"
              >
                <ChevronLeft className="w-3.5 h-3.5" />
              </button>
              <span className="px-1.5 font-semibold text-mapu-navy">
                {page + 1}/{totalPages}
              </span>
              <button
                type="button"
                disabled={page + 1 >= totalPages}
                onClick={() => setPage((p) => p + 1)}
                className="p-1 rounded border border-mapu-border bg-white disabled:opacity-40"
              >
                <ChevronRight className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        </aside>

        {/* Right: Geospatial Map & Booth Coverage Command Grid */}
        <section className="relative min-h-[360px] xl:min-h-0 rounded-xl border border-mapu-border bg-white shadow-xs flex flex-col overflow-hidden">
          <div className="px-4 py-2.5 border-b border-mapu-border bg-mapu-canvas/50 flex flex-wrap items-center justify-between gap-2">
            <div
              role="tablist"
              aria-label="Cadre coverage views"
              className="inline-flex items-center gap-0.5 rounded-lg border border-mapu-border bg-white p-0.5"
            >
              <button
                type="button"
                role="tab"
                aria-selected={rightTab === 'map'}
                onClick={() => setRightTab('map')}
                className={`inline-flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-xs font-semibold transition-colors ${
                  rightTab === 'map'
                    ? 'bg-mapu-navy text-white shadow-xs'
                    : 'text-mapu-navy hover:bg-mapu-canvas'
                }`}
              >
                <MapPin className="w-3.5 h-3.5" />
                Geospatial Map
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={rightTab === 'booths'}
                onClick={() => setRightTab('booths')}
                className={`inline-flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-xs font-semibold transition-colors ${
                  rightTab === 'booths'
                    ? 'bg-mapu-navy text-white shadow-xs'
                    : 'text-mapu-navy hover:bg-mapu-canvas'
                }`}
              >
                <ShieldCheck className="w-3.5 h-3.5" />
                Booth Coverage ({boothGroups.length})
              </button>
            </div>
            {locatedBoothCode && (
              <button
                type="button"
                onClick={() => setLocatedBoothCode(null)}
                className="text-[11px] font-semibold text-mapu-navy underline"
              >
                Clear highlight ({locatedBoothCode})
              </button>
            )}
          </div>

          {rightTab === 'map' ? (
            <div className="flex-1 min-h-0 overflow-y-auto p-3">
              <CadreDirectoryMapPanel
                constituencyId={constituencyId}
                selectedBoothId={boothId || null}
                onSelectBooth={(nextBoothId) => {
                  setBoothId(nextBoothId || '');
                  setPage(0);
                  setSelectedCadre(null);
                }}
                directoryLoading={loading && !directory}
              />
            </div>
          ) : (
            <>
              <div className="px-4 py-2 border-b border-mapu-border bg-white">
                <span className="text-[11px] font-bold uppercase tracking-wide text-mapu-muted">
                  Booth-Wise Cadre Coverage ({boothGroups.length} booths)
                </span>
              </div>
              <div className="flex-1 min-h-0 overflow-y-auto p-4 grid grid-cols-1 md:grid-cols-2 2xl:grid-cols-3 gap-3 content-start">
                {boothGroups.map((grp) => {
                  const isHighlighted = locatedBoothCode === grp.booth_code;
                  return (
                    <div
                      key={grp.booth_code}
                      className={`rounded-xl border p-3 space-y-2 transition-all ${
                        isHighlighted
                          ? 'border-mapu-navy ring-2 ring-mapu-navy/20 bg-mapu-navy/5'
                          : 'border-mapu-border bg-white hover:border-mapu-navy/40'
                      }`}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <div className="text-xs font-mono font-bold text-mapu-navy">
                            {grp.booth_code}
                          </div>
                          <div className="text-[11px] text-mapu-muted truncate">
                            {grp.booth_short}
                          </div>
                        </div>
                        <span className="shrink-0 rounded-full bg-mapu-navy text-white px-2 py-0.5 text-[10px] font-bold">
                          {grp.members.length}
                        </span>
                      </div>
                      <div className="flex flex-wrap gap-1">
                        {grp.members.slice(0, 4).map((m) => (
                          <button
                            key={m.id}
                            type="button"
                            onClick={() => setSelectedCadre(m)}
                            className="rounded-md border border-mapu-border bg-mapu-canvas px-2 py-0.5 text-[11px] font-medium text-mapu-navy hover:bg-white truncate max-w-[150px]"
                          >
                            {m.full_name}
                          </button>
                        ))}
                        {grp.members.length > 4 && (
                          <span className="text-[11px] text-mapu-muted px-1 py-0.5">
                            +{grp.members.length - 4} more
                          </span>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            </>
          )}

          {/* Progressive Disclosure Slide-Over Detail Drawer */}
          {selectedCadre && (
            <div className="absolute inset-y-0 right-0 w-full sm:w-80 bg-white/95 backdrop-blur-md border-l border-mapu-border shadow-xl p-4 flex flex-col justify-between z-20">
              <div className="space-y-4">
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    <div className="w-10 h-10 rounded-full bg-mapu-navy text-white text-sm font-bold flex items-center justify-center">
                      {cadreInitials(selectedCadre.full_name)}
                    </div>
                    <div>
                      <h2 className="text-sm font-bold text-mapu-navy">
                        {selectedCadre.full_name}
                      </h2>
                      <StatusPill tone="emerald" label="Active Cadre" />
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => setSelectedCadre(null)}
                    className="p-1 rounded-lg border border-mapu-border text-mapu-muted hover:text-mapu-navy"
                  >
                    <X className="w-4 h-4" />
                  </button>
                </div>

                <dl className="space-y-2.5 text-xs border-t border-mapu-border pt-3">
                  <div>
                    <dt className="text-[10px] font-bold uppercase text-mapu-muted">Village</dt>
                    <dd className="font-semibold text-mapu-navy mt-0.5">{selectedCadre.village}</dd>
                  </div>
                  <div>
                    <dt className="text-[10px] font-bold uppercase text-mapu-muted">
                      Assigned Booth
                    </dt>
                    <dd className="font-semibold text-mapu-navy mt-0.5">
                      {selectedCadre.booth_short || selectedCadre.booth_code || 'Unmapped'}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[10px] font-bold uppercase text-mapu-muted">Phone</dt>
                    <dd className="font-mono font-semibold text-mapu-navy mt-0.5">
                      {selectedCadre.phone_number ? (
                        selectedCadreWhatsAppUrl ? (
                          <a
                            href={selectedCadreWhatsAppUrl}
                            target="_blank"
                            rel="noopener noreferrer"
                            title={`Open WhatsApp chat with ${selectedCadre.full_name} (${selectedCadre.phone_number})`}
                            className="inline-flex items-center gap-1 text-emerald-700 hover:underline"
                          >
                            <MessageCircle className="w-3.5 h-3.5" />
                            {selectedCadre.phone_number}
                          </a>
                        ) : (
                          selectedCadre.phone_number
                        )
                      ) : (
                        'Not recorded'
                      )}
                    </dd>
                  </div>
                </dl>
              </div>

              <div className="space-y-2 pt-3 border-t border-mapu-border">
                {selectedCadre.phone_number && (
                  <div className="grid grid-cols-2 gap-2">
                    <a
                      href={`tel:${selectedCadre.phone_number}`}
                      className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-2 text-xs font-bold text-white hover:bg-emerald-700"
                    >
                      <Phone className="w-3.5 h-3.5" />
                      Call
                    </a>
                    {selectedCadreWhatsAppUrl && (
                      <a
                        href={selectedCadreWhatsAppUrl}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-mapu-border bg-white px-3 py-2 text-xs font-bold text-mapu-navy hover:bg-mapu-canvas"
                      >
                        <MessageCircle className="w-3.5 h-3.5" />
                        WhatsApp
                      </a>
                    )}
                  </div>
                )}
                {selectedCadre.booth_code && (
                  <button
                    type="button"
                    onClick={() => handleLocateBooth(selectedCadre.booth_code)}
                    className="w-full inline-flex items-center justify-center gap-1.5 rounded-lg bg-mapu-navy px-3 py-2 text-xs font-bold text-white"
                  >
                    <MapPin className="w-3.5 h-3.5" />
                    Locate {selectedCadre.booth_code}
                  </button>
                )}
              </div>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
