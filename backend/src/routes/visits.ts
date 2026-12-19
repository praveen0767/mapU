import { Router } from 'express';
import { z } from 'zod';
import { getDb } from '../db/connection.js';
import { authenticate } from '../middleware/auth.js';
import { getVisitWithDetails, saveVisitDraft, submitVisit } from '../services/visitService.js';
import { AppError } from '../utils/errors.js';

const router = Router();

router.use(authenticate);

router.get('/', (req, res, next) => {
  try {
    const db = getDb();
    const user = req.user!;
    const status = typeof req.query.status === 'string' ? req.query.status : '';
    const visitNumber = req.query.visitNumber ? Number(req.query.visitNumber) : undefined;
    const areaId = req.query.areaId ? Number(req.query.areaId) : undefined;
    const page = Math.max(1, Number(req.query.page || 1));
    const limit = Math.min(100, Math.max(1, Number(req.query.limit || 25)));
    const offset = (page - 1) * limit;

    const conditions: string[] = ['1=1'];
    const params: unknown[] = [];

    if (user.role === 'coordinator') {
      conditions.push('v.coordinator_id = ?');
      params.push(user.id);
    }
    if (status === 'draft' || status === 'submitted') {
      conditions.push('v.status = ?');
      params.push(status);
    }
    if (visitNumber === 1 || visitNumber === 2) {
      conditions.push('v.visit_number = ?');
      params.push(visitNumber);
    }
    if (areaId) {
      conditions.push('h.area_id = ?');
      params.push(areaId);
    }

    const fromJoin = `
      FROM visits v
      JOIN households h ON h.id = v.household_id
      JOIN areas a ON a.id = h.area_id
      JOIN users u ON u.id = v.coordinator_id
      JOIN survey_versions sv ON sv.id = v.survey_version_id
      WHERE ${conditions.join(' AND ')}
    `;

    const totalRow = db.prepare(`SELECT COUNT(*) AS total ${fromJoin}`).get(...params) as { total: number };
    const visits = db
      .prepare(
        `SELECT
           v.id,
           v.household_id,
           h.household_code,
           h.household_name,
           a.area_name,
           v.coordinator_id,
           u.full_name AS coordinator_name,
           v.survey_version_id,
           sv.version_number,
           v.visit_number,
           v.status,
           v.notes,
           v.started_at,
           v.submitted_at,
           v.created_at
         ${fromJoin}
         ORDER BY COALESCE(v.submitted_at, v.started_at) DESC, v.id DESC
         LIMIT ? OFFSET ?`
      )
      .all(...params, limit, offset);

    res.json({
      visits,
      pagination: {
        page,
        limit,
        total: totalRow.total,
        totalPages: Math.ceil(totalRow.total / limit),
      },
    });
  } catch (err) {
    next(err);
  }
});

router.get('/:id', (req, res, next) => {
  try {
    const id = Number(req.params.id);
    if (!Number.isInteger(id) || id <= 0) {
      throw new AppError(400, 'INVALID_ID', 'Invalid visit ID.');
    }

    const visit = getVisitWithDetails(id, req.user!);
    res.json({ visit });
  } catch (err) {
    next(err);
  }
});

const answerSchema = z.object({
  questionId: z.number().int().positive(),
  answerText: z.string().max(2000).optional().nullable(),
  selectedOptionIds: z.array(z.number().int().positive()).optional(),
});

const draftSchema = z.object({
  householdId: z.number().int().positive(),
  visitNumber: z.union([z.literal(1), z.literal(2)]),
  notes: z.string().max(2000).optional().nullable(),
  answers: z.array(answerSchema).default([]),
});

router.post('/draft', (req, res, next) => {
  try {
    const payload = draftSchema.parse(req.body);
    const visit = saveVisitDraft(req.user!, payload);
    res.json({ visit });
  } catch (err) {
    next(err);
  }
});

const submitSchema = z
  .object({
    notes: z.string().max(2000).optional().nullable(),
    answers: z.array(answerSchema).optional(),
  })
  .optional();

router.post('/:id/submit', (req, res, next) => {
  try {
    const visitId = Number(req.params.id);
    if (!Number.isInteger(visitId) || visitId <= 0) {
      throw new AppError(400, 'INVALID_ID', 'Invalid visit ID.');
    }

    const payload = submitSchema.parse(req.body);
    const visit = submitVisit(req.user!, visitId, payload);
    res.json({ visit });
  } catch (err) {
    next(err);
  }
});

export default router;
