import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { Booth, BoothCoverage, MetricValue } from '../../types';
import { findMetric, formatCount, formatRatioPct, SuppressionBadge } from './MetricFormat';

interface CoverageAndProgressPanelProps {
  summaryMetrics: MetricValue[];
  boothItems: BoothCoverage[];
  boothRegistry: Booth[];
  totalBooths: number;
  selectedBoothId?: string;
  onSelectBooth?: (boothId: string) => void;
  showSection: 'all' | 'coverage' | 'assignments' | 'completion';
}

const CHART_COLORS = ['#0B1F49', '#D4B875', '#667085', '#A1130C'];

export function CoverageAndProgressPanel({
  summaryMetrics,
  boothItems,
  boothRegistry,
  totalBooths,
  selectedBoothId,
  onSelectBooth,
  showSection,
}: CoverageAndProgressPanelProps) {
  const boothNameById = new Map(boothRegistry.map((b) => [b.id, b.display_name]));

  const assignedM = findMetric(summaryMetrics, 'references_assigned_share');
  const unassignedM = findMetric(summaryMetrics, 'unassigned_references');
  const pendingM = findMetric(summaryMetrics, 'pending_assignments');
  const declinedM = findMetric(summaryMetrics, 'declined_consent_share');
  const v1M = findMetric(summaryMetrics, 'visit_1_progress');
  const v2M = findMetric(summaryMetrics, 'visit_2_progress');
  const completedM = findMetric(summaryMetrics, 'completed_submissions');

  // Assignment composition donut: render only when BOTH assigned & unassigned are unsuppressed
  const canRenderAssignmentChart =
    assignedM &&
    unassignedM &&
    !assignedM.suppressed &&
    !unassignedM.suppressed &&
    (assignedM.numerator ?? 0) + (unassignedM.numerator ?? 0) > 0;

  const assignmentPieData = canRenderAssignmentChart
    ? [
        { name: 'Assigned', value: assignedM.numerator ?? 0 },
        { name: 'Unassigned', value: unassignedM.numerator ?? 0 },
      ]
    : [];

  // Completion bar chart: only include unsuppressed metrics with denominator > 0
  const completionBarData = [
    { label: 'Visit 1', metric: v1M },
    { label: 'Visit 2', metric: v2M },
    { label: 'Pending', metric: pendingM },
    { label: 'Declined', metric: declinedM },
  ]
    .filter((entry) => entry.metric && !entry.metric.suppressed && entry.metric.ratio !== null)
    .map((entry) => ({
      name: entry.label,
      pct: Number(((entry.metric?.ratio ?? 0) * 100).toFixed(1)),
      detail: `${entry.metric?.numerator ?? 0}/${entry.metric?.denominator ?? 0}`,
    }));

  const showAssignments = showSection === 'all' || showSection === 'assignments';
  const showCompletion = showSection === 'all' || showSection === 'completion';
  const showCoverage = showSection === 'all' || showSection === 'coverage';

  return (
    <div className="space-y-6">
      {(showAssignments || showCompletion) && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {showAssignments && (
            <section
              aria-labelledby="assignment-progress-heading"
              className="bg-white rounded-xl border border-mapu-border p-5 space-y-4"
            >
              <div>
                <h2 id="assignment-progress-heading" className="text-base font-semibold text-mapu-navy">
                  Assignment Progress
                </h2>
                <p className="text-xs text-mapu-muted">
                  Operational workload composition across authorised scopes. No household reference
                  codes are shown.
                </p>
              </div>

              {canRenderAssignmentChart ? (
                <div className="h-56" role="img" aria-label="Assignment composition donut chart">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={assignmentPieData}
                        dataKey="value"
                        nameKey="name"
                        innerRadius={52}
                        outerRadius={80}
                        paddingAngle={2}
                      >
                        {assignmentPieData.map((entry, idx) => (
                          <Cell key={entry.name} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                        ))}
                      </Pie>
                      <Tooltip />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="rounded-lg bg-mapu-canvas border border-mapu-border p-6 text-center text-xs text-mapu-muted">
                  {assignedM?.suppressed || unassignedM?.suppressed
                    ? 'Assignment composition chart withheld because one or more underlying counts are suppressed.'
                    : 'No assignment workload data recorded in this scope yet.'}
                </div>
              )}

              <div className="grid grid-cols-2 gap-3 text-xs">
                {[
                  { label: 'Assigned', m: assignedM },
                  { label: 'Unassigned', m: unassignedM },
                  { label: 'Pending', m: pendingM },
                  { label: 'Declined Consent', m: declinedM },
                ].map(({ label, m }) => (
                  <div
                    key={label}
                    className="rounded-lg border border-mapu-border bg-mapu-canvas px-3 py-2 flex items-center justify-between gap-2"
                  >
                    <span className="text-mapu-muted">{label}</span>
                    {m?.suppressed ? (
                      <SuppressionBadge reason={m.suppression_reason} />
                    ) : (
                      <span className="font-semibold text-mapu-navy">
                        {formatCount(m?.numerator)} / {formatCount(m?.denominator)}
                      </span>
                    )}
                  </div>
                ))}
              </div>
            </section>
          )}

          {showCompletion && (
            <section
              aria-labelledby="survey-completion-heading"
              className="bg-white rounded-xl border border-mapu-border p-5 space-y-4"
            >
              <div>
                <h2 id="survey-completion-heading" className="text-base font-semibold text-mapu-navy">
                  Survey Completion
                </h2>
                <p className="text-xs text-mapu-muted">
                  Rates are computed strictly from API numerators and denominators (unit: %).
                </p>
              </div>

              {completionBarData.length > 0 ? (
                <div className="h-56" role="img" aria-label="Survey completion bar chart">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={completionBarData}
                      layout="vertical"
                      margin={{ top: 4, right: 20, bottom: 4, left: 16 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E7EF" />
                      <XAxis type="number" domain={[0, 100]} unit="%" tick={{ fontSize: 11 }} />
                      <YAxis type="category" dataKey="name" width={72} tick={{ fontSize: 12 }} />
                      <Tooltip formatter={(val: number) => [`${val}%`, 'Share']} />
                      <Bar dataKey="pct" fill="#0B1F49" radius={[0, 4, 4, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="rounded-lg bg-mapu-canvas border border-mapu-border p-6 text-center text-xs text-mapu-muted">
                  {v1M?.suppressed || v2M?.suppressed
                    ? 'Completion chart withheld because underlying counts are suppressed or below threshold.'
                    : 'No submitted survey visits with non-zero denominators in this scope.'}
                </div>
              )}

              <div className="grid grid-cols-3 gap-2 text-xs">
                {[
                  { label: 'Visit 1', m: v1M },
                  { label: 'Visit 2', m: v2M },
                  { label: 'Total Submitted', m: completedM },
                ].map(({ label, m }) => (
                  <div
                    key={label}
                    className="rounded-lg border border-mapu-border bg-mapu-canvas px-3 py-2"
                  >
                    <div className="text-mapu-muted">{label}</div>
                    <div className="mt-1 font-semibold text-mapu-navy">
                      {m?.suppressed ? (
                        <SuppressionBadge reason={m.suppression_reason} />
                      ) : (
                        <>
                          {formatRatioPct(m?.ratio, m?.denominator)}{' '}
                          <span className="text-mapu-muted font-normal">
                            ({formatCount(m?.numerator)}/{formatCount(m?.denominator)})
                          </span>
                        </>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </section>
          )}
        </div>
      )}

      {showCoverage && (
        <section
          aria-labelledby="booth-coverage-heading"
          className="bg-white rounded-xl border border-mapu-border overflow-hidden"
        >
          <div className="px-5 py-4 border-b border-mapu-border flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
            <div>
              <h2 id="booth-coverage-heading" className="text-base font-semibold text-mapu-navy">
                Booth Coverage ({totalBooths} authorised)
              </h2>
              <p className="text-xs text-mapu-muted">
                Displays only verified booth records registered in mapU. Missing booths are not
                fabricated.
              </p>
            </div>
          </div>

          {boothItems.length === 0 ? (
            <div className="p-8 text-center text-sm text-mapu-muted">
              No booth coverage records found for the selected filter.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-mapu-canvas uppercase text-mapu-muted">
                  <tr>
                    <th className="px-4 py-3">Booth</th>
                    <th className="px-4 py-3">Assigned</th>
                    <th className="px-4 py-3">Unassigned</th>
                    <th className="px-4 py-3">Visit 1</th>
                    <th className="px-4 py-3">Visit 2</th>
                    <th className="px-4 py-3">Pending</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-mapu-border">
                  {boothItems.map((booth) => {
                    const assigned = findMetric(booth.metrics, 'references_assigned_share');
                    const unassigned = findMetric(booth.metrics, 'unassigned_references');
                    const v1 = findMetric(booth.metrics, 'visit_1_progress');
                    const v2 = findMetric(booth.metrics, 'visit_2_progress');
                    const pending = findMetric(booth.metrics, 'pending_assignments');
                    const name = boothNameById.get(booth.booth_id);

                    const renderCell = (m: MetricValue | undefined) => {
                      if (!m) return '—';
                      if (m.suppressed) return <SuppressionBadge reason={m.suppression_reason} />;
                      if (m.denominator === 0) return <span className="text-mapu-muted">0 / 0</span>;
                      return (
                        <span>
                          <strong className="text-mapu-navy">
                            {formatRatioPct(m.ratio, m.denominator)}
                          </strong>{' '}
                          <span className="text-mapu-muted">
                            ({formatCount(m.numerator)}/{formatCount(m.denominator)})
                          </span>
                        </span>
                      );
                    };

                    const isRowSelected = selectedBoothId === booth.booth_id;
                    return (
                      <tr
                        key={booth.booth_id}
                        onClick={() => onSelectBooth?.(isRowSelected ? '' : booth.booth_id)}
                        className={`transition-colors ${
                          onSelectBooth ? 'cursor-pointer' : ''
                        } ${isRowSelected ? 'bg-mapu-tint/60' : 'hover:bg-mapu-canvas/70'}`}
                      >
                        <td className="px-4 py-3">
                          <div className="font-mono font-semibold text-mapu-navy">
                            {booth.booth_code}
                          </div>
                          {name && <div className="text-[11px] text-mapu-muted">{name}</div>}
                        </td>
                        <td className="px-4 py-3">{renderCell(assigned)}</td>
                        <td className="px-4 py-3">{renderCell(unassigned)}</td>
                        <td className="px-4 py-3">{renderCell(v1)}</td>
                        <td className="px-4 py-3">{renderCell(v2)}</td>
                        <td className="px-4 py-3">{renderCell(pending)}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}
    </div>
  );
}
