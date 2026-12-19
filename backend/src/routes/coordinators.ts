import { Router } from 'express';
import bcrypt from 'bcryptjs';
import { z } from 'zod';
import { getDb } from '../db/connection.js';
import { authenticate, requireAdmin } from '../middleware/auth.js';
import { AppError } from '../utils/errors.js';

const router = Router();

router.use(authenticate, requireAdmin);

router.get('/', (_req, res, next) => {
  try {
    const db = getDb();
    const coordinators = db
      .prepare(
        `SELECT
           u.id,
           u.full_name,
           u.email,
           u.is_active,
           u.created_at,
           COUNT(DISTINCT CASE WHEN ha.ended_at IS NULL THEN ha.household_id END) AS assignedHouseholds,
           COUNT(DISTINCT CASE WHEN v.status = 'submitted' AND v.visit_number = 1 THEN v.id END) AS visit1Submitted,
           COUNT(DISTINCT CASE WHEN v.status = 'submitted' AND v.visit_number = 2 THEN v.id END) AS visit2Submitted,
           COUNT(DISTINCT CASE WHEN v.status = 'draft' THEN v.id END) AS draftVisits
         FROM users u
         LEFT JOIN household_assignments ha ON ha.coordinator_id = u.id AND ha.ended_at IS NULL
         LEFT JOIN visits v ON v.coordinator_id = u.id
         WHERE u.role = 'coordinator'
         GROUP BY u.id
         ORDER BY u.full_name ASC`
      )
      .all() as Array<Record<string, unknown>>;

    res.json({
      coordinators: coordinators.map((c) => ({
        ...c,
        is_active: Boolean(c.is_active),
      })),
    });
  } catch (err) {
    next(err);
  }
});

const createCoordinatorSchema = z.object({
  fullName: z.string().trim().min(2, 'Full name is required').max(120),
  email: z.string().trim().email('Valid email is required'),
  password: z.string().min(6, 'Password must be at least 6 characters'),
});

router.post('/', (req, res, next) => {
  try {
    const { fullName, email, password } = createCoordinatorSchema.parse(req.body);
    const db = getDb();
    const hash = bcrypt.hashSync(password, 10);

    const resInsert = db
      .prepare(
        "INSERT INTO users (full_name, email, password_hash, role, is_active) VALUES (?, ?, ?, 'coordinator', 1)"
      )
      .run(fullName, email, hash);

    const created = db
      .prepare('SELECT id, full_name, email, role, is_active, created_at FROM users WHERE id = ?')
      .get(resInsert.lastInsertRowid) as Record<string, unknown>;

    res.status(201).json({
      coordinator: {
        ...created,
        is_active: Boolean(created.is_active),
      },
    });
  } catch (err) {
    next(err);
  }
});

const updateCoordinatorSchema = z.object({
  fullName: z.string().trim().min(2).max(120).optional(),
  email: z.string().trim().email().optional(),
  password: z.string().min(6).optional(),
  isActive: z.boolean().optional(),
});

router.put('/:id', (req, res, next) => {
  try {
    const coordinatorId = Number(req.params.id);
    if (!Number.isInteger(coordinatorId) || coordinatorId <= 0) {
      throw new AppError(400, 'INVALID_ID', 'Invalid coordinator ID.');
    }

    const body = updateCoordinatorSchema.parse(req.body);
    const db = getDb();

    const existing = db
      .prepare("SELECT id, full_name, email, is_active FROM users WHERE id = ? AND role = 'coordinator'")
      .get(coordinatorId) as { id: number; full_name: string; email: string; is_active: number } | undefined;

    if (!existing) {
      throw new AppError(404, 'NOT_FOUND', 'Coordinator not found.');
    }

    const nextName = body.fullName ?? existing.full_name;
    const nextEmail = body.email ?? existing.email;
    const nextActive = body.isActive !== undefined ? (body.isActive ? 1 : 0) : existing.is_active;

    if (body.password) {
      const hash = bcrypt.hashSync(body.password, 10);
      db.prepare('UPDATE users SET full_name = ?, email = ?, is_active = ?, password_hash = ? WHERE id = ?').run(
        nextName,
        nextEmail,
        nextActive,
        hash,
        coordinatorId
      );
    } else {
      db.prepare('UPDATE users SET full_name = ?, email = ?, is_active = ? WHERE id = ?').run(
        nextName,
        nextEmail,
        nextActive,
        coordinatorId
      );
    }

    const updated = db
      .prepare('SELECT id, full_name, email, role, is_active, created_at FROM users WHERE id = ?')
      .get(coordinatorId) as Record<string, unknown>;

    res.json({
      coordinator: {
        ...updated,
        is_active: Boolean(updated.is_active),
      },
    });
  } catch (err) {
    next(err);
  }
});

export default router;
