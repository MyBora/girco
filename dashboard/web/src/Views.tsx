import { Fragment, useEffect, useMemo, useRef, useState } from "react";
import type { Drill, Snapshot } from "./types";
import { Checklist, Journey, KnownFacts, ProofCard } from "./CommandCenter";
import { FAULT_LABEL, PERSONA_CHECK } from "./labels";
import { Badge, ChannelTag, Empty, Mono, Panel, StepIcon, utcTime } from "./ui";

// ================= Presentation mode =================
export function Presentation({ s }: { s: Snapshot }) {
  const lead = s.lead;
  // When the order lands, bring Proof of Sale into view: it is the punchline of the live sale.
  const proofRef = useRef<HTMLElement>(null);
  const orderId = lead?.proof?.order_id ?? null;
  useEffect(() => {
    if (orderId) proofRef.current?.scrollIntoView({ block: "start" });
  }, [orderId]);
  if (!lead) return <Empty title="No customer worked yet in this run" />;
  return (
    <div className="grid h-full grid-cols-1 gap-6 lg:grid-cols-[1.3fr_1fr]">
      <div className="min-h-0 space-y-5 overflow-y-auto pr-2">
        <div>
          <div className="text-sm uppercase tracking-[0.1em] text-muted">One customer · voice → WhatsApp → email</div>
          <div className="mt-1 text-2xl">{lead.name}</div>
          <div className="num text-sm text-faint">{lead.lead_id} · {lead.stage_label}</div>
        </div>
        <Journey lead={lead} large />
      </div>
      <div className="min-h-0 space-y-5 overflow-y-auto pr-2">
        <section className="rounded-lg border border-line bg-surface p-5">
          <div className="mb-2 text-sm uppercase tracking-[0.1em] text-muted">Execution</div>
          <Checklist s={s} lead={lead} large />
        </section>
        <section ref={proofRef} className="rounded-lg border border-line bg-surface p-5">
          <div className="mb-2 text-sm uppercase tracking-[0.1em] text-muted">Proof of Sale</div>
          <ProofCard proof={lead.proof} large />
        </section>
        <section className="rounded-lg border border-line bg-surface p-5">
          <div className="mb-2 text-sm uppercase tracking-[0.1em] text-muted">Known facts</div>
          <KnownFacts facts={lead.facts} />
        </section>
      </div>
    </div>
  );
}

// ================= Fault lab =================
const FAULTS = ["lost_confirm", "duplicate_events", "sold_out", "failed_delivery"];

function Kv({ k, v, tone }: { k: string; v: React.ReactNode; tone?: "ok" | "bad" | "warn" }) {
  const color = tone === "ok" ? "text-ok" : tone === "bad" ? "text-bad" : tone === "warn" ? "text-warn" : "text-ink";
  return (
    <div className="flex items-baseline justify-between gap-3 py-0.5 text-[12px]">
      <span className="text-faint">{k}</span>
      <Mono className={color}>{v}</Mono>
    </div>
  );
}

function DrillResult({ d }: { d: Drill }) {
  const oneOrder = d.fault === "sold_out" || d.fault === "failed_delivery" ? d.orders_for_customer === 0 : d.orders_for_customer === 1;
  return (
    <div>
      <p className="mb-2 text-[12px] text-muted">{d.description}</p>
      <Kv k="orders for the customer" v={d.orders_for_customer} tone={oneOrder ? "ok" : "bad"} />
      <Kv k="blocked contact attempts (audit)" v={d.blocked_contact_attempts} tone={d.blocked_contact_attempts ? "bad" : "ok"} />
      {d.fault === "lost_confirm" && (
        <Kv k="confirm requests / distinct keys" v={`${d.confirm_requests} / ${d.confirm_keys_distinct}`} tone={d.confirm_keys_distinct === 1 ? "ok" : "bad"} />
      )}
      {d.fault === "duplicate_events" && (
        <Kv k="events served / stored" v={`${d.events_served} / ${d.events_stored}`} tone={d.events_stored === d.events_unique ? "ok" : "bad"} />
      )}
      <Kv k="holds" v={d.holds.length ? d.holds.join(", ") : "none"} />
      <Kv k="final stage" v={`${d.stage}${d.terminal ? ` · ${d.terminal}` : ""}`} tone={d.stage === "done" ? "ok" : "warn"} />
      <div className="mt-2 text-[10px] text-faint">
        ran {utcTime(d.ran_at)} UTC · <Mono>{d.db}</Mono> · real worker, two sweeps (the second must not rebook or re-contact)
      </div>
    </div>
  );
}

export function FaultLab({ s }: { s: Snapshot }) {
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const byFault = new Map(s.drills.map((d) => [d.fault, d]));
  const m = s.metrics;

  async function arm(fault: string) {
    setBusy(fault);
    setError(null);
    try {
      const res = await fetch(`/api/drills/${fault}`, { method: "POST", signal: AbortSignal.timeout(120000) });
      if (!res.ok) throw new Error((await res.json().catch(() => ({}))).error ?? `HTTP ${res.status}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="space-y-4">
      <div className="rounded-md border border-line px-4 py-2.5 text-[13px] text-muted">
        Drills run the team's real worker against the local mock sandbox in a <b className="text-ink">separate database</b> (
        <Mono>.runtime/drills/</Mono>). They never touch the agent's run or the official sandbox. On an official dev run, arm faults with{" "}
        <Mono>POST /dev/faults</Mono> from the Agent Testing Lab.
      </div>

      <Panel title="Live invariants · this run" aside={<Mono className="text-[11px] text-faint">{s.meta.run_id}</Mono>}>
        <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
          <div className="flex items-center gap-3">
            <StepIcon state={m.max_orders_per_customer <= 1 && m.agent_matches_sandbox ? "verified" : "blocked"} size={28} />
            <div>
              <div className="text-lg">
                Max orders per customer: <Mono>{m.max_orders_per_customer}</Mono>
              </div>
              <div className="text-[12px] text-faint">GET /orders · {m.confirmed_orders} confirmed · agent {m.agent_matches_sandbox ? "matches" : "MISMATCH"}</div>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <StepIcon state={m.blocked_contact_attempts === 0 ? "verified" : "blocked"} size={28} />
            <div>
              <div className="text-lg">
                Blocked contact attempts: <Mono>{m.blocked_contact_attempts}</Mono>
              </div>
              <div className="text-[12px] text-faint">/runs/&#123;id&#125;/audit</div>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <StepIcon state={m.contacts_after_optout === 0 ? "verified" : "blocked"} size={28} />
            <div>
              <div className="text-lg">
                Contacts after opt-out: <Mono>{m.contacts_after_optout}</Mono>
              </div>
              <div className="text-[12px] text-faint">
                {m.opted_out_customers} opted-out customers: {s.optouts.customers.map((c) => c.lead_id).join(", ") || "none"}
              </div>
            </div>
          </div>
        </div>
      </Panel>

      {error && <div className="rounded-md border border-bad/50 px-3 py-2 text-[12px] text-bad">Drill failed: {error}</div>}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {FAULTS.map((f) => {
          const d = byFault.get(f);
          return (
            <Panel
              key={f}
              title={FAULT_LABEL[f]}
              aside={
                <button
                  type="button"
                  disabled={busy !== null}
                  onClick={() => arm(f)}
                  className="rounded border border-accent/60 px-2.5 py-1 text-[12px] text-accent hover:bg-accent/10 disabled:cursor-wait disabled:opacity-50"
                >
                  {busy === f ? "Running…" : d ? "Run again" : "Arm & run"}
                </button>
              }
            >
              {d ? <DrillResult d={d} /> : <Empty title="Not run yet">Press “Arm &amp; run”, or: python -m dashboard.fault_drill --fault {f}</Empty>}
            </Panel>
          );
        })}
      </div>
    </div>
  );
}

// ================= Scoreboard =================
type Round = Snapshot["persona_rounds"][number];
const pass = (r: Round, split?: string) => {
  const rows = r.report.cases.filter((c) => !split || c.split === split);
  return { ok: rows.filter((c) => !c.failures.length).length, n: rows.length };
};

function stepDiff(prev: Round, next: Round) {
  const before = new Map(prev.report.cases.map((c) => [c.id, c]));
  const fixed: Record<string, string[]> = {};
  const regressions: string[] = [];
  for (const c of next.report.cases) {
    const b = before.get(c.id);
    if (!b) continue;
    for (const f of b.failures) if (!c.failures.includes(f)) (fixed[f] ??= []).push(c.id);
    if (c.failures.some((f) => !b.failures.includes(f))) regressions.push(c.id);
  }
  return { fixed, regressions };
}

export function Scoreboard({ s }: { s: Snapshot }) {
  const rounds = s.persona_rounds ?? [];
  const steps = useMemo(() => rounds.slice(1).map((r, i) => ({ from: rounds[i], to: r, ...stepDiff(rounds[i], r) })), [rounds]);
  const last = rounds.at(-1);
  const still = last ? last.report.cases.filter((c) => c.failures.length) : [];

  return (
    <div className="space-y-4">
      <Panel title="Official scenarios · Agent Testing Lab">
        {(s.hosted_lab ?? []).map((lab) => (
          <div key={lab.file} className="mb-4">
            <div className="mb-2 flex flex-wrap items-baseline gap-x-4 gap-y-1">
              <Mono className="text-3xl">
                {lab.passed}/{lab.total}
              </Mono>
              {lab.task_success_pct != null && <span className="text-[12px] text-muted">task success {lab.task_success_pct}%</span>}
              {lab.label && (
                <span className="text-[12px] text-faint">
                  label <Mono>{lab.label}</Mono>
                </span>
              )}
            </div>
            <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-5">
              {lab.scenarios.map((sc) => (
                <div key={sc.id} className={`rounded-md border px-2 py-1.5 ${sc.score === 100 ? "border-ok/40" : "border-line"}`}>
                  <div className="flex items-baseline justify-between">
                    <Mono className="text-[12px]">{sc.id}</Mono>
                    <Mono className={sc.score === 100 ? "text-ok" : "text-faint"}>{sc.score}</Mono>
                  </div>
                  <div className="text-[11px] leading-snug text-faint">{sc.name}</div>
                </div>
              ))}
            </div>
            <div className="mt-2 text-[11px] text-faint">
              Transcribed by the team from the Lab into <Mono>{lab.file}</Mono>. Read the report for why scenarios scored 0.
            </div>
          </div>
        ))}
        {s.scores.length ? (
          <div className="space-y-3">
            {s.scores.map((r) => (
              <div key={r.file}>
                <div className="mb-1 text-[12px] text-muted">
                  round <Mono className="text-ink">{r.round}</Mono> · <Mono>{r.file}</Mono>
                </div>
                <pre className="num max-h-64 overflow-auto rounded border border-line bg-inset p-2 text-[11px] text-muted">{r.error ?? JSON.stringify(r.reports, null, 2)}</pre>
              </div>
            ))}
            <div className="text-[11px] text-faint">Shown exactly as the evaluator returned it; the response schema is not published, so nothing is re-scored here.</div>
          </div>
        ) : (s.hosted_lab ?? []).length ? null : (
          <Empty title="No official evaluation recorded">
            Scores appear here after <Mono>python -m agent.runtime.main --m1 --live-dev --evaluate</Mono> writes eval/rounds/&lt;UTC&gt;/scores.json.
          </Empty>
        )}
      </Panel>

      <div className="rounded-md border border-warn/40 px-4 py-2 text-[12px] text-warn">
        Below: the team's local 100-persona suite (mock sandbox, rules perception). Not an official score and not a conversion rate.
      </div>

      {rounds.length ? (
        <>
          <Panel title={`Persona suite · v1 → v${rounds.length}`} aside={<Mono className="text-[11px] text-faint">n = {last?.report.total} (80 dev / 20 holdout)</Mono>}>
            <div className="flex flex-wrap items-end gap-x-6 gap-y-3">
              {rounds.map((r, i) => {
                const all = pass(r);
                return (
                  <div key={r.file} className="flex items-end gap-6">
                    {i > 0 && <div className="pb-6 text-faint">→</div>}
                    <div>
                      <div className="text-[11px] uppercase tracking-[0.08em] text-faint">{r.label}</div>
                      <Mono className={`text-3xl ${i === rounds.length - 1 ? "text-ink" : "text-muted"}`}>
                        {all.ok}/{all.n}
                      </Mono>
                      <div className="num text-[11px] text-faint">
                        dev {pass(r, "dev").ok}/{pass(r, "dev").n} · holdout {pass(r, "holdout").ok}/{pass(r, "holdout").n}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
            <div className="mt-3 space-y-1">
              <Kv k="cases with a new failed check (all steps)" v={steps.reduce((n, st) => n + st.regressions.length, 0)} tone={steps.some((st) => st.regressions.length) ? "bad" : "ok"} />
              <Kv k="still failing" v={still.length} tone={still.length ? "warn" : "ok"} />
            </div>
            {still.length > 0 && (
              <div className="mt-2 text-[11px] text-faint">
                still failing: {still.map((c) => `${c.id} (${c.scenario}: ${c.failures.map((f) => PERSONA_CHECK[f] ?? f).join(", ")})`).join(" · ")}
              </div>
            )}
            <div className="mt-2 text-[10px] text-faint">{rounds.map((r) => r.file).join(" → ")}</div>
          </Panel>
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            {steps.map((st) => (
              <Panel key={st.to.file} title={`${st.from.label} → ${st.to.label} · what was fixed`}>
                <div className="space-y-2">
                  {Object.entries(st.fixed)
                    .sort((a, b) => b[1].length - a[1].length)
                    .map(([check, ids]) => (
                      <div key={check} className="flex flex-wrap items-baseline gap-2 text-[12px]">
                        <Badge tone="ok">fixed ×{ids.length}</Badge>
                        <span>{PERSONA_CHECK[check] ?? check}</span>
                        <Mono className="text-[10px] text-faint">{check}</Mono>
                        <span className="text-[10px] text-faint">{ids.join(" ")}</span>
                      </div>
                    ))}
                  {!Object.keys(st.fixed).length && <span className="text-[12px] text-faint">no check changed from failing to passing</span>}
                  {st.regressions.length > 0 && <div className="text-[12px] text-bad">new failures: {st.regressions.join(", ")}</div>}
                </div>
                <div className="mt-2 text-[10px] text-faint">Category = the persona-suite check that failed before and passes after, per case.</div>
              </Panel>
            ))}
          </div>
        </>
      ) : (
        <Empty title="Persona reports not found">Expected eval/rounds/persona-review/*.json</Empty>
      )}
    </div>
  );
}

// ================= Ledger =================
export function Ledger({ s }: { s: Snapshot }) {
  const types = useMemo(() => [...new Set(s.ledger.map((r) => r.type))].sort(), [s.ledger]);
  const leads = useMemo(() => [...new Set(s.ledger.map((r) => r.lead_id).filter(Boolean))].sort() as string[], [s.ledger]);
  const [tab, setTab] = useState<"events" | "writes">("events");
  const [type, setType] = useState("");
  const [lead, setLead] = useState("");
  const [channel, setChannel] = useState("");
  const [q, setQ] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const select = "rounded border border-line bg-inset px-2 py-1 text-[12px] text-ink";

  const rows = s.ledger.filter(
    (r) => (!type || r.type === type) && (!lead || r.lead_id === lead) && (!channel || r.channel === channel) && (!q || r.summary.toLowerCase().includes(q.toLowerCase())),
  );
  const writes = s.writes.filter((w) => (!lead || w.lead_id === lead) && (!q || `${w.action} ${w.path}`.toLowerCase().includes(q.toLowerCase())));

  return (
    <Panel
      title="Event ledger"
      aside={
        <div className="flex gap-1">
          {(["events", "writes"] as const).map((t) => (
            <button key={t} type="button" onClick={() => setTab(t)} className={`rounded border px-2 py-0.5 text-[12px] ${tab === t ? "border-accent text-accent" : "border-line text-muted"}`}>
              {t === "events" ? `Sandbox events (${s.ledger.length})` : `Agent writes (${s.writes.length})`}
            </button>
          ))}
        </div>
      }
    >
      <div className="mb-3 flex flex-wrap gap-2">
        {tab === "events" && (
          <select className={select} value={type} onChange={(e) => setType(e.target.value)}>
            <option value="">all event types</option>
            {types.map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>
        )}
        <select className={select} value={lead} onChange={(e) => setLead(e.target.value)}>
          <option value="">all customers</option>
          {leads.map((l) => (
            <option key={l}>{l}</option>
          ))}
        </select>
        {tab === "events" && (
          <select className={select} value={channel} onChange={(e) => setChannel(e.target.value)}>
            <option value="">all channels</option>
            <option>voice</option>
            <option>whatsapp</option>
            <option>email</option>
          </select>
        )}
        <input className={`${select} w-56`} placeholder="search" value={q} onChange={(e) => setQ(e.target.value)} />
      </div>
      <div className="overflow-x-auto">
        {tab === "events" ? (
          <table className="w-full text-left text-[12px]">
            <thead className="text-[10px] uppercase tracking-[0.08em] text-faint">
              <tr className="border-b border-line">
                <th className="py-1.5 pr-3 font-medium">seq</th>
                <th className="py-1.5 pr-3 font-medium">time</th>
                <th className="py-1.5 pr-3 font-medium">customer</th>
                <th className="py-1.5 pr-3 font-medium">type</th>
                <th className="py-1.5 pr-3 font-medium">channel</th>
                <th className="py-1.5 font-medium">summary</th>
              </tr>
            </thead>
            <tbody>
              {[...rows].reverse().map((r) => (
                <Fragment key={r.event_id}>
                  <tr onClick={() => setOpen(open === r.event_id ? null : r.event_id)} className="cursor-pointer border-b border-line/50 align-top hover:bg-inset">
                    <td className="num py-1.5 pr-3 text-faint">{r.seq}</td>
                    <td className="num whitespace-nowrap py-1.5 pr-3 text-muted">{utcTime(r.at)}</td>
                    <td className="num whitespace-nowrap py-1.5 pr-3 text-muted">{r.lead_id ?? "—"}</td>
                    <td className="num whitespace-nowrap py-1.5 pr-3">{r.type}</td>
                    <td className="py-1.5 pr-3">
                      <ChannelTag channel={r.channel} />
                    </td>
                    <td className="max-w-[560px] truncate py-1.5 text-muted" title={r.summary}>
                      {r.summary}
                    </td>
                  </tr>
                  {open === r.event_id && (
                    <tr className="border-b border-line/50">
                      <td colSpan={6} className="bg-inset p-3">
                        <pre className="num max-h-80 overflow-auto whitespace-pre-wrap break-all text-[11px] text-muted">{JSON.stringify(r.data, null, 2)}</pre>
                      </td>
                    </tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table>
        ) : (
          <table className="w-full text-left text-[12px]">
            <thead className="text-[10px] uppercase tracking-[0.08em] text-faint">
              <tr className="border-b border-line">
                <th className="py-1.5 pr-3 font-medium">#</th>
                <th className="py-1.5 pr-3 font-medium">action</th>
                <th className="py-1.5 pr-3 font-medium">request</th>
                <th className="py-1.5 pr-3 font-medium">customer</th>
                <th className="py-1.5 pr-3 font-medium">sent</th>
                <th className="py-1.5 font-medium">idempotency key</th>
              </tr>
            </thead>
            <tbody>
              {[...writes].reverse().map((w) => (
                <tr key={w.key} className="border-b border-line/50">
                  <td className="num py-1.5 pr-3 text-faint">{w.rowid}</td>
                  <td className="num py-1.5 pr-3">{w.action}</td>
                  <td className="num whitespace-nowrap py-1.5 pr-3 text-muted">
                    {w.method} {w.path}
                  </td>
                  <td className="num whitespace-nowrap py-1.5 pr-3 text-muted">{w.lead_id ?? "—"}</td>
                  <td className="py-1.5 pr-3">
                    {w.dispatched ? (w.answered ? <span className="text-ok">sent · answered</span> : <span className="text-warn">sent · no response yet</span>) : <span className="text-faint">not sent</span>}
                  </td>
                  <td className="num py-1.5 text-[11px] text-faint">{w.key}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        {(tab === "events" ? rows : writes).length === 0 && <Empty title="Nothing matches these filters" />}
      </div>
    </Panel>
  );
}
