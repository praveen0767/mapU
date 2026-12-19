import { getDb } from '../db/connection.js';
import type { AuthUser } from '../middleware/auth.js';
import { AppError } from '../utils/errors.js';

export interface AnswerInput {
  questionId: number;
  answerText?: string | null;
  selectedOptionIds?: number[];
}

export interface SaveDraftInput {
  householdId: number;
  visitNumber: 1 | 2;
  notes?: string | null;
  answers: AnswerInput[];
}

export interface SubmitVisitInput {
  notes?: string | null;
  answers?: AnswerInput[];
}

function assertHouseholdAccess(householdId: number, user: AuthUser): void {
  const db = getDb();
  const household = db.prepare('SELECT id FROM households WHERE id = ?').get(householdId);
  if (!household) {
    throw new AppError(404, 'HOUSEHOLD_NOT_FOUND', 'Household not found.');
  }

  if (user.role === 'coordinator') {
    const assignment = db
      .prepare(
        'SELECT id FROM household_assignments WHERE household_id = ? AND coordinator_id = ? AND ended_at IS NULL'
      )
      .get(householdId, user.id);

    if (!assignment) {
      throw new AppError(403, 'FORBIDDEN', 'You are not assigned to this household.');
    }
  }
}

function assertVisitSequence(householdId: number, visitNumber: 1 | 2): void {
  if (visitNumber === 2) {
    const db = getDb();
    const visit1 = db
      .prepare('SELECT id, status FROM visits WHERE household_id = ? AND visit_number = 1')
      .get(householdId) as { id: number; status: string } | undefined;

    if (!visit1 || visit1.status !== 'submitted') {
      throw new AppError(
        400,
        'INVALID_VISIT_SEQUENCE',
        'Visit 2 cannot be started or submitted until Visit 1 is submitted.'
      );
    }
  }
}

function persistAnswers(
  visitId: number,
  surveyVersionId: number,
  answers: AnswerInput[]
): void {
  const db = getDb();

  const questionRows = db
    .prepare(
      'SELECT id, question_type, is_active FROM questions WHERE survey_version_id = ?'
    )
    .all(surveyVersionId) as Array<{ id: number; question_type: string; is_active: number }>;

  const questionMap = new Map(questionRows.map((q) => [q.id, q]));

  const optionRows = db
    .prepare(
      `SELECT qo.id, qo.question_id
       FROM question_options qo
       JOIN questions q ON q.id = qo.question_id
       WHERE q.survey_version_id = ?`
    )
    .all(surveyVersionId) as Array<{ id: number; question_id: number }>;

  const validOptionsByQuestion = new Map<number, Set<number>>();
  for (const opt of optionRows) {
    let set = validOptionsByQuestion.get(opt.question_id);
    if (!set) {
      set = new Set<number>();
      validOptionsByQuestion.set(opt.question_id, set);
    }
    set.add(opt.id);
  }

  const upsertResponse = db.prepare(`
    INSERT INTO responses (visit_id, question_id, answer_text)
    VALUES (?, ?, ?)
    ON CONFLICT(visit_id, question_id) DO UPDATE SET answer_text = excluded.answer_text
  `);
  const getResponseId = db.prepare(
    'SELECT id FROM responses WHERE visit_id = ? AND question_id = ?'
  );
  const clearSelectedOptions = db.prepare(
    'DELETE FROM response_selected_options WHERE response_id = ?'
  );
  const insertSelectedOption = db.prepare(
    'INSERT INTO response_selected_options (response_id, option_id) VALUES (?, ?)'
  );

  for (const ans of answers) {
    const q = questionMap.get(ans.questionId);
    if (!q || q.is_active !== 1) {
      throw new AppError(
        400,
        'INVALID_QUESTION',
        `Question ${ans.questionId} is not active in this survey version.`
      );
    }

    const optionIds = Array.from(new Set(ans.selectedOptionIds || []));
    const validSet = validOptionsByQuestion.get(ans.questionId) || new Set<number>();

    if (q.question_type === 'single_choice' || q.question_type === 'yes_no') {
      if (optionIds.length > 1) {
        throw new AppError(
          400,
          'INVALID_OPTION_COUNT',
          `Question ${ans.questionId} allows at most one selected option.`
        );
      }
      for (const optId of optionIds) {
        if (!validSet.has(optId)) {
          throw new AppError(
            400,
            'INVALID_OPTION',
            `Option ${optId} does not belong to question ${ans.questionId}.`
          );
        }
      }
      upsertResponse.run(visitId, ans.questionId, null);
    } else if (q.question_type === 'multiple_choice') {
      for (const optId of optionIds) {
        if (!validSet.has(optId)) {
          throw new AppError(
            400,
            'INVALID_OPTION',
            `Option ${optId} does not belong to question ${ans.questionId}.`
          );
        }
      }
      upsertResponse.run(visitId, ans.questionId, null);
    } else if (q.question_type === 'number') {
      const trimmed = (ans.answerText ?? '').trim();
      if (trimmed.length > 0 && Number.isNaN(Number(trimmed))) {
        throw new AppError(
          400,
          'INVALID_NUMBER',
          `Question ${ans.questionId} requires a valid numeric answer.`
        );
      }
      upsertResponse.run(visitId, ans.questionId, trimmed.length > 0 ? trimmed : null);
    } else {
      // short_text
      const trimmed = (ans.answerText ?? '').trim();
      upsertResponse.run(visitId, ans.questionId, trimmed.length > 0 ? trimmed : null);
    }

    const respRow = getResponseId.get(visitId, ans.questionId) as { id: number };
    clearSelectedOptions.run(respRow.id);
    for (const optId of optionIds) {
      insertSelectedOption.run(respRow.id, optId);
    }
  }
}

export function getVisitWithDetails(visitId: number, user: AuthUser) {
  const db = getDb();
  const visit = db
    .prepare(
      `SELECT v.*, h.household_code, h.household_name, a.area_name, u.full_name AS coordinator_name,
              sv.version_number, sv.title AS survey_title
       FROM visits v
       JOIN households h ON h.id = v.household_id
       JOIN areas a ON a.id = h.area_id
       JOIN users u ON u.id = v.coordinator_id
       JOIN survey_versions sv ON sv.id = v.survey_version_id
       WHERE v.id = ?`
    )
    .get(visitId) as Record<string, unknown> | undefined;

  if (!visit) {
    throw new AppError(404, 'VISIT_NOT_FOUND', 'Visit record not found.');
  }

  assertHouseholdAccess(Number(visit.household_id), user);

  const questions = db
    .prepare(
      `SELECT id, survey_version_id, question_text, category, question_type, is_required, display_order, is_active
       FROM questions
       WHERE survey_version_id = ? AND is_active = 1
       ORDER BY display_order ASC`
    )
    .all(visit.survey_version_id) as Array<Record<string, unknown>>;

  const options = db
    .prepare(
      `SELECT qo.id, qo.question_id, qo.option_label, qo.display_order
       FROM question_options qo
       JOIN questions q ON q.id = qo.question_id
       WHERE q.survey_version_id = ?
       ORDER BY qo.display_order ASC`
    )
    .all(visit.survey_version_id) as Array<{
      id: number;
      question_id: number;
      option_label: string;
      display_order: number;
    }>;

  const responses = db
    .prepare('SELECT id, question_id, answer_text FROM responses WHERE visit_id = ?')
    .all(visitId) as Array<{ id: number; question_id: number; answer_text: string | null }>;

  const selectedOptions = db
    .prepare(
      `SELECT rso.response_id, rso.option_id, qo.option_label
       FROM response_selected_options rso
       JOIN responses r ON r.id = rso.response_id
       JOIN question_options qo ON qo.id = rso.option_id
       WHERE r.visit_id = ?`
    )
    .all(visitId) as Array<{ response_id: number; option_id: number; option_label: string }>;

  const optionsByQuestion = new Map<number, typeof options>();
  for (const opt of options) {
    const list = optionsByQuestion.get(opt.question_id) || [];
    list.push(opt);
    optionsByQuestion.set(opt.question_id, list);
  }

  const selectedByResponse = new Map<number, Array<{ optionId: number; optionLabel: string }>>();
  for (const so of selectedOptions) {
    const list = selectedByResponse.get(so.response_id) || [];
    list.push({ optionId: so.option_id, optionLabel: so.option_label });
    selectedByResponse.set(so.response_id, list);
  }

  const responseByQuestion = new Map<
    number,
    { answerText: string | null; selectedOptions: Array<{ optionId: number; optionLabel: string }> }
  >();
  for (const r of responses) {
    responseByQuestion.set(r.question_id, {
      answerText: r.answer_text,
      selectedOptions: selectedByResponse.get(r.id) || [],
    });
  }

  return {
    ...visit,
    questions: questions.map((q) => ({
      ...q,
      is_required: Boolean(q.is_required),
      is_active: Boolean(q.is_active),
      options: optionsByQuestion.get(Number(q.id)) || [],
      response: responseByQuestion.get(Number(q.id)) || null,
    })),
  };
}

export function saveVisitDraft(user: AuthUser, input: SaveDraftInput) {
  const db = getDb();

  const visitId = db.transaction(() => {
    assertHouseholdAccess(input.householdId, user);
    assertVisitSequence(input.householdId, input.visitNumber);

    const existing = db
      .prepare('SELECT id, status, survey_version_id FROM visits WHERE household_id = ? AND visit_number = ?')
      .get(input.householdId, input.visitNumber) as
      | { id: number; status: 'draft' | 'submitted'; survey_version_id: number }
      | undefined;

    if (existing) {
      if (existing.status === 'submitted') {
        throw new AppError(
          409,
          'VISIT_ALREADY_SUBMITTED',
          `Visit ${input.visitNumber} has already been submitted and is locked.`
        );
      }

      if (input.notes !== undefined) {
        db.prepare('UPDATE visits SET notes = ? WHERE id = ?').run(input.notes ?? null, existing.id);
      }

      if (input.answers.length > 0) {
        persistAnswers(existing.id, existing.survey_version_id, input.answers);
      }

      return existing.id;
    }

    const activeSurvey = db
      .prepare("SELECT id FROM survey_versions WHERE status = 'active' ORDER BY version_number DESC LIMIT 1")
      .get() as { id: number } | undefined;

    if (!activeSurvey) {
      throw new AppError(400, 'NO_ACTIVE_SURVEY', 'No active survey version is configured.');
    }

    const insertRes = db
      .prepare(
        `INSERT INTO visits (household_id, coordinator_id, survey_version_id, visit_number, status, notes)
         VALUES (?, ?, ?, ?, 'draft', ?)`
      )
      .run(
        input.householdId,
        user.id,
        activeSurvey.id,
        input.visitNumber,
        input.notes ?? null
      );

    const newVisitId = Number(insertRes.lastInsertRowid);
    if (input.answers.length > 0) {
      persistAnswers(newVisitId, activeSurvey.id, input.answers);
    }

    return newVisitId;
  })();

  return getVisitWithDetails(visitId, user);
}

export function submitVisit(user: AuthUser, visitId: number, input?: SubmitVisitInput) {
  const db = getDb();

  db.transaction(() => {
    const visit = db
      .prepare('SELECT id, household_id, coordinator_id, survey_version_id, visit_number, status FROM visits WHERE id = ?')
      .get(visitId) as
      | {
          id: number;
          household_id: number;
          coordinator_id: number;
          survey_version_id: number;
          visit_number: 1 | 2;
          status: 'draft' | 'submitted';
        }
      | undefined;

    if (!visit) {
      throw new AppError(404, 'VISIT_NOT_FOUND', 'Visit record not found.');
    }

    assertHouseholdAccess(visit.household_id, user);

    if (visit.status === 'submitted') {
      throw new AppError(
        409,
        'VISIT_ALREADY_SUBMITTED',
        `Visit ${visit.visit_number} has already been submitted.`
      );
    }

    assertVisitSequence(visit.household_id, visit.visit_number);

    if (input?.notes !== undefined) {
      db.prepare('UPDATE visits SET notes = ? WHERE id = ?').run(input.notes ?? null, visitId);
    }

    if (input?.answers && input.answers.length > 0) {
      persistAnswers(visitId, visit.survey_version_id, input.answers);
    }

    // Validate required questions
    const activeQuestions = db
      .prepare(
        `SELECT id, question_text, question_type, is_required
         FROM questions
         WHERE survey_version_id = ? AND is_active = 1
         ORDER BY display_order ASC`
      )
      .all(visit.survey_version_id) as Array<{
        id: number;
        question_text: string;
        question_type: string;
        is_required: number;
      }>;

    const savedResponses = db
      .prepare('SELECT id, question_id, answer_text FROM responses WHERE visit_id = ?')
      .all(visitId) as Array<{ id: number; question_id: number; answer_text: string | null }>;

    const selectedCounts = db
      .prepare(
        `SELECT r.question_id, COUNT(rso.id) AS cnt
         FROM responses r
         LEFT JOIN response_selected_options rso ON rso.response_id = r.id
         WHERE r.visit_id = ?
         GROUP BY r.question_id`
      )
      .all(visitId) as Array<{ question_id: number; cnt: number }>;

    const respMap = new Map(savedResponses.map((r) => [r.question_id, r]));
    const optCountMap = new Map(selectedCounts.map((s) => [s.question_id, s.cnt]));

    const missingQuestionIds: number[] = [];

    for (const q of activeQuestions) {
      if (q.is_required !== 1) continue;

      if (q.question_type === 'single_choice' || q.question_type === 'multiple_choice' || q.question_type === 'yes_no') {
        const cnt = optCountMap.get(q.id) || 0;
        if (cnt < 1) {
          missingQuestionIds.push(q.id);
        }
      } else if (q.question_type === 'number') {
        const txt = respMap.get(q.id)?.answer_text?.trim() ?? '';
        if (txt.length === 0 || Number.isNaN(Number(txt))) {
          missingQuestionIds.push(q.id);
        }
      } else {
        const txt = respMap.get(q.id)?.answer_text?.trim() ?? '';
        if (txt.length === 0) {
          missingQuestionIds.push(q.id);
        }
      }
    }

    if (missingQuestionIds.length > 0) {
      throw new AppError(
        400,
        'MISSING_REQUIRED_ANSWERS',
        `Please answer all required questions before submitting (${missingQuestionIds.length} remaining).`,
        { missingQuestionIds }
      );
    }

    const updateRes = db
      .prepare(
        `UPDATE visits
         SET status = 'submitted', submitted_at = datetime('now')
         WHERE id = ? AND status = 'draft'`
      )
      .run(visitId);

    if (updateRes.changes !== 1) {
      throw new AppError(409, 'VISIT_ALREADY_SUBMITTED', 'Visit was already submitted.');
    }
  })();

  return getVisitWithDetails(visitId, user);
}
