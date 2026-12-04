export const componentNames = Object.freeze({ summary: "Summary", matrix: "Matrix", regression_comparison: "Comparison", task_detail: "Detail" });
export const displayNumber = (value) => typeof value === "number" && Number.isFinite(value) ? value.toLocaleString() : "Unknown";
export const manualPlan = (scope) => scope === "all" ? ["matrix"] : ["matrix", "task_detail"];

export function validViewPlan(result, snapshot, packages) {
  if (!result || !snapshot || result.snapshot !== snapshot) return false;
  if (result.scope !== "all" && !packages.some((p) => p.id === result.scope)) return false;
  const components = result.components;
  return Array.isArray(components) && components.length > 0 && components.length <= 4 &&
    new Set(components).size === components.length && components.every((name) => Object.hasOwn(componentNames, name)) &&
    (result.scope !== "all" || !components.some((name) => name === "task_detail" || name === "regression_comparison"));
}
