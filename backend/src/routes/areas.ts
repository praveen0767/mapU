import { Router } from 'express';
import { z } from 'zod';
import { getDb } from '../db/connection.js';
import { authenticate, requireAdmin } from '../middleware/auth.js';

const router = Router();

router.use(authenticate);

router.get('/', (_req, res, next) => {
  try {
    const db = getDb();
    const areas = db
      .prepare('SELECT id, area_name, description, created_at FROM areas ORDER BY area_name ASC')
      .all();
    res.json({ areas });
  } catch (err) {
    next(err);
  }
});

const createAreaSchema = z.object({
  areaName: z.string().trim().min(2, 'Area name is required').max(100),
  description: z.string().trim().max(300).optional().nullable(),
});

router.post('/', requireAdmin, (req, res, next) => {
  try {
    const { areaName, description } = createAreaSchema.parse(req.body);
    const db = getDb();
    const result = db
      .prepare('INSERT INTO areas (area_name, description) VALUES (?, ?)')
      .run(areaName, description ?? null);
    const created = db
      .prepare('SELECT id, area_name, description, created_at FROM areas WHERE id = ?')
      .get(result.lastInsertRowid);
    res.status(201).json({ area: created });
  } catch (err) {
    next(err);
  }
});

export default router;
