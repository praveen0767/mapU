import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight } from 'lucide-react';
import { apiRequest } from '../api/client';
import type { VisitRecord } from '../types';
import { VisitStatusBadge } from '../components/StatusBadge';

export function CoordinatorVisitsPage() {
  const [visits, setVisits] = useState<VisitRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    apiRequest<{ visits: VisitRecord[] }>('/visits?limit=50')
      .then((res) => setVisits(res.visits))
      .catch((err) => setError(err.message || 'Failed to load your submissions.'))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="max-w-3xl mx-auto py-12 text-center text-sm text-slate-500">
        Loading your submissions...
      </div>
    );
  }

  // Track which households already have a Visit 2 record so we can offer "Start Visit 2" on Visit 1 rows
  const householdsWithVisit2 = new Set(
    visits.filter((v) => v.visit_number === 2).map((v) => v.household_id)
  );

  return (
    <div className="max-w-3xl mx-auto space-y-5">
      <div className="flex items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">My Submissions</h1>
          <p className="text-sm text-slate-600">
            Previous household visits, drafts, and follow-up eligibility.
          </p>
        </div>
        <Link
          to="/survey"
          className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-medium rounded-lg bg-blue-600 text-white hover:bg-blue-700"
        >
          <span>New Survey</span>
          <ArrowRight className="w-3.5 h-3.5" />
        </Link>
      </div>

      {error && (
        <div className="rounded-lg bg-red-50 border border-red-200 p-3 text-sm text-red-700">{error}</div>
      )}

      <div className="bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden">
        {visits.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-500">
            No visits recorded yet.{' '}
            <Link to="/survey" className="text-blue-600 font-medium hover:underline">
              Start your first survey
            </Link>
            .
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3 font-medium">Household</th>
                  <th className="px-4 py-3 font-medium">Area</th>
                  <th className="px-4 py-3 font-medium">Visit</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                  <th className="px-4 py-3 font-medium">Timestamp</th>
                  <th className="px-4 py-3 font-medium text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {visits.map((v) => {
                  const canStartVisit2 =
                    v.visit_number === 1 &&
                    v.status === 'submitted' &&
                    !householdsWithVisit2.has(v.household_id);

                  return (
                    <tr key={v.id} className="hover:bg-slate-50">
                      <td className="px-4 py-3">
                        <div className="font-medium text-slate-900">{v.household_name}</div>
                        <div className="text-xs font-mono text-slate-500">{v.household_code}</div>
                      </td>
                      <td className="px-4 py-3 text-slate-600">{v.area_name}</td>
                      <td className="px-4 py-3 font-medium text-slate-800">Visit {v.visit_number}</td>
                      <td className="px-4 py-3">
                        <VisitStatusBadge status={v.status} />
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-500">
                        {v.submitted_at ? `Submitted ${v.submitted_at}` : `Started ${v.started_at}`}
                      </td>
                      <td className="px-4 py-3 text-right whitespace-nowrap">
                        {v.status === 'draft' ? (
                          <Link
                            to={`/survey?householdId=${v.household_id}&visit=${v.visit_number}`}
                            className="text-xs font-medium text-blue-600 hover:text-blue-700"
                          >
                            Resume Draft
                          </Link>
                        ) : canStartVisit2 ? (
                          <Link
                            to={`/survey?householdId=${v.household_id}&visit=2`}
                            className="text-xs font-medium text-blue-600 hover:text-blue-700"
                          >
                            Start Visit 2
                          </Link>
                        ) : (
                          <span className="text-xs text-slate-400">Submitted</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
