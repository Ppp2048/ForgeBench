import test from 'node:test';
import assert from 'node:assert/strict';
import { displayNumber, manualPlan, validViewPlan } from '../src/evidence-model.js';

const packages = [{id: 'F-echo'}, {id: 'F-other'}];
const plan = {snapshot: 'captured-sha', scope: 'F-echo', components: ['regression_comparison', 'task_detail']};
test('accepts only a bounded plan for a known task and current snapshot', () => {
  assert.equal(validViewPlan(plan, 'captured-sha', packages), true);
  for (const bad of [
    {...plan, snapshot: 'old'}, {...plan, scope: 'unknown'}, {...plan, components: []},
    {...plan, components: ['matrix', 'matrix']}, {...plan, components: ['<html>']},
    {...plan, scope: 'all'}, {...plan, components: ['matrix', 'summary', 'task_detail', 'regression_comparison', 'matrix']},
  ]) assert.equal(validViewPlan(bad, 'captured-sha', packages), false);
  assert.equal(validViewPlan(null, 'captured-sha', packages), false);
  assert.equal(validViewPlan(plan, null, packages), false);
});
test('zero remains distinct from missing or invalid counts', () => {
  assert.equal(displayNumber(0), '0');
  for (const value of [null, undefined, NaN, Infinity, '0']) assert.equal(displayNumber(value), 'Unknown');
});
test('manual selection has a deterministic offline route', () => {
  assert.deepEqual(manualPlan('all'), ['matrix']);
  assert.deepEqual(manualPlan('F-echo'), ['matrix', 'task_detail']);
});
