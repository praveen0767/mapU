import { Router } from 'express';
import { z } from 'zod';
import { getDb } from '../db/connection.js';
import { authenticate, requireAdmin } from '../middleware/auth.js';
import { AppError } from '../utils/errors.js';

const router = Router();

router.use(authenticate);

function getSurveyWithQuestions(surveyVersionId: number, includeInactive = false) {
  const db = getDb();
  const survey = db
    .prepare('SELECT id, version_number, title, status, created_at FROM survey_versions WHERE id = ?')
    .get(surveyVersionId) as Record<string, unknown> | undefined;

  if (!survey) {
    return null;
  }

  const questions = db
    .prepare(
      `SELECT id, survey_version_id, question_text, category, question_type, is_required, display_order, is_active
       FROM questions
       WHERE survey_version_id = ? ${includeInactive ? '' : 'AND is_active = 1'}
       ORDER BY display_order ASC, id ASC`
    )
    .all(surveyVersionId) as Array<Record<string, unknown>>;

  const options = db
    .prepare(
      `SELECT qo.id, qo.question_id, qo.option_label, qo.display_order
       FROM question_options qo
       JOIN questions q ON q.id = qo.question_id
       WHERE q.survey_version_id = ?
       ORDER BY qo.display_order ASC, qo.id ASC`
    )
    .all(surveyVersionId) as Array<{
      id: number;
      question_id: number;
      option_label: string;
      display_order: number;
    }>;

  const optsByQ = new Map<number, typeof options>();
  for (const o of options) {
    const arr = optsByQ.get(o.question_id) || [];
    arr.push(o);
    optsByQ.set(o.question_id, arr);
  }

  return {
    ...survey,
    questions: questions.map((q) => ({
      ...q,
      is_required: Boolean(q.is_required),
      is_active: Boolean(q.is_active),
      options: optsByQ.get(Number(q.id)) || [],
    })),
  };
}

router.get('/active', (_req, res, next) => {
  try {
    const db = getDb();
    const active = db
      .prepare("SELECT id FROM survey_versions WHERE status = 'active' ORDER BY version_number DESC LIMIT 1")
      .get() as { id: number } | undefined;

    if (!active) {
      throw new AppError(404, 'NO_ACTIVE_SURVEY', 'No active survey version found.');
    }

    res.json({ survey: getSurveyWithQuestions(active.id, false) });
  } catch (err) {
    next(err);
  }
});

router.get('/versions', requireAdmin, (_req, res, next) => {
  try {
    const db = getDb();
    const versions = db
      .prepare(
        `SELECT sv.*, COUNT(q.id) AS questionCount
         FROM survey_versions sv
         LEFT JOIN questions q ON q.survey_version_id = sv.id
         GROUP BY sv.id
         ORDER BY sv.version_number DESC`
      )
      .all();
    res.json({ versions });
  } catch (err) {
    next(err);
  }
});

router.get('/:id/questions', (req, res, next) => {
  try {
    const id = Number(req.params.id);
    if (!Number.isInteger(id) || id <= 0) {
      throw new AppError(400, 'INVALID_ID', 'Invalid survey version ID.');
    }
    const includeInactive = req.user?.role === 'admin' && req.query.includeInactive === 'true';
    const survey = getSurveyWithQuestions(id, includeInactive);
    if (!survey) {
      throw new AppError(404, 'SURVEY_NOT_FOUND', 'Survey version not found.');
    }
    res.json({ survey });
  } catch (err) {
    next(err);
  }
});

const createVersionSchema = z.object({
  title: z.string().trim().min(3, 'Survey title is required').max(150),
  cloneFromVersionId: z.number().int().positive().optional().nullable(),
  activateImmediately: z.boolean().default(true),
});

router.post('/versions', requireAdmin, (req, res, next) => {
  try {
    const body = createVersionSchema.parse(req.body);
    const db = getDb();

    const newVersionId = db.transaction(() => {
      const maxRow = db
        .prepare('SELECT COALESCE(MAX(version_number), 0) AS maxVer FROM survey_versions')
        .get() as { maxVer: number };
      const nextVersionNumber = maxRow.maxVer + 1;

      if (body.activateImmediately) {
        db.prepare("UPDATE survey_versions SET status = 'archived' WHERE status = 'active'").run();
      }

      const svRes = db
        .prepare('INSERT INTO survey_versions (version_number, title, status) VALUES (?, ?, ?)')
        .run(nextVersionNumber, body.title, body.activateImmediately ? 'active' : 'draft');

      const svId = Number(svRes.lastInsertRowid);

      if (body.cloneFromVersionId) {
        const sourceQuestions = db
          .prepare('SELECT * FROM questions WHERE survey_version_id = ? ORDER BY display_order ASC')
          .all(body.cloneFromVersionId) as Array<{
            id: number;
            question_text: string;
            category: string;
            question_type: string;
            is_required: number;
            display_order: number;
            is_active: number;
          }>;

        const insertQ = db.prepare(
          `INSERT INTO questions (survey_version_id, question_text, category, question_type, is_required, display_order, is_active)
           VALUES (?, ?, ?, ?, ?, ?, ?)`
        );
        const getOpts = db.prepare(
          'SELECT option_label, display_order FROM question_options WHERE question_id = ? ORDER BY display_order ASC'
        );
        const insertOpt = db.prepare(
          'INSERT INTO question_options (question_id, option_label, display_order) VALUES (?, ?, ?)'
        );

        for (const q of sourceQuestions) {
          const qIns = insertQ.run(
            svId,
            q.question_text,
            q.category,
            q.question_type,
            q.is_required,
            q.display_order,
            q.is_active
          );
          const newQId = Number(qIns.lastInsertRowid);
          const opts = getOpts.all(q.id) as Array<{ option_label: string; display_order: number }>;
          for (const opt of opts) {
            insertOpt.run(newQId, opt.option_label, opt.display_order);
          }
        }
      }

      return svId;
    })();

    res.status(201).json({ survey: getSurveyWithQuestions(newVersionId, true) });
  } catch (err) {
    next(err);
  }
});

const questionSchema = z.object({
  surveyVersionId: z.number().int().positive(),
  questionText: z.string().trim().min(3, 'Question text is required').max(300),
  category: z.string().trim().min(2, 'Category is required').max(80),
  questionType: z.enum(['single_choice', 'multiple_choice', 'yes_no', 'short_text', 'number']),
  isRequired: z.boolean().default(true),
  displayOrder: z.number().int().min(1).optional(),
  isActive: z.boolean().default(true),
  options: z.array(z.string().trim().min(1)).optional(),
});

router.post('/questions', requireAdmin, (req, res, next) => {
  try {
    const body = questionSchema.parse(req.body);
    const db = getDb();

    const sv = db.prepare('SELECT id FROM survey_versions WHERE id = ?').get(body.surveyVersionId);
    if (!sv) {
      throw new AppError(404, 'SURVEY_NOT_FOUND', 'Survey version not found.');
    }

    // Prevent mutating a survey version that already has submitted visits; require a new version instead
    const usedInSubmitted = db
      .prepare("SELECT 1 FROM visits WHERE survey_version_id = ? AND status = 'submitted' LIMIT 1")
      .get(body.surveyVersionId);
    if (usedInSubmitted) {
      throw new AppError(
        409,
        'SURVEY_VERSION_LOCKED',
        'This survey version already has submitted responses. Create a new survey version to add questions without altering historical data.'
      );
    }

    const questionId = db.transaction(() => {
      const orderRow = db
        .prepare('SELECT COALESCE(MAX(display_order), 0) AS maxOrder FROM questions WHERE survey_version_id = ?')
        .get(body.surveyVersionId) as { maxOrder: number };
      const order = body.displayOrder ?? orderRow.maxOrder + 1;

      const ins = db
        .prepare(
          `INSERT INTO questions (survey_version_id, question_text, category, question_type, is_required, display_order, is_active)
           VALUES (?, ?, ?, ?, ?, ?, ?)`
        )
        .run(
          body.surveyVersionId,
          body.questionText,
          body.category,
          body.questionType,
          body.isRequired ? 1 : 0,
          order,
          body.isActive ? 1 : 0
        );

      const qId = Number(ins.lastInsertRowid);
      const optionLabels =
        body.questionType === 'yes_no' && (!body.options || body.options.length === 0)
          ? ['Yes', 'No']
          : body.options || [];

      const insOpt = db.prepare(
        'INSERT INTO question_options (question_id, option_label, display_order) VALUES (?, ?, ?)'
      );
      optionLabels.forEach((label, idx) => {
        insOpt.run(qId, label, idx + 1);
      });

      return qId;
    })();

    const created = db.prepare('SELECT * FROM questions WHERE id = ?').get(questionId) as Record<string, unknown>;
    const options = db
      .prepare('SELECT * FROM question_options WHERE question_id = ? ORDER BY display_order ASC')
      .all(questionId);

    res.status(201).json({
      question: {
        ...created,
        is_required: Boolean(created.is_required),
        is_active: Boolean(created.is_active),
        options,
      },
    });
  } catch (err) {
    next(err);
  }
});

const updateQuestionSchema = z.object({
  questionText: z.string().trim().min(3).max(300).optional(),
  category: z.string().trim().min(2).max(80).optional(),
  questionType: z.enum(['single_choice', 'multiple_choice', 'yes_no', 'short_text', 'number']).optional(),
  isRequired: z.boolean().optional(),
  displayOrder: z.number().int().min(1).optional(),
  isActive: z.boolean().optional(),
  options: z.array(z.string().trim().min(1)).optional(),
});

router.put('/questions/:id', requireAdmin, (req, res, next) => {
  try {
    const questionId = Number(req.params.id);
    if (!Number.isInteger(questionId) || questionId <= 0) {
      throw new AppError(400, 'INVALID_ID', 'Invalid question ID.');
    }

    const body = updateQuestionSchema.parse(req.body);
    const db = getDb();

    const existing = db.prepare('SELECT * FROM questions WHERE id = ?').get(questionId) as
      | {
          id: number;
          survey_version_id: number;
          question_text: string;
          category: string;
          question_type: string;
          is_required: number;
          display_order: number;
          is_active: number;
        }
      | undefined;

    if (!existing) {
      throw new AppError(404, 'QUESTION_NOT_FOUND', 'Question not found.');
    }

    const usedInSubmitted = db
      .prepare("SELECT 1 FROM visits WHERE survey_version_id = ? AND status = 'submitted' LIMIT 1")
      .get(existing.survey_version_id);

    if (usedInSubmitted) {
      throw new AppError(
        409,
        'SURVEY_VERSION_LOCKED',
        'This survey version already has submitted responses. Create a new survey version to modify questions.'
      );
    }

    db.transaction(() => {
      db.prepare(
        `UPDATE questions
         SET question_text = ?, category = ?, question_type = ?, is_required = ?, display_order = ?, is_active = ?
         WHERE id = ?`
      ).run(
        body.questionText ?? existing.question_text,
        body.category ?? existing.category,
        body.questionType ?? existing.question_type,
        body.isRequired !== undefined ? (body.isRequired ? 1 : 0) : existing.is_required,
        body.displayOrder ?? existing.display_order,
        body.isActive !== undefined ? (body.isActive ? 1 : 0) : existing.is_active,
        questionId
      );

      if (body.options !== undefined) {
        db.prepare('DELETE FROM question_options WHERE question_id = ?').run(questionId);
        const insOpt = db.prepare(
          'INSERT INTO question_options (question_id, option_label, display_order) VALUES (?, ?, ?)'
        );
        body.options.forEach((label, idx) => {
          insOpt.run(questionId, label, idx + 1);
        });
      }
    })();

    const updated = db.prepare('SELECT * FROM questions WHERE id = ?').get(questionId) as Record<string, unknown>;
    const options = db
      .prepare('SELECT * FROM question_options WHERE question_id = ? ORDER BY display_order ASC')
      .all(questionId);

    res.json({
      question: {
        ...updated,
        is_required: Boolean(updated.is_required),
        is_active: Boolean(updated.is_active),
        options,
      },
    });
  } catch (err) {
    next(err);
  }
});

export default router;
