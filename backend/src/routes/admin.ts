import { Router } from 'express';
import { getDb } from '../db/connection.js';
import { authenticate, requireAdmin } from '../middleware/auth.js';
import { getAnalyticsOverview } from '../services/analyticsService.js';
import coordinatorRoutes from './coordinators.js';
import assignmentRoutes from './assignments.js';
import surveyRoutes from './surveys.js';

const router = Router();

router.use(authenticate, requireAdmin);

router.get('/overview', (_req, res, next) => {
  try {
    res.json({ overview: getAnalyticsOverview({}) });
  } catch (err) {
    next(err);
  }
});

router.use('/coordinators', coordinatorRoutes);
router.use('/assignments', assignmentRoutes);

// GET /api/admin/responses — survey response viewer
router.get('/responses', (req, res, next) => {
  try {
    const db = getDb();
    const visitNumber = req.query.visitNumber ? Number(req.query.visitNumber) : undefined;
    const areaId = req.query.areaId ? Number(req.query.areaId) : undefined;
    const limit = Math.min(200, Math.max(1, Number(req.query.limit || 50)));

    const conditions: string[] = ["v.status = 'submitted'"];
    const params: unknown[] = [];
    if (visitNumber === 1 || visitNumber === 2) {
      conditions.push('v.visit_number = ?');
      params.push(visitNumber);
    }
    if (areaId) {
      conditions.push('h.area_id = ?');
      params.push(areaId);
    }

    const responses = db
      .prepare(
        `SELECT
           v.id AS visit_id,
           v.visit_number,
           v.submitted_at,
           h.id AS household_id,
           h.household_code,
           h.household_name,
           a.area_name,
           u.full_name AS coordinator_name,
           q.id AS question_id,
           q.category,
           q.question_text,
           q.question_type,
           COALESCE(GROUP_CONCAT(qo.option_label, '; '), r.answer_text, '') AS answer_value
         FROM visits v
         JOIN households h ON h.id = v.household_id
         JOIN areas a ON a.id = h.area_id
         JOIN users u ON u.id = v.coordinator_id
         JOIN responses r ON r.visit_id = v.id
         JOIN questions q ON q.id = r.question_id
         LEFT JOIN response_selected_options rso ON rso.response_id = r.id
         LEFT JOIN question_options qo ON qo.id = rso.option_id
         WHERE ${conditions.join(' AND ')}
         GROUP BY v.id, q.id
         ORDER BY v.submitted_at DESC, q.display_order ASC
         LIMIT ?`
      )
      .all(...params, limit);

    res.json({ responses });
  } catch (err) {
    next(err);
  }
});

// GET /api/admin/questions — returns active survey version's questions (including inactive)
router.get('/questions', (_req, res, next) => {
  try {
    const db = getDb();
    const active = db
      .prepare("SELECT id FROM survey_versions WHERE status = 'active' ORDER BY version_number DESC LIMIT 1")
      .get() as { id: number } | undefined;

    if (!active) {
      res.json({ questions: [] });
      return;
    }

    const questions = db
      .prepare(
        `SELECT id, survey_version_id, question_text, category, question_type, is_required, display_order, is_active
         FROM questions WHERE survey_version_id = ? ORDER BY display_order ASC`
      )
      .all(active.id);

    res.json({ questions });
  } catch (err) {
    next(err);
  }
});

// Forward /api/admin/questions POST/PUT to surveyRoutes
router.use('/', surveyRoutes);

export default router;
