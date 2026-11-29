import { useContext, useEffect, useMemo, useRef, useState } from "react";
import type { Blocker, Candidate, Channel, Execution, Facts, LeadView, Snapshot } from "./types";
import { ACT_LABEL, CHECK_LABEL, TIER_LABEL } from "./labels";
import { Badge, ChannelIcon, ChannelTag, Dot, Empty, FocusContext, Icon, Mono, SeqLink, Stat, StepIcon, short, utcTime, type StepState } from "./ui";
import { useNow } from "./data";
import galata from "./assets/galata.jpg";

export function usd(v: string | number | null | undefined) {
  if (v === null || v === undefined || v === "") return "—";
  const n = Number(v);
  return Number.isFinite(n) ? `$${n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}` : String(v);
}

// ================= Run summary =================
export function Metrics({ s }: { s: Snapshot }) {
  const m = s.metrics;
  return (
    <section aria-label="Run summary" className="case-metrics grid grid-cols-2 gap-y-5 md:grid-cols-5 md:divide-x md:divide-line">
      <div className="md:pr-5">
        <Stat
          label="Confirmed orders"
          value={m.confirmed_orders}
          sub={
            <>{m.agent_verified_orders} linked to this agent</>
          }
        />
      </div>
      <div className="md:px-5">
        <Stat label="Mock revenue" value={usd(m.revenue_usd)} sub="Confirmed mock orders" />
      </div>
      <div className="md:px-5">
        <Stat label="Pending approvals" value={m.pending_approvals} sub="orders awaiting the organizer" tone={m.pending_approvals ? "warn" : undefined} />
      </div>
      <div className="md:px-5">
        <Stat
          label="Blocked contacts"
          value={<span className={m.blocked_contact_attempts ? "text-bad" : ""}>{m.blocked_contact_attempts}</span>}
          sub={
            <>
              audit log · after opt-out <span className={m.contacts_after_optout ? "text-bad" : "text-muted"}>{m.contacts_after_optout}</span>
            </>
          }
        />
      </div>
      <div className="md:pl-5">
        <Stat label="Customers worked" value={m.customers_worked} sub="Recorded by this agent" />
      </div>
    </section>
  );
}

// ================= Customer header =================


// ================= Deal rail: the sale at a glance =================
type RailState = "done" | "current" | "pending" | "stopped" | "skipped" | "todo";
interface RailStep {
  id: string;
  label: string;
  icon: (size: number) => React.ReactNode;
  detail?: string | null;
  seq?: number | null;
  state: RailState;
}

function railSteps(lead: LeadView): RailStep[] {
  const j = lead.journey;
  const ex = lead.execution;
  const on = (ch: string) => j.filter((i) => i.channel === ch && i.kind !== "system");
  const voiceEnded = j.some((i) => i.kind === "system" && i.channel === "voice" && i.text === "Voice call ended");
  const voice = on("voice");
  const wa = on("whatsapp");
  const waReply = wa.find((i) => i.kind === "customer");
  const email = on("email");
  const emailReply = email.find(item => item.kind === "customer");
  const steps: RailStep[] = [
    {
      id: "voice", label: "Voice call", icon: (n) => <ChannelIcon channel="voice" size={n} />, seq: voice[0]?.seq,
      detail: voice.length ? `${voice.filter((i) => i.kind === "customer").length} customer turns` : null,
      state: voiceEnded ? "done" : voice.length ? "current" : "todo",
    },
    {
      id: "whatsapp", label: "WhatsApp", icon: (n) => <ChannelIcon channel="whatsapp" size={n} />, seq: (waReply ?? wa[0])?.seq,
      detail: waReply ? "customer replied" : wa.length ? "follow-up sent" : null,
      state: waReply ? "done" : wa.length ? "current" : email.length ? "skipped" : "todo",
    },
  ];
  if (email.length) {
    const last = email.at(-1)!;
    steps.push({
      id: "email", label: "Email", icon: n => <ChannelIcon channel="email" size={n} />,
      seq: (emailReply ?? last).seq,
      detail: last.status === "failed" ? "delivery failed" : emailReply ? "customer replied" : last.status ?? "recorded",
      state: last.status === "failed" ? "stopped" : emailReply || last.status === "delivered" ? "done" : "current",
    });
  }
  if (ex.eligibility) {
    const st = ex.eligibility.state;
    steps.push({
      id: "eligibility", label: "Eligibility", icon: (n) => <Icon.shield size={n} />, seq: ex.eligibility.seq,
      detail: st ?? (ex.eligibility.request_id ? "requested" : null),
      state: st === "approved" ? "done" : st === "rejected" ? "stopped" : ex.eligibility.request_id ? "pending" : "todo",
    });
  }
  steps.push(
    {
      id: "quote", label: "Server quote", icon: (n) => <Icon.tag size={n} />, seq: ex.quote?.seq,
      detail: ex.quote ? usd(ex.quote.final_price_usd) : null, state: ex.quote ? "done" : "todo",
    },
    {
      id: "approval", label: "Explicit yes", icon: (n) => <Icon.hand size={n} />, seq: ex.approval?.seq,
      detail: ex.approval ? "unconditional" : null,
      state: ex.approval ? (ex.approval.explicit_yes && ex.approval.current_answer ? "done" : "pending") : "todo",
    },
    {
      id: "hold", label: "Seat hold", icon: (n) => <Icon.clock size={n} />, seq: ex.hold?.seq,
      detail: ex.hold ? (ex.hold.state === "consumed" ? "used by order" : ex.hold.state ?? null) : null,
      state: ex.hold ? (ex.hold.state === "released" ? "skipped" : "done") : "todo",
    },
    {
      id: "order", label: "Order", icon: (n) => <Icon.receipt size={n} />, seq: ex.order?.seq,
      detail: ex.order ? (ex.order.state === "confirmed_mock" ? "confirmed" : "awaiting approval") : ex.reconciling ? "looking up" : null,
      state: ex.order ? (ex.order.state === "confirmed_mock" ? "done" : "pending") : ex.reconciling ? "current" : "todo",
    },
    {
      id: "crm", label: "CRM", icon: (n) => <Icon.database size={n} />,
      detail: ex.crm.deal_stage ? ex.crm.deal_stage.replace(/_/g, " ") : null,
      state: ex.order ? (ex.crm.record_synced && (ex.crm.deal_stage === "booked" || ex.order.state === "pending_approval") ? "done" : "current") : "todo",
    },
  );
  // The first unfinished step is where the deal is now; on a stopped journey it is where it stopped.
  const idx = steps.findIndex((st) => st.state === "todo");
  const active = steps.some((st) => st.state === "current" || st.state === "pending" || st.state === "stopped");
  if (idx >= 0 && !active) {
    if (lead.terminal) steps[idx] = { ...steps[idx], state: "stopped", detail: lead.terminal };
    else if (lead.stage !== "done" && lead.stage !== "start") steps[idx] = { ...steps[idx], state: "current", detail: "in progress" };
  }
  return steps;
}

function CaseProgress({ lead }: { lead: LeadView }) {
  const steps = railSteps(lead);
  const { focus } = useContext(FocusContext);
  const transcriptSeqs = new Set(lead.journey.map((item) => item.seq));
  return (
    <ol className="case-progress" aria-label="Sale progress">
      {steps.map(({ id, seq, state, label, detail, icon }) => {
        const marker = state === "done" ? <Icon.check size={14} /> : icon(14);
        return (
          <li key={id} className="case-step" data-status={state}>
            {seq == null || state === "todo" ? (
              <span className="case-step-label">{marker}<span>{label}</span></span>
            ) : transcriptSeqs.has(seq) ? (
              <button type="button" onClick={() => focus(seq)} title={`Show event #${seq} in the conversation`}>
                {marker}<span>{label}</span>
              </button>
            ) : (
              <a href={`#/ledger?seq=${seq}`} title={`Show event #${seq} in the ledger`}>{marker}<span>{label}</span></a>
            )}
            {detail && <span className="case-step-detail" title={detail}>{detail}</span>}
          </li>
        );
      })}
    </ol>
  );
}

// ================= Deal hero =================
function stageTone(lead: LeadView): "ok" | "warn" | "accent" | "neutral" {
  if (lead.proof?.verified) return "ok";
  if (lead.proof?.pending || lead.execution.eligibility?.state === "requested") return "warn";
  if (lead.terminal || lead.handoff) return "neutral";
  if (lead.stage === "start") return "neutral";
  return "accent";
}

function CustomerQuote({ lead }: { lead: LeadView }) {
  const optOut = lead.terminal ? lead.facts.consents.optouts.at(-1) : undefined;
  const approval = lead.execution.approval;
  const message = lead.journey.find((item) => item.kind === "customer" && (optOut
    ? item.seq === optOut.seq && item.text === optOut.text
    : approval?.explicit_yes && approval.current_answer && !!approval.message_id && item.ref === approval.message_id));
  if (!message?.text) return null;
  return (
    <figure className="customer-quotation">
      <blockquote>“{message.text}”</blockquote>
      <figcaption>
        {message.channel && <ChannelIcon channel={message.channel} size={14} />}
        {optOut ? "Customer opt-out" : "Customer approval"}
        {message.seq != null && <SeqLink seq={message.seq} kind="customer" />}
      </figcaption>
    </figure>
  );
}

export function DealHero({ lead, city, large = false }: { lead: LeadView; city?: string | null; large?: boolean }) {
  const ex = lead.execution;
  const tier = ex.order?.tier_id ?? ex.quote?.tier_id ?? lead.facts.interested_tier;
  const value = ex.order
    ? { label: ex.order.state === "confirmed_mock" ? "Order confirmed" : ex.order.state === "pending_approval" ? "Awaiting organizer approval" : ex.order.state, amount: usd(ex.order.amount_usd) }
    : ex.quote
      ? { label: lead.terminal ? "Last server quote" : "Server quote", amount: usd(ex.quote.final_price_usd) }
      : lead.facts.budget
        ? { label: "Budget", amount: usd(lead.facts.budget.usd) }
        : null;
  const tone = stageTone(lead);
  const event = ex.order ?? ex.quote;
  const ref = event?.seq;
  return (
    <>
    <section className="case-cover" aria-label="Customer overview">
      <div className="case-cover-copy">
        <div className="case-byline">
          <span className="case-status"><Dot tone={tone} />{lead.stage_label}</span>
          {city && <span className="case-city">{city}</span>}
          <Mono>{lead.lead_id}</Mono>
        </div>
        <h1 className="case-name">{lead.name ?? lead.lead_id}</h1>
        <CustomerQuote lead={lead} />
        <a className="case-play-link" href={`?lead=${encodeURIComponent(lead.lead_id)}#/replay`}><span className="play-glyph" aria-hidden="true" />Replay this case</a>
        {lead.terminal && <p className="case-stop">{lead.terminal}</p>}
      </div>
      <div className="event-folio">
        <div className="event-print">
          <div className="event-mast">Global Connect <span>15–16 May 2027</span></div>
          <div className="ticket-photo"><img src={galata} alt="" /><span className="event-place" lang="tr">İstanbul</span></div>
        </div>
        <div className="fare-stub">
          <div className="stub-heading"><span className="stub-tier">{tier ? TIER_LABEL[tier] ?? tier : "Event ticket"}</span>{event && <span className="stub-quantity" title="Ticket quantity">{event.quantity} {event.quantity === 1 ? "ticket" : "tickets"}</span>}</div>
          <div className="stub-value"><span>{value?.amount ?? "—"}</span><p>{value?.label ?? "No quote recorded"}</p></div>
          <div className="stub-reference">{ref != null ? <a href={`#/ledger?seq=${ref}`}>{ex.order ? "Order" : "Quote"} #{ref}<Icon.arrow size={13} /></a> : <span>{lead.stage_label}</span>}</div>
        </div>
      </div>
    </section>
    {large && <CaseProgress lead={lead} />}
    </>
  );

}

// ================= Transcript =================
function customerNotes(lead: LeadView): Map<number, string[]> {
  const out = new Map<number, string[]>();
  const add = (seq: number | null | undefined, label: string) => {
    if (seq == null) return;
    out.set(seq, [...(out.get(seq) ?? []), label]);
  };
  const f = lead.facts;
  f.discussed.forEach((d) => add(d.raised_seq, d.topic === "travel" ? "raises trip cost" : d.topic === "matching" ? "asks for meeting guarantee" : d.topic));
  f.consents.optouts.forEach((o) => add(o.seq, `opt-out · ${o.scope}`));
  f.consents.switches.forEach((sw) => add(sw.seq, "asks for email instead"));
  if (f.approval) add(f.approval.seq, "explicit approval");
  return out;
}

function RecalledAnswer({ lead, topic }: { lead: LeadView; topic: string }) {
  const source = lead.facts.discussed.find(item => item.topic === topic);
  const question = lead.journey.find(item => item.kind === "customer" && item.seq === source?.raised_seq);
  const answer = lead.journey.find(item => item.kind === "agent" && item.seq === source?.answered_seq);
  const topicLabel = topic === "travel" ? "Trip costs" : topic === "matching" ? "Investor meetings" : topic;
  if (!question?.text || !question.channel) return <span className="mt-1 text-xs text-accent">Recalled · {topicLabel}</span>;
  return (
    <details className="memory-source">
      <summary><ChannelIcon channel={question.channel} size={12} />{topicLabel} · from {channelNames[question.channel]}<span aria-hidden="true">↗</span></summary>
      <blockquote>{question.text}</blockquote>
      {answer?.text && <p>{answer.text}</p>}
      <SeqLink seq={question.seq} kind="customer" label={`Open exchange #${question.seq}`} />
    </details>
  );
}

export function Journey({ lead, large = false, channel }: { lead: LeadView; large?: boolean; channel?: Channel }) {
  const { focused, focusedKind } = useContext(FocusContext);
  const notes = useMemo(() => customerNotes(lead), [lead]);
  // Messages that arrive after the first render get a brief highlight, so the audience sees what is new.
  const seen = useRef<Set<string> | null>(null);
  const turns = channel ? lead.journey.filter(item => item.channel === channel) : lead.journey;
  const keys = turns.map((j, i) => `${lead.lead_id}-${j.seq}-${j.sub}-${j.kind}-${i}`);
  const fresh = new Set(seen.current ? keys.filter((k) => !seen.current!.has(k)) : []);
  useEffect(() => {
    seen.current = new Set(keys);
  });
  // Presentation mode follows the newest message. Instant scroll: a smooth one can be cut short by the next poll.
  const listRef = useRef<HTMLOListElement>(null);
  const pinned = useRef(true); // panel view: follow new messages only while the reader is at the bottom
  const count = turns.length;
  useEffect(() => {
    const list = listRef.current;
    if (!list) return;
    if (focused != null) {
      const kind = focusedKind ? `[data-kind="${focusedKind}"]` : "";
      const row = list.querySelector<HTMLLIElement>(`[data-seq="${focused}"]${kind}`);
      if (!row) return;
      const top = list.scrollTop + row.getBoundingClientRect().top - list.getBoundingClientRect().top - (list.clientHeight - row.offsetHeight) / 2;
      list.scrollTo({ top, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
    } else if (pinned.current) list.scrollTop = list.scrollHeight;
  }, [large, count, focused, focusedKind]);
  const onScroll = (e: React.UIEvent<HTMLOListElement>) => {
    const el = e.currentTarget;
    pinned.current = el.scrollHeight - el.scrollTop - el.clientHeight < 40;
  };
  if (!count) return <Empty title="No contact yet">The agent has not contacted this customer.</Empty>;

  return (
    <ol ref={listRef} onScroll={onScroll} className={`overflow-y-auto pr-2 stage-transcript ${large ? "h-full" : "case-transcript"}`}>
      {turns.map((j, idx) => {
        const key = keys[idx];
        const isNew = fresh.has(key) ? "landed" : "";
        const flash = focused != null && focused === j.seq && (!focusedKind || focusedKind === j.kind) ? "flash" : "";
        if (j.kind === "system")
          return (
            <li key={key} data-seq={j.seq} data-kind={j.kind} className={`flex items-center gap-3 py-1 text-[11.5px] text-faint ${flash}`}>
              <span className="h-px flex-1 bg-line-soft" />
              {j.channel && <ChannelIcon channel={j.channel} size={11} />}
              <span>{j.text}</span>
              <Mono>#{j.seq}</Mono>
              <span className="h-px flex-1 bg-line-soft" />
            </li>
          );
        const isCustomer = j.kind === "customer";
        const isAgent = j.kind === "agent";
        const tags = isCustomer && j.seq != null ? notes.get(j.seq) ?? [] : [];
        const verifiedApproval = isCustomer && !!j.ref && lead.proof?.verified && lead.proof.approval_message_id === j.ref;
        return (
          <li key={key} data-seq={j.seq} data-kind={j.kind} className={`stage-turn ${isAgent ? "stage-turn-agent" : ""} ${verifiedApproval ? "stage-turn-approved" : ""} ${isNew} ${flash}`}>
            <div className="stage-speaker">
              <span>{isCustomer ? (lead.name?.split(" ")[0] || "Customer") : isAgent ? "Atlas" : "Other sender"}</span>
              <span className="flex items-center gap-1.5 text-faint">
                {j.channel && <ChannelIcon channel={j.channel} size={14} />}
                <Mono>#{j.seq}</Mono>
              </span>
            </div>
            <div className="min-w-0">
              <p className="stage-message whitespace-pre-wrap break-words">{j.text ?? <span className="text-faint">Text unavailable</span>}</p>
              <div className="flex flex-wrap gap-x-3">
                {!large && isAgent && j.act && <span className="mt-1 text-xs text-muted">{ACT_LABEL[j.act] ?? j.act}</span>}
                {tags.map((tag) => <span key={tag} className={`mt-1 text-xs ${verifiedApproval && tag === "explicit approval" ? "text-ok" : "text-muted"}`}>{tag}</span>)}
                {(j.recap ?? []).map(topic => <RecalledAnswer key={topic} lead={lead} topic={topic} />)}
                {j.status === "failed" && <span className="mt-1 text-xs text-warn">Delivery failed</span>}
              </div>
            </div>
          </li>
        );
      })}
    </ol>
  );
}

// ================= Known facts =================
function FactRow({ label, children, src }: { label: string; children: React.ReactNode; src?: React.ReactNode }) {
  return (
    <div className="grid grid-cols-[88px_1fr_auto] items-start gap-3 border-b border-line-soft py-2.5 last:border-0">
      <div className="label pt-0.5">{label}</div>
      <div className="min-w-0 text-[13px] text-ink">{children}</div>
      <div className="flex flex-wrap items-center justify-end gap-1">{src}</div>
    </div>
  );
}
const CrmTag = () => <Badge>CRM</Badge>;
const NotAsked = () => <Badge tone="accent">not asked</Badge>;

export function KnownFacts({ facts }: { facts: Facts }) {
  const c = facts.consents;
  const perm = (ch: "voice" | "whatsapp" | "email") => {
    const crmOk = c.crm?.[ch] && !c.crm?.opted_out_all;
    const suppressed = c.suppressed.includes(ch) || c.suppressed.includes("all");
    const tone = !crmOk ? "neutral" : suppressed ? "bad" : "ok";
    return (
      <Badge key={ch} tone={tone}>
        <ChannelIcon channel={ch} size={11} />
        {!crmOk ? "no consent" : suppressed ? "opted out" : ch === "whatsapp" ? "WhatsApp" : ch === "email" ? "Email" : "Voice"}
      </Badge>
    );
  };
  return (
    <div>
      <FactRow
        label="Budget"
        src={
          facts.budget && (
            <>
              {facts.budget.source === "customer" ? <SeqLink seq={facts.budget.declared_seq} /> : <CrmTag />}
              {facts.budget.asked ? <Badge>asked once</Badge> : <NotAsked />}
            </>
          )
        }
      >
        {facts.budget ? (
          <>
            <Mono>{usd(facts.budget.usd)}</Mono>
            <span className="ml-1.5 text-[12px] text-faint">{facts.budget.source === "customer" ? "stated by the customer" : "from CRM"}</span>
            {facts.budget.crm_usd && facts.budget.declared_usd && (
              <div className="text-[11.5px] text-faint">
                CRM {usd(facts.budget.crm_usd)} · customer {usd(facts.budget.declared_usd)} · lower one applies
              </div>
            )}
          </>
        ) : (
          <span className="text-faint">no budget known</span>
        )}
      </FactRow>
      <FactRow label="Role" src={facts.role && <><CrmTag /><NotAsked /></>}>
        {facts.role ? <>{facts.role.value}{facts.startup && <span className="text-faint"> · {facts.startup}</span>}</> : <span className="text-faint">not in CRM</span>}
      </FactRow>
      <FactRow label="Goal" src={facts.goal && <><CrmTag /><NotAsked /></>}>
        {facts.goal ? facts.goal.value : <span className="text-faint">not in CRM</span>}
      </FactRow>
      <FactRow label="Objections" src={facts.discussed.map((d) => <SeqLink key={d.topic} seq={d.raised_seq} />)}>
        {facts.discussed.length ? (
          <ul className="space-y-1">
            {facts.discussed.map((d) => (
              <li key={d.topic}>
                {d.topic === "travel" ? "Total trip cost" : d.topic === "matching" ? "Investor meeting guarantee" : d.topic}
                {d.raised_text && <span className="text-faint"> — “{d.raised_text}”</span>}
              </li>
            ))}
          </ul>
        ) : (
          <span className="text-faint">none raised in conversation</span>
        )}
      </FactRow>
      <FactRow label="Language" src={<SeqLink seq={facts.language.voice_seq} label="voice" />}>
        <span className="text-muted">{facts.language.conversation ?? "—"}</span>
        <span className="text-faint"> · CRM {facts.language.crm ?? "—"}</span>
      </FactRow>
      <FactRow
        label="Consent"
        src={
          <>
            {c.optouts.map((o) => <SeqLink key={o.seq} seq={o.seq} />)}
            {c.switches.map((sw) => <SeqLink key={sw.seq} seq={sw.seq} />)}
          </>
        }
      >
        <div className="flex flex-wrap gap-1.5">{(["voice", "whatsapp", "email"] as const).map(perm)}</div>
        {c.switches.length > 0 && <div className="mt-1.5 text-[11.5px] text-faint">customer moved the follow-up to email</div>}
      </FactRow>
      <FactRow label="Approval" src={facts.approval && <SeqLink seq={facts.approval.seq} />}>
        {facts.approval ? <span>“{facts.approval.text}”</span> : <span className="text-faint">no explicit approval yet</span>}
      </FactRow>

      {facts.recaps.length > 0 && (
        <div className="mt-3 space-y-2">
          {facts.recaps.map((r) => {
            const src = facts.discussed.find((d) => d.topic === r.topic);
            return (
              <div key={`${r.topic}-${r.seq}`} className="flex items-start gap-2.5 rounded-lg bg-accent/[0.06] px-3 py-2.5 text-[12px] text-muted ring-1 ring-inset ring-accent/15">
                <span className="mt-0.5 text-accent">
                  <ChannelIcon channel={r.channel} size={12} />
                </span>
                <span className="min-w-0 flex-1">
                  <span className="font-medium text-ink">Cross-channel memory.</span> The {r.channel === "whatsapp" ? "WhatsApp" : "email"} message <SeqLink seq={r.seq} /> repeats the{" "}
                  {r.topic === "travel" ? "trip-cost" : "investor-meeting"} answer from the voice call <SeqLink seq={src?.answered_seq} /> instead of asking again.
                </span>
              </div>
            );
          })}
        </div>
      )}
      <p className="mt-3 text-[11px] text-faint">{facts.source_note}</p>
    </div>
  );
}

// ================= Decision =================
function blockerTone(b: Blocker): "ok" | "warn" | "neutral" {
  if (!b.tracked || b.status === "not raised" || b.status === "unchecked" || b.status === "no decline detected") return "neutral";
  if (b.status === "blocking") return "warn";
  return "ok";
}

export function DecisionPanel({ lead }: { lead: LeadView }) {
  const d = lead.decision;
  const candidates = d.candidates ?? [];
  const selected = candidates.find((c) => d.selected === c.id);
  const alternatives = candidates.filter((c) => c.allowed && c !== selected);
  const blocked = candidates.filter((c) => !c.allowed && c !== selected);
  const byRule = new Map<string, Candidate[]>();
  blocked.forEach((c) => byRule.set(c.rule ?? "Blocked", [...(byRule.get(c.rule ?? "Blocked") ?? []), c]));

  return (
    <div className="space-y-5">
      <section className="rounded-lg border border-line border-l-2 border-l-accent bg-inset px-4 py-3.5">
        <p className="label">Next action</p>
        <h3 className="mt-1 text-[20px] leading-tight font-semibold tracking-tight">{selected?.label ?? d.reason}</h3>
        {selected && d.reason && d.reason !== selected.label && <p className="mt-2 text-sm leading-snug text-muted">{d.reason}</p>}
      </section>
      <section>
        <h3 className="mb-1 font-medium text-ink">Rule checks</h3>
        <ul className="divide-y divide-line">
          {lead.blockers.map((b) => {
            const tone = blockerTone(b);
            return (
              <li key={b.id} className="flex items-start justify-between gap-3 py-2.5">
                <div>
                  <div className="font-medium text-ink">{b.label}</div>
                  {b.detail && <div className="mt-0.5 text-xs text-muted">{b.detail}</div>}
                </div>
                <div className="flex flex-wrap justify-end gap-1 text-right text-xs">
                  <span className={tone === "warn" ? "text-warn" : tone === "ok" ? "text-ok" : "text-faint"}>{b.status}</span>
                  {b.source && <><SeqLink seq={b.source.raised_seq} /><SeqLink seq={b.source.answered_seq} /></>}
                </div>
              </li>
            );
          })}
        </ul>
      </section>
      {d.candidates == null && <Empty title="Rule check unavailable">The CRM lead record could not be read from the sandbox.</Empty>}
      {blocked.length > 0 && (
        <details className="rounded-lg border border-line bg-inset px-3.5 py-2.5">
          <summary className="cursor-pointer font-medium text-muted hover:text-ink">{blocked.length} blocked {blocked.length === 1 ? "action" : "actions"}</summary>
          <ul className="mt-2 divide-y divide-line">
            {[...byRule.entries()].map(([rule, list]) => (
              <li key={rule} className="flex items-start gap-2.5 py-2.5">
                <StepIcon state="blocked" size={16} />
                <div><p className="text-[13px] text-ink">{rule}</p><p className="mt-1 text-xs text-muted">{list.map((c) => c.label).join(" · ")}</p></div>
              </li>
            ))}
          </ul>
        </details>
      )}
      {(d.path.length > 0 || alternatives.length > 0) && (
        <details className="border-t border-line pt-3 text-sm text-muted">
          <summary className="cursor-pointer font-medium hover:text-ink">Decision history</summary>
          {alternatives.length > 0 && <p className="mt-2">Other allowed actions: {alternatives.map((c) => c.label).join(" · ")}</p>}
          <ol className="mt-2 flex flex-wrap items-baseline gap-x-2 gap-y-1 text-xs">
            {d.path.map((step, i) => <li className="flex items-center gap-2" key={i}>{i > 0 && <Icon.arrow size={10} />}{step.label || step.stage}</li>)}
          </ol>
          <p className="mt-2 text-xs text-faint">{d.executed.filter((w) => w.dispatched).length} writes sent · {d.executed.filter((w) => !w.dispatched).length} prepared · {utcTime(d.evaluated_at)} UTC</p>
        </details>
      )}
      {lead.terminal && <p className="text-sm text-muted">Stopped: {lead.terminal}</p>}
      {lead.handoff && <p className="text-sm text-accent">Human handoff: {lead.handoff}</p>}
    </div>
  );
}

// ================= Execution timeline =================
function Step({ state, title, children, large, last }: { state: StepState | "todo"; title: string; children?: React.ReactNode; large?: boolean; last?: boolean }) {
  const size = large ? 26 : 20;
  return (
    <li className="relative flex gap-3.5 pb-5 last:pb-0">
      {!last && <span className="absolute top-[26px] bottom-0 w-px bg-line" style={{ left: size / 2 }} />}
      {state === "todo" ? (
        <span className="relative z-10 inline-flex shrink-0 rounded-full bg-surface ring-1 ring-inset ring-line" style={{ width: size, height: size }} />
      ) : (
        <span className="relative z-10 rounded-full bg-surface">
          <StepIcon state={state} size={size} />
        </span>
      )}
      <div className="min-w-0 flex-1 pt-0.5">
        <div className={`${large ? "text-[17px]" : "text-[13px]"} font-medium ${state === "todo" || state === "na" ? "text-faint" : "text-ink"}`}>{title}</div>
        {children && <div className={`mt-1 ${large ? "text-[15px]" : "text-[12px]"} leading-relaxed text-muted`}>{children}</div>}
      </div>
    </li>
  );
}

function HoldClock({ s, expires }: { s: Snapshot; expires: string }) {
  const now = useNow(1000);
  const base = new Date(s.meta.sandbox_clock).getTime();
  const sandboxNow = s.meta.clock_ticks ? base + (now - new Date(s.meta.generated_at).getTime()) : base;
  const left = Math.floor((new Date(expires).getTime() - sandboxNow) / 1000);
  if (left <= 0) return <span className="text-faint">expired on sandbox clock</span>;
  const mm = String(Math.floor(left / 60)).padStart(2, "0");
  const ss = String(left % 60).padStart(2, "0");
  return (
    <span>
      <span className={`tabular-nums ${left < 180 ? "text-warn" : "text-ink"}`}>{`${mm}:${ss}`}</span> left
      {!s.meta.clock_ticks && <span className="text-faint"> · mock clock is frozen</span>}
    </span>
  );
}

const ACTIVE: Record<string, number> = {
  start: 0, voice: 0, end_voice: 0, quote: 1, eligibility_wait: 8, budget_option: 1, budget_choice: 1, program: 1,
  program_delivery: 1, answer_fact: 1, whatsapp: 1, wa_reply: 1, wa_close: 1, email: 1, accept: 3, reconfirm: 3,
  approval: 3, hold: 2, confirm: 4, reconcile_order: 4, crm: 5, done: 7, stopped: -1,
};

export function Checklist({ s, lead, large = false }: { s: Snapshot; lead: LeadView; large?: boolean }) {
  const ex: Execution = lead.execution;
  const at = ACTIVE[lead.stage] ?? 0;
  const pending = (i: number): StepState | "todo" => (at === i ? "pending" : "todo");
  return (
    <div>
      {lead.terminal && (
        <div className="mb-4 rounded-lg bg-warn/[0.07] px-3 py-2 text-[12px] text-warn ring-1 ring-inset ring-warn/25">Journey stopped: {lead.terminal}</div>
      )}
      <ol>
        <Step
          large={large}
          title="Consent check"
          state={ex.consent.audit_for_lead > 0 ? "blocked" : ex.consent.email_allowed ? "verified" : ex.consent.email_allowed === false ? "na" : "todo"}
        >
          Email {ex.consent.email_allowed ? "permitted" : "not permitted"} · {ex.consent.audit_for_lead} audit entries
          {ex.consent.suppressed.length > 0 && <> · opted out: {ex.consent.suppressed.join(", ")}</>}
        </Step>
        {ex.eligibility && (
          <Step
            large={large}
            title="Eligibility review"
            state={ex.eligibility.state === "approved" ? "verified" : ex.eligibility.state === "rejected" ? "na" : ex.eligibility.request_id ? "pending" : pending(8)}
          >
            {ex.eligibility.request_id ? (
              <>
                <Mono className="text-ink">{short(ex.eligibility.request_id, 16)}</Mono> · {ex.eligibility.state ?? "requested"} <SeqLink seq={ex.eligibility.seq} />
                <div>
                  {ex.eligibility.state === "approved" ? (
                    "Organizer approved · quote and checkout may proceed"
                  ) : ex.eligibility.state === "rejected" ? (
                    <span className="text-warn">Organizer rejected · sale stopped, nothing promised</span>
                  ) : (
                    "Waiting for the organizer · no quote or promise until approved"
                  )}
                </div>
              </>
            ) : (
              `${TIER_LABEL[ex.eligibility.tier_id] ?? ex.eligibility.tier_id} needs organizer approval before any quote`
            )}
          </Step>
        )}
        <Step large={large} title="Server quote" state={ex.quote ? (ex.quote.within_budget ? "verified" : "pending") : pending(1)}>
          {ex.quote ? (
            <>
              <span className="text-muted">
                {TIER_LABEL[ex.quote.tier_id] ?? ex.quote.tier_id} × {ex.quote.quantity} · <Mono>{usd(ex.quote.base_price_usd)}</Mono>
                {ex.quote.campaign_code && (
                  <>
                    {" "}− <Mono>{usd(ex.quote.discount_usd)}</Mono> <Badge tone="accent">{ex.quote.campaign_code}</Badge>
                  </>
                )}{" "}
                = <Mono className="text-ink">{usd(ex.quote.final_price_usd)}</Mono>
              </span>
              <div>
                {ex.quote.within_budget ? <span className="text-ok">Within budget</span> : <span className="text-warn">Over budget</span>} · <Mono className="text-faint">{short(ex.quote.quote_id, 16)}</Mono>{" "}
                <SeqLink seq={ex.quote.seq} />
              </div>
            </>
          ) : (
            "Price comes only from POST /quotes"
          )}
        </Step>
        <Step large={large} title="15-minute seat hold" state={ex.hold ? (ex.hold.state === "released" ? "na" : "verified") : pending(2)}>
          {ex.hold ? (
            <>
              <Mono className="text-faint">{short(ex.hold.hold_id, 16)}</Mono> · {ex.hold.state ?? "state unknown"} <SeqLink seq={ex.hold.seq} />
              <div>
                Until {utcTime(ex.hold.expires_at)}
                {" · "}
                {ex.hold.state === "active" && ex.hold.expires_at ? <HoldClock s={s} expires={ex.hold.expires_at} /> : ex.hold.state === "consumed" ? "consumed by the order" : ""}
              </div>
            </>
          ) : (
            "Placed only after an explicit approval"
          )}
        </Step>
        <Step large={large} title="Explicit customer approval" state={ex.approval ? (ex.approval.explicit_yes && ex.approval.current_answer ? "verified" : "pending") : pending(3)}>
          {ex.approval ? (
            <>
              <span className={`${large ? "text-[19px]" : "text-[13.5px]"} text-ink`}>“{ex.approval.text}”</span>
              <div className="mt-1 flex flex-wrap items-center gap-1.5">
                <ChannelTag channel="email" /> <SeqLink seq={ex.approval.seq} />
                {ex.approval.source === "dev_helper" && <Badge tone="warn">recorded via dev helper · dev runs only</Badge>}
              </div>
            </>
          ) : (
            "Waiting for an unconditional yes to the current quote"
          )}
        </Step>
        <Step large={large} title="Order confirmed" state={ex.order ? (ex.order.state === "confirmed_mock" ? "verified" : "pending") : pending(4)}>
          {ex.order ? (
            <>
              <Mono className="text-ink">{short(ex.order.order_id, 18)}</Mono> · {ex.order.state === "confirmed_mock" ? "confirmed (mock)" : ex.order.state} · not charged{" "}
              <SeqLink seq={ex.order.seq} />
              {ex.order.state === "pending_approval" && <div className="text-warn">Awaiting the organizer's approval of this order</div>}
            </>
          ) : ex.reconciling ? (
            <span className="text-warn">Response uncertain · looking up the existing order with the same key, never re-booking</span>
          ) : null}
        </Step>
        <Step
          large={large}
          title="CRM synced"
          state={ex.order ? (ex.crm.record_synced && (ex.crm.deal_stage === "booked" || ex.order.state === "pending_approval") ? "verified" : "pending") : pending(5)}
        >
          {ex.order || ex.crm.deal_stage ? (
            <>
              Deal stage <span className="text-ink">{ex.crm.deal_stage ?? "—"}</span>
              {ex.crm.record_synced != null && <> · sale record {ex.crm.record_synced ? "synced" : "pending"}</>}
              {ex.crm.pending_records > 0 && <> · {ex.crm.pending_records} waiting</>}
            </>
          ) : null}
        </Step>
        <Step large={large} last title="Idempotency key" state={ex.idempotency ? (ex.idempotency.answered ? "verified" : "pending") : pending(4)}>
          {ex.idempotency ? (
            <>
              <Mono className="break-all text-[11px] text-faint">{ex.idempotency.key}</Mono>
              <div>Same key on every retry · {ex.idempotency.answered ? "response stored" : "response not yet stored"}</div>
            </>
          ) : (
            "One stable key per confirm (run, customer, hold)"
          )}
        </Step>
      </ol>
    </div>
  );
}

// ================= Proof of Sale =================
export function ProofCard({ lead, expanded = false }: { lead: LeadView; expanded?: boolean }) {
  const { proof, journey, execution } = lead;
  if (!proof && lead.terminal) return <Empty title="Journey stopped">{lead.terminal}</Empty>;
  if (!proof) return <Empty title="No order recorded">{lead.stage_label}</Empty>;
  const priority = (result: boolean | null) => result === false ? 0 : result === null ? 1 : 2;
  const checks = Object.entries(proof.checks).sort((a, b) => priority(a[1]) - priority(b[1]));
  const passed = checks.filter(([, v]) => v === true).length;
  const transcriptSeqs = new Set(journey.map((item) => item.seq));
  const eventLabels = new Map([
    [execution.quote?.seq, "Quote"], [execution.approval?.seq, "Approval"],
    [execution.hold?.seq, "Hold"], [execution.order?.seq, "Order"],
  ]);
  return (
    <div className="stage-proof">
      <div className="receipt-heading">
        <span aria-hidden="true" className="receipt-rule" data-verified={proof.verified} />
        <div><h3>{proof.verified ? "Order verified" : proof.pending ? (proof.state === "pending_approval" ? "Approval pending" : "Sync pending") : "Review required"}</h3>
          {proof.pending && proof.pending_reasons.length > 0 && <p>Awaiting {proof.pending_reasons.join(" and ")}</p>}
          {proof.approval_source === "dev_helper" && <p>Approval via dev helper</p>}
        </div>
      </div>
      <dl className="receipt-lines">
        <div><dt>{TIER_LABEL[proof.tier_id] ?? proof.tier_id} × {proof.quantity}</dt><dd>{usd(proof.base_price_usd)}</dd></div>
        {Number(proof.discount_usd) > 0 && <div><dt>{proof.campaign_code ?? "Discount"}</dt><dd>−{usd(proof.discount_usd)}</dd></div>}
        <div className="receipt-total"><dt>Order total</dt><dd>{usd(proof.amount_usd)}</dd></div>
      </dl>
      <details className="proof-references">
        <summary>Order and approval IDs</summary>
        <dl className="mt-4 grid grid-cols-[72px_minmax(0,1fr)] gap-x-3 gap-y-1.5 text-[13px]">
          <dt className="label pt-0.5">Order</dt>
          <dd className="num min-w-0 break-all text-ink">{proof.order_id}</dd>
          <dt className="label pt-0.5">Approval</dt>
          <dd className="num min-w-0 break-all text-muted">
            {proof.approval_id ?? "—"} <span className="text-faint">· {short(proof.approval_message_id, 14)}</span>
          </dd>
        </dl>
      </details>
      {proof.linked_seqs.length > 0 && <ol className="evidence-trail" aria-label="Order evidence">
        {proof.linked_seqs.map((seq) => {
          const label = eventLabels.get(seq) ?? "Event";
          const caption = <>{label} <Mono>#{seq}</Mono></>;
          return <li key={seq}>{transcriptSeqs.has(seq) ? <SeqLink seq={seq} label={caption} /> : (
            <a href={`#/ledger?seq=${seq}`} title={`Open ${label.toLowerCase()} in the ledger`}>{caption}</a>
          )}</li>;
        })}
      </ol>}

      <details className="check-review" key={proof.verified ? "verified" : "review"} open={expanded || !proof.verified}>
        <summary>
          <span>{passed} of {checks.length} checks passed</span>
          <span aria-hidden="true" className="check-strip">{checks.map(([key, result]) => <i key={key} data-result={String(result)} />)}</span>
        </summary>
        <ul className="grid grid-cols-1 gap-x-4 gap-y-2 sm:grid-cols-2">
          {checks.map(([k, v]) => (
            <li key={k} className="stage-check flex items-start gap-2 text-[14px]">
              <StepIcon state={v === null ? "pending" : v ? "verified" : "failed"} size={16} />
              <span className={v === null ? "text-warn" : v ? "text-muted" : "text-ink"}>
                {CHECK_LABEL[k] ?? k}
                {v === null ? (["order_matches_quote", "order_matches_hold"].includes(k) ? " · evidence unavailable" : " · pending") : v === false ? " · failed" : null}
              </span>
            </li>
          ))}
        </ul>
      </details>
    </div>
  );
}

// ================= Screen =================
function Inspector({ s, lead }: { s: Snapshot; lead: LeadView }) {
  const [view, setView] = useState<"decision" | "execution" | "proof">(lead.proof ? "proof" : "decision");
  const options = [
    { id: "decision", label: "Decision" },
    { id: "execution", label: "Execution" },
    { id: "proof", label: "Proof of Sale" },
  ] as const;
  return (
    <section className="case-inspector" aria-label="Deal inspector">
      <div className="case-switch" role="group" aria-label="Evidence view">
        {options.map(({ id, label }) => <button key={id} type="button" aria-pressed={view === id} onClick={() => setView(id)}>{label}</button>)}
      </div>
      <div className="case-inspector-content">
        {view === "decision" ? <DecisionPanel lead={lead} /> : view === "execution" ? <Checklist s={s} lead={lead} /> : <ProofCard lead={lead} />}
      </div>
    </section>
  );
}

const channelNames: Record<Channel, string> = { voice: "Voice", whatsapp: "WhatsApp", email: "Email" };

export function CaseConversation({ lead, large = false }: { lead: LeadView; large?: boolean }) {
  const [showFacts, setShowFacts] = useState(false);
  const [selection, setSelection] = useState<Channel | "all" | null>(null);
  const { focused } = useContext(FocusContext);
  const messages = lead.journey.filter(item => item.kind !== "system");
  const channels = (Object.keys(channelNames) as Channel[]).filter(channel => messages.some(item => item.channel === channel));
  const latest = messages.at(-1)?.channel;
  const channel = selection === "all" ? undefined : selection ?? latest ?? undefined;
  const focusChannel = focused == null ? null : lead.journey.find(item => item.seq === focused)?.channel;
  useEffect(() => {
    if (focused != null) {
      setShowFacts(false);
      setSelection(focusChannel ?? "all");
    }
  }, [focused, focusChannel]);
  return (
    <section className={large ? "case-conversation stage-conversation" : "case-conversation"} aria-label="Customer record">
      <div className="case-switch" role="group" aria-label="Customer view">
        <button type="button" aria-pressed={!showFacts} onClick={() => setShowFacts(false)}>Conversation</button>
        <button type="button" aria-pressed={showFacts} onClick={() => setShowFacts(true)}>Known facts</button>
      </div>
      {showFacts ? <div className="case-facts"><KnownFacts facts={lead.facts} /></div> : <>
        {!!channels.length && <div className="thread-channels" role="group" aria-label="Conversation channels">
          {channels.map(id => <button key={id} type="button" aria-pressed={channel === id} onClick={() => setSelection(id)}>
            <ChannelIcon channel={id} size={16} /><span>{channelNames[id]}</span><small aria-hidden="true">{messages.filter(item => item.channel === id).length}</small>
          </button>)}
          <button type="button" className="channel-all" aria-pressed={!channel} onClick={() => setSelection("all")}>All turns</button>
        </div>}
        <Journey key={channel ?? "all"} lead={lead} channel={channel} large={large} />
      </>}
    </section>
  );
}

export function RunOverview({ s }: { s: Snapshot }) {
  const count = s.crm?.rows.length ?? 0;
  return <section className="run-overview" aria-labelledby="run-overview-title">
    <div className="run-overview-copy">
      <p className="case-byline">Girişimciler Global Connect · 2027</p>
      <h1 id="run-overview-title">Customer directory</h1>
      <p>{count.toLocaleString("en-US")} customer profiles in this run. The first conversation recorded by this agent will appear here.</p>
      <div className="overview-actions"><a href="#/crm">Open CRM <Icon.arrow size={16} /></a>
        {s.ledger.some(e => e.lead_id && e.seq != null) && <a href="#/replay">Replay a case <Icon.arrow size={16} /></a>}</div>
    </div>
    <figure><img src={galata} alt="" /><figcaption>İstanbul <span>15–16 May 2027</span></figcaption></figure>
  </section>;
}

export function CommandCenter({ s }: { s: Snapshot }) {
  const lead = s.lead;
  return (
    <div className="case-workspace">
      {lead ? <DealHero lead={lead} city={s.crm?.rows.find(row => row.lead_id === lead.lead_id)?.city} /> : <RunOverview s={s} />}
      {lead && (
        <div key={lead.lead_id} className="case-record">
          <CaseConversation lead={lead} />
          <Inspector s={s} lead={lead} />
        </div>
      )}
      {lead && <details className="transaction-trace">
        <summary><span>Transaction timeline</span><span className="trace-count">{railSteps(lead).length} stages</span></summary>
        <CaseProgress lead={lead} />
      </details>}
      <Metrics s={s} />
    </div>
  );
}
