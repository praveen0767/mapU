import { after, before, describe, it } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'fs';
import path from 'path';
import type http from 'http';

// Use an isolated test database file before importing app modules
const testDbPath = path.resolve(process.cwd(), 'data', 'test-mapu.db');
process.env.NODE_ENV = 'test';
process.env.DB_PATH = testDbPath;
process.env.JWT_SECRET = 'test-secret';

const [{ createApp }, { closeDb, getDb }, { runMigrations }, { seedDatabase }] = await Promise.all([
  import('../src/index.js'),
  import('../src/db/connection.js'),
  import('../src/db/migrate.js'),
  import('../src/db/seed.js'),
]);

let server: http.Server;
let baseUrl: string;
let adminToken = '';
let coord1Token = '';
let coord2Token = '';

async function req(urlPath: string, options: RequestInit = {}) {
  const res = await fetch(`${baseUrl}${urlPath}`, options);
  const contentType = res.headers.get('content-type') || '';
  const body = contentType.includes('application/json') ? await res.json() : await res.text();
  return { status: res.status, body };
}

describe('mapU End-to-End API & Persistence Tests', () => {
  before(async () => {
    for (const suffix of ['', '-wal', '-shm']) {
      const f = `${testDbPath}${suffix}`;
      if (fs.existsSync(f)) fs.unlinkSync(f);
    }

    runMigrations();
    seedDatabase();

    const app = createApp();
    await new Promise<void>((resolve) => {
      server = app.listen(0, () => {
        const addr = server.address() as { port: number };
        baseUrl = `http://127.0.0.1:${addr.port}/api`;
        resolve();
      });
    });
  });

  after(async () => {
    await new Promise<void>((resolve) => server.close(() => resolve()));
    closeDb();
    for (const suffix of ['', '-wal', '-shm']) {
      const f = `${testDbPath}${suffix}`;
      if (fs.existsSync(f)) fs.unlinkSync(f);
    }
  });

  it('rejects unauthenticated requests', async () => {
    const res = await req('/households');
    assert.equal(res.status, 401);
  });

  it('logs in admin and coordinators with role-aware responses', async () => {
    const adminRes = await req('/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email: 'admin@mapu.local', password: 'Admin123!' }),
    });
    assert.equal(adminRes.status, 200);
    assert.equal(adminRes.body.user.role, 'admin');
    adminToken = adminRes.body.token;

    const c1Res = await req('/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email: 'coordinator1@mapu.local', password: 'Coord123!' }),
    });
    assert.equal(c1Res.status, 200);
    assert.equal(c1Res.body.user.role, 'coordinator');
    coord1Token = c1Res.body.token;

    const c2Res = await req('/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email: 'coordinator2@mapu.local', password: 'Coord123!' }),
    });
    assert.equal(c2Res.status, 200);
    coord2Token = c2Res.body.token;
  });

  it('enforces coordinator-only household visibility and admin full visibility', async () => {
    const adminList = await req('/households?limit=50', {
      headers: { Authorization: `Bearer ${adminToken}` },
    });
    assert.equal(adminList.status, 200);
    assert.equal(adminList.body.households.length, 20);

    const c1List = await req('/households?limit=50', {
      headers: { Authorization: `Bearer ${coord1Token}` },
    });
    assert.equal(c1List.status, 200);
    assert.equal(c1List.body.households.length, 11);

    const c2List = await req('/households?limit=50', {
      headers: { Authorization: `Bearer ${coord2Token}` },
    });
    assert.equal(c2List.status, 200);
    assert.equal(c2List.body.households.length, 9);

    // Coordinator 2 cannot access Coordinator 1's household
    const c1HouseholdId = c1List.body.households[0].id;
    const forbidden = await req(`/households/${c1HouseholdId}`, {
      headers: { Authorization: `Bearer ${coord2Token}` },
    });
    assert.equal(forbidden.status, 403);

    // Coordinator cannot access admin analytics
    const adminOnly = await req('/analytics/overview', {
      headers: { Authorization: `Bearer ${coord1Token}` },
    });
    assert.equal(adminOnly.status, 403);
  });

  it('registers a household and rejects duplicate household codes', async () => {
    const areasRes = await req('/areas', {
      headers: { Authorization: `Bearer ${adminToken}` },
    });
    const areaId = areasRes.body.areas[0].id;

    const coordsRes = await req('/coordinators', {
      headers: { Authorization: `Bearer ${adminToken}` },
    });
    const coord1 = coordsRes.body.coordinators.find(
      (c: { email: string }) => c.email === 'coordinator1@mapu.local'
    );

    const createRes = await req('/households', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${adminToken}`,
      },
      body: JSON.stringify({
        householdCode: 'HH-9999',
        householdName: 'Test Lifecycle Household',
        address: '100 Verification Way',
        areaId,
        coordinatorId: coord1.id,
      }),
    });
    assert.equal(createRes.status, 201);

    const dupRes = await req('/households', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${adminToken}`,
      },
      body: JSON.stringify({
        householdCode: 'HH-9999',
        householdName: 'Duplicate Attempt',
        address: '101 Verification Way',
        areaId,
      }),
    });
    assert.equal(dupRes.status, 409);
  });

  it('executes full Visit 1 -> lock -> Visit 2 workflow without overwriting Visit 1', async () => {
    const listRes = await req('/households?search=HH-9999', {
      headers: { Authorization: `Bearer ${coord1Token}` },
    });
    const householdId = listRes.body.households[0].id;

    // Load dynamic survey questions from SQLite
    const surveyRes = await req('/surveys/active', {
      headers: { Authorization: `Bearer ${coord1Token}` },
    });
    assert.equal(surveyRes.status, 200);
    const questions = surveyRes.body.survey.questions;
    assert.equal(questions.length, 15);

    // Visit 2 must be rejected before Visit 1 is submitted
    const prematureV2 = await req('/visits/draft', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${coord1Token}`,
      },
      body: JSON.stringify({ householdId, visitNumber: 2, answers: [] }),
    });
    assert.equal(prematureV2.status, 400);

    // Save Visit 1 draft
    const answersV1 = questions.map((q: { id: number; question_type: string; options: Array<{ id: number }> }) => {
      if (q.question_type === 'number') return { questionId: q.id, answerText: '8' };
      if (q.question_type === 'short_text') return { questionId: q.id, answerText: 'Visit 1 feedback' };
      return { questionId: q.id, selectedOptionIds: [q.options[0].id] };
    });

    const draftV1 = await req('/visits/draft', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${coord1Token}`,
      },
      body: JSON.stringify({ householdId, visitNumber: 1, notes: 'V1 draft', answers: answersV1 }),
    });
    assert.equal(draftV1.status, 200);
    const visit1Id = draftV1.body.visit.id;

    // Submit Visit 1
    const submitV1 = await req(`/visits/${visit1Id}/submit`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${coord1Token}`,
      },
      body: JSON.stringify({}),
    });
    assert.equal(submitV1.status, 200);
    assert.equal(submitV1.body.visit.status, 'submitted');

    // Re-submitting Visit 1 is rejected (idempotency / lock protection)
    const resubmitV1 = await req(`/visits/${visit1Id}/submit`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${coord1Token}`,
      },
      body: JSON.stringify({}),
    });
    assert.equal(resubmitV1.status, 409);

    // Start & submit Visit 2 with different answers
    const answersV2 = questions.map((q: { id: number; question_type: string; options: Array<{ id: number }> }) => {
      if (q.question_type === 'number') return { questionId: q.id, answerText: '10' };
      if (q.question_type === 'short_text') return { questionId: q.id, answerText: 'Visit 2 feedback' };
      const optIdx = q.options.length > 1 ? 1 : 0;
      return { questionId: q.id, selectedOptionIds: [q.options[optIdx].id] };
    });

    const draftV2 = await req('/visits/draft', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${coord1Token}`,
      },
      body: JSON.stringify({ householdId, visitNumber: 2, notes: 'V2 notes', answers: answersV2 }),
    });
    assert.equal(draftV2.status, 200);
    const visit2Id = draftV2.body.visit.id;

    const submitV2 = await req(`/visits/${visit2Id}/submit`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${coord1Token}`,
      },
      body: JSON.stringify({}),
    });
    assert.equal(submitV2.status, 200);
    assert.equal(submitV2.body.visit.status, 'submitted');

    // Duplicate Visit 2 submission is prevented
    const dupV2 = await req(`/visits/${visit2Id}/submit`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${coord1Token}`,
      },
      body: JSON.stringify({}),
    });
    assert.equal(dupV2.status, 409);

    // Verify Visit 1 was NOT overwritten by Visit 2
    const checkV1 = await req(`/visits/${visit1Id}`, {
      headers: { Authorization: `Bearer ${coord1Token}` },
    });
    assert.equal(checkV1.status, 200);
    assert.equal(checkV1.body.visit.notes, 'V1 draft');
    const shortTextQ = checkV1.body.visit.questions.find(
      (q: { question_type: string }) => q.question_type === 'short_text'
    );
    assert.equal(shortTextQ.response.answerText, 'Visit 1 feedback');
  });

  it('persists responses across database close/reopen and reflects in analytics & CSV exports', async () => {
    // Simulate server restart by closing and reopening SQLite connection
    closeDb();
    const db = getDb();
    const row = db
      .prepare("SELECT COUNT(*) AS cnt FROM households WHERE household_code = 'HH-9999'")
      .get() as { cnt: number };
    assert.equal(row.cnt, 1);

    // Analytics overview & /api/admin/* endpoints match database
    const overviewRes = await req('/analytics/overview', {
      headers: { Authorization: `Bearer ${adminToken}` },
    });
    assert.equal(overviewRes.status, 200);
    assert.equal(overviewRes.body.overview.totalHouseholds, 21);

    const adminOvRes = await req('/admin/overview', {
      headers: { Authorization: `Bearer ${adminToken}` },
    });
    assert.equal(adminOvRes.status, 200);
    assert.equal(adminOvRes.body.overview.totalHouseholds, 21);

    const adminRespRes = await req('/admin/responses?limit=10', {
      headers: { Authorization: `Bearer ${adminToken}` },
    });
    assert.equal(adminRespRes.status, 200);
    assert.ok(adminRespRes.body.responses.length > 0);

    // CSV exports contain saved household and responses
    const hhCsv = await req('/exports/households', {
      headers: { Authorization: `Bearer ${adminToken}` },
    });
    assert.equal(hhCsv.status, 200);
    assert.ok(String(hhCsv.body).includes('HH-9999'));

    const respCsv = await req('/exports/responses', {
      headers: { Authorization: `Bearer ${adminToken}` },
    });
    assert.equal(respCsv.status, 200);
    assert.ok(String(respCsv.body).includes('Visit 1 feedback'));
    assert.ok(String(respCsv.body).includes('Visit 2 feedback'));
  });
});
