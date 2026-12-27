import test from 'node:test';
import assert from 'node:assert/strict';
import {
  filterActiveSurveyorPhases,
  formatEmptySearchMessage,
  resolveSelectedPhaseId,
} from '../src/lib/phaseScope.ts';

function makePhase(overrides = {}) {
  return {
    id: 'p-1',
    code: 'PHASE-1',
    name: 'Mandrem Field Survey',
    description: null,
    constituency_id: 'c-1',
    constituency_code: 'AC-01-MANDREM',
    constituency_name: 'Mandrem',
    status: 'active',
    planned_start_date: null,
    target_completion_date: null,
    activated_at: null,
    completed_at: null,
    total_booths: 5,
    completed_booths: 0,
    pending_booths: 5,
    active_surveyor_count: 1,
    total_electors: 3305,
    completed_unique_voters: 0,
    coverage_pct: 0,
    booth_codes: ['AC01-037', 'AC01-038', 'AC01-039', 'AC01-040', 'AC01-041'],
    created_at: '2026-12-27T00:00:00Z',
    updated_at: '2026-12-27T00:00:00Z',
    completion_reason: null,
    booths: [],
    surveyors: [
      {
        field_worker_id: 'user-1',
        display_name: 'Shmiksha (Demo)',
        username: 'shmiksha',
        status: 'active',
        assigned_at: '2026-12-27T00:00:00Z',
        removed_at: null,
      },
    ],
    ...overrides,
  };
}

test('filterActiveSurveyorPhases keeps active phase and excludes draft/paused/completed/cancelled/removed', () => {
  const active = makePhase({ id: 'p-active', status: 'active' });
  const draft = makePhase({ id: 'p-draft', status: 'draft' });
  const paused = makePhase({ id: 'p-paused', status: 'paused' });
  const completed = makePhase({ id: 'p-done', status: 'completed' });
  const cancelled = makePhase({ id: 'p-cancel', status: 'cancelled' });
  const removedMembership = makePhase({
    id: 'p-removed',
    status: 'active',
    surveyors: [
      {
        field_worker_id: 'user-1',
        display_name: 'Shmiksha (Demo)',
        username: 'shmiksha',
        status: 'removed',
        assigned_at: '2026-12-27T00:00:00Z',
        removed_at: '2026-12-27T01:00:00Z',
      },
    ],
  });

  const res = filterActiveSurveyorPhases(
    [active, draft, paused, completed, cancelled, removedMembership],
    'user-1'
  );
  assert.deepEqual(
    res.map((p) => p.id),
    ['p-active']
  );
});

test('resolveSelectedPhaseId handles single, multiple, and empty active phases', () => {
  assert.equal(resolveSelectedPhaseId([], null), null);
  const p1 = makePhase({ id: 'p-1' });
  const p2 = makePhase({ id: 'p-2', code: 'PHASE-2' });
  assert.equal(resolveSelectedPhaseId([p1, p2], null), 'p-1');
  assert.equal(resolveSelectedPhaseId([p1, p2], 'p-2'), 'p-2');
  assert.equal(resolveSelectedPhaseId([p1], 'p-2'), 'p-1');
});

test('formatEmptySearchMessage shows exact authorized booth codes or safe fallbacks', () => {
  assert.equal(
    formatEmptySearchMessage(['AC01-037', 'AC01-040'], true),
    'No matching voter was found in your authorized booths: AC01-037, AC01-040. Check the spelling or booth assignment.'
  );
  assert.equal(
    formatEmptySearchMessage([], true),
    'No polling booths are currently authorized for your account. Contact your coordinator.'
  );
  assert.equal(
    formatEmptySearchMessage([], false),
    'No matching voter was found in your authorized booths. Check the spelling or booth assignment.'
  );
});
