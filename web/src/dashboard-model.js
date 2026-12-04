export const caseType = value => value === 'oracle' ? 'Oracle' : value === 'nop' ? 'No-op baseline' : value?.startsWith('semantic:') ? 'Semantic variant' : 'Unknown';
export const mean = values => values.length > 0 && values.every(Number.isFinite) ? values.reduce((a,b) => a+b, 0) / values.length : null;
export const sumKnown = values => values.every(Number.isFinite) ? values.reduce((a,b) => a+b, 0) : null;
export const percentMatching = (rows, predicate) => rows.length && rows.every(row => [0, 0.5, 1].includes(row.reward)) ? Math.round(rows.filter(predicate).length / rows.length * 100) : null;
// The funnel and reward distribution count every trial; incomplete values would
// otherwise be silently treated as failed observations.
export const completeChartEvidence = trials => trials.length > 0 && trials.every(t =>
  [0, 0.5, 1].includes(t.reward) && Number.isFinite(t.feature_passes));
export function filterTrials(trials, scope, selectedCase, enabled) {
  return trials.filter(t => !enabled || ((scope === 'all' || t.id === scope) && (selectedCase === 'All' || t.kind === selectedCase)));
}
export function compareToOracle(trial, all) {
  const reference = all.find(t => t.id === trial.id && t.case === 'oracle')?.regression_passes;
  return {...trial, reference, decrease: Number.isFinite(reference) && Number.isFinite(trial.regression_passes) ? reference - trial.regression_passes : null};
}
