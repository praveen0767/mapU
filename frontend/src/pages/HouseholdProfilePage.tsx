import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Calendar, Eye, EyeOff, Lock, MapPin, Phone, UserCheck } from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import type { VisitRecord } from '../types';
import { VisitStatusBadge } from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';

interface HouseholdDetail {
  id: number;
  household_code: string;
  household_name: string;
  contact_number: string | null;
  address: string | null;
  area_id: number;
  area_name: string;
  created_at: string;
  coordinator_id: number | null;
  coordinator_name: string | null;
  assigned_at: string | null;
}

export function HouseholdProfilePage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();

  const [household, setHousehold] = useState<HouseholdDetail | null>(null);
  const [visits, setVisits] = useState<VisitRecord[]>([]);
  const [expandedVisit, setExpandedVisit] = useState<VisitRecord | null>(null);
  const [showContact, setShowContact] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    apiRequest<{ household: HouseholdDetail; visits: VisitRecord[] }>(`/households/${id}`)
      .then((res) => {
        setHousehold(res.household);
        setVisits(res.visits);
      })
      .catch((err) => {
        setError(err instanceof ApiError ? err.message : 'Failed to load household profile.');
      })
      .finally(() => setLoading(false));
  }, [id]);

  const loadVisitDetails = async (visitId: number) => {
    if (expandedVisit?.id === visitId) {
      setExpandedVisit(null);
      return;
    }
    try {
      const res = await apiRequest<{ visit: VisitRecord }>(`/visits/${visitId}`);
      setExpandedVisit(res.visit);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load visit responses.');
    }
  };

  if (loading) {
    return <div className="py-12 text-center text-sm text-slate-500">Loading household profile...</div>;
  }

  if (error || !household) {
    return (
      <div className="space-y-4">
        <button
          onClick={() => navigate(-1)}
          className="inline-flex items-center gap-1.5 text-sm text-slate-600 hover:text-slate-900"
        >
          <ArrowLeft className="w-4 h-4" /> Back
        </button>
        <div className="rounded-lg bg-red-50 border border-red-200 p-4 text-sm text-red-700">
          {error || 'Household not found.'}
        </div>
      </div>
    );
  }

  const visit1 = visits.find((v) => v.visit_number === 1);
  const visit2 = visits.find((v) => v.visit_number === 2);
  const visit1Submitted = visit1?.status === 'submitted';

  const maskedContact = household.contact_number
    ? showContact
      ? household.contact_number
      : `••••••${household.contact_number.slice(-4)}`
    : 'Not provided';

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <Link
          to={user?.role === 'admin' ? '/admin/households' : '/coordinator'}
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900"
        >
          <ArrowLeft className="w-4 h-4" /> Back to Households
        </Link>
      </div>

      {/* Household Header Card */}
      <div className="bg-white border border-slate-200 rounded-xl p-5 sm:p-6">
        <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-2.5">
              <span className="text-xs font-mono font-semibold px-2.5 py-1 rounded bg-slate-100 text-slate-700">
                {household.household_code}
              </span>
              <span className="text-xs font-medium px-2.5 py-1 rounded bg-blue-50 text-blue-700">
                {household.area_name}
              </span>
            </div>
            <h1 className="mt-2 text-xl font-semibold text-slate-900">{household.household_name}</h1>
          </div>

          <div className="text-xs text-slate-500 flex items-center gap-1.5">
            <Calendar className="w-3.5 h-3.5" />
            <span>Registered {household.created_at.slice(0, 10)}</span>
          </div>
        </div>

        <div className="mt-5 grid grid-cols-1 sm:grid-cols-3 gap-4 pt-4 border-t border-slate-100 text-sm">
          <div className="flex items-start gap-2 text-slate-600">
            <MapPin className="w-4 h-4 text-slate-400 mt-0.5 shrink-0" />
            <div>
              <div className="text-xs font-medium text-slate-500">Address</div>
              <div className="text-slate-900">{household.address || 'Not provided'}</div>
            </div>
          </div>

          <div className="flex items-start gap-2 text-slate-600">
            <Phone className="w-4 h-4 text-slate-400 mt-0.5 shrink-0" />
            <div>
              <div className="text-xs font-medium text-slate-500">Contact (Optional)</div>
              <div className="flex items-center gap-2 text-slate-900">
                <span>{maskedContact}</span>
                {household.contact_number && (
                  <button
                    type="button"
                    onClick={() => setShowContact((s) => !s)}
                    className="text-slate-400 hover:text-slate-700"
                    title={showContact ? 'Hide contact' : 'Show contact'}
                  >
                    {showContact ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                  </button>
                )}
              </div>
            </div>
          </div>

          <div className="flex items-start gap-2 text-slate-600">
            <UserCheck className="w-4 h-4 text-slate-400 mt-0.5 shrink-0" />
            <div>
              <div className="text-xs font-medium text-slate-500">Assigned Coordinator</div>
              <div className="text-slate-900">{household.coordinator_name || 'Unassigned'}</div>
            </div>
          </div>
        </div>
      </div>

      {/* Visit 1 & Visit 2 Workflow Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Visit 1 */}
        <div className="bg-white border border-slate-200 rounded-xl p-5 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between">
              <h2 className="text-base font-semibold text-slate-900">Visit 1 — Baseline Survey</h2>
              <VisitStatusBadge status={visit1?.status} />
            </div>
            <p className="mt-1 text-xs text-slate-500">
              {visit1?.submitted_at
                ? `Submitted on ${visit1.submitted_at} (Survey v${visit1.version_number})`
                : visit1?.started_at
                ? `Draft started on ${visit1.started_at}`
                : 'Initial product & household feedback visit.'}
            </p>
          </div>

          <div className="mt-4 flex flex-wrap items-center gap-2">
            {visit1?.status === 'submitted' ? (
              <button
                type="button"
                onClick={() => loadVisitDetails(visit1.id)}
                className="px-3.5 py-2 text-xs font-medium rounded-lg border border-slate-300 text-slate-700 hover:bg-slate-50"
              >
                {expandedVisit?.id === visit1.id ? 'Hide Responses' : 'View Submitted Responses'}
              </button>
            ) : (
              <Link
                to={`/households/${household.id}/survey/1`}
                className="px-4 py-2 text-xs font-medium rounded-lg bg-blue-600 text-white hover:bg-blue-700"
              >
                {visit1?.status === 'draft' ? 'Resume Visit 1 Draft' : 'Start Visit 1'}
              </Link>
            )}
          </div>
        </div>

        {/* Visit 2 */}
        <div className="bg-white border border-slate-200 rounded-xl p-5 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between">
              <h2 className="text-base font-semibold text-slate-900">Visit 2 — Follow-Up Survey</h2>
              <VisitStatusBadge status={visit2?.status} />
            </div>
            <p className="mt-1 text-xs text-slate-500">
              {!visit1Submitted
                ? 'Locked until Visit 1 is submitted.'
                : visit2?.submitted_at
                ? `Submitted on ${visit2.submitted_at} (Survey v${visit2.version_number})`
                : visit2?.started_at
                ? `Draft started on ${visit2.started_at}`
                : 'Follow-up comparison & satisfaction visit.'}
            </p>
          </div>

          <div className="mt-4 flex flex-wrap items-center gap-2">
            {!visit1Submitted ? (
              <span className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium rounded-lg bg-slate-100 text-slate-500">
                <Lock className="w-3.5 h-3.5" /> Complete Visit 1 First
              </span>
            ) : visit2?.status === 'submitted' ? (
              <button
                type="button"
                onClick={() => loadVisitDetails(visit2.id)}
                className="px-3.5 py-2 text-xs font-medium rounded-lg border border-slate-300 text-slate-700 hover:bg-slate-50"
              >
                {expandedVisit?.id === visit2.id ? 'Hide Responses' : 'View Submitted Responses'}
              </button>
            ) : (
              <Link
                to={`/households/${household.id}/survey/2`}
                className="px-4 py-2 text-xs font-medium rounded-lg bg-blue-600 text-white hover:bg-blue-700"
              >
                {visit2?.status === 'draft' ? 'Resume Visit 2 Draft' : 'Start Visit 2'}
              </Link>
            )}
          </div>
        </div>
      </div>

      {/* Expanded Historical Visit Responses */}
      {expandedVisit && (
        <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-slate-200">
            <div>
              <h3 className="text-base font-semibold text-slate-900">
                Visit {expandedVisit.visit_number} Submitted Responses
              </h3>
              <p className="text-xs text-slate-500">
                Recorded by {expandedVisit.coordinator_name} • {expandedVisit.submitted_at} •{' '}
                {expandedVisit.survey_title}
              </p>
            </div>
            <VisitStatusBadge status={expandedVisit.status} />
          </div>

          {expandedVisit.notes && (
            <div className="bg-slate-50 border border-slate-200 rounded-lg p-3 text-xs text-slate-700">
              <span className="font-semibold">Visit Notes:</span> {expandedVisit.notes}
            </div>
          )}

          <div className="divide-y divide-slate-100">
            {expandedVisit.questions?.map((q, idx) => {
              const selectedLabels = q.response?.selectedOptions.map((o) => o.optionLabel) || [];
              const answerDisplay =
                selectedLabels.length > 0
                  ? selectedLabels.join(', ')
                  : q.response?.answerText || '—';

              return (
                <div key={q.id} className="py-3">
                  <div className="text-xs font-medium text-slate-500">
                    Q{idx + 1} • {q.category}
                  </div>
                  <div className="text-sm font-medium text-slate-900 mt-0.5">{q.question_text}</div>
                  <div className="mt-1 text-sm text-blue-700 font-medium">{answerDisplay}</div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
