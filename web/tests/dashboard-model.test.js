import {test} from 'node:test';
import assert from 'node:assert/strict';
import {caseType, mean, sumKnown, filterTrials, compareToOracle, percentMatching, completeChartEvidence} from '../src/dashboard-model.js';

test('missing values stay unknown while zero remains an observed value', () => {
  assert.equal(mean([]), null);
  assert.equal(mean([0, 0]), 0);
  assert.equal(mean([0, undefined]), null);
  assert.equal(sumKnown([0, undefined]), null);
  assert.equal(sumKnown([0, 2]), 2);
});

test('reward rates distinguish missing values from observed failures', () => {
  assert.equal(percentMatching([{reward: 0}], t => t.reward === 1), 0);
  assert.equal(percentMatching([{reward: 1}, {reward: undefined}], t => t.reward === 1), null);
  assert.equal(percentMatching([], t => t.reward === 1), null);
});

test('chart totals require complete supported observations', () => {
  assert.equal(completeChartEvidence([{reward: 0, feature_passes: 0}, {reward: 0.5, feature_passes: 1}]), true);
  assert.equal(completeChartEvidence([{reward: 0, feature_passes: null}]), false);
  assert.equal(completeChartEvidence([{reward: null, feature_passes: 0}]), false);
  assert.equal(completeChartEvidence([{reward: 0.7, feature_passes: 1}]), false);
  assert.equal(completeChartEvidence([]), false);
});

test('filtering never changes the oracle used for a regression comparison', () => {
  const all = [
    {id:'echo', case:'oracle', kind:caseType('oracle'), regression_passes:2434},
    {id:'echo', case:'semantic:ignore-no-newline', kind:caseType('semantic:ignore-no-newline'), regression_passes:1971, reward:0},
    {id:'other', case:'nop', kind:caseType('nop'), regression_passes:2434}
  ];
  const filtered = filterTrials(all, 'echo', 'Semantic variant', true);
  assert.equal(filtered.length, 1);
  assert.equal(compareToOracle(filtered[0], all).decrease, 463);
  assert.equal(compareToOracle({...filtered[0], id:'missing'}, all).decrease, null);
  assert.equal(filterTrials(all, 'missing', 'Oracle', false).length, 3);
});
