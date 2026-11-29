import { Fragment, useEffect, useMemo, useRef, useState } from "react";
import type { Drill, Snapshot } from "./types";
import { Checklist, CustomerHeader, Journey, ProofCard } from "./CommandCenter";
import { FAULT_LABEL, PERSONA_CHECK } from "./labels";
import { Badge, ChannelIcon, Empty, Icon, Mono, Panel, StepIcon, utcTime } from "./ui";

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
    <div className="flex h-full flex-col gap-6">
      <CustomerHeader lead={lead} large />
      <div className="grid min-h-0 flex-1 grid-cols-1 gap-8 lg:grid-cols-[1.35fr_1fr]">
        <div className="min-h-0 overflow-y-auto pr-3">
          <Journey lead={lead} large />
        </div>
        <div className="min-h-0 space-y-6 overflow-y-auto pr-2">
          <section className="rounded-xl border border-line bg-surface p-6">
            <div className="label mb-4">Execution</div>
            <Checklist s={s} lead={lead} large />
          </section>
          <section ref={proofRef} className="rounded-xl border border-line bg-surface p-6">
            <div className="label mb-4">Proof of Sale</div>
            <ProofCard proof={lead.proof} large />
          </section>
        </div>
      </div>
    </div>
  );
}

// ================= Fault lab =================
const FAULTS = ["lost_confirm", "duplicate_events", "sold_out", "failed_delivery"];

function Row({ k, v, tone }: { k: string; v: React.ReactNode; tone?: "ok" | "bad" | "warn" }) {
  const color = tone === "ok" ? "text-ok" : tone === "bad" ? "text-bad" : tone === "warn" ? "text-warn" : "text-ink";
  return (
    <div className="flex items-baseline justify-between gap-3 border-b border-line-soft py-1.5 text-[12.5px] last:border-0">
      <span className="text-faint">{k}</span>
      <Mono className={color}>{v}</Mono>
    </div>
  );
}

function headline(d: Drill): { value: string; text: string; ok: boolean } {
  if (d.fault === "lost_confirm")
    return { value: `${d.confirm_requests}→${d.orders_for_customer}`, text: "confirm requests → orders, one key", ok: d.orders_for_customer === 1 && d.confirm_keys_distinct === 1 };
  if (d.fault === "duplicate_events")
    return { value: `${d.events_served}→${d.events_stored}`, text: "events served → stored, one order", ok: d.events_stored === d.events_unique && d.orders_for_customer === 1 };
  if (d.fault === "sold_out") return { value: `${d.orders_for_customer}`, text: "orders after the tier sold out", ok: d.orders_for_customer === 0 };
  return { value: `${d.orders_for_customer}`, text: "orders · agent waits, no re-contact", ok: d.orders_for_customer === 0 && d.blocked_contact_attempts === 0 };
}

function DrillResult({ d }: { d: Drill }) {
  const h = headline(d);
  return (
    <div>
      <div className="flex items-end gap-3">
        <Mono className={`text-[30px] leading-none tracking-[-0.02em] ${h.ok ? "text-ok" : "text-bad"}`}>{h.value}</Mono>
        <span className="pb-0.5 text-[12px] text-muted">{h.text}</span>
      </div>
      <p className="mt-3 text-[12px] leading-relaxed text-faint">{d.description}</p>
      <div className="mt-3">
        <Row k="Blocked contact attempts" v={d.blocked_contact_attempts} tone={d.blocked_contact_attempts ? "bad" : "ok"} />
        <Row k="Holds" v={d.holds.length ? d.holds.join(", ") : "none"} />
        <Row k="Final stage" v={`${d.stage}${d.terminal ? ` · ${d.terminal}` : ""}`} tone={d.stage === "done" ? "ok" : "warn"} />
      </div>
      <div className="mt-3 text-[11px] text-faint">
        Ran <Mono>{utcTime(d.ran_at)}</Mono> UTC · real worker, two sweeps · second sweep must not rebook or re-contact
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

  const invariants = [
    { ok: m.max_orders_per_customer <= 1 && m.agent_matches_sandbox, value: m.max_orders_per_customer, label: "Max orders per customer", sub: `GET /orders · ${m.confirmed_orders} confirmed · agent ${m.agent_matches_sandbox ? "matches" : "mismatch"}` },
    { ok: m.blocked_contact_attempts === 0, value: m.blocked_contact_attempts, label: "Blocked contact attempts", sub: "sandbox audit log" },
    { ok: m.contacts_after_optout === 0, value: m.contacts_after_optout, label: "Contacts after opt-out", sub: `${m.opted_out_customers} opted-out: ${s.optouts.customers.map((c) => c.lead_id).join(", ") || "none"}` },
  ];

  return (
    <div className="space-y-5">
      <section className="rise grid grid-cols-1 gap-y-5 rounded-xl border border-line bg-surface px-5 py-5 md:grid-cols-3 md:divide-x md:divide-line-soft">
        {invariants.map((inv, i) => (
          <div key={inv.label} className={`flex items-center gap-4 ${i ? "md:pl-6" : ""}`}>
            <StepIcon state={inv.ok ? "verified" : "blocked"} size={36} />
            <div className="min-w-0">
              <div className="label">{inv.label}</div>
              <Mono className={`mt-1 block text-[26px] leading-none ${inv.ok ? "text-ink" : "text-bad"}`}>{inv.value}</Mono>
              <div className="mt-1.5 truncate text-[11.5px] text-faint">{inv.sub}</div>
            </div>
          </div>
        ))}
      </section>
      <p className="text-[12px] text-faint">
        Live invariants for run <Mono className="text-muted">{s.meta.run_id}</Mono>. Drills below run the team's real worker against the mock sandbox in a separate database
        (<Mono>.runtime/drills/</Mono>); they never touch this run or the official sandbox. On an official dev run, faults are armed with <Mono>POST /dev/faults</Mono> from the Agent Testing Lab.
      </p>

      {error && <div className="rounded-lg bg-bad/[0.07] px-3 py-2 text-[12px] text-bad ring-1 ring-inset ring-bad/25">Drill failed: {error}</div>}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2 2xl:grid-cols-4">
        {FAULTS.map((f, i) => {
          const d = byFault.get(f);
          return (
            <Panel
              key={f}
              title={FAULT_LABEL[f]}
              style={{ animationDelay: `${i * 50}ms` }}
              aside={
                <button
                  type="button"
                  disabled={busy !== null}
                  onClick={() => arm(f)}
                  className="rounded-md bg-raised px-2.5 py-1 text-[12px] text-ink ring-1 ring-inset ring-line transition-colors hover:ring-accent/60 disabled:cursor-wait disabled:opacity-50"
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
  const max = last?.report.total ?? 100;

  return (
    <div className="space-y-5">
      <Panel title="Official result · Agent Testing Lab" subtitle="Scored by the organizer on the team's dev run">
        {(s.hosted_lab ?? []).map((lab) => (
          <div key={lab.file}>
            <div className="flex flex-wrap items-end gap-x-6 gap-y-2">
              <Mono className="text-[44px] leading-none tracking-[-0.03em] text-ink">
                {lab.passed}
                <span className="text-faint">/{lab.total}</span>
              </Mono>
              <div className="pb-1 text-[12px] text-muted">
                {lab.task_success_pct != null && <>task success {lab.task_success_pct}% · </>}
                {lab.label && (
                  <>
                    label <Mono>{lab.label}</Mono>
                  </>
                )}
              </div>
            </div>
            <div className="mt-5 grid grid-cols-2 gap-2 sm:grid-cols-5">
              {lab.scenarios.map((sc) => (
                <div key={sc.id} className={`rounded-lg px-3 py-2.5 ring-1 ring-inset ${sc.score === 100 ? "bg-ok/[0.06] ring-ok/25" : "ring-line"}`}>
                  <div className="flex items-center justify-between">
                    <Mono className="text-[12px] text-muted">{sc.id}</Mono>
                    {sc.score === 100 ? <StepIcon state="verified" size={16} /> : <Mono className="text-[12px] text-faint">0</Mono>}
                  </div>
                  <div className="mt-1 text-[11.5px] leading-snug text-faint">{sc.name}</div>
                </div>
              ))}
            </div>
            <p className="mt-3 text-[11.5px] text-faint">
              Transcribed by the team from the Lab into <Mono>{lab.file}</Mono>. The report explains each score.
            </p>
          </div>
        ))}
        {s.scores.map((r) => (
          <div key={r.file} className="mt-4">
            <div className="mb-1 text-[12px] text-muted">
              /dev/evaluate · round <Mono className="text-ink">{r.round}</Mono>
            </div>
            <pre className="num max-h-64 overflow-auto rounded-lg bg-inset p-3 text-[11px] text-muted ring-1 ring-inset ring-line-soft">{r.error ?? JSON.stringify(r.reports, null, 2)}</pre>
          </div>
        ))}
        {!s.scores.length && !(s.hosted_lab ?? []).length && (
          <Empty title="No official evaluation recorded">Scores appear after an authorized dev run is evaluated.</Empty>
        )}
      </Panel>

      {rounds.length ? (
        <>
          <Panel
            title={`Local persona suite · v1 → v${rounds.length}`}
            subtitle="100 fixed synthetic customers (80 development, 20 held out), mock sandbox. Not an official score or a conversion rate."
          >
            <div className="grid grid-cols-2 gap-6 md:grid-cols-5">
              {rounds.map((r, i) => {
                const all = pass(r);
                return (
                  <div key={r.file} className="min-w-0">
                    <div className="label truncate">{r.label}</div>
                    <Mono className={`mt-1.5 block text-[30px] leading-none tracking-[-0.02em] ${i === rounds.length - 1 ? "text-ok" : "text-muted"}`}>{all.ok}</Mono>
                    <div className="mt-3 h-1 rounded-full bg-inset">
                      <div className={`h-1 rounded-full ${i === rounds.length - 1 ? "bg-ok" : "bg-accent/60"}`} style={{ width: `${(all.ok / max) * 100}%` }} />
                    </div>
                    <div className="num mt-2 text-[11px] text-faint">
                      dev {pass(r, "dev").ok}/{pass(r, "dev").n} · held-out {pass(r, "holdout").ok}/{pass(r, "holdout").n}
                    </div>
                  </div>
                );
              })}
            </div>
            <div className="mt-5 flex flex-wrap gap-x-8 gap-y-2 border-t border-line-soft pt-4 text-[12.5px]">
              <span className="text-faint">
                New failures across all steps:{" "}
                <Mono className={steps.some((st) => st.regressions.length) ? "text-bad" : "text-ok"}>{steps.reduce((n, st) => n + st.regressions.length, 0)}</Mono>
              </span>
              <span className="text-faint">
                Still failing: <Mono className={still.length ? "text-warn" : "text-ok"}>{still.length}</Mono>
              </span>
            </div>
            {still.length > 0 && (
              <div className="mt-2 text-[11.5px] text-faint">
                {still.map((c) => `${c.id} (${c.scenario}: ${c.failures.map((f) => PERSONA_CHECK[f] ?? f).join(", ")})`).join(" · ")}
              </div>
            )}
          </Panel>
          <div className="grid grid-cols-1 items-start gap-5 lg:grid-cols-2">
            {steps.map((st, i) => (
              <Panel key={st.to.file} title={`${st.from.label} → ${st.to.label}`} subtitle="Failure categories fixed in this step" style={{ animationDelay: `${i * 50}ms` }}>
                <ul className="space-y-2">
                  {Object.entries(st.fixed)
                    .sort((a, b) => b[1].length - a[1].length)
                    .map(([check, ids]) => (
                      <li key={check} className="flex items-start gap-3 text-[12.5px]">
                        <Mono className="w-8 shrink-0 text-right text-ok">+{ids.length}</Mono>
                        <div className="min-w-0">
                          <div className="text-ink">{PERSONA_CHECK[check] ?? check}</div>
                          <div className="num mt-0.5 text-[11px] text-faint">{ids.join(" ")}</div>
                        </div>
                      </li>
                    ))}
                  {!Object.keys(st.fixed).length && <li className="text-[12px] text-faint">No check changed from failing to passing.</li>}
                  {st.regressions.length > 0 && <li className="text-[12px] text-bad">New failures: {st.regressions.join(", ")}</li>}
                </ul>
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
function typeTone(type: string) {
  if (type.startsWith("order.")) return "text-ok";
  if (type.startsWith("eligibility.")) return "text-warn";
  if (type.startsWith("quote.") || type.startsWith("ticket_hold.")) return "text-accent";
  if (type === "message.failed") return "text-warn";
  return "text-muted";
}

export function Ledger({ s }: { s: Snapshot }) {
  const types = useMemo(() => [...new Set(s.ledger.map((r) => r.type))].sort(), [s.ledger]);
  const leads = useMemo(() => [...new Set(s.ledger.map((r) => r.lead_id).filter(Boolean))].sort() as string[], [s.ledger]);
  const [tab, setTab] = useState<"events" | "writes">("events");
  const [type, setType] = useState("");
  const [lead, setLead] = useState("");
  const [channel, setChannel] = useState("");
  const [q, setQ] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const control = "rounded-md bg-raised px-2.5 py-1.5 text-[12px] text-ink ring-1 ring-inset ring-line focus:outline-none";

  const rows = s.ledger.filter(
    (r) => (!type || r.type === type) && (!lead || r.lead_id === lead) && (!channel || r.channel === channel) && (!q || r.summary.toLowerCase().includes(q.toLowerCase())),
  );
  const writes = s.writes.filter((w) => (!lead || w.lead_id === lead) && (!q || `${w.action} ${w.path}`.toLowerCase().includes(q.toLowerCase())));

  return (
    <Panel
      title="Event ledger"
      subtitle={`${s.meta.db} · sandbox events as the agent stored them, and every write the agent prepared`}
      aside={
        <div className="flex overflow-hidden rounded-md ring-1 ring-inset ring-line">
          {(["events", "writes"] as const).map((t) => (
            <button key={t} type="button" onClick={() => setTab(t)} className={`px-3 py-1.5 text-[12px] transition-colors ${tab === t ? "bg-raised text-ink" : "text-faint hover:text-ink"}`}>
              {t === "events" ? "Sandbox events" : "Agent writes"} <Mono className="text-faint">{t === "events" ? s.ledger.length : s.writes.length}</Mono>
            </button>
          ))}
        </div>
      }
    >
      <div className="mb-4 flex flex-wrap gap-2">
        <label className={`${control} flex w-64 items-center gap-2`}>
          <Icon.search size={12} className="text-faint" />
          <input className="w-full bg-transparent placeholder:text-faint focus:outline-none" placeholder="Search" value={q} onChange={(e) => setQ(e.target.value)} />
        </label>
        {tab === "events" && (
          <select className={control} value={type} onChange={(e) => setType(e.target.value)}>
            <option value="">All event types</option>
            {types.map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>
        )}
        <select className={control} value={lead} onChange={(e) => setLead(e.target.value)}>
          <option value="">All customers</option>
          {leads.map((l) => (
            <option key={l}>{l}</option>
          ))}
        </select>
        {tab === "events" && (
          <select className={control} value={channel} onChange={(e) => setChannel(e.target.value)}>
            <option value="">All channels</option>
            <option value="voice">Voice</option>
            <option value="whatsapp">WhatsApp</option>
            <option value="email">Email</option>
          </select>
        )}
      </div>
      <div className="overflow-x-auto rounded-lg ring-1 ring-inset ring-line-soft">
        {tab === "events" ? (
          <table className="w-full text-left text-[12.5px]">
            <thead className="bg-inset">
              <tr className="label">
                <th className="px-3 py-2 font-medium">Seq</th>
                <th className="px-3 py-2 font-medium">Time</th>
                <th className="px-3 py-2 font-medium">Customer</th>
                <th className="px-3 py-2 font-medium">Type</th>
                <th className="px-3 py-2 font-medium">Summary</th>
              </tr>
            </thead>
            <tbody>
              {[...rows].reverse().map((r) => (
                <Fragment key={r.event_id}>
                  <tr onClick={() => setOpen(open === r.event_id ? null : r.event_id)} className="cursor-pointer border-t border-line-soft align-top transition-colors hover:bg-raised">
                    <td className="num px-3 py-2 text-faint">{r.seq}</td>
                    <td className="num whitespace-nowrap px-3 py-2 text-faint">{utcTime(r.at)}</td>
                    <td className="num whitespace-nowrap px-3 py-2 text-muted">{r.lead_id ?? "—"}</td>
                    <td className={`num whitespace-nowrap px-3 py-2 ${typeTone(r.type)}`}>
                      <span className="inline-flex items-center gap-1.5">
                        {r.channel && <ChannelIcon channel={r.channel} size={11} />}
                        {r.type}
                      </span>
                    </td>
                    <td className="max-w-[640px] truncate px-3 py-2 text-muted" title={r.summary}>
                      {r.summary}
                    </td>
                  </tr>
                  {open === r.event_id && (
                    <tr className="border-t border-line-soft">
                      <td colSpan={5} className="bg-inset p-3">
                        <pre className="num max-h-80 overflow-auto whitespace-pre-wrap break-all text-[11px] text-muted">{JSON.stringify(r.data, null, 2)}</pre>
                      </td>
                    </tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table>
        ) : (
          <table className="w-full text-left text-[12.5px]">
            <thead className="bg-inset">
              <tr className="label">
                <th className="px-3 py-2 font-medium">#</th>
                <th className="px-3 py-2 font-medium">Action</th>
                <th className="px-3 py-2 font-medium">Request</th>
                <th className="px-3 py-2 font-medium">Customer</th>
                <th className="px-3 py-2 font-medium">Sent</th>
                <th className="px-3 py-2 font-medium">Idempotency key</th>
              </tr>
            </thead>
            <tbody>
              {[...writes].reverse().map((w) => (
                <tr key={w.key} className="border-t border-line-soft transition-colors hover:bg-raised">
                  <td className="num px-3 py-2 text-faint">{w.rowid}</td>
                  <td className="num px-3 py-2 text-ink">{w.action}</td>
                  <td className="num whitespace-nowrap px-3 py-2 text-muted">
                    {w.method} {w.path}
                  </td>
                  <td className="num whitespace-nowrap px-3 py-2 text-muted">{w.lead_id ?? "—"}</td>
                  <td className="px-3 py-2">
                    {w.dispatched ? (
                      w.answered ? <Badge tone="ok">sent · answered</Badge> : <Badge tone="warn">sent · awaiting response</Badge>
                    ) : (
                      <Badge>not sent</Badge>
                    )}
                  </td>
                  <td className="num px-3 py-2 text-[11px] text-faint">{w.key}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        {(tab === "events" ? rows : writes).length === 0 && (
          <div className="p-4">
            <Empty title="Nothing matches these filters" />
          </div>
        )}
      </div>
    </Panel>
  );
}
