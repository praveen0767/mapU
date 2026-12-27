import test from 'node:test';
import assert from 'node:assert/strict';
import {
  formatUserDirectoryError,
  loadAllEligibleSurveyors,
  type PaginatedUserListOut,
} from '../src/lib/surveyorDirectory.ts';

test('loadAllEligibleSurveyors paginates >100 users, finds Shmiksha on page 2, deduplicates, and filters roles/status', async () => {
  const page1Items = Array.from({ length: 100 }, (_, i) => ({
    id: `u-${i}`,
    display_name: `User ${i}`,
    email: `u${i}@mapu.invalid`,
    username: `u${i}`,
    status: i % 2 === 0 ? 'active' : 'deactivated',
    roles: i % 4 === 0 ? ['FIELD_WORKER'] : ['ADMIN'],
  }));

  const page2Items = [
    // duplicate ID from page 1 should be ignored
    page1Items[0],
    {
      id: '930a5684-9100-4730-bbd4-570a1ae2ce6a',
      display_name: 'Shmiksha (Demo)',
      email: 'shmiksha@mapu.invalid',
      username: 'shmiksha',
      status: 'active',
      roles: ['FIELD_WORKER'],
    },
    {
      id: 'u-revoked',
      display_name: 'No Role User',
      email: 'norel@mapu.invalid',
      username: 'norel',
      status: 'active',
      roles: [],
    },
  ];

  const calls: Array<{ offset: number; limit: number }> = [];
  const res = await loadAllEligibleSurveyors(async (offset, limit) => {
    calls.push({ offset, limit });
    if (offset === 0) {
      return { items: page1Items, total: 102, limit, offset };
    }
    return { items: page2Items, total: 102, limit, offset };
  });

  assert.deepEqual(calls, [
    { offset: 0, limit: 100 },
    { offset: 100, limit: 100 },
  ]);
  assert.equal(res.length, 26); // 25 active FIELD_WORKERs on page 1 + Shmiksha on page 2
  assert.ok(res.some((u) => u.id === '930a5684-9100-4730-bbd4-570a1ae2ce6a'));
  assert.ok(!res.some((u) => u.status !== 'active'));
  assert.ok(!res.some((u) => !u.roles.includes('FIELD_WORKER')));
});

test('loadAllEligibleSurveyors throws on unexpected response shape instead of returning empty array', async () => {
  await assert.rejects(
    () =>
      loadAllEligibleSurveyors(
        async () => ({ bad: true } as unknown as PaginatedUserListOut)
      ),
    /Unexpected response format/
  );
});

test('formatUserDirectoryError formats 401, 403, 422, and network errors clearly', () => {
  assert.match(formatUserDirectoryError({ status: 401, message: 'Unauthorized' }), /401/);
  assert.match(formatUserDirectoryError({ status: 403, message: 'Forbidden' }), /403/);
  assert.match(formatUserDirectoryError({ status: 422, message: 'limit <= 100' }), /422/);
  assert.equal(formatUserDirectoryError(new Error('Network down')), 'Network down');
});
