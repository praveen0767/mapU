import { Router } from 'express';
import { parse } from 'csv-parse/sync';
import { z } from 'zod';
import { getDb } from '../db/connection.js';
import { authenticate, requireAdmin } from '../middleware/auth.js';
import { AppError } from '../utils/errors.js';

const router = Router();

router.use(authenticate);

router.get('/', (req, res, next) => {
  try {
    const db = getDb();
    const user = req.user!;

    const search = typeof req.query.search === 'string' ? req.query.search.trim() : '';
    const areaId = req.query.areaId ? Number(req.query.areaId) : undefined;
    const visitStatus = typeof req.query.visitStatus === 'string' ? req.query.visitStatus : '';
    const coordinatorIdParam = req.query.coordinatorId ? Number(req.query.coordinatorId) : undefined;
    const page = Math.max(1, Number(req.query.page || 1));
    const limit = Math.min(100, Math.max(1, Number(req.query.limit || 25)));
    const offset = (page - 1) * limit;

    const conditions: string[] = ['1=1'];
    const params: unknown[] = [];

    if (user.role === 'coordinator') {
      conditions.push('ha.coordinator_id = ? AND ha.ended_at IS NULL');
      params.push(user.id);
    } else if (coordinatorIdParam) {
      conditions.push('ha.coordinator_id = ? AND ha.ended_at IS NULL');
      params.push(coordinatorIdParam);
    }

    if (areaId) {
      conditions.push('h.area_id = ?');
      params.push(areaId);
    }

    if (search) {
      conditions.push('(h.household_code LIKE ? OR h.household_name LIKE ? OR h.address LIKE ?)');
      const like = `%${search}%`;
      params.push(like, like, like);
    }

    if (visitStatus === 'pending_visit1') {
      conditions.push('v1.id IS NULL');
    } else if (visitStatus === 'visit1_draft') {
      conditions.push("v1.status = 'draft'");
    } else if (visitStatus === 'pending_visit2') {
      conditions.push("v1.status = 'submitted' AND v2.id IS NULL");
    } else if (visitStatus === 'visit2_draft') {
      conditions.push("v2.status = 'draft'");
    } else if (visitStatus === 'completed') {
      conditions.push("v1.status = 'submitted' AND v2.status = 'submitted'");
    }

    const fromJoin = `
      FROM households h
      JOIN areas a ON a.id = h.area_id
      LEFT JOIN household_assignments ha ON ha.household_id = h.id AND ha.ended_at IS NULL
      LEFT JOIN users u ON u.id = ha.coordinator_id
      LEFT JOIN visits v1 ON v1.household_id = h.id AND v1.visit_number = 1
      LEFT JOIN visits v2 ON v2.household_id = h.id AND v2.visit_number = 2
      WHERE ${conditions.join(' AND ')}
    `;

    const totalRow = db.prepare(`SELECT COUNT(*) AS total ${fromJoin}`).get(...params) as { total: number };

    const rows = db
      .prepare(
        `SELECT
           h.id,
           h.household_code,
           h.household_name,
           h.contact_number,
           h.address,
           h.area_id,
           a.area_name,
           h.created_at,
           ha.id AS assignment_id,
           ha.coordinator_id,
           u.full_name AS coordinator_name,
           v1.id AS visit1_id,
           v1.status AS visit1_status,
           v1.submitted_at AS visit1_submitted_at,
           v2.id AS visit2_id,
           v2.status AS visit2_status,
           v2.submitted_at AS visit2_submitted_at
         ${fromJoin}
         ORDER BY h.created_at DESC, h.id DESC
         LIMIT ? OFFSET ?`
      )
      .all(...params, limit, offset);

    res.json({
      households: rows,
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
      throw new AppError(400, 'INVALID_ID', 'Invalid household ID.');
    }

    const db = getDb();
    const user = req.user!;

    const household = db
      .prepare(
        `SELECT
           h.id,
           h.household_code,
           h.household_name,
           h.contact_number,
           h.address,
           h.area_id,
           a.area_name,
           h.created_at,
           ha.id AS assignment_id,
           ha.coordinator_id,
           ha.assigned_at,
           u.full_name AS coordinator_name,
           u.email AS coordinator_email
         FROM households h
         JOIN areas a ON a.id = h.area_id
         LEFT JOIN household_assignments ha ON ha.household_id = h.id AND ha.ended_at IS NULL
         LEFT JOIN users u ON u.id = ha.coordinator_id
         WHERE h.id = ?`
      )
      .get(id) as Record<string, unknown> | undefined;

    if (!household) {
      throw new AppError(404, 'HOUSEHOLD_NOT_FOUND', 'Household not found.');
    }

    if (user.role === 'coordinator' && Number(household.coordinator_id) !== user.id) {
      throw new AppError(403, 'FORBIDDEN', 'You are not assigned to this household.');
    }

    const visits = db
      .prepare(
        `SELECT v.*, u.full_name AS coordinator_name, sv.version_number, sv.title AS survey_title
         FROM visits v
         JOIN users u ON u.id = v.coordinator_id
         JOIN survey_versions sv ON sv.id = v.survey_version_id
         WHERE v.household_id = ?
         ORDER BY v.visit_number ASC`
      )
      .all(id);

    res.json({ household, visits });
  } catch (err) {
    next(err);
  }
});

router.get('/:id/visits', (req, res, next) => {
  try {
    const id = Number(req.params.id);
    if (!Number.isInteger(id) || id <= 0) {
      throw new AppError(400, 'INVALID_ID', 'Invalid household ID.');
    }

    const db = getDb();
    const user = req.user!;

    const household = db.prepare('SELECT id FROM households WHERE id = ?').get(id);
    if (!household) {
      throw new AppError(404, 'HOUSEHOLD_NOT_FOUND', 'Household not found.');
    }

    if (user.role === 'coordinator') {
      const assigned = db
        .prepare('SELECT id FROM household_assignments WHERE household_id = ? AND coordinator_id = ? AND ended_at IS NULL')
        .get(id, user.id);
      if (!assigned) {
        throw new AppError(403, 'FORBIDDEN', 'You are not assigned to this household.');
      }
    }

    const visits = db
      .prepare(
        `SELECT v.*, u.full_name AS coordinator_name, sv.version_number, sv.title AS survey_title
         FROM visits v
         JOIN users u ON u.id = v.coordinator_id
         JOIN survey_versions sv ON sv.id = v.survey_version_id
         WHERE v.household_id = ?
         ORDER BY v.visit_number ASC`
      )
      .all(id);

    res.json({ visits });
  } catch (err) {
    next(err);
  }
});

const createHouseholdSchema = z.object({
  householdCode: z.string().trim().min(2, 'Household code is required').max(40),
  householdName: z.string().trim().min(2, 'Household name is required').max(120),
  contactNumber: z.string().trim().max(30).optional().nullable(),
  address: z.string().trim().max(250).optional().nullable(),
  areaId: z.number().int().positive('Area is required'),
  coordinatorId: z.number().int().positive().optional().nullable(),
});

router.post('/', requireAdmin, (req, res, next) => {
  try {
    const body = createHouseholdSchema.parse(req.body);
    const db = getDb();

    const area = db.prepare('SELECT id FROM areas WHERE id = ?').get(body.areaId);
    if (!area) {
      throw new AppError(400, 'INVALID_AREA', 'Selected area does not exist.');
    }

    if (body.coordinatorId) {
      const coord = db
        .prepare("SELECT id, is_active FROM users WHERE id = ? AND role = 'coordinator'")
        .get(body.coordinatorId) as { id: number; is_active: number } | undefined;
      if (!coord || coord.is_active !== 1) {
        throw new AppError(400, 'INVALID_COORDINATOR', 'Selected coordinator is invalid or inactive.');
      }
    }

    const householdId = db.transaction(() => {
      const ins = db
        .prepare(
          `INSERT INTO households (household_code, household_name, contact_number, address, area_id)
           VALUES (?, ?, ?, ?, ?)`
        )
        .run(
          body.householdCode.toUpperCase(),
          body.householdName,
          body.contactNumber || null,
          body.address || null,
          body.areaId
        );

      const newId = Number(ins.lastInsertRowid);
      if (body.coordinatorId) {
        db.prepare('INSERT INTO household_assignments (household_id, coordinator_id) VALUES (?, ?)').run(
          newId,
          body.coordinatorId
        );
      }
      return newId;
    })();

    const created = db.prepare('SELECT * FROM households WHERE id = ?').get(householdId);
    res.status(201).json({ household: created });
  } catch (err) {
    next(err);
  }
});

const updateHouseholdSchema = z.object({
  householdName: z.string().trim().min(2).max(120).optional(),
  contactNumber: z.string().trim().max(30).optional().nullable(),
  address: z.string().trim().max(250).optional().nullable(),
  areaId: z.number().int().positive().optional(),
});

router.put('/:id', requireAdmin, (req, res, next) => {
  try {
    const id = Number(req.params.id);
    if (!Number.isInteger(id) || id <= 0) {
      throw new AppError(400, 'INVALID_ID', 'Invalid household ID.');
    }

    const body = updateHouseholdSchema.parse(req.body);
    const db = getDb();

    const existing = db.prepare('SELECT * FROM households WHERE id = ?').get(id) as
      | {
          id: number;
          household_name: string;
          contact_number: string | null;
          address: string;
          area_id: number;
        }
      | undefined;

    if (!existing) {
      throw new AppError(404, 'HOUSEHOLD_NOT_FOUND', 'Household not found.');
    }

    if (body.areaId) {
      const area = db.prepare('SELECT id FROM areas WHERE id = ?').get(body.areaId);
      if (!area) {
        throw new AppError(400, 'INVALID_AREA', 'Selected area does not exist.');
      }
    }

    db.prepare(
      'UPDATE households SET household_name = ?, contact_number = ?, address = ?, area_id = ? WHERE id = ?'
    ).run(
      body.householdName ?? existing.household_name,
      body.contactNumber !== undefined ? body.contactNumber || null : existing.contact_number,
      body.address !== undefined ? body.address || null : existing.address,
      body.areaId ?? existing.area_id,
      id
    );

    const updated = db.prepare('SELECT * FROM households WHERE id = ?').get(id);
    res.json({ household: updated });
  } catch (err) {
    next(err);
  }
});

const csvImportSchema = z.object({
  csvText: z.string().min(1, 'CSV content is required'),
});

router.post('/import', requireAdmin, (req, res, next) => {
  try {
    const { csvText } = csvImportSchema.parse(req.body);
    const records = parse(csvText, {
      columns: true,
      skip_empty_lines: true,
      trim: true,
    }) as Array<Record<string, string>>;

    if (records.length === 0) {
      throw new AppError(400, 'EMPTY_CSV', 'No rows found in CSV.');
    }

    const db = getDb();
    const areas = db.prepare('SELECT id, area_name FROM areas').all() as Array<{ id: number; area_name: string }>;
    const areaByName = new Map(areas.map((a) => [a.area_name.toLowerCase(), a.id]));

    const coordinators = db
      .prepare("SELECT id, email FROM users WHERE role = 'coordinator' AND is_active = 1")
      .all() as Array<{ id: number; email: string }>;
    const coordByEmail = new Map(coordinators.map((c) => [c.email.toLowerCase(), c.id]));

    const checkCode = db.prepare('SELECT id FROM households WHERE household_code = ?');
    const insertHousehold = db.prepare(
      'INSERT INTO households (household_code, household_name, contact_number, address, area_id) VALUES (?, ?, ?, ?, ?)'
    );
    const insertAssignment = db.prepare(
      'INSERT INTO household_assignments (household_id, coordinator_id) VALUES (?, ?)'
    );

    let importedCount = 0;
    const skipped: Array<{ row: number; householdCode?: string; reason: string }> = [];

    db.transaction(() => {
      records.forEach((row, idx) => {
        const rowNum = idx + 2; // 1-indexed + header
        const code = (row.household_code || row.code || '').trim().toUpperCase();
        const name = (row.household_name || row.name || '').trim();
        const address = (row.address || '').trim() || null;
        const areaName = (row.area_name || row.area || '').trim();
        const contact = (row.contact_number || row.contact || '').trim() || null;
        const coordEmail = (row.coordinator_email || '').trim().toLowerCase();

        if (!code || !name || !areaName) {
          skipped.push({ row: rowNum, householdCode: code, reason: 'Missing required fields (household_code, household_name, area_name)' });
          return;
        }

        const areaId = areaByName.get(areaName.toLowerCase());
        if (!areaId) {
          skipped.push({ row: rowNum, householdCode: code, reason: `Unknown area: ${areaName}` });
          return;
        }

        if (checkCode.get(code)) {
          skipped.push({ row: rowNum, householdCode: code, reason: 'Duplicate household code' });
          return;
        }

        const resIns = insertHousehold.run(code, name, contact, address, areaId);
        const hId = Number(resIns.lastInsertRowid);

        if (coordEmail) {
          const coordId = coordByEmail.get(coordEmail);
          if (coordId) {
            insertAssignment.run(hId, coordId);
          }
        }
        importedCount++;
      });
    })();

    res.status(201).json({
      importedCount,
      skippedCount: skipped.length,
      skipped,
    });
  } catch (err) {
    next(err);
  }
});

export default router;
