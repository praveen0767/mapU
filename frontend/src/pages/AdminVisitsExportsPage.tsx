import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Download } from 'lucide-react';
import { apiRequest, downloadCsv } from '../api/client';
import type { VisitRecord } from '../types';
import { VisitStatusBadge } from '../components/StatusBadge';

export function AdminVisitsExportsPage() {
  const [visits, setVisits] = useState<VisitRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    apiRequest<{ visits: VisitRecord[] }>('/visits?limit=50')
      .then((res) => setVisits(res.visits))
      .catch((err) => setError(err.message || 'Failed to load visits.'))
      .finally(() => setLoading(false));
  }, []);

  const handleExport = async (path: string, filename: string) => {
    setError('');
    try {
      await downloadCsv(path, filename);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Export failed.');
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">Visits & CSV Data Exports</h1>
        <p className="text-sm text-slate-600">
          Inspect all field visits and download real-time CSV exports from the SQLite database.
        </p>
      </div>

      {error && (
        <div className="rounded-lg bg-red-50 border border-red-200 p-3 text-sm text-red-700">{error}</div>
      )}

      {/* CSV Exports Grid */}
      <div className="bg-white border border-slate-200 rounded-xl p-5">
        <h2 className="text-sm font-semibold text-slate-900 mb-3">Export Data to CSV</h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          {[
            { label: 'Household Records', path: '/exports/households', file: 'mapu_households.csv' },
            { label: 'Survey Responses', path: '/exports/responses', file: 'mapu_survey_responses.csv' },
            { label: 'Assignments', path: '/exports/assignments', file: 'mapu_assignments.csv' },
            { label: 'Visit History', path: '/exports/visits', file: 'mapu_visits.csv' },
            { label: 'Area Summaries', path: '/exports/areas', file: 'mapu_area_summary.csv' },
          ].map((exp) => (
            <button
              key={exp.path}
              type="button"
              onClick={() => handleExport(exp.path, exp.file)}
              className="flex items-center justify-center gap-2 px-3.5 py-2.5 text-xs font-medium rounded-lg border border-slate-300 bg-slate-50 text-slate-800 hover:bg-blue-50 hover:border-blue-300 hover:text-blue-700 transition-colors"
            >
              <Download className="w-4 h-4 shrink-0" />
              <span>{exp.label}</span>
            </button>
          ))}
        </div>
      </div>

      {/* Visits Table */}
      <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
        <div className="px-4 py-3 border-b border-slate-200">
          <h2 className="text-sm font-semibold text-slate-900">Recent Visits ({visits.length})</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3 font-medium">Household</th>
                <th className="px-4 py-3 font-medium">Area</th>
                <th className="px-4 py-3 font-medium">Coordinator</th>
                <th className="px-4 py-3 font-medium">Visit</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 font-medium">Timestamp</th>
                <th className="px-4 py-3 font-medium text-right">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {loading ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-slate-500">
                    Loading...
                  </td>
                </tr>
              ) : visits.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-slate-500">
                    No visits found.
                  </td>
                </tr>
              ) : (
                visits.map((v) => (
                  <tr key={v.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3">
                      <div className="font-medium text-slate-900">{v.household_name}</div>
                      <div className="text-xs font-mono text-slate-500">{v.household_code}</div>
                    </td>
                    <td className="px-4 py-3 text-slate-600">{v.area_name}</td>
                    <td className="px-4 py-3 text-slate-700">{v.coordinator_name}</td>
                    <td className="px-4 py-3 font-medium">Visit {v.visit_number}</td>
                    <td className="px-4 py-3">
                      <VisitStatusBadge status={v.status} />
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-500">
                      {v.submitted_at || v.started_at}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <Link
                        to={`/households/${v.household_id}`}
                        className="text-xs font-medium text-blue-600 hover:text-blue-700"
                      >
                        View Profile
                      </Link>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
