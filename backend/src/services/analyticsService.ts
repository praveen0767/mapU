import { getDb } from '../db/connection.js';

export interface AnalyticsFilters {
  startDate?: string;
  endDate?: string;
  areaId?: number;
  coordinatorId?: number;
  visitNumber?: 1 | 2;
}

function buildVisitWhereClause(filters: AnalyticsFilters, alias = 'v', householdAlias = 'h') {
  const conditions: string[] = [`${alias}.status = 'submitted'`];
  const params: unknown[] = [];

  if (filters.startDate) {
    conditions.push(`date(${alias}.submitted_at) >= date(?)`);
    params.push(filters.startDate);
  }
  if (filters.endDate) {
    conditions.push(`date(${alias}.submitted_at) <= date(?)`);
    params.push(filters.endDate);
  }
  if (filters.areaId) {
    conditions.push(`${householdAlias}.area_id = ?`);
    params.push(filters.areaId);
  }
  if (filters.coordinatorId) {
    conditions.push(`${alias}.coordinator_id = ?`);
    params.push(filters.coordinatorId);
  }
  if (filters.visitNumber) {
    conditions.push(`${alias}.visit_number = ?`);
    params.push(filters.visitNumber);
  }

  return {
    whereSql: conditions.join(' AND '),
    params,
  };
}

export function getAnalyticsOverview(filters: AnalyticsFilters) {
  const db = getDb();

  // Household counts (optionally filtered by area or active coordinator)
  const hConditions: string[] = ['1=1'];
  const hParams: unknown[] = [];
  if (filters.areaId) {
    hConditions.push('h.area_id = ?');
    hParams.push(filters.areaId);
  }
  if (filters.coordinatorId) {
    hConditions.push('ha.coordinator_id = ?');
    hParams.push(filters.coordinatorId);
  }

  const householdTotals = db
    .prepare(
      `SELECT
         COUNT(DISTINCT h.id) AS totalHouseholds,
         COUNT(DISTINCT CASE WHEN ha.id IS NOT NULL THEN h.id END) AS totalAssignedHouseholds
       FROM households h
       LEFT JOIN household_assignments ha ON ha.household_id = h.id AND ha.ended_at IS NULL
       WHERE ${hConditions.join(' AND ')}`
    )
    .get(...hParams) as { totalHouseholds: number; totalAssignedHouseholds: number };

  const coordCountRow = db
    .prepare("SELECT COUNT(*) AS count FROM users WHERE role = 'coordinator' AND is_active = 1")
    .get() as { count: number };

  const { whereSql, params } = buildVisitWhereClause(filters);

  const visitStats = db
    .prepare(
      `SELECT
         COUNT(CASE WHEN v.visit_number = 1 THEN 1 END) AS firstVisitsCompleted,
         COUNT(CASE WHEN v.visit_number = 2 THEN 1 END) AS secondVisitsCompleted,
         COUNT(*) AS totalSubmittedSurveys
       FROM visits v
       JOIN households h ON h.id = v.household_id
       WHERE ${whereSql}`
    )
    .get(...params) as {
      firstVisitsCompleted: number;
      secondVisitsCompleted: number;
      totalSubmittedSurveys: number;
    };

  // Pending follow-ups = households where Visit 1 is submitted and Visit 2 is not submitted
  const pendingFollowUpsRow = db
    .prepare(
      `SELECT COUNT(*) AS count
       FROM v_household_status hs
       WHERE hs.visit1_status = 'submitted'
         AND (hs.visit2_status IS NULL OR hs.visit2_status != 'submitted')
         ${filters.areaId ? 'AND hs.area_id = ?' : ''}
         ${filters.coordinatorId ? 'AND hs.coordinator_id = ?' : ''}`
    )
    .get(
      ...[
        ...(filters.areaId ? [filters.areaId] : []),
        ...(filters.coordinatorId ? [filters.coordinatorId] : []),
      ]
    ) as { count: number };

  return {
    totalHouseholds: householdTotals.totalHouseholds,
    totalAssignedHouseholds: householdTotals.totalAssignedHouseholds,
    totalCoordinators: coordCountRow.count,
    firstVisitsCompleted: visitStats.firstVisitsCompleted,
    secondVisitsCompleted: visitStats.secondVisitsCompleted,
    pendingFollowUps: pendingFollowUpsRow.count,
    totalSubmittedSurveys: visitStats.totalSubmittedSurveys,
  };
}

export function getAreaCoverage(filters: AnalyticsFilters) {
  const db = getDb();
  const conditions: string[] = ['1=1'];
  const params: unknown[] = [];

  if (filters.areaId) {
    conditions.push('a.id = ?');
    params.push(filters.areaId);
  }
  if (filters.coordinatorId) {
    conditions.push('ha.coordinator_id = ?');
    params.push(filters.coordinatorId);
  }

  return db
    .prepare(
      `SELECT
         a.id AS areaId,
         a.area_name AS areaName,
         COUNT(DISTINCT h.id) AS totalHouseholds,
         COUNT(DISTINCT CASE WHEN v1.status = 'submitted' THEN h.id END) AS visit1Completed,
         COUNT(DISTINCT CASE WHEN v2.status = 'submitted' THEN h.id END) AS visit2Completed,
         COUNT(DISTINCT CASE WHEN v1.status IS NULL OR v1.status = 'draft' THEN h.id END) AS pendingVisit1
       FROM areas a
       LEFT JOIN households h ON h.area_id = a.id
       LEFT JOIN household_assignments ha ON ha.household_id = h.id AND ha.ended_at IS NULL
       LEFT JOIN visits v1 ON v1.household_id = h.id AND v1.visit_number = 1
       LEFT JOIN visits v2 ON v2.household_id = h.id AND v2.visit_number = 2
       WHERE ${conditions.join(' AND ')}
       GROUP BY a.id, a.area_name
       ORDER BY a.area_name ASC`
    )
    .all(...params);
}

export function getTopOptionCountsByCategory(category: string, filters: AnalyticsFilters) {
  const db = getDb();
  const { whereSql, params } = buildVisitWhereClause(filters);

  return db
    .prepare(
      `SELECT
         qo.option_label AS label,
         COUNT(*) AS count
       FROM visits v
       JOIN households h ON h.id = v.household_id
       JOIN responses r ON r.visit_id = v.id
       JOIN questions q ON q.id = r.question_id
       JOIN response_selected_options rso ON rso.response_id = r.id
       JOIN question_options qo ON qo.id = rso.option_id
       WHERE ${whereSql}
         AND LOWER(q.category) = LOWER(?)
       GROUP BY qo.option_label
       ORDER BY count DESC, qo.option_label ASC
       LIMIT 10`
    )
    .all(...params, category) as Array<{ label: string; count: number }>;
}

export function getVisitComparison(filters: AnalyticsFilters) {
  const db = getDb();
  const baseFilters = { ...filters, visitNumber: undefined };
  const { whereSql, params } = buildVisitWhereClause(baseFilters);

  const byVisit = db
    .prepare(
      `SELECT
         v.visit_number AS visitNumber,
         COUNT(DISTINCT v.id) AS submittedCount,
         ROUND(AVG(CASE WHEN q.question_type = 'number' THEN CAST(r.answer_text AS REAL) END), 2) AS avgDemandScore
       FROM visits v
       JOIN households h ON h.id = v.household_id
       LEFT JOIN responses r ON r.visit_id = v.id
       LEFT JOIN questions q ON q.id = r.question_id
       WHERE ${whereSql}
       GROUP BY v.visit_number
       ORDER BY v.visit_number ASC`
    )
    .all(...params) as Array<{ visitNumber: number; submittedCount: number; avgDemandScore: number | null }>;

  const satisfactionByVisit = db
    .prepare(
      `SELECT
         v.visit_number AS visitNumber,
         qo.option_label AS optionLabel,
         COUNT(*) AS count
       FROM visits v
       JOIN households h ON h.id = v.household_id
       JOIN responses r ON r.visit_id = v.id
       JOIN questions q ON q.id = r.question_id
       JOIN response_selected_options rso ON rso.response_id = r.id
       JOIN question_options qo ON qo.id = rso.option_id
       WHERE ${whereSql}
         AND LOWER(q.category) = 'satisfaction'
         AND q.question_type = 'single_choice'
       GROUP BY v.visit_number, qo.option_label
       ORDER BY v.visit_number ASC, count DESC`
    )
    .all(...params);

  return {
    byVisit,
    satisfactionByVisit,
  };
}

export function getSubmissionTrends(filters: AnalyticsFilters) {
  const db = getDb();
  const { whereSql, params } = buildVisitWhereClause(filters);

  return db
    .prepare(
      `SELECT
         date(v.submitted_at) AS date,
         COUNT(CASE WHEN v.visit_number = 1 THEN 1 END) AS visit1Count,
         COUNT(CASE WHEN v.visit_number = 2 THEN 1 END) AS visit2Count,
         COUNT(*) AS totalCount
       FROM visits v
       JOIN households h ON h.id = v.household_id
       WHERE ${whereSql}
         AND v.submitted_at IS NOT NULL
       GROUP BY date(v.submitted_at)
       ORDER BY date(v.submitted_at) ASC`
    )
    .all(...params);
}
