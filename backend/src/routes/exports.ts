import { Router } from 'express';
import { getDb } from '../db/connection.js';
import { authenticate, requireAdmin } from '../middleware/auth.js';

const router = Router();

router.use(authenticate, requireAdmin);

function escapeCsvCell(value: unknown): string {
  if (value === null || value === undefined) return '';
  const str = String(value);
  if (/[",\r\n]/.test(str)) {
    return `"${str.replace(/"/g, '""')}"`;
  }
  return str;
}

function toCsv(headers: string[], rows: Array<Record<string, unknown>>, keys: string[]): string {
  const headerLine = headers.map(escapeCsvCell).join(',');
  const dataLines = rows.map((row) => keys.map((k) => escapeCsvCell(row[k])).join(','));
  return [headerLine, ...dataLines].join('\r\n');
}

router.get('/households', (_req, res, next) => {
  try {
    const db = getDb();
    const rows = db
      .prepare(
        `SELECT
           h.household_code,
           h.household_name,
           a.area_name,
           h.address,
           h.contact_number,
           COALESCE(u.full_name, 'Unassigned') AS coordinator_name,
           COALESCE(v1.status, 'pending') AS visit1_status,
           v1.submitted_at AS visit1_submitted_at,
           COALESCE(v2.status, 'pending') AS visit2_status,
           v2.submitted_at AS visit2_submitted_at,
           h.created_at
         FROM households h
         JOIN areas a ON a.id = h.area_id
         LEFT JOIN household_assignments ha ON ha.household_id = h.id AND ha.ended_at IS NULL
         LEFT JOIN users u ON u.id = ha.coordinator_id
         LEFT JOIN visits v1 ON v1.household_id = h.id AND v1.visit_number = 1
         LEFT JOIN visits v2 ON v2.household_id = h.id AND v2.visit_number = 2
         ORDER BY h.household_code ASC`
      )
      .all() as Array<Record<string, unknown>>;

    const csv = toCsv(
      [
        'Household Code',
        'Household Name',
        'Area',
        'Address',
        'Contact Number',
        'Assigned Coordinator',
        'Visit 1 Status',
        'Visit 1 Submitted At',
        'Visit 2 Status',
        'Visit 2 Submitted At',
        'Registered At',
      ],
      rows,
      [
        'household_code',
        'household_name',
        'area_name',
        'address',
        'contact_number',
        'coordinator_name',
        'visit1_status',
        'visit1_submitted_at',
        'visit2_status',
        'visit2_submitted_at',
        'created_at',
      ]
    );

    res.setHeader('Content-Type', 'text/csv; charset=utf-8');
    res.setHeader('Content-Disposition', 'attachment; filename="mapu_households.csv"');
    res.send(csv);
  } catch (err) {
    next(err);
  }
});

router.get('/responses', (_req, res, next) => {
  try {
    const db = getDb();
    const rows = db
      .prepare(
        `SELECT
           v.id AS visit_id,
           h.household_code,
           h.household_name,
           a.area_name,
           u.full_name AS coordinator_name,
           sv.version_number AS survey_version,
           v.visit_number,
           v.submitted_at,
           q.category,
           q.question_text,
           q.question_type,
           COALESCE(GROUP_CONCAT(qo.option_label, '; '), r.answer_text, '') AS answer_value
         FROM visits v
         JOIN households h ON h.id = v.household_id
         JOIN areas a ON a.id = h.area_id
         JOIN users u ON u.id = v.coordinator_id
         JOIN survey_versions sv ON sv.id = v.survey_version_id
         JOIN responses r ON r.visit_id = v.id
         JOIN questions q ON q.id = r.question_id
         LEFT JOIN response_selected_options rso ON rso.response_id = r.id
         LEFT JOIN question_options qo ON qo.id = rso.option_id
         WHERE v.status = 'submitted'
         GROUP BY v.id, q.id
         ORDER BY v.submitted_at DESC, v.id ASC, q.display_order ASC`
      )
      .all() as Array<Record<string, unknown>>;

    const csv = toCsv(
      [
        'Visit ID',
        'Household Code',
        'Household Name',
        'Area',
        'Coordinator',
        'Survey Version',
        'Visit Number',
        'Submitted At',
        'Category',
        'Question',
        'Question Type',
        'Answer',
      ],
      rows,
      [
        'visit_id',
        'household_code',
        'household_name',
        'area_name',
        'coordinator_name',
        'survey_version',
        'visit_number',
        'submitted_at',
        'category',
        'question_text',
        'question_type',
        'answer_value',
      ]
    );

    res.setHeader('Content-Type', 'text/csv; charset=utf-8');
    res.setHeader('Content-Disposition', 'attachment; filename="mapu_survey_responses.csv"');
    res.send(csv);
  } catch (err) {
    next(err);
  }
});

router.get('/assignments', (_req, res, next) => {
  try {
    const db = getDb();
    const rows = db
      .prepare(
        `SELECT
           ha.id AS assignment_id,
           h.household_code,
           h.household_name,
           a.area_name,
           u.full_name AS coordinator_name,
           u.email AS coordinator_email,
           ha.assigned_at,
           COALESCE(ha.ended_at, 'Active') AS status_or_ended_at
         FROM household_assignments ha
         JOIN households h ON h.id = ha.household_id
         JOIN areas a ON a.id = h.area_id
         JOIN users u ON u.id = ha.coordinator_id
         ORDER BY ha.assigned_at DESC`
      )
      .all() as Array<Record<string, unknown>>;

    const csv = toCsv(
      ['Assignment ID', 'Household Code', 'Household Name', 'Area', 'Coordinator', 'Coordinator Email', 'Assigned At', 'Ended At'],
      rows,
      ['assignment_id', 'household_code', 'household_name', 'area_name', 'coordinator_name', 'coordinator_email', 'assigned_at', 'status_or_ended_at']
    );

    res.setHeader('Content-Type', 'text/csv; charset=utf-8');
    res.setHeader('Content-Disposition', 'attachment; filename="mapu_assignments.csv"');
    res.send(csv);
  } catch (err) {
    next(err);
  }
});

router.get('/visits', (_req, res, next) => {
  try {
    const db = getDb();
    const rows = db
      .prepare(
        `SELECT
           v.id AS visit_id,
           h.household_code,
           h.household_name,
           a.area_name,
           u.full_name AS coordinator_name,
           sv.version_number,
           v.visit_number,
           v.status,
           v.started_at,
           v.submitted_at,
           v.notes
         FROM visits v
         JOIN households h ON h.id = v.household_id
         JOIN areas a ON a.id = h.area_id
         JOIN users u ON u.id = v.coordinator_id
         JOIN survey_versions sv ON sv.id = v.survey_version_id
         ORDER BY v.created_at DESC`
      )
      .all() as Array<Record<string, unknown>>;

    const csv = toCsv(
      ['Visit ID', 'Household Code', 'Household Name', 'Area', 'Coordinator', 'Survey Version', 'Visit Number', 'Status', 'Started At', 'Submitted At', 'Notes'],
      rows,
      ['visit_id', 'household_code', 'household_name', 'area_name', 'coordinator_name', 'version_number', 'visit_number', 'status', 'started_at', 'submitted_at', 'notes']
    );

    res.setHeader('Content-Type', 'text/csv; charset=utf-8');
    res.setHeader('Content-Disposition', 'attachment; filename="mapu_visits.csv"');
    res.send(csv);
  } catch (err) {
    next(err);
  }
});

router.get('/areas', (_req, res, next) => {
  try {
    const db = getDb();
    const rows = db
      .prepare(
        `SELECT
           a.area_name,
           COUNT(DISTINCT h.id) AS total_households,
           COUNT(DISTINCT CASE WHEN v1.status = 'submitted' THEN h.id END) AS visit1_completed,
           COUNT(DISTINCT CASE WHEN v2.status = 'submitted' THEN h.id END) AS visit2_completed,
           COUNT(DISTINCT CASE WHEN v1.status IS NULL OR v1.status = 'draft' THEN h.id END) AS pending_visit1
         FROM areas a
         LEFT JOIN households h ON h.area_id = a.id
         LEFT JOIN visits v1 ON v1.household_id = h.id AND v1.visit_number = 1
         LEFT JOIN visits v2 ON v2.household_id = h.id AND v2.visit_number = 2
         GROUP BY a.id, a.area_name
         ORDER BY a.area_name ASC`
      )
      .all() as Array<Record<string, unknown>>;

    const csv = toCsv(
      ['Area', 'Total Households', 'Visit 1 Completed', 'Visit 2 Completed', 'Pending Visit 1'],
      rows,
      ['area_name', 'total_households', 'visit1_completed', 'visit2_completed', 'pending_visit1']
    );

    res.setHeader('Content-Type', 'text/csv; charset=utf-8');
    res.setHeader('Content-Disposition', 'attachment; filename="mapu_area_summary.csv"');
    res.send(csv);
  } catch (err) {
    next(err);
  }
});

export default router;
