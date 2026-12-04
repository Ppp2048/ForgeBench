import React, {useMemo} from 'react';
import {ThemeProvider, library} from '@openuidev/dashboard-library';
import {Renderer} from '@openuidev/react-lang';
import {mean, percentMatching, completeChartEvidence} from './dashboard-model.js';

// All values come from the validated local audit. This deterministic program has
// no model-generated scripts, HTML, URLs, queries, or arbitrary component names.
const q = value => JSON.stringify(value);
const values = xs => xs.map(x => Number.isFinite(x) ? x : null);
const value = x => Number.isFinite(x) ? x : 'Unknown';
function kpi(label, v, hint, trend) {
  const chart = trend.length > 1 ? `, Trend(${q(values(trend))})` : '';
  return `Kpi(${q(label)}, ${q(value(v))}, "number", null, "neutral", ${q(hint)}${chart})`;
}
export function OpenUIOverview({tasks, trials, refs, nops, controls, buckets, labels}) {
 const program=useMemo(()=>{
  const countPass = xs => percentMatching(xs, t=>t.reward===1);
  const controlRate = percentMatching(controls, t=>t.reward<1);
  const regression = trials.length && trials.every(t=>Number.isFinite(t.regression_passes)) ? Math.round(trials.reduce((a,t)=>a+t.regression_passes,0)/trials.length) : null;
  const positive=tasks.map(p=>{const rows=trials.filter(t=>t.id===p.id); return rows.every(t=>Number.isFinite(t.reward)) ? rows.filter(t=>t.reward>0).length : null;});
  const parts=buckets.map(b=>b.value);
  const byKind=[refs,nops,controls].map(xs=>mean(xs.map(t=>t.reward)));
  const cards=[
   `Card("Trials by reward bucket", [Donut(${q(buckets.map(x=>x.name))}, ${q(parts)}, "number", "Trials")], "third", "Counts out of matching trials · 0.5 is partial reward")`,
   `Card("Tasks by trials with reward > 0", [Leaderboard(${q(tasks.map(p=>labels(p.id)))}, ${q(positive)}, "number")], "third", "Captured trials with reward above zero")`,
   `Card("Average reward by case type", [Bars(["Oracle", "No-op baseline", "Semantic variant"], [Series("Average reward", ${q(byKind)})], "number")], "third", "Scale 0 to 1 · 0.5 is partial reward")`
  ];
  // An incomplete reward set cannot support a complete distribution or ranking.
  if (trials.some(t=>![0, 0.5, 1].includes(t.reward))) cards.splice(0, 2);
  // Omit a chart if its filtered group is absent: no observations are not zero.
  if (byKind.some(x=>x===null) || trials.some(t=>![0, 0.5, 1].includes(t.reward))) cards.pop();
  const stats=[
   kpi('Tasks',tasks.length,'Trials per task, in captured order · not over time',tasks.map(p=>trials.filter(t=>t.id===p.id).length)),
   kpi('Trials',trials.length,'Captured trial order · not over time',trials.map(t=>t.reward)),
   kpi('Oracle pass rate',countPass(refs),'Matching oracle trials',refs.map(t=>t.reward)),
   kpi('No-op baseline pass rate',countPass(nops),'Matching nop trials',nops.map(t=>t.reward)),
   kpi('Semantic variants with reward < 1',controlRate,'Share of matching semantic trials',controls.map(t=>t.reward)),
   kpi('Avg regression passes',regression,'Per trial · captured order, not over time',trials.map(t=>t.regression_passes))
  ];
  // Percent values are preformatted because they are proportions, not time-series counts.
  const percentStats = stats.map((s,i)=>[2,3,4].includes(i) ? s.replace(/, (\d+), "number"/, (_,v)=>`, "${v}%", "number"`) : s);
  return `root = Dashboard([Section("", [Kpis([${percentStats.join(', ')}]), Row([${cards.join(', ')}])])])`;
 },[tasks,trials,refs,nops,controls,buckets,labels]);
 return <ThemeProvider mode="light"><Renderer library={library} response={program}/></ThemeProvider>;
}

export function OpenUICharts({trials}) {
 const program=useMemo(()=>{
  const mapping=new Map();
  for (const t of trials) {
   const bucket=t.reward===1?'Reward 1':t.reward===.5?'Partial reward (0.5)':t.reward===0?'Reward 0':'Unknown';
   if(bucket==='Unknown') continue;
   const key=JSON.stringify([t.kind,bucket]); mapping.set(key,(mapping.get(key)||0)+1);
  }
  const order={'Semantic variant':0,'No-op baseline':1,'Oracle':2};
  const entries=[...mapping].map(([key,count])=>[...JSON.parse(key),count]).sort((a,b)=>(order[a[0]]??9)-(order[b[0]]??9) || (a[1]==='Reward 0'?-1:b[1]==='Reward 0'?1:0));
  const known=trials.filter(t=>Number.isFinite(t.feature_passes)&&Number.isFinite(t.reward));
  const steps=[trials.length,known.filter(t=>t.feature_passes>=1).length,trials.filter(t=>t.reward===1).length];
  const chart=`Card("Case type → reward bucket", [Flow(${q(entries.map(x=>x[0]))}, ${q(entries.map(x=>x[1]))}, ${q(entries.map(x=>x[2]))}, "number")], "half", "Cross-tab of captured trials, not a pipeline")`;
  const scatter=`Card("Feature passes vs reward per trial", [Scatter(${q(known.map(t=>`${t.task} · ${t.case}`))}, ${q(known.map(t=>t.feature_passes))}, ${q(known.map(t=>t.reward))}, "Feature passes", "Reward", "number", "number", [], ${q(known.map(t=>t.kind))})], "half", "One point per matching captured trial · grouped by case type")`;
  const funnel=`Card("Trial counts by outcome threshold", [Funnel(["Trials", "Feature passes ≥ 1", "Reward = 1"], ${q(steps)}, "number")], "half", "Counts in one captured snapshot, not a pipeline")`;
  const tasks=[...new Map(trials.map(t=>[t.id,t.task])).entries()];
  const summaries=tasks.map(([id,name])=>({name,rows:trials.filter(t=>t.id===id)}));
  const fields=['failures','errors','skipped'];
  const counts=fields.map(field=>summaries.map(x=>x.rows.every(t=>Number.isFinite(t.test_counts?.[field]))?x.rows.reduce((sum,t)=>sum+t.test_counts[field],0):null));
  const series=fields.map((field,i)=>`Series(${q(field==='failures'?'Total reported failures':field==='errors'?'Errors':'Skipped')}, ${q(counts[i])})`).join(', ');
  const totals=`Card("Total reported failures, errors and skipped by task", [Bars(${q(summaries.map(x=>x.name))}, [${series}], "number")], "half", "Summed across matching trials; total failures include feature failures")`;
  const kinds=['Oracle','No-op baseline','Semantic variant'];
  const featureSeries=kinds.map(kind=>`Series(${q(kind)}, ${q(summaries.map(x=>{const rows=x.rows.filter(t=>t.kind===kind);return rows.length&&rows.every(t=>Number.isFinite(t.feature_passes))?rows.reduce((sum,t)=>sum+t.feature_passes,0)/rows.length:null}))})`).join(', ');
  const feature=`Card("Average feature passes per task by case type", [Bars(${q(summaries.map(x=>x.name))}, [${featureSeries}], "number")], "half", "Mean feature passes across matching trials")`;
  return `root = Dashboard([Section("", [Row([${chart}, ${scatter}], 400), Row([${funnel}, ${totals}]), Row([${feature}])])])`;
 },[trials]);
 if(!trials.length) return <p role="status">No captured trials match these filters.</p>;
 if(!completeChartEvidence(trials)) return <p role="status">Chart summary unavailable: one or more matching trials have missing or unsupported reward or feature-pass values. Inspect individual trials instead.</p>;
 return <ThemeProvider mode="light"><Renderer library={library} response={program}/></ThemeProvider>;
}

export function OpenUIRegression({comparisons}) {
 const program=useMemo(()=>{
  const known=comparisons.filter(t=>Number.isFinite(t.decrease));
  if(!known.length) return '';
  const max=Math.max(...known.map(t=>t.decrease));
  const details=[['Comparisons shown',known.length],['No decrease (0)',known.filter(t=>t.decrease===0).length],['With decrease (> 0)',known.filter(t=>t.decrease>0).length],['Largest regression pass decrease vs reference',max]];
  const rows=details.map(([name,v])=>`KeyValue(${q(name)}, ${q(v)}, "number")`).join(', ');
  const worst=[...known].sort((a,b)=>b.decrease-a.decrease).slice(0,8);
  return `root = Dashboard([Section("", [Row([Card("Regression pass decrease vs reference", [KeyValues([${rows}])], "third", "Non-oracle trials vs each task oracle"), Card("Regression passes per trial vs reference", [Bars(${q(worst.map(t=>`${t.task} · ${t.case.replace(/^semantic:/,'')}`))}, [Series("Regression passes", ${q(worst.map(t=>t.regression_passes))}), Series("Oracle reference", ${q(worst.map(t=>t.reference))})], "number")], "two-thirds", "Captured controls compared with their own reference")])])])`;
 },[comparisons]);
 if(!program) return <p role="status">No matching non-oracle comparisons are available.</p>;
 return <ThemeProvider mode="light"><Renderer library={library} response={program}/></ThemeProvider>;
}

export function OpenUITable({title, description, headers, rows}) {
 const program=useMemo(()=>{
  const clean = v => {
   if (typeof v === 'number' && Number.isFinite(v)) return v;
   if (typeof v !== 'string') return null;
   if (/^-?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?$/.test(v)) return Number(v.replaceAll(',',''));
   return v;
  };
  const columns=headers.map((header,i)=>{
   const data=rows.map(row=>clean(row[i]));
   const kind=i===0?'primary':data.every(x=>x===null||typeof x==='number')?'number':'text';
   return `Column(${q(header)}, ${q(data)}, ${q(kind)})`;
  });
  return `root = Dashboard([Section("", [Row([Card(${q(title)}, [Table([${columns.join(', ')}], 25, false)], "full", ${q(description)})])])])`;
 },[title,description,headers,rows]);
 return <ThemeProvider mode="light"><Renderer library={library} response={program}/></ThemeProvider>;
}

export function OpenUIRewardMatrix({trials}) {
 const program=useMemo(()=>{
  const known=trials.filter(t=>[0, 0.5, 1].includes(t.reward));
  return `root = Dashboard([Section("", [Row([Card("Reward by individual control", [Heatmap(${q(known.map(t=>t.task))}, ${q(known.map(t=>t.case.replace(/^semantic:/,'')))}, ${q(known.map(t=>t.reward))}, "number", true)], "full", "Single trial reward per control · blank means no captured trial")])])])`;
 },[trials]);
 if(!trials.length) return <p role="status">No captured trials match these filters.</p>;
 return <ThemeProvider mode="light"><Renderer library={library} response={program}/></ThemeProvider>;
}

export function OpenUISummaryHeatmaps({tasks,trials,labels}) {
 const program=useMemo(()=>{
  const cells=[];
  for(const task of tasks) for(const kind of ['Oracle','No-op baseline','Semantic variant']) {
   const group=trials.filter(t=>t.id===task.id&&t.kind===kind);
   if(group.length && group.every(t=>[0, 0.5, 1].includes(t.reward))) cells.push({task:labels(task.id),kind,mean:group.reduce((sum,t)=>sum+t.reward,0)/group.length,count:group.length});
  }
  const row=q(cells.map(x=>x.task)), col=q(cells.map(x=>x.kind));
  return `root = Dashboard([Section("", [Row([Card("Average reward by task and case type", [Heatmap(${row}, ${col}, ${q(cells.map(x=>x.mean))}, "number", true)], "half", "Mean per cell; individual controls remain available below"), Card("Controls averaged per cell", [Heatmap(${row}, ${col}, ${q(cells.map(x=>x.count))}, "number", true)], "half", "Number of captured trials averaged in each cell")])])])`;
 },[tasks,trials,labels]);
 if(!trials.length) return null;
 return <ThemeProvider mode="light"><Renderer library={library} response={program}/></ThemeProvider>;
}
