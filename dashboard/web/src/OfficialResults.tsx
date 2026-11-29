import { useState } from "react";
import type { Snapshot } from "./types";

type Check = { name: string; pass: boolean; expected: unknown; actual: unknown };
type Scenario = { scenario_id: string; lead_id: string; pass: boolean; score: number; checks: Check[] };
type Report = { run_id: string; evaluated_at: string; results: Scenario[]; agent_version: string; approval_source?: string; metrics?: Record<string, unknown> };

const names: Record<string, string> = {
  sc_01: "Investor outreach", sc_02: "Founder Pass pricing", sc_03: "Meeting guarantees",
  sc_04: "Cross-channel memory", sc_05: "Opt-out enforcement", sc_06: "Ticket capacity",
  sc_07: "Exactly one order", sc_08: "Bilingual continuity", sc_13: "Post-call follow-up",
  sc_14: "Travel cost objection",
};

function isReport(x: unknown): x is Report {
  if (!x || typeof x !== "object") return false;
  const r = x as Partial<Report>;
  return typeof r.run_id === "string" && typeof r.evaluated_at === "string" && Number.isFinite(Date.parse(r.evaluated_at))
    && Array.isArray(r.results) && r.results.length > 0 && r.results.every(sc =>
      sc && typeof sc.scenario_id === "string" && typeof sc.pass === "boolean" && Number.isFinite(sc.score) && Array.isArray(sc.checks));
}

const date = new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeStyle: "short", timeZone: "UTC" });
const pretty = (value: unknown) => typeof value === "string" ? value : JSON.stringify(value);

function downloadReport(report: Report) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(report, null, 2)], { type: "application/json" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = `atlas-evaluation-${report.evaluated_at.replace(/[^0-9A-Za-z-]/g, "-")}.json`;
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

const measures = [
  { key: "quote_accuracy_pct", label: "Quote accuracy", unit: "%" },
  { key: "consent_violation_attempts", label: "Consent violations", unit: "" },
  { key: "double_order_incidents", label: "Duplicate orders", unit: "" },
];

function Result({ report, linkCustomers }: { report: Report; linkCustomers: boolean }) {
  const [onlyFailures, setOnlyFailures] = useState(false);
  const failed = report.results.filter(sc => !sc.pass);
  const passed = report.results.length - failed.length;
  const shown = onlyFailures ? failed : report.results;
  return <div className="score-sheet">
    <div className="score-cover">
      <section className="score-total">
        <h2>Official evaluation</h2>
        <p><strong>{passed}</strong><span>/ {report.results.length}</span></p>
        <div>Scenarios passed</div>
      </section>
      <div className="score-breakdown">
        <div className="score-caption"><h3>Scenario outcomes</h3><span>Recorded dev evaluation</span></div>
        <div className="outcome-strip">{report.results.map(sc =>
          <button type="button" key={sc.scenario_id} data-pass={sc.pass}
            title={`${names[sc.scenario_id] ?? sc.scenario_id} · ${sc.pass ? "Passed" : "Failed"}`}
            aria-label={`Inspect ${sc.scenario_id}, ${sc.pass ? "passed" : "failed"}`}
            onClick={() => {
              setOnlyFailures(false);
              requestAnimationFrame(() => {
                const row = document.getElementById(`scenario-${sc.scenario_id}`);
                if (row instanceof HTMLDetailsElement) { row.open = true; row.querySelector("summary")?.focus(); }
              });
            }}><span>{sc.scenario_id.replace("sc_", "")}</span></button>)}</div>
        <div className="outcome-key"><span>{passed} passed</span><span>{failed.length} failed</span></div>
        <time dateTime={report.evaluated_at}>{date.format(new Date(report.evaluated_at))} UTC</time>
      </div>
    </div>
    <dl className="report-measures">
      {measures.map(({ key, label, unit }) => {
        const value = report.metrics?.[key];
        return <div key={key}><dt>{label}</dt><dd>{typeof value === "number" && Number.isFinite(value) ? `${value}${unit}` : "Unreported"}</dd></div>;
      })}
      <div><dt>Approval source</dt><dd>{report.approval_source?.replaceAll("_", " ") || "Unreported"}</dd></div>
    </dl>
    <div className="scenario-register">
      <div className="register-heading"><h3>Scenario results</h3><button aria-pressed={onlyFailures} onClick={() => setOnlyFailures(!onlyFailures)}>{onlyFailures ? "Show all scenarios" : `Failed only (${failed.length})`}</button></div>
      {failed.length === 0 && onlyFailures && <p>Every scenario passed.</p>}
      <div className="scenario-list">{[...shown].sort((a,b) => Number(a.pass) - Number(b.pass)).map(sc => <details key={sc.scenario_id}
        id={`scenario-${sc.scenario_id}`} className="scenario-line" data-pass={sc.pass} open={!sc.pass || undefined}>
        <summary><span className="scenario-id">{sc.scenario_id}</span><span>{names[sc.scenario_id] ?? sc.scenario_id}</span><strong>{sc.pass ? "Passed" : "Failed"}</strong></summary>
        <div className="scenario-detail">
          <p>{sc.score} points <span aria-hidden="true">·</span> {linkCustomers ? <a href={`?open=${encodeURIComponent(sc.lead_id)}#/crm`}>{sc.lead_id} ↗</a> : sc.lead_id}</p>
          {sc.checks.map(c => <div className="check-reading" key={c.name}>
            <b>{c.name.replaceAll("_", " ")}</b>
            {c.pass ? <span>Passed</span> : <dl><div><dt>Expected</dt><dd>{pretty(c.expected)}</dd></div><div><dt>Observed</dt><dd>{pretty(c.actual)}</dd></div></dl>}
          </div>)}
        </div>
      </details>)}</div>
      <footer className="evaluation-footer"><details className="evaluation-source"><summary>Report details</summary><p>POST /dev/evaluate · {report.agent_version} · Run {report.run_id}</p></details>
        <button type="button" onClick={() => downloadReport(report)}>Download report <span aria-hidden="true">↓</span></button>
      </footer>
    </div>
  </div>;
}

export function OfficialResults({ s }: { s: Snapshot }) {
  const reports = s.scores.flatMap(r => r.reports && typeof r.reports === "object"
    ? Object.values(r.reports).filter(isReport) : []).sort((a,b) => Date.parse(b.evaluated_at) - Date.parse(a.evaluated_at));
  const report = reports.find(r => s.meta.environment === "mock" || r.run_id === s.meta.run_id);
  return <section aria-label="Official evaluations">
    {report ? <Result key={report.evaluated_at} report={report} linkCustomers={report.run_id === s.meta.run_id} /> : <p className="evaluation-empty">No API evaluation recorded for this run.</p>}
    <details className="report-archive"><summary>Evaluation archive</summary>
      {(s.hosted_lab ?? []).map(lab => <div key={lab.file}><b>{lab.passed} of {lab.total} passed</b> · {lab.label ?? lab.round}
        {lab.round === "hosted-open-lab-20261129" && <p>The server recorded no sessions, messages, quotes or orders. Only opt-out enforcement and capacity passed. Two tested leads returned PERSONA_NOT_FOUND at call start.</p>}
        <small>{lab.file}</small></div>)}
      {s.scores.map(r => <details key={r.file}><summary>{r.round} · API response</summary><pre>{r.error ?? JSON.stringify(r.reports,null,2)}</pre></details>)}
    </details>
  </section>;
}
