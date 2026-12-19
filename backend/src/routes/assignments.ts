import { Router } from 'express';
import { z } from 'zod';
import { getDb } from '../db/connection.js';
import { authenticate, requireAdmin } from '../middleware/auth.js';
import { AppError } from '../utils/errors.js';

const router = Router();

router.use(authenticate, requireAdmin);

router.get('/', (_req, res, next) => {
  try {
    const db = getDb();
    const assignments = db
      .prepare(
        `SELECT
           ha.id,
           ha.household_id,
           h.household_code,
           h.household_name,
           a.area_name,
           ha.coordinator_id,
           u.full_name AS coordinator_name,
           u.email AS coordinator_email,
           ha.assigned_at,
           ha.ended_at
         FROM household_assignments ha
         JOIN households h ON h.id = ha.household_id
         JOIN areas a ON a.id = h.area_id
         JOIN users u ON u.id = ha.coordinator_id
         ORDER BY ha.ended_at IS NOT NULL ASC, ha.assigned_at DESC`
      )
      .all();

    res.json({ assignments });
  } catch (err) {
    next(err);
  }
});

const assignSchema = z.object({
  householdId: z.number().int().positive(),
  coordinatorId: z.number().int().positive(),
});

router.post('/', (req, res, next) => {
  try {
    const { householdId, coordinatorId } = assignSchema.parse(req.body);
    const db = getDb();

    const household = db.prepare('SELECT id FROM households WHERE id = ?').get(householdId);
    if (!household) {
      throw new AppError(404, 'HOUSEHOLD_NOT_FOUND', 'Household not found.');
    }

    const coord = db
      .prepare("SELECT id, is_active FROM users WHERE id = ? AND role = 'coordinator'")
      .get(coordinatorId) as { id: number; is_active: number } | undefined;
    if (!coord || coord.is_active !== 1) {
      throw new AppError(400, 'INVALID_COORDINATOR', 'Active coordinator not found.');
    }

    const assignmentId = db.transaction(() => {
      // End any previous active assignment for this household
      db.prepare(
        "UPDATE household_assignments SET ended_at = datetime('now') WHERE household_id = ? AND ended_at IS NULL"
      ).run(householdId);

      const ins = db
        .prepare('INSERT INTO household_assignments (household_id, coordinator_id) VALUES (?, ?)')
        .run(householdId, coordinatorId);

      return Number(ins.lastInsertRowid);
    })();

    const created = db
      .prepare('SELECT * FROM household_assignments WHERE id = ?')
      .get(assignmentId);

    res.status(201).json({ assignment: created });
  } catch (err) {
    next(err);
  }
});

const updateAssignmentSchema = z.object({
  coordinatorId: z.number().int().positive().optional(),
  endAssignment: z.boolean().optional(),
});

router.put('/:id', (req, res, next) => {
  try {
    const id = Number(req.params.id);
    if (!Number.isInteger(id) || id <= 0) {
      throw new AppError(400, 'INVALID_ID', 'Invalid assignment ID.');
    }

    const body = updateAssignmentSchema.parse(req.body);
    const db = getDb();

    const existing = db
      .prepare('SELECT id, household_id, coordinator_id, ended_at FROM household_assignments WHERE id = ?')
      .get(id) as
      | { id: number; household_id: number; coordinator_id: number; ended_at: string | null }
      | undefined;

    if (!existing) {
      throw new AppError(404, 'NOT_FOUND', 'Assignment not found.');
    }

    if (body.endAssignment) {
      db.prepare("UPDATE household_assignments SET ended_at = datetime('now') WHERE id = ? AND ended_at IS NULL").run(id);
      const updated = db.prepare('SELECT * FROM household_assignments WHERE id = ?').get(id);
      res.json({ assignment: updated });
      return;
    }

    if (body.coordinatorId) {
      const coord = db
        .prepare("SELECT id, is_active FROM users WHERE id = ? AND role = 'coordinator'")
        .get(body.coordinatorId) as { id: number; is_active: number } | undefined;
      if (!coord || coord.is_active !== 1) {
        throw new AppError(400, 'INVALID_COORDINATOR', 'Active coordinator not found.');
      }

      const newId = db.transaction(() => {
        db.prepare(
          "UPDATE household_assignments SET ended_at = datetime('now') WHERE household_id = ? AND ended_at IS NULL"
        ).run(existing.household_id);
        const ins = db
          .prepare('INSERT INTO household_assignments (household_id, coordinator_id) VALUES (?, ?)')
          .run(existing.household_id, body.coordinatorId);
        return Number(ins.lastInsertRowid);
      })();

      const created = db.prepare('SELECT * FROM household_assignments WHERE id = ?').get(newId);
      res.json({ assignment: created });
      return;
    }

    res.json({ assignment: existing });
  } catch (err) {
    next(err);
  }
});

export default router;
