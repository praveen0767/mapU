import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Search, MapPin, ArrowRight, CheckCircle2, Clock } from 'lucide-react';
import { apiRequest } from '../api/client';
import type { Area, HouseholdSummary } from '../types';
import { VisitStatusBadge, getHouseholdStageLabel } from '../components/StatusBadge';

export function CoordinatorDashboardPage() {
  const [households, setHouseholds] = useState<HouseholdSummary[]>([]);
  const [areas, setAreas] = useState<Area[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [search, setSearch] = useState('');
  const [areaId, setAreaId] = useState('');
  const [visitStatus, setVisitStatus] = useState('');

  useEffect(() => {
    Promise.all([
      apiRequest<{ households: HouseholdSummary[] }>('/households?limit=100'),
      apiRequest<{ areas: Area[] }>('/areas'),
    ])
      .then(([hRes, aRes]) => {
        setHouseholds(hRes.households);
        setAreas(aRes.areas);
      })
      .catch((err) => setError(err.message || 'Failed to load assigned households.'))
      .finally(() => setLoading(false));
  }, []);

  const stats = useMemo(() => {
    const total = households.length;
    const v1Completed = households.filter((h) => h.visit1_status === 'submitted').length;
    const v1Pending = total - v1Completed;
    const v2Completed = households.filter((h) => h.visit2_status === 'submitted').length;
    const v2Pending = households.filter(
      (h) => h.visit1_status === 'submitted' && h.visit2_status !== 'submitted'
    ).length;

    return { total, v1Completed, v1Pending, v2Completed, v2Pending };
  }, [households]);

  const filtered = useMemo(() => {
    return households.filter((h) => {
      if (areaId && String(h.area_id) !== areaId) return false;
      if (search.trim()) {
        const q = search.trim().toLowerCase();
        const match =
          h.household_code.toLowerCase().includes(q) ||
          h.household_name.toLowerCase().includes(q) ||
          (h.address || '').toLowerCase().includes(q);
        if (!match) return false;
      }
      if (visitStatus === 'pending_visit1' && h.visit1_status !== null) return false;
      if (visitStatus === 'visit1_draft' && h.visit1_status !== 'draft') return false;
      if (visitStatus === 'pending_visit2' && !(h.visit1_status === 'submitted' && h.visit2_status === null))
        return false;
      if (visitStatus === 'visit2_draft' && h.visit2_status !== 'draft') return false;
      if (visitStatus === 'completed' && !(h.visit1_status === 'submitted' && h.visit2_status === 'submitted'))
        return false;
      return true;
    });
  }, [households, search, areaId, visitStatus]);

  const recentlyVisited = useMemo(() => {
    return households
      .filter((h) => h.visit1_submitted_at || h.visit2_submitted_at)
      .sort((a, b) => {
        const aDate = a.visit2_submitted_at || a.visit1_submitted_at || '';
        const bDate = b.visit2_submitted_at || b.visit1_submitted_at || '';
        return bDate.localeCompare(aDate);
      })
      .slice(0, 4);
  }, [households]);

  if (loading) {
    return <div className="py-12 text-center text-sm text-slate-500">Loading your assigned households...</div>;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">Coordinator Dashboard</h1>
        <p className="text-sm text-slate-600">
          Manage your assigned households and record Visit 1 and Visit 2 surveys.
        </p>
      </div>

      {error && (
        <div className="rounded-lg bg-red-50 border border-red-200 p-3 text-sm text-red-700">{error}</div>
      )}

      {/* Summary Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
        <div className="bg-white border border-slate-200 rounded-xl p-4">
          <div className="text-xs font-medium text-slate-500">Assigned Households</div>
          <div className="mt-1 text-2xl font-semibold text-slate-900">{stats.total}</div>
        </div>
        <div className="bg-white border border-slate-200 rounded-xl p-4">
          <div className="text-xs font-medium text-slate-500 flex items-center gap-1">
            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" /> Visit 1 Done
          </div>
          <div className="mt-1 text-2xl font-semibold text-emerald-700">{stats.v1Completed}</div>
        </div>
        <div className="bg-white border border-slate-200 rounded-xl p-4">
          <div className="text-xs font-medium text-slate-500 flex items-center gap-1">
            <Clock className="w-3.5 h-3.5 text-amber-600" /> Visit 1 Pending
          </div>
          <div className="mt-1 text-2xl font-semibold text-slate-900">{stats.v1Pending}</div>
        </div>
        <div className="bg-white border border-slate-200 rounded-xl p-4">
          <div className="text-xs font-medium text-slate-500 flex items-center gap-1">
            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" /> Visit 2 Done
          </div>
          <div className="mt-1 text-2xl font-semibold text-emerald-700">{stats.v2Completed}</div>
        </div>
        <div className="bg-white border border-slate-200 rounded-xl p-4 col-span-2 sm:col-span-1">
          <div className="text-xs font-medium text-slate-500 flex items-center gap-1">
            <Clock className="w-3.5 h-3.5 text-blue-600" /> Visit 2 Pending
          </div>
          <div className="mt-1 text-2xl font-semibold text-blue-700">{stats.v2Pending}</div>
        </div>
      </div>

      {/* Filters */}
      <div className="bg-white border border-slate-200 rounded-xl p-4">
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div className="relative">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search code, name, or address..."
              className="w-full pl-9 pr-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500"
            />
          </div>

          <select
            value={areaId}
            onChange={(e) => setAreaId(e.target.value)}
            className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500"
          >
            <option value="">All Areas</option>
            {areas.map((a) => (
              <option key={a.id} value={a.id}>
                {a.area_name}
              </option>
            ))}
          </select>

          <select
            value={visitStatus}
            onChange={(e) => setVisitStatus(e.target.value)}
            className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500"
          >
            <option value="">All Visit Statuses</option>
            <option value="pending_visit1">Pending Visit 1</option>
            <option value="visit1_draft">Visit 1 Draft</option>
            <option value="pending_visit2">Awaiting Visit 2</option>
            <option value="visit2_draft">Visit 2 Draft</option>
            <option value="completed">Completed (Both Visits)</option>
          </select>
        </div>
      </div>

      {/* Assigned Households List */}
      <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
        <div className="px-4 py-3 border-b border-slate-200 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-slate-900">
            Assigned Households ({filtered.length})
          </h2>
        </div>

        {filtered.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-500">
            No assigned households match your filters.
          </div>
        ) : (
          <div className="divide-y divide-slate-200">
            {filtered.map((h) => {
              const nextAction =
                h.visit1_status !== 'submitted'
                  ? {
                      label: h.visit1_status === 'draft' ? 'Resume Visit 1' : 'Start Visit 1',
                      to: `/households/${h.id}/survey/1`,
                      primary: true,
                    }
                  : h.visit2_status !== 'submitted'
                  ? {
                      label: h.visit2_status === 'draft' ? 'Resume Visit 2' : 'Start Visit 2',
                      to: `/households/${h.id}/survey/2`,
                      primary: true,
                    }
                  : {
                      label: 'View Profile',
                      to: `/households/${h.id}`,
                      primary: false,
                    };

              return (
                <div
                  key={h.id}
                  className="p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 hover:bg-slate-50/70 transition-colors"
                >
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-xs font-mono font-semibold px-2 py-0.5 rounded bg-slate-100 text-slate-700">
                        {h.household_code}
                      </span>
                      <Link
                        to={`/households/${h.id}`}
                        className="text-sm font-semibold text-slate-900 hover:text-blue-600"
                      >
                        {h.household_name}
                      </Link>
                      <span className="text-xs text-slate-500">• {getHouseholdStageLabel(h)}</span>
                    </div>
                    <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-500">
                      <span className="inline-flex items-center gap-1">
                        <MapPin className="w-3.5 h-3.5" />
                        {h.area_name}{h.address ? ` — ${h.address}` : ''}
                      </span>
                    </div>
                    <div className="flex items-center gap-3 pt-1">
                      <span className="text-xs text-slate-500 flex items-center gap-1.5">
                        Visit 1: <VisitStatusBadge status={h.visit1_status} />
                      </span>
                      <span className="text-xs text-slate-500 flex items-center gap-1.5">
                        Visit 2: <VisitStatusBadge status={h.visit2_status} />
                      </span>
                    </div>
                  </div>

                  <div className="flex items-center gap-2 shrink-0">
                    <Link
                      to={`/households/${h.id}`}
                      className="px-3 py-2 text-xs font-medium text-slate-700 bg-white border border-slate-300 rounded-lg hover:bg-slate-50"
                    >
                      Details
                    </Link>
                    <Link
                      to={nextAction.to}
                      className={`inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium rounded-lg transition-colors ${
                        nextAction.primary
                          ? 'bg-blue-600 text-white hover:bg-blue-700'
                          : 'bg-emerald-50 text-emerald-700 border border-emerald-200 hover:bg-emerald-100'
                      }`}
                    >
                      <span>{nextAction.label}</span>
                      <ArrowRight className="w-3.5 h-3.5" />
                    </Link>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Recently Visited */}
      {recentlyVisited.length > 0 && (
        <div className="bg-white border border-slate-200 rounded-xl p-4">
          <h2 className="text-sm font-semibold text-slate-900 mb-3">Recently Visited Households</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            {recentlyVisited.map((h) => (
              <Link
                key={h.id}
                to={`/households/${h.id}`}
                className="p-3 rounded-lg border border-slate-200 hover:border-blue-300 hover:bg-blue-50/30 transition-colors"
              >
                <div className="text-xs font-mono text-slate-500">{h.household_code}</div>
                <div className="text-sm font-medium text-slate-900 truncate">{h.household_name}</div>
                <div className="mt-2 flex items-center justify-between text-xs text-slate-500">
                  <span>{h.area_name}</span>
                  <span className="font-medium text-emerald-700">
                    {h.visit2_status === 'submitted' ? 'V2 Done' : 'V1 Done'}
                  </span>
                </div>
              </Link>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
