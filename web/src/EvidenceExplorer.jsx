import React, { createContext, useContext, useEffect, useRef, useState } from "react";
import { createLibrary, defineComponent, Renderer } from "@openuidev/react-lang";
import { z } from "zod/v4";
import { componentNames, displayNumber as number, manualPlan, validViewPlan } from "./evidence-model.js";

const names = {
  "F-00beaac1b4": "Parameter sources", "F-19dcac5d9c": "Echo terminator",
  "F-901f00121d": "Grouped help", "F-a9bb2a4447": "ISO dates", "F-afa48710a2": "Confirmation",
};
const label = (id) => names[id] || id;
const caseName = (value) => value === "oracle" ? "Reference" : value === "nop" ? "Unchanged" : (value || "Unknown").replace(/^semantic:/, "").replaceAll("-", " ");
const Evidence = createContext(null);

function Matrix() {
  const { packages, choose, scope } = useContext(Evidence);
  const controlCount = Math.max(0, ...packages.map((p) => (p.trials || []).filter((t) => t.case !== "oracle" && t.case !== "nop").length));
  return <section className="evidence-section" aria-labelledby="matrix-title">
    <div className="section-heading"><div><h2 id="matrix-title">Task results</h2><p>Captured rewards, in trial order</p></div><span>{packages.length} tasks</span></div>
    <div className="table-scroll" role="region" aria-label="Task reward matrix" tabIndex={0}>
      <table className="matrix-table"><thead><tr><th scope="col">Task</th><th scope="col">Reference</th><th scope="col">Unchanged</th>{Array.from({length: controlCount}, (_, i) => <th key={i} scope="col">Control {i + 1}</th>)}</tr></thead>
        <tbody>{packages.map((p) => <tr key={p.id} className={p.id === scope ? "selected" : ""}>
          <th scope="row"><button className="task-link" onClick={() => choose(p.id)} aria-pressed={p.id === scope}>{label(p.id)}<span className="task-id">{p.id}</span></button></th>
          {[p.trials?.find((t) => t.case === "oracle"), p.trials?.find((t) => t.case === "nop"), ...Array.from({length: controlCount}, (_, i) => (p.trials || []).filter((t) => t.case !== "oracle" && t.case !== "nop")[i])].map((trial, i) => <td key={i}>{trial ? number(trial.reward) : <span className="muted">—</span>}</td>)}
        </tr>)}</tbody></table>
    </div><p className="table-note">A dash means no recorded trial. Unknown means a value was not supplied. Select a task to inspect its trials.</p>
  </section>;
}
function Detail() {
  const { selected } = useContext(Evidence);
  if (!selected) return <p className="empty-note">Select a task to inspect its evidence.</p>;
  const trials = selected.trials || [];
  const reference = trials.find((t) => t.case === "oracle");
  const hasPenalty = Number.isFinite(reference?.regression_passes) && trials.some((t) => Number.isFinite(t.regression_passes) && t.regression_passes < reference.regression_passes && t.reward === 0);
  return <section className="evidence-section inspector" aria-labelledby="inspector-title">
    <div className="section-heading"><div><h2 id="inspector-title">Evidence inspector</h2><p>{label(selected.id)} <code>{selected.id}</code></p></div><span>Captured</span></div>
    <p className="explanation">{hasPenalty ? "A control has fewer regression passes than the reference and a recorded reward of zero." : "Review feature and regression passes alongside each recorded reward."}</p>
    <div className="table-scroll" role="region" aria-label={`${label(selected.id)} trial details`} tabIndex={0}>
      <table className="detail-table"><thead><tr><th scope="col">Implementation</th><th scope="col">Feature passes</th><th scope="col">Regression passes</th><th scope="col">Reported</th><th scope="col">Skipped</th><th scope="col">Reward</th></tr></thead>
        <tbody>{trials.map((t, i) => <tr key={`${t.case}-${i}`}><th scope="row">{caseName(t.case)}</th><td>{number(t.feature_passes)}</td><td>{number(t.regression_passes)}</td><td>{number(t.test_counts?.tests)}</td><td>{number(t.test_counts?.skipped)}</td><td>{number(t.reward)}</td></tr>)}</tbody></table>
    </div><p className="table-note">Source: checksum-verified local Click audit. Values are recorded, not live.</p>
  </section>;
}
function Comparison() {
  const { selected } = useContext(Evidence);
  if (!selected) return null;
  const trials = selected.trials || [];
  const reference = trials.find((t) => t.case === "oracle");
  const controls = trials.filter((t) => t.case !== "oracle" && Number.isFinite(t.regression_passes) && Number.isFinite(reference?.regression_passes) && t.regression_passes < reference.regression_passes);
  return <section className="comparison" aria-labelledby="comparison-title"><h2 id="comparison-title">Regression comparison</h2>
    {controls.length ? controls.map((t, i) => <p key={i}><strong>{caseName(t.case)}</strong>: {number(t.regression_passes)} regression passes versus {number(reference.regression_passes)} for the reference. Reward: {number(t.reward)}.</p>) : <p>No recorded regression decrease for the selected task, or comparable counts are unavailable.</p>}
  </section>;
}
function Summary() { const { packages } = useContext(Evidence); return <p className="plan-summary">Showing {packages.length} captured task records. The model selects the view; the audit supplies the evidence.</p>; }
const component = (name, Component) => defineComponent({ name, description: name, props: z.object({}), component: () => <Component /> });
const SummaryNode = component("Summary", Summary), MatrixNode = component("Matrix", Matrix), ComparisonNode = component("Comparison", Comparison), DetailNode = component("Detail", Detail);
const Layout = defineComponent({ name: "Layout", description: "Ordered evidence sections", props: z.object({ items: z.array(z.union([SummaryNode.ref, MatrixNode.ref, ComparisonNode.ref, DetailNode.ref])) }), component: ({ props, renderNode }) => <>{renderNode(props.items)}</> });
const library = createLibrary({ components: [Layout, SummaryNode, MatrixNode, ComparisonNode, DetailNode] });

export function EvidenceExplorer({ packages, snapshot, loading = false, onRefresh }) {
  const [scope, setScope] = useState("all");
  const [plan, setPlan] = useState(["matrix"]);
  const [question, setQuestion] = useState("");
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState("");
  const sequence = useRef(0);
  const lastSnapshot = useRef(snapshot);
  useEffect(() => {
    if (lastSnapshot.current !== snapshot) {
      lastSnapshot.current = snapshot; sequence.current += 1; setPending(false); setScope("all"); setPlan(["matrix"]); setMessage("Evidence changed. Select a task or ask again.");
    }
  }, [snapshot]);
  const choose = (id) => { sequence.current += 1; setPending(false); setScope(id); setPlan(manualPlan(id)); setMessage(""); };
  const selected = packages.find((p) => p.id === scope);
  async function ask(event) {
    event.preventDefault(); const request = ++sequence.current; setPending(true); setMessage("");
    try {
      const response = await fetch("/api/evidence-plan", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question, snapshot }) });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || "Local model unavailable.");
      if (request !== sequence.current) return;
      if (!validViewPlan(result, snapshot, packages)) throw new Error("The suggested view was invalid or out of date.");
      setScope(result.scope); setPlan(result.components); setMessage(`Showing ${result.scope === "all" ? "all tasks" : label(result.scope)}. Check the selection against the evidence.`);
    } catch (error) {
      if (request !== sequence.current) return;
      setMessage(`${error.message} Manual selection remains available.`);
      if (onRefresh && /stale|out of date/i.test(error.message)) onRefresh();
    } finally { if (request === sequence.current) setPending(false); }
  }
  const safePlan = plan.filter((p) => Object.hasOwn(componentNames, p));
  const program = `root = Layout([${safePlan.map((p) => `${componentNames[p]}()`).join(", ")}])`;
  return <div className="evidence-workspace">
    <section className="evidence-controls" aria-labelledby="explore-title"><div><h2 id="explore-title">Explore evidence</h2><p>Choose a task or ask the optional local model to arrange a view.</p></div>
      <label>Task <select value={selected?.id || "all"} onChange={(event) => choose(event.target.value)}><option value="all">All tasks</option>{packages.map((p) => <option key={p.id} value={p.id}>{label(p.id)}</option>)}</select></label>
      <form onSubmit={ask}><label htmlFor="evidence-question">Ask about these trials</label><div className="query-row"><input id="evidence-question" value={question} maxLength={300} onChange={(e) => setQuestion(e.target.value)} placeholder="Which implementation broke existing behavior?" /><button type="submit" disabled={pending || !question.trim() || !snapshot || !packages.length}>{pending ? "Selecting…" : "Find evidence"}</button></div><small>Optional local model. No evidence values are generated.</small></form>
      {message && <p role="status" className="notice">{message}</p>}
    </section>
    {loading ? <p role="status" className="empty-note">Loading captured evidence…</p> : !packages.length ? <p className="empty-note">Captured evidence is unavailable. Check the evidence volume.</p> : <Evidence.Provider value={{ packages, selected, scope, choose }}><Renderer library={library} response={program} /></Evidence.Provider>}
  </div>;
}
