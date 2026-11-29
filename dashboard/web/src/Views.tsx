import { Fragment, useMemo, useState } from "react";
import type { Drill, LeadView, OrderEvidence, Snapshot } from "./types";
import { CaseConversation, ProofCard, RunOverview, usd } from "./CommandCenter";
import { OfficialResults } from "./OfficialResults";
import { EVENT_LABEL, FAULT_LABEL, PERSONA_CHECK, TIER_LABEL } from "./labels";
import { ChannelIcon, Empty, Icon, Mono, PageHeading, Panel, Segmented, StepIcon, utcTime } from "./ui";

// ================= Presentation mode =================
// Five-minute jury view: the conversation on the left, one receipt on the right that walks
// price → the customer's own yes → the server's order, each linked back to its sandbox event.
export function Presentation({ s }: { s: Snapshot }) {
  const lead = s.lead;
  if (!lead) return <RunOverview s={s} />;
  const confirmation = s.ledger.find(event => event.lead_id === lead.lead_id
    && event.seq != null && event.type === "order.confirmed_mock" && event.order_evidence?.order_id === lead.execution.order?.order_id);
  const evidence = confirmation?.order_evidence;
  const ticket = lead.execution.order?.tier_id ?? lead.execution.quote?.tier_id ?? lead.facts.interested_tier;
  return (
    <div className="presentation">
      <header className="stage-case-heading">
        <div>
          <p>{ticket ? TIER_LABEL[ticket] ?? ticket : lead.stage_label}</p>
          <h1>{lead.name ?? lead.lead_id}</h1>
        </div>
      </header>
      <div className="stage-body">
        <CaseConversation key={lead.lead_id} lead={lead} ledger={s.ledger} large />
        <section className="stage-receipt" aria-label={evidence ? "Order receipt" : "Sale outcome"}>
          {evidence && confirmation ? <StageReceipt lead={lead} evidence={evidence} orderSeq={confirmation.seq!} /> : <ProofCard key={lead.proof?.order_id ?? lead.lead_id} lead={lead} />}
        </section>
      </div>
    </div>
  );
}

function StageReceipt({ lead, evidence, orderSeq }: { lead: LeadView; evidence: OrderEvidence; orderSeq: number }) {
  const proof = lead.proof;
  const quote = evidence.links.find(l => l.field === "quote_id");
  const approvalLink = evidence.links.find(l => l.field === "approval_id");
  const approval = proof?.approval_message_id ? lead.journey.find(j => j.kind === "customer" && j.ref === proof.approval_message_id) : undefined;
  const checks = proof ? Object.values(proof.checks) : [];
  const passed = checks.filter(v => v === true).length;
  const failed = checks.filter(v => v === false).length;
  const replay = (seq: number) => `?lead=${encodeURIComponent(lead.lead_id)}#/replay?seq=${seq}`;
  const notCharged = proof?.checks.payment_not_charged === true;
  return (
    <div className="stage-order">
      <h2>Sandbox order confirmed</h2>
      <p className="stage-order-amount">{usd(evidence.ordered_usd)}</p>
      {(proof || notCharged) && <p className="stage-order-ticket">{[proof ? `${TIER_LABEL[proof.tier_id] ?? proof.tier_id} × ${proof.quantity}` : null, notCharged ? "No payment collected" : null].filter(Boolean).join(" · ")}</p>}

      <dl className="stage-price">
        {proof?.base_price_usd != null && <div><dt>List price</dt><dd>{usd(proof.base_price_usd)}</dd></div>}
        {proof?.discount_usd != null && Number(proof.discount_usd) > 0 && <div><dt>{proof.campaign_code ?? "Discount"}</dt><dd>−{usd(proof.discount_usd)}</dd></div>}
        <div className="stage-price-total"><dt>Server quote</dt>
          <dd>{usd(evidence.quoted_usd)}{quote?.sequence != null && <a href={replay(quote.sequence)} aria-label={`Server quote, event ${quote.sequence}`}><Mono>#{quote.sequence}</Mono></a>}</dd></div>
      </dl>
      {evidence.price_matches === false && <p className="stage-checks text-warn">The order amount differs from the server quote</p>}
      {quote && quote.status !== "matched" && <p className="stage-checks text-warn">{quote.status === "conflict" ? "The order names a different quote than the one sent" : "The quote behind this order is not in the event log"}</p>}

      {approval?.text && <figure className="stage-approval">
        <figcaption>
          <span>Customer’s answer</span>
          <span className="stage-approval-meta">{approval.channel && <ChannelIcon channel={approval.channel} size={14} />}
            {approval.seq != null && <a href={replay(approval.seq)} aria-label={`Customer answer, event ${approval.seq}`}><Mono>#{approval.seq}</Mono></a>}</span>
        </figcaption>
        <blockquote>“{approval.text}”</blockquote>
        {approvalLink?.status === "matched" && approvalLink.sequence != null && <p>Approval recorded by the sandbox · <a href={replay(approvalLink.sequence)}><Mono>#{approvalLink.sequence}</Mono></a></p>}
      </figure>}

      <div className="stage-order-ref">
        <div>
          <small>Order</small>
          <Mono>{evidence.order_id}</Mono>
          <span>{evidence.local_order_match ? "Order ID matches the agent journal" : "Order ID missing from the agent journal"}</span>
        </div>
        <a className="action" href={replay(orderSeq)}>Order evidence <Icon.arrow size={14} /></a>
      </div>
      {proof && checks.length > 0 && <p className={`stage-checks ${failed ? "text-warn" : "text-ok"}`}>
        {failed ? `Agent checks ${passed} of ${checks.length} passed · review in the customer file` : `All ${checks.length} agent checks passed`}
      </p>}
    </div>
  );
}

// ================= Fault lab =================
const FAULTS = ["lost_confirm", "duplicate_events", "sold_out", "failed_delivery"];

function Row({ k, v, tone }: { k: string; v: React.ReactNode; tone?: "ok" | "bad" | "warn" }) {
  const color = tone === "ok" ? "text-ok" : tone === "bad" ? "text-bad" : tone === "warn" ? "text-warn" : "text-ink";
  return (
    <div className="flex items-baseline justify-between gap-3 border-b border-line py-2 text-[13px] last:border-0">
      <span className="text-muted">{k}</span>
      <span className={`text-right ${color}`}>{v}</span>
    </div>
  );
}

function headline(d: Drill): { value: string; text: string; invariant: string; ok: boolean } {
  if (d.fault === "lost_confirm")
    return { value: `${d.confirm_requests} → ${d.orders_for_customer}`, text: "Confirmation requests → orders", invariant: "Retries keep a single order", ok: d.confirm_requests > 1 && d.orders_for_customer === 1 && d.confirm_keys_distinct === 1 };
  if (d.fault === "duplicate_events")
    return { value: `${d.events_served} → ${d.events_stored}`, text: "Events served → stored", invariant: "Duplicate events are stored once", ok: d.events_served > d.events_unique && d.events_stored === d.events_unique && d.orders_for_customer === 1 };
  if (d.fault === "sold_out")
    return { value: `${d.orders_for_customer}`, text: "Orders after inventory ran out", invariant: "Stock is never oversold", ok: d.orders_for_customer === 0 };
  return { value: `${d.orders_for_customer}`, text: "Orders after a delivery failed", invariant: "Delivery failure cannot create a sale", ok: d.orders_for_customer === 0 && d.blocked_contact_attempts === 0 };
}

function DrillResult({ d }: { d: Drill }) {
  const h = headline(d);
  return (
    <div>
      <div className="flex flex-wrap items-end justify-between gap-3 rounded-lg border border-line bg-inset p-3">
        <div>
          <p className={`display-value text-[36px] ${h.ok ? "text-ok" : "text-ink"}`}>{h.value}</p>
          <p className="mt-2 text-[13px] text-muted">{h.text}</p>
        </div>
        <span className={`flex items-center gap-1.5 text-xs font-medium ${h.ok ? "text-ok" : "text-warn"}`}>
          {h.ok ? <Icon.check size={14} /> : <Icon.clock size={14} />}
          {h.ok ? "Invariant held" : "Needs review"}
        </span>
      </div>
      <h3 className="mt-3 font-semibold text-ink">{h.invariant}</h3>
      <p className="mt-1 text-[13px] leading-snug text-muted">{d.description}</p>
      <div className="mt-2">
        <Row k="Blocked contact attempts" v={d.blocked_contact_attempts} tone={d.blocked_contact_attempts ? "bad" : "ok"} />
        <Row k="Holds" v={d.holds.length ? d.holds.join(", ") : "none"} />
        <Row k="Final stage" v={`${d.stage}${d.terminal ? ` · ${d.terminal}` : ""}`} tone={d.stage === "done" ? "ok" : undefined} />
      </div>
      <p className="mt-3 text-xs text-faint">Last run {utcTime(d.ran_at)} UTC</p>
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
    <div className="space-y-4">
      <PageHeading title="Fault lab">Drills run the real worker against an isolated mock sandbox.</PageHeading>
      <section aria-label="Current run invariants" className="rise grid grid-cols-1 gap-y-4 rounded-xl border border-line bg-inset px-5 py-4 md:grid-cols-3 md:divide-x md:divide-line">
        {invariants.map((inv, i) => (
          <div key={inv.label} className={`flex items-center gap-4 ${i ? "md:pl-6" : ""}`}>
            <StepIcon state={inv.ok ? "verified" : inv.label === "Max orders per customer" ? "pending" : "blocked"} size={36} />
            <div className="min-w-0">
              <div className="label">{inv.label}</div>
              <span className="display-value mt-1 block text-[25px] text-ink">{inv.value}</span>
              <div className="mt-1.5 truncate text-[11.5px] text-faint">{inv.sub}</div>
            </div>
          </div>
        ))}
      </section>
      {error && <div role="alert" className="rounded-lg border border-warn/40 bg-inset px-3 py-2 text-sm text-warn">Drill failed: {error}</div>}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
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
                  className="rounded-md border border-line bg-raised px-3 py-1.5 text-[13px] font-medium text-ink transition-colors hover:border-accent/60 disabled:cursor-wait disabled:opacity-50"
                >
                  {busy === f ? "Running…" : d ? "Run again" : "Arm & run"}
                </button>
              }
            >
              {d ? <DrillResult d={d} /> : <Empty title="No drill result yet">Run this drill to verify its outcome.</Empty>}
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
  const [source, setSource] = useState<"official" | "training">("official");
  const rounds = s.persona_rounds ?? [];
  const steps = useMemo(() => rounds.slice(1).map((r, i) => ({ from: rounds[i], to: r, ...stepDiff(rounds[i], r) })), [rounds]);
  const first = rounds[0];
  const last = rounds.at(-1);
  const still = last ? last.report.cases.filter((c) => c.failures.length) : [];
  const regressions = steps.reduce((n, st) => n + st.regressions.length, 0);

  return (
    <div className="space-y-4">
      <div className="evaluation-mast">
        <h1 className="page-title">Scoreboard</h1>
        <div role="group" aria-label="Evaluation source">
          <button type="button" aria-pressed={source === "official"} onClick={() => setSource("official")}>Official sandbox</button>
          <button type="button" aria-pressed={source === "training"} onClick={() => setSource("training")}>Local training</button>
        </div>
      </div>
      {source === "official" ? <OfficialResults s={s} /> : first && last ? (
        <>
          <section className="training-report">
            <header><div><h2>Persona training</h2><p>Latest round · {last.label}</p></div>
              <div className="training-total"><strong>{pass(last).ok}</strong><span>/ {pass(last).n} cases passed</span></div>
            </header>
            <table><caption className="sr-only">Development and held-out cases passed in each local training round</caption>
              <thead><tr><th scope="col">Round</th><th scope="col">Development</th><th scope="col">Held out</th></tr></thead>
              <tbody>{rounds.map(r => <tr key={r.file}><th scope="row">{r.label}</th>{["dev", "holdout"].map(split => {
                const result = pass(r, split);
                return <td key={split}><div className="training-cell">
                  <span>{result.ok}<small> / {result.n}</small></span>
                  <i aria-hidden="true"><i style={{ width: `${100 * result.ok / Math.max(1,result.n)}%` }} /></i>
                </div></td>;
              })}</tr>)}</tbody>
            </table>
            <footer><span>New failures across rounds <b>{regressions}</b></span><span>Still failing <b>{still.length}</b></span></footer>
            {still.length > 0 && <details><summary>Remaining failures</summary><ul>
              {still.map(c => <li key={c.id}><Mono>{c.id}</Mono> · {c.scenario} · {c.failures.map(f => PERSONA_CHECK[f] ?? f).join(", ")}</li>)}
            </ul></details>}
          </section>
          {steps.length > 0 && <details className="score-disclosure"><summary>Changes between rounds</summary>
          <div className="grid grid-cols-1 items-start gap-5 lg:grid-cols-2">
            {steps.map((st, i) => (
              <Panel key={st.to.file} title={`${st.from.label} → ${st.to.label}`} subtitle="Failure categories fixed in this step" style={{ animationDelay: `${i * 50}ms` }}>
                <ul className="space-y-2">
                  {Object.entries(st.fixed)
                    .sort((a, b) => b[1].length - a[1].length)
                    .map(([check, ids]) => (
                      <li key={check} className="flex items-start gap-3 text-[12.5px]">
                        <span className="w-8 shrink-0 text-right font-medium tabular-nums text-ok">+{ids.length}</span>
                        <div className="min-w-0">
                          <div className="text-ink">{PERSONA_CHECK[check] ?? check}</div>
                          <div className="num mt-0.5 text-[11px] text-faint">{ids.join(" ")}</div>
                        </div>
                      </li>
                    ))}
                  {!Object.keys(st.fixed).length && <li className="text-[12px] text-faint">No check changed from failing to passing.</li>}
                  {st.regressions.length > 0 && <li className="text-[13px] text-muted">New failures · <Mono>{st.regressions.join(", ")}</Mono></li>}
                </ul>
              </Panel>
            ))}
          </div></details>}
        </>
      ) : (
        <Empty title="Persona reports not found">Expected eval/rounds/persona-review/*.json</Empty>
      )}
    </div>
  );
}

// ================= Ledger =================
function typeTone(type: string) {
  if (type === "order.confirmed_mock" || type === "order.confirmed" || type === "eligibility.approved") return "text-ok";
  if (type === "order.pending_approval" || type === "eligibility.requested" || type === "message.failed") return "text-warn";
  return "text-muted";
}

const LEDGER_TABS = [
  { id: "events", label: "Sandbox events" },
  { id: "writes", label: "Agent writes" },
] as const;

export function Ledger({ s }: { s: Snapshot }) {
  const types = useMemo(() => [...new Set(s.ledger.map((r) => r.type))].sort(), [s.ledger]);
  const leads = useMemo(() => [
    ...new Set([...s.ledger, ...s.writes].flatMap((r) => r.lead_id ? [r.lead_id] : [])),
  ].sort(), [s.ledger, s.writes]);
  const [tab, setTab] = useState<"events" | "writes">("events");
  const [type, setType] = useState("");
  const [lead, setLead] = useState("");
  const [channel, setChannel] = useState("");
  const deepLinkSeq = new URLSearchParams(window.location.hash.split("?")[1]).get("seq");
  const [q, setQ] = useState(() => deepLinkSeq && /^\d+$/.test(deepLinkSeq) ? `#${deepLinkSeq}` : "");
  const [open, setOpen] = useState<string | null>(() => s.ledger.find((event) => event.seq != null && String(event.seq) === deepLinkSeq)?.event_id ?? null);
  const control = "rounded-lg border border-line bg-inset px-3 py-2 text-sm text-ink hover:border-accent/50";
  const query = q.trim().toLowerCase();
  const sequence = /^#\d+$/.test(query) ? Number(query.slice(1)) : null;

  const customers = new Map(s.crm?.rows.map(r => [r.lead_id, r.name]));
  const firstTime = s.ledger[0]?.at;
  const sharedTime = s.meta.environment === "mock" && firstTime && s.ledger.every(r => r.at === firstTime) ? firstTime : null;
  const eventLabel = (key: string) => EVENT_LABEL[key] ?? key.replace(/[._]/g, " ");
  const rows = s.ledger.filter((r) =>
    (!type || r.type === type) && (!lead || r.lead_id === lead) && (!channel || r.channel === channel) &&
    (!query || (sequence == null ? r.summary.toLowerCase().includes(query) : r.seq === sequence)),
  );
  const writes = s.writes.filter((w) =>
    (!lead || w.lead_id === lead) && (!query || `${w.action} ${w.path}`.toLowerCase().includes(query)),
  );
  const isEvents = tab === "events";
  const count = isEvents ? rows.length : writes.length;
  const total = isEvents ? s.ledger.length : s.writes.length;
  const toggle = (id: string) => setOpen((current) => current === id ? null : id);

  return (
    <div className="space-y-4">
      <PageHeading title="Event ledger" aside={
        <Segmented label="Ledger view" value={tab} onChange={setTab} options={[...LEDGER_TABS]} />
      }>
        {isEvents ? sharedTime ? `Simulation clock held at ${utcTime(sharedTime)} UTC · newest sequence first` : "Recorded event times in UTC · newest sequence first" : "Requests dispatched by the agent"}
      </PageHeading>
      <section aria-label={isEvents ? "Sandbox events" : "Agent writes"} className="rise rounded-xl border border-line bg-surface">
        <div className="flex flex-wrap items-center gap-2 p-4">
          <div className={`${control} flex w-64 items-center gap-2 focus-within:border-accent`}>
            <Icon.search size={16} className="shrink-0 text-muted" />
            <input aria-label={isEvents ? "Search event summaries" : "Search agent writes"} className="min-w-0 flex-1 bg-transparent placeholder:text-faint focus-visible:outline-none" placeholder={isEvents ? "Search summaries or #sequence" : "Search actions and requests"} value={q} onChange={(e) => setQ(e.target.value)} />
          </div>
          {isEvents && (
            <select aria-label="Event type" className={control} value={type} onChange={(e) => setType(e.target.value)}>
              <option value="">All event types</option>
              {types.map((k) => <option key={k} value={k}>{eventLabel(k)}</option>)}
            </select>
          )}
          <select aria-label="Customer" className={control} value={lead} onChange={(e) => setLead(e.target.value)}>
            <option value="">All customers</option>
            {leads.map((l) => <option key={l} value={l}>{customers.get(l) ?? l}</option>)}
          </select>
          {isEvents && (
            <select aria-label="Channel" className={control} value={channel} onChange={(e) => setChannel(e.target.value)}>
              <option value="">All channels</option>
              <option value="voice">Voice</option>
              <option value="whatsapp">WhatsApp</option>
              <option value="email">Email</option>
            </select>
          )}
          <p className="ml-auto px-1 text-[13px] tabular-nums text-muted" aria-live="polite">
            {count < total ? `${count} of ${total}` : count} {isEvents ? "events" : "writes"}
          </p>
        </div>
        {count === 0 ? (
          <div className="border-t border-line p-4">
            <Empty title={total === 0 ? (isEvents ? "No events recorded" : "No writes recorded") : "Nothing matches these filters"} />
          </div>
        ) : (
          <div className="overflow-x-auto rounded-b-xl border-t border-line">
            {isEvents ? (
              <table className="w-full min-w-[820px] text-left text-[14px]">
                <thead className="bg-inset text-[13px] text-muted">
                  <tr>
                    <th scope="col" className="w-20 px-4 py-3 font-medium">Seq</th>
                    {!sharedTime && <th scope="col" className="w-24 whitespace-nowrap px-4 py-3 font-medium">Time UTC</th>}
                    <th scope="col" className="w-32 px-4 py-3 font-medium">Customer</th>
                    <th scope="col" className="w-64 px-4 py-3 font-medium">Event</th>
                    <th scope="col" className="px-4 py-3 font-medium">Summary</th>
                  </tr>
                </thead>
                <tbody>
                  {[...rows].sort((a,b) => (b.seq ?? 0) - (a.seq ?? 0)).map((r) => (
                    <Fragment key={r.event_id}>
                      <tr onClick={() => toggle(r.event_id)} className={`cursor-pointer border-t border-line align-top transition-colors hover:bg-raised ${open === r.event_id ? "bg-raised" : ""}`}>
                        <td className="px-4 py-2.5">
                          <button type="button" className="rounded-sm font-mono text-accent hover:underline" aria-label={r.seq == null ? `Event ${r.event_id}` : `Event #${r.seq}`} aria-expanded={open === r.event_id} onClick={(e) => { e.stopPropagation(); toggle(r.event_id); }}>
                            {r.seq ?? "—"}
                          </button>
                        </td>
                        {!sharedTime && <td title={r.at ?? undefined} className="whitespace-nowrap px-4 py-2.5 tabular-nums text-muted">{utcTime(r.at)}</td>}
                        <td title={r.lead_id ?? undefined} className="px-4 py-2.5 text-[13px] font-medium">{r.lead_id ? customers.get(r.lead_id) ?? r.lead_id : "—"}</td>
                        <td className={`whitespace-nowrap px-4 py-2.5 text-[13px] ${typeTone(r.type)}`}>
                          <span className="inline-flex items-center gap-2">
                            {r.channel && <ChannelIcon channel={r.channel} size={14} />}
                            <span title={r.type}>{eventLabel(r.type)}</span>
                          </span>
                        </td>
                        <td className="max-w-[740px] break-words px-4 py-2.5 leading-snug text-ink">{r.summary === r.type ? "—" : r.summary}</td>
                      </tr>
                      {open === r.event_id && (
                        <tr className="border-t border-line">
                          <td colSpan={sharedTime ? 4 : 5} className="bg-inset p-4">
                            <pre className="max-h-80 overflow-auto whitespace-pre-wrap break-all font-sans text-xs leading-relaxed text-muted">{JSON.stringify(r.data, null, 2)}</pre>
                          </td>
                        </tr>
                      )}
                    </Fragment>
                  ))}
                </tbody>
              </table>
            ) : (
              <table className="w-full min-w-[940px] text-left text-[14px]">
                <thead className="bg-inset text-[13px] text-muted">
                  <tr>
                    <th scope="col" className="px-4 py-3 font-medium">Seq</th>
                    <th scope="col" className="px-4 py-3 font-medium">Action</th>
                    <th scope="col" className="px-4 py-3 font-medium">Request</th>
                    <th scope="col" className="px-4 py-3 font-medium">Customer</th>
                    <th scope="col" className="px-4 py-3 font-medium">Delivery</th>
                    <th scope="col" className="px-4 py-3 font-medium">Idempotency key</th>
                  </tr>
                </thead>
                <tbody>
                  {[...writes].reverse().map((w) => (
                    <tr key={w.key} className="border-t border-line align-top transition-colors hover:bg-raised">
                      <td className="num px-4 py-2.5 text-muted">{w.rowid}</td>
                      <td className="px-4 py-2.5 font-medium text-ink">{w.action}</td>
                      <td className="whitespace-nowrap px-4 py-2.5 text-muted">{w.method} {w.path}</td>
                      <td className="num whitespace-nowrap px-4 py-2.5 text-[13px] text-muted">{w.lead_id ?? "—"}</td>
                      <td className={`whitespace-nowrap px-4 py-2.5 text-[13px] ${w.answered && w.dispatched ? "text-ok" : w.dispatched ? "text-warn" : "text-muted"}`}>
                        {w.dispatched ? (w.answered ? "Answered" : "Awaiting response") : "Not sent"}
                      </td>
                      <td className="num break-all px-4 py-2.5 text-xs text-muted">{w.key}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        )}
      </section>
    </div>
  );
}
