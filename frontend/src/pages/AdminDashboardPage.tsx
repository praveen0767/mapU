import { useEffect, useState } from 'react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
  LineChart,
  Line,
} from 'recharts';
import { apiRequest } from '../api/client';
import type { Area, CoordinatorSummary } from '../types';

interface OverviewStats {
  totalHouseholds: number;
  totalAssignedHouseholds: number;
  totalCoordinators: number;
  firstVisitsCompleted: number;
  secondVisitsCompleted: number;
  pendingFollowUps: number;
  totalSubmittedSurveys: number;
}

interface AreaCoverageRow {
  areaId: number;
  areaName: string;
  totalHouseholds: number;
  visit1Completed: number;
  visit2Completed: number;
  pendingVisit1: number;
}

interface OptionCount {
  label: string;
  count: number;
}

interface TrendRow {
  date: string;
  visit1Count: number;
  visit2Count: number;
  totalCount: number;
}

interface ComparisonData {
  byVisit: Array<{ visitNumber: number; submittedCount: number; avgDemandScore: number | null }>;
}

export function AdminDashboardPage() {
  const [areas, setAreas] = useState<Area[]>([]);
  const [coordinators, setCoordinators] = useState<CoordinatorSummary[]>([]);

  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [areaId, setAreaId] = useState('');
  const [coordinatorId, setCoordinatorId] = useState('');
  const [visitNumber, setVisitNumber] = useState('');

  const [overview, setOverview] = useState<OverviewStats | null>(null);
  const [areaCoverage, setAreaCoverage] = useState<AreaCoverageRow[]>([]);
  const [problems, setProblems] = useState<OptionCount[]>([]);
  const [benefits, setBenefits] = useState<OptionCount[]>([]);
  const [trends, setTrends] = useState<TrendRow[]>([]);
  const [comparison, setComparison] = useState<ComparisonData | null>(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    Promise.all([
      apiRequest<{ areas: Area[] }>('/areas'),
      apiRequest<{ coordinators: CoordinatorSummary[] }>('/coordinators'),
    ])
      .then(([aRes, cRes]) => {
        setAreas(aRes.areas);
        setCoordinators(cRes.coordinators);
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    const params = new URLSearchParams();
    if (startDate) params.set('startDate', startDate);
    if (endDate) params.set('endDate', endDate);
    if (areaId) params.set('areaId', areaId);
    if (coordinatorId) params.set('coordinatorId', coordinatorId);
    if (visitNumber) params.set('visitNumber', visitNumber);

    const qs = params.toString() ? `?${params.toString()}` : '';

    setLoading(true);
    Promise.all([
      apiRequest<{ overview: OverviewStats }>(`/analytics/overview${qs}`),
      apiRequest<{ areas: AreaCoverageRow[] }>(`/analytics/areas${qs}`),
      apiRequest<{ problems: OptionCount[] }>(`/analytics/problems${qs}`),
      apiRequest<{ benefits: OptionCount[] }>(`/analytics/benefits${qs}`),
      apiRequest<{ trends: TrendRow[] }>(`/analytics/trends${qs}`),
      apiRequest<{ comparison: ComparisonData }>(`/analytics/visit-comparison${qs}`),
    ])
      .then(([ov, ar, pr, be, tr, cmp]) => {
        setOverview(ov.overview);
        setAreaCoverage(ar.areas);
        setProblems(pr.problems);
        setBenefits(be.benefits);
        setTrends(tr.trends);
        setComparison(cmp.comparison);
        setError('');
      })
      .catch((err) => setError(err.message || 'Failed to load analytics.'))
      .finally(() => setLoading(false));
  }, [startDate, endDate, areaId, coordinatorId, visitNumber]);

  const visitOverviewChart = overview
    ? [
        { name: 'Visit 1 Done', count: overview.firstVisitsCompleted },
        { name: 'Pending Follow-up', count: overview.pendingFollowUps },
        { name: 'Visit 2 Done', count: overview.secondVisitsCompleted },
      ]
    : [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">Admin Analytics Dashboard</h1>
        <p className="text-sm text-slate-600">
          Real-time field survey metrics, area coverage, and customer intelligence from SQLite.
        </p>
      </div>

      {/* Filters */}
      <div className="bg-white border border-slate-200 rounded-xl p-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          <div>
            <label className="block text-xs font-medium text-slate-500 mb-1">From Date</label>
            <input
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="w-full px-3 py-1.5 text-sm border border-slate-300 rounded-lg"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-500 mb-1">To Date</label>
            <input
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              className="w-full px-3 py-1.5 text-sm border border-slate-300 rounded-lg"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-500 mb-1">Area</label>
            <select
              value={areaId}
              onChange={(e) => setAreaId(e.target.value)}
              className="w-full px-3 py-1.5 text-sm border border-slate-300 rounded-lg bg-white"
            >
              <option value="">All Areas</option>
              {areas.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.area_name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-500 mb-1">Coordinator</label>
            <select
              value={coordinatorId}
              onChange={(e) => setCoordinatorId(e.target.value)}
              className="w-full px-3 py-1.5 text-sm border border-slate-300 rounded-lg bg-white"
            >
              <option value="">All Coordinators</option>
              {coordinators.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.full_name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-500 mb-1">Visit Number</label>
            <select
              value={visitNumber}
              onChange={(e) => setVisitNumber(e.target.value)}
              className="w-full px-3 py-1.5 text-sm border border-slate-300 rounded-lg bg-white"
            >
              <option value="">All Visits</option>
              <option value="1">Visit 1 Only</option>
              <option value="2">Visit 2 Only</option>
            </select>
          </div>
        </div>
      </div>

      {error && (
        <div className="rounded-lg bg-red-50 border border-red-200 p-3 text-sm text-red-700">{error}</div>
      )}

      {/* Summary KPI Cards */}
      {overview && (
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3">
          <div className="bg-white border border-slate-200 rounded-xl p-3.5">
            <div className="text-xs text-slate-500">Total Households</div>
            <div className="mt-1 text-2xl font-semibold text-slate-900">{overview.totalHouseholds}</div>
          </div>
          <div className="bg-white border border-slate-200 rounded-xl p-3.5">
            <div className="text-xs text-slate-500">Assigned</div>
            <div className="mt-1 text-2xl font-semibold text-slate-900">
              {overview.totalAssignedHouseholds}
            </div>
          </div>
          <div className="bg-white border border-slate-200 rounded-xl p-3.5">
            <div className="text-xs text-slate-500">Coordinators</div>
            <div className="mt-1 text-2xl font-semibold text-slate-900">{overview.totalCoordinators}</div>
          </div>
          <div className="bg-white border border-slate-200 rounded-xl p-3.5">
            <div className="text-xs text-slate-500">Visit 1 Done</div>
            <div className="mt-1 text-2xl font-semibold text-emerald-700">
              {overview.firstVisitsCompleted}
            </div>
          </div>
          <div className="bg-white border border-slate-200 rounded-xl p-3.5">
            <div className="text-xs text-slate-500">Visit 2 Done</div>
            <div className="mt-1 text-2xl font-semibold text-emerald-700">
              {overview.secondVisitsCompleted}
            </div>
          </div>
          <div className="bg-white border border-slate-200 rounded-xl p-3.5">
            <div className="text-xs text-slate-500">Pending Follow-ups</div>
            <div className="mt-1 text-2xl font-semibold text-amber-600">{overview.pendingFollowUps}</div>
          </div>
          <div className="bg-white border border-slate-200 rounded-xl p-3.5 col-span-2 sm:col-span-1">
            <div className="text-xs text-slate-500">Submitted Surveys</div>
            <div className="mt-1 text-2xl font-semibold text-blue-700">
              {overview.totalSubmittedSurveys}
            </div>
          </div>
        </div>
      )}

      {loading && !overview ? (
        <div className="py-12 text-center text-sm text-slate-500">Loading charts...</div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          {/* Visit Completion Overview */}
          <div className="bg-white border border-slate-200 rounded-xl p-5">
            <h2 className="text-sm font-semibold text-slate-900 mb-4">Visit Completion Overview</h2>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={visitOverviewChart}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Bar dataKey="count" fill="#2563eb" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Area-wise Household Coverage */}
          <div className="bg-white border border-slate-200 rounded-xl p-5">
            <h2 className="text-sm font-semibold text-slate-900 mb-4">Area-wise Household Coverage</h2>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={areaCoverage}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="areaName" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Bar dataKey="visit1Completed" name="Visit 1 Done" fill="#2563eb" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="visit2Completed" name="Visit 2 Done" fill="#10b981" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="pendingVisit1" name="Pending V1" fill="#cbd5e1" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Most Frequently Reported Problems */}
          <div className="bg-white border border-slate-200 rounded-xl p-5">
            <h2 className="text-sm font-semibold text-slate-900 mb-4">
              Most Frequently Reported Customer Problems
            </h2>
            {problems.length === 0 ? (
              <div className="h-64 flex items-center justify-center text-sm text-slate-400">
                No problem data for selected filters.
              </div>
            ) : (
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={problems} layout="vertical" margin={{ left: 20 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis type="number" allowDecimals={false} tick={{ fontSize: 12 }} />
                    <YAxis dataKey="label" type="category" width={150} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="count" name="Mentions" fill="#f59e0b" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>

          {/* Most Selected Product Benefits */}
          <div className="bg-white border border-slate-200 rounded-xl p-5">
            <h2 className="text-sm font-semibold text-slate-900 mb-4">Most Selected Product Benefits</h2>
            {benefits.length === 0 ? (
              <div className="h-64 flex items-center justify-center text-sm text-slate-400">
                No benefit data for selected filters.
              </div>
            ) : (
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={benefits} layout="vertical" margin={{ left: 20 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis type="number" allowDecimals={false} tick={{ fontSize: 12 }} />
                    <YAxis dataKey="label" type="category" width={150} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="count" name="Selections" fill="#10b981" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>

          {/* Survey Submission Trends */}
          <div className="bg-white border border-slate-200 rounded-xl p-5">
            <h2 className="text-sm font-semibold text-slate-900 mb-4">Survey Submission Trends</h2>
            {trends.length === 0 ? (
              <div className="h-64 flex items-center justify-center text-sm text-slate-400">
                No submissions in selected date range.
              </div>
            ) : (
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={trends}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Line type="monotone" dataKey="visit1Count" name="Visit 1" stroke="#2563eb" strokeWidth={2} />
                    <Line type="monotone" dataKey="visit2Count" name="Visit 2" stroke="#10b981" strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>

          {/* Visit 1 vs Visit 2 Comparison */}
          <div className="bg-white border border-slate-200 rounded-xl p-5">
            <h2 className="text-sm font-semibold text-slate-900 mb-4">Visit 1 vs Visit 2 Comparison</h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              {[1, 2].map((vNum) => {
                const row = comparison?.byVisit.find((b) => b.visitNumber === vNum);
                return (
                  <div key={vNum} className="rounded-lg border border-slate-200 bg-slate-50 p-4">
                    <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                      Visit {vNum}
                    </div>
                    <div className="mt-2 text-2xl font-semibold text-slate-900">
                      {row?.submittedCount ?? 0}{' '}
                      <span className="text-xs font-normal text-slate-500">submitted</span>
                    </div>
                    <div className="mt-2 text-xs text-slate-600">
                      Avg. Purchase Likelihood:{' '}
                      <span className="font-semibold text-blue-700">
                        {row?.avgDemandScore !== null && row?.avgDemandScore !== undefined
                          ? `${row.avgDemandScore} / 10`
                          : '—'}
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
