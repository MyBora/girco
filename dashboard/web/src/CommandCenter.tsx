import { useContext, useEffect, useMemo, useRef } from "react";
import type { Blocker, Candidate, Execution, Facts, JourneyItem, LeadView, Proof, Snapshot } from "./types";
import { ACT_LABEL, CHECK_LABEL, TIER_LABEL } from "./labels";
import { Badge, ChannelTag, Empty, FocusContext, Mono, Panel, SeqLink, StepIcon, short, utcTime, type StepState } from "./ui";
import { useNow } from "./data";

export function usd(v: string | number | null | undefined) {
  if (v === null || v === undefined || v === "") return "—";
  const n = Number(v);
  return Number.isFinite(n) ? `$${n.toFixed(2)}` : String(v);
}

// ================= Metrics =================
function Tile({ label, value, sub, empty }: { label: string; value: React.ReactNode; sub: React.ReactNode; empty?: boolean }) {
  return (
    <div className="rounded-lg border border-line bg-surface px-4 py-3">
      <div className="text-[11px] font-medium uppercase tracking-[0.08em] text-muted">{label}</div>
      <div className={`num mt-1 text-[28px] leading-tight ${empty ? "text-faint" : "text-ink"}`}>{value}</div>
      <div className="mt-1 text-[11px] leading-snug text-faint">{sub}</div>
    </div>
  );
}

export function Metrics({ s }: { s: Snapshot }) {
  const m = s.metrics;
  const score = s.scores.filter((x) => !x.error).at(-1);
  const lab = (s.hosted_lab ?? []).at(-1);
  return (
    <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
      <Tile
        label="Confirmed mock orders"
        value={m.confirmed_orders}
        sub={
          <>
            GET /orders · agent verified <Mono>{m.agent_verified_orders}</Mono> ·{" "}
            {m.agent_matches_sandbox ? <span className="text-ok">match</span> : <span className="text-bad">mismatch</span>}
          </>
        }
      />
      <Tile label="Mock revenue" value={usd(m.revenue_usd)} sub="confirmed orders only · pending approvals excluded · not charged" />
      <Tile label="Pending approvals" value={m.pending_approvals} sub="orders in pending_approval (GET /orders)" />
      <Tile
        label="Blocked contact attempts"
        value={<span className={m.blocked_contact_attempts ? "text-bad" : ""}>{m.blocked_contact_attempts}</span>}
        sub={
          <>
            /runs/&#123;id&#125;/audit · contacts after opt-out{" "}
            <Mono className={m.contacts_after_optout ? "text-bad" : "text-ok"}>{m.contacts_after_optout}</Mono>
          </>
        }
      />
      {score ? (
        <Tile label="Latest official scenario score" value={<span className="text-[18px]">{score.round}</span>} sub={<>see Scoreboard · {score.file}</>} />
      ) : lab ? (
        <Tile
          label="Latest official scenario score"
          value={`${lab.passed}/${lab.total}`}
          sub={<>Agent Testing Lab{lab.task_success_pct != null && <> · task success {lab.task_success_pct}%</>} · transcribed in {lab.file}</>}
        />
      ) : (
        <Tile label="Latest official scenario score" value="—" empty sub="no /dev/evaluate run recorded (eval/rounds/*/scores.json)" />
      )}
    </div>
  );
}

// ================= Journey =================
function customerNotes(lead: LeadView): Map<number, string[]> {
  const out = new Map<number, string[]>();
  const add = (seq: number | null | undefined, label: string) => {
    if (seq == null) return;
    out.set(seq, [...(out.get(seq) ?? []), label]);
  };
  const f = lead.facts;
  f.discussed.forEach((d) => add(d.raised_seq, d.topic === "travel" ? "raises trip cost" : d.topic === "matching" ? "asks for meeting guarantee" : d.topic));
  f.consents.optouts.forEach((o) => add(o.seq, `opt-out: ${o.scope}`));
  f.consents.switches.forEach((sw) => add(sw.seq, "asks for email instead"));
  if (f.approval) add(f.approval.seq, "explicit approval");
  return out;
}

function channelPath(journey: JourneyItem[]) {
  const path: string[] = [];
  for (const j of journey) if (j.kind === "customer" && j.channel && path[path.length - 1] !== j.channel) path.push(j.channel);
  return path;
}

export function Journey({ lead, large = false }: { lead: LeadView; large?: boolean }) {
  const { focused } = useContext(FocusContext);
  const notes = useMemo(() => customerNotes(lead), [lead]);
  const refs = useRef(new Map<number, HTMLLIElement>());
  useEffect(() => {
    if (focused != null) refs.current.get(focused)?.scrollIntoView({ block: "center", behavior: "smooth" });
  }, [focused]);
  // Presentation mode follows the newest message so the audience sees each step as it lands.
  // Instant scroll: a smooth animation can be cut short by the next poll or a throttled tab.
  const listRef = useRef<HTMLOListElement>(null);
  const count = lead.journey.length;
  useEffect(() => {
    if (large && focused == null) listRef.current?.lastElementChild?.scrollIntoView({ block: "end" });
  }, [large, count, focused]);
  const path = channelPath(lead.journey);
  if (!lead.journey.length) return <Empty title="No contact yet">The agent has not contacted this customer.</Empty>;

  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center gap-1.5 text-faint">
        {path.map((c, i) => (
          <span key={i} className="flex items-center gap-1.5">
            {i > 0 && <span>→</span>}
            <ChannelTag channel={c as never} size={large ? "lg" : "sm"} />
          </span>
        ))}
      </div>
      <ol ref={listRef} className={`space-y-2 ${large ? "" : "max-h-[520px] overflow-y-auto pr-1"}`}>
        {lead.journey.map((j, idx) => {
          const key = `${j.seq}-${j.sub}-${j.kind}-${idx}`;
          const flash = focused != null && focused === j.seq ? "flash" : "";
          const setRef = (el: HTMLLIElement | null) => {
            if (el && j.seq != null && !refs.current.has(j.seq)) refs.current.set(j.seq, el);
          };
          if (j.kind === "system")
            return (
              <li key={key} ref={setRef} className={`flex items-center gap-2 px-1 text-[11px] text-faint ${flash}`}>
                <span className="h-px flex-1 bg-line" />
                <ChannelTag channel={j.channel} /> {j.text} <Mono>#{j.seq}</Mono>
                <span className="h-px flex-1 bg-line" />
              </li>
            );
          const isCustomer = j.kind === "customer";
          return (
            <li
              key={key}
              ref={setRef}
              className={`rounded-md border px-3 py-2 ${isCustomer ? "border-line bg-inset" : j.kind === "noncustomer" ? "border-dashed border-line" : "ml-6 border-transparent"} ${flash}`}
            >
              <div className={`flex flex-wrap items-center gap-2 ${large ? "text-sm" : "text-[11px]"} text-faint`}>
                <span className={isCustomer ? "font-medium text-ink" : j.kind === "agent" ? "font-medium text-accent" : "font-medium text-muted"}>
                  {isCustomer ? "Customer" : j.kind === "agent" ? "Agent" : "Non-customer sender"}
                </span>
                <ChannelTag channel={j.channel} />
                <Mono>#{j.seq}</Mono>
                <Mono>{utcTime(j.at)}</Mono>
                {j.kind === "agent" && j.act && <Badge>{ACT_LABEL[j.act] ?? j.act}</Badge>}
                {j.status === "failed" && <Badge tone="warn">delivery failed</Badge>}
                {(j.recap ?? []).map((t) => (
                  <Badge key={t} tone="accent">
                    recaps {t === "travel" ? "trip-cost" : "investor-meeting"} answer · no re-ask
                  </Badge>
                ))}
                {isCustomer && j.seq != null && (notes.get(j.seq) ?? []).map((t) => <Badge key={t}>{t}</Badge>)}
              </div>
              <p className={`mt-1 whitespace-pre-wrap break-words ${large ? "text-xl leading-snug" : "text-[13px] leading-relaxed"} ${isCustomer ? "text-ink" : "text-muted"}`}>
                {j.text ?? <span className="text-faint">text not recorded</span>}
              </p>
            </li>
          );
        })}
      </ol>
    </div>
  );
}

// ================= Known facts =================
function FactRow({ label, children, src }: { label: string; children: React.ReactNode; src?: React.ReactNode }) {
  return (
    <div className="grid grid-cols-[84px_1fr_auto] items-start gap-3 border-b border-line/60 py-2 last:border-0">
      <div className="text-[11px] uppercase tracking-[0.06em] text-faint">{label}</div>
      <div className="min-w-0 text-[13px]">{children}</div>
      <div className="flex flex-wrap justify-end gap-1">{src}</div>
    </div>
  );
}
const CrmTag = () => <Badge>CRM record</Badge>;
const NotAsked = () => <Badge tone="accent">not asked · already known</Badge>;

export function KnownFacts({ facts }: { facts: Facts }) {
  const c = facts.consents;
  const perm = (ch: "voice" | "whatsapp" | "email") => {
    const crmOk = c.crm?.[ch] && !c.crm?.opted_out_all;
    const suppressed = c.suppressed.includes(ch) || c.suppressed.includes("all");
    if (!crmOk) return <Badge key={ch} tone="neutral">{ch} · no CRM consent</Badge>;
    if (suppressed) return <Badge key={ch} tone="bad">{ch} opted out</Badge>;
    return <Badge key={ch} tone="ok">{ch}</Badge>;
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
            <Mono>{usd(facts.budget.usd)}</Mono>{" "}
            <span className="text-[11px] text-faint">
              · {facts.budget.source === "customer" ? "stated by the customer" : "from CRM"}
              {facts.budget.crm_usd && facts.budget.declared_usd && <> (CRM {usd(facts.budget.crm_usd)}, customer {usd(facts.budget.declared_usd)})</>}
            </span>
            <div className="text-[11px] text-faint">{facts.budget.used_by}</div>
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
      <FactRow
        label="Objection"
        src={facts.discussed.map((d) => <SeqLink key={d.topic} seq={d.raised_seq} />)}
      >
        {facts.discussed.length ? (
          <ul className="space-y-0.5">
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
        {facts.crm_objections.length > 0 && (
          <div className="mt-1 text-[11px] text-faint">CRM before contact: {facts.crm_objections.join(" · ")}</div>
        )}
      </FactRow>
      <FactRow label="Language" src={<SeqLink seq={facts.language.voice_seq} label="voice" />}>
        CRM <Mono>{facts.language.crm ?? "—"}</Mono> · conversation <Mono>{facts.language.conversation ?? "—"}</Mono>
      </FactRow>
      <FactRow
        label="Consents"
        src={
          <>
            <CrmTag />
            {c.optouts.map((o) => <SeqLink key={o.seq} seq={o.seq} />)}
            {c.switches.map((sw) => <SeqLink key={sw.seq} seq={sw.seq} />)}
          </>
        }
      >
        <div className="flex flex-wrap gap-1.5">{(["voice", "whatsapp", "email"] as const).map(perm)}</div>
        <div className="mt-1 text-[11px] text-faint">
          {c.crm?.consent_source ?? "consent source not recorded"}
          {c.switches.length > 0 && " · customer moved the follow-up to email"}
        </div>
      </FactRow>
      <FactRow label="Approval" src={facts.approval && <SeqLink seq={facts.approval.seq} />}>
        {facts.approval ? <span>“{facts.approval.text}”</span> : <span className="text-faint">no explicit approval yet</span>}
      </FactRow>

      {facts.recaps.length > 0 && (
        <div className="mt-3 space-y-1.5">
          {facts.recaps.map((r) => {
            const src = facts.discussed.find((d) => d.topic === r.topic);
            return (
              <div key={`${r.topic}-${r.seq}`} className="flex items-start gap-2 rounded-md border border-accent/30 bg-accent/5 px-2.5 py-2 text-[12px] text-muted">
                <Badge tone="accent">memory</Badge>
                <span className="min-w-0 flex-1">
                  {r.channel} message <SeqLink seq={r.seq} /> repeats the {r.topic === "travel" ? "trip-cost" : "investor-meeting"} answer given in the voice
                  call <SeqLink seq={src?.answered_seq} /> instead of asking again.
                </span>
              </div>
            );
          })}
        </div>
      )}
      <p className="mt-2 text-[11px] text-faint">{facts.source_note}</p>
    </div>
  );
}

// ================= Decision =================
function blockerTone(b: Blocker) {
  if (!b.tracked || b.status === "not raised" || b.status === "unchecked" || b.status === "no decline detected") return "faint";
  if (b.status === "blocking") return "warn";
  return "ok";
}

function CandidateRow({ c, selected, reason }: { c: Candidate; selected: boolean; reason: string }) {
  return (
    <tr className={`border-b border-line/60 align-top ${selected ? "" : "text-faint"}`}>
      <td className="py-2 pr-2">
        <div className={selected ? "font-medium text-ink" : ""}>{c.label}</div>
      </td>
      <td className="py-2 pr-2">
        {c.not_implemented ? (
          <span className="text-faint">not in agent</span>
        ) : c.allowed ? (
          <span className="text-ok">allowed</span>
        ) : (
          <span className="text-bad">
            blocked · <Mono className="text-[11px]">{c.rule}</Mono>
          </span>
        )}
        {c.note && <div className="text-[11px] text-faint">{c.note}</div>}
      </td>
      <td className="py-2">
        {selected ? (
          <div>
            <Badge tone="accent">selected</Badge>
            <div className="mt-1 text-[11px] text-muted">{reason}</div>
          </div>
        ) : (
          <span>not chosen</span>
        )}
      </td>
    </tr>
  );
}

export function DecisionPanel({ lead }: { lead: LeadView }) {
  const d = lead.decision;
  return (
    <div className="space-y-4">
      <div>
        <div className="mb-2 text-[11px] uppercase tracking-[0.08em] text-faint">What could block the purchase · tracked by the agent</div>
        <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-3">
          {lead.blockers.map((b) => {
            const tone = blockerTone(b);
            return (
              <div key={b.id} className={`rounded-md border px-2.5 py-1.5 ${tone === "warn" ? "border-warn/50" : tone === "ok" ? "border-ok/40" : "border-line"}`}>
                <div className={`text-[12px] ${tone === "warn" ? "text-warn" : tone === "ok" ? "text-ok" : "text-faint"}`}>{b.label}</div>
                <div className="mt-0.5 text-[11px] text-faint">
                  {b.status}
                  {b.source && (
                    <>
                      {" "}· raised <SeqLink seq={b.source.raised_seq} /> answered <SeqLink seq={b.source.answered_seq} />
                    </>
                  )}
                  {(b.recap ?? []).map((r) => (
                    <span key={r.seq}>
                      {" "}· recap <SeqLink seq={r.seq} />
                    </span>
                  ))}
                </div>
                {b.detail && <div className="mt-0.5 text-[11px] text-faint">{b.detail}</div>}
              </div>
            );
          })}
        </div>
      </div>

      <div>
        <div className="mb-1 flex flex-wrap items-baseline justify-between gap-2">
          <span className="text-[11px] uppercase tracking-[0.08em] text-faint">Candidate actions now</span>
          <span className="text-[11px] text-faint">
            stage <Mono className="text-muted">{lead.stage}</Mono> · {lead.stage_label}
          </span>
        </div>
        {d.candidates ? (
          <table className="w-full text-left text-[12px]">
            <thead className="text-[10px] uppercase tracking-[0.08em] text-faint">
              <tr className="border-b border-line">
                <th className="py-1.5 font-medium">Action</th>
                <th className="py-1.5 font-medium">Rule check</th>
                <th className="py-1.5 font-medium">Agent</th>
              </tr>
            </thead>
            <tbody>
              {d.candidates.map((c) => (
                <CandidateRow key={c.id} c={c} selected={d.selected === c.id} reason={d.reason} />
              ))}
            </tbody>
          </table>
        ) : (
          <Empty title="Rule check unavailable">The CRM lead record could not be read from the sandbox.</Empty>
        )}
        {!d.selected && <div className="mt-2 rounded-md border border-line px-3 py-2 text-[12px] text-muted">{d.reason}</div>}
        {lead.stage === "done" && (
          <p className="mt-2 text-[11px] text-muted">
            After a verified sale the rule gate refuses every further sales write for this customer. That refusal is what makes a second order impossible.
          </p>
        )}
        <p className="mt-2 text-[11px] leading-relaxed text-faint">
          Rule check = the agent's own write gate (<Mono>core.compliance.authorize</Mono>) run read-only on the saved state at sandbox clock{" "}
          <Mono>{utcTime(d.evaluated_at)}</Mono>. Red = blocked by a rule; grey "not chosen" = allowed but the agent picked another step.
        </p>
      </div>

      <div>
        <div className="mb-1.5 text-[11px] uppercase tracking-[0.08em] text-faint">Path taken</div>
        <ol className="flex flex-wrap items-center gap-1 text-[11px]">
          {d.path.map((p, i) => (
            <li key={i} className="flex items-center gap-1">
              {i > 0 && <span className="text-faint">→</span>}
              <span className={`num rounded border px-1.5 py-px ${p.stage === "done" ? "border-ok/50 text-ok" : p.stage === "stopped" ? "border-warn/50 text-warn" : "border-line text-muted"}`} title={p.label}>
                {p.stage}
              </span>
            </li>
          ))}
        </ol>
        {lead.terminal && <div className="mt-1.5 text-[12px] text-warn">Stopped because: {lead.terminal}</div>}
        {lead.handoff && <div className="mt-1.5 text-[12px] text-warn">Human handoff: {lead.handoff}</div>}
        <div className="mt-1.5 text-[11px] text-faint">
          {d.executed.length} sandbox writes · {d.executed.filter((w) => w.dispatched).length} passed the rule check and were sent ·{" "}
          {d.executed.filter((w) => !w.dispatched).length} prepared but not sent
        </div>
      </div>
    </div>
  );
}

// ================= Execution =================
function Step({ state, title, children, large }: { state: StepState | "todo"; title: string; children?: React.ReactNode; large?: boolean }) {
  return (
    <li className="flex gap-3 py-2">
      {state === "todo" ? (
        <svg width={large ? 26 : 20} height={large ? 26 : 20} viewBox="0 0 20 20" className="shrink-0 text-line" fill="none" stroke="currentColor" strokeWidth={1.8}>
          <circle cx="10" cy="10" r="8.5" />
        </svg>
      ) : (
        <StepIcon state={state} size={large ? 26 : 20} />
      )}
      <div className="min-w-0 flex-1">
        <div className={`${large ? "text-lg" : "text-[13px]"} font-medium ${state === "todo" || state === "na" ? "text-faint" : "text-ink"}`}>{title}</div>
        {children && <div className={`mt-0.5 ${large ? "text-base" : "text-[12px]"} text-muted`}>{children}</div>}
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
      <Mono className={left < 180 ? "text-warn" : "text-ink"}>{`${mm}:${ss}`}</Mono> left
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
        <div className="mb-2 rounded-md border border-warn/40 px-3 py-1.5 text-[12px] text-warn">Journey stopped: {lead.terminal}</div>
      )}
      <ol className="divide-y divide-line/60">
        <Step
          large={large}
          title="Consent check"
          state={ex.consent.audit_for_lead > 0 ? "blocked" : ex.consent.email_allowed ? "verified" : ex.consent.email_allowed === false ? "na" : "todo"}
        >
          email {ex.consent.email_allowed ? "permitted" : "not permitted"} · audit entries <Mono>{ex.consent.audit_for_lead}</Mono>
          {ex.consent.suppressed.length > 0 && <> · opted out: {ex.consent.suppressed.join(", ")}</>}
        </Step>
        {ex.eligibility && (
          <Step
            large={large}
            title="Eligibility review (organizer)"
            state={ex.eligibility.state === "approved" ? "verified" : ex.eligibility.state === "rejected" ? "na" : ex.eligibility.request_id ? "pending" : pending(8)}
          >
            {ex.eligibility.request_id ? (
              <>
                <Mono className="text-ink">{ex.eligibility.request_id}</Mono> · <Mono>{ex.eligibility.state ?? "requested"}</Mono> <SeqLink seq={ex.eligibility.seq} />
                <div>
                  {ex.eligibility.state === "approved"
                    ? "approved: quote and checkout may proceed"
                    : ex.eligibility.state === "rejected"
                      ? <span className="text-warn">rejected by the organizer: sale stopped, nothing promised</span>
                      : "waiting for the organizer; no quote or promise until approved"}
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
              <Mono className="text-ink">{ex.quote.quote_id}</Mono> <SeqLink seq={ex.quote.seq} />
              <div>
                {TIER_LABEL[ex.quote.tier_id] ?? ex.quote.tier_id} × {ex.quote.quantity} · <Mono>{usd(ex.quote.base_price_usd)}</Mono>
                {ex.quote.campaign_code && (
                  <>
                    {" "}− <Mono>{usd(ex.quote.discount_usd)}</Mono> <Badge tone="accent">{ex.quote.campaign_code}</Badge>
                  </>
                )}{" "}
                = <Mono className="text-ink">{usd(ex.quote.final_price_usd)}</Mono>
                {ex.quote.within_budget ? <span className="text-ok"> · within CRM budget</span> : <span className="text-warn"> · over CRM budget</span>}
              </div>
            </>
          ) : (
            "price comes only from POST /quotes"
          )}
        </Step>
        <Step large={large} title="15-minute seat hold" state={ex.hold ? (ex.hold.state === "released" ? "na" : "verified") : pending(2)}>
          {ex.hold ? (
            <>
              <Mono className="text-ink">{ex.hold.hold_id}</Mono> · {ex.hold.state ?? "state unknown"} <SeqLink seq={ex.hold.seq} />
              <div>
                until <Mono>{utcTime(ex.hold.expires_at)}</Mono>
                {" · "}
                {ex.hold.state === "active" && ex.hold.expires_at ? <HoldClock s={s} expires={ex.hold.expires_at} /> : ex.hold.state === "consumed" ? "consumed by the order" : ""}
              </div>
            </>
          ) : (
            "placed only after an explicit approval"
          )}
        </Step>
        <Step large={large} title="Explicit customer approval" state={ex.approval ? (ex.approval.explicit_yes && ex.approval.current_answer ? "verified" : "pending") : pending(3)}>
          {ex.approval ? (
            <>
              <span className={`${large ? "text-xl" : "text-[13px]"} text-ink`}>“{ex.approval.text}”</span>
              <div className="flex flex-wrap items-center gap-1.5">
                <ChannelTag channel="email" /> <SeqLink seq={ex.approval.seq} />
                {ex.approval.approval_id && <Mono className="text-[11px]">{ex.approval.approval_id}</Mono>}
                {ex.approval.source === "dev_helper" && <Badge tone="warn">recorded via dev helper · dev runs only</Badge>}
              </div>
            </>
          ) : (
            "waiting for an unconditional yes to the current quote"
          )}
        </Step>
        <Step large={large} title="Order confirmed" state={ex.order ? (ex.order.state === "confirmed_mock" ? "verified" : "pending") : pending(4)}>
          {ex.order ? (
            <>
              <Mono className="text-ink">{ex.order.order_id}</Mono> · <Mono>{ex.order.state}</Mono> · payment {ex.order.payment_status} <SeqLink seq={ex.order.seq} />
              {ex.order.state === "pending_approval" && <div className="text-warn">awaiting the organizer's approval of this order</div>}
            </>
          ) : ex.reconciling ? (
            <span className="text-warn">response uncertain: looking up the existing order with the same key, never re-booking</span>
          ) : null}
        </Step>
        <Step
          large={large}
          title="CRM synced"
          state={ex.order ? (ex.crm.record_synced && (ex.crm.deal_stage === "booked" || ex.order.state === "pending_approval") ? "verified" : "pending") : pending(5)}
        >
          {ex.order || ex.crm.deal_stage ? (
            <>
              deal stage <Mono className="text-ink">{ex.crm.deal_stage ?? "—"}</Mono>
              {ex.crm.record_synced != null && <> · sale record {ex.crm.record_synced ? "synced" : "pending"}</>}
              {ex.crm.pending_records > 0 && <> · <Mono>{ex.crm.pending_records}</Mono> records waiting</>}
            </>
          ) : null}
        </Step>
        <Step large={large} title="Idempotency key" state={ex.idempotency ? (ex.idempotency.answered ? "verified" : "pending") : pending(4)}>
          {ex.idempotency ? (
            <>
              <Mono className="break-all text-[11px]">{ex.idempotency.key}</Mono>
              <div>{ex.idempotency.answered ? "response stored" : "sent, response not yet stored"} · same key on every retry</div>
            </>
          ) : (
            "one stable key per confirm (run, lead, hold)"
          )}
        </Step>
      </ol>
    </div>
  );
}

export function ProofCard({ proof, large = false }: { proof: Proof | null; large?: boolean }) {
  if (!proof) return <Empty title="No order for this customer yet">Proof of Sale appears when GET /orders shows an order.</Empty>;
  const row = (k: string, v: React.ReactNode) => (
    <div className="grid grid-cols-[120px_1fr] gap-2 py-1">
      <div className={`${large ? "text-sm" : "text-[11px]"} uppercase tracking-[0.06em] text-faint`}>{k}</div>
      <div className={`${large ? "text-base" : "text-[13px]"} min-w-0 break-words`}>{v}</div>
    </div>
  );
  return (
    <div>
      <div className="mb-2 flex flex-wrap items-center gap-2">
        {proof.verified ? (
          <Badge tone="ok">all checks pass</Badge>
        ) : proof.pending ? (
          <Badge tone="warn">{proof.pending_reasons?.length ? `awaiting ${proof.pending_reasons.join(" and ")}` : "pending"}</Badge>
        ) : (
          <Badge tone="bad">a check failed</Badge>
        )}
        {proof.approval_source === "dev_helper" && <Badge tone="warn">approval via dev helper</Badge>}
      </div>
      {row("Order id", <Mono>{proof.order_id}</Mono>)}
      {row("Tier", <>{TIER_LABEL[proof.tier_id] ?? proof.tier_id} × {proof.quantity}</>)}
      {row(
        "Server price",
        <>
          <Mono>{usd(proof.amount_usd)}</Mono>
          {proof.base_price_usd && (
            <span className="text-faint">
              {" "}({usd(proof.base_price_usd)} − {usd(proof.discount_usd)})
            </span>
          )}
        </>,
      )}
      {row("Campaign code", proof.campaign_code ? <Mono>{proof.campaign_code}</Mono> : <span className="text-faint">none</span>)}
      {row("Approval ref", <Mono className="text-[12px]">{proof.approval_id ?? "—"} · {short(proof.approval_message_id, 14)}</Mono>)}
      {row("Linked events", <div className="flex flex-wrap gap-1">{proof.linked_seqs.map((s) => <SeqLink key={s} seq={s} />)}</div>)}
      <div className="mt-2 grid grid-cols-1 gap-x-3 gap-y-1 border-t border-line pt-2 sm:grid-cols-2">
        {Object.entries(proof.checks).map(([k, v]) => (
          <div key={k} className="flex items-center gap-1.5 text-[11px]">
            <StepIcon state={v === null ? "pending" : v ? "verified" : "blocked"} size={13} />
            <span className={v === null ? "text-warn" : v ? "text-muted" : "text-bad"}>
              {CHECK_LABEL[k] ?? k}
              {v === null && " (pending)"}
            </span>
          </div>
        ))}
      </div>
      <div className="mt-2 text-[10px] text-faint">Checks compare GET /orders, the quote, the hold and the audit log with the agent's saved state.</div>
    </div>
  );
}

// ================= Screen =================
export function CommandCenter({ s }: { s: Snapshot }) {
  const lead = s.lead;
  return (
    <div className="space-y-4">
      <Metrics s={s} />
      {!lead ? (
        <Empty title="No customer worked yet in this run">Start the agent, or run python -m dashboard.demo_run.</Empty>
      ) : (
        <div className="grid grid-cols-1 gap-4 xl:grid-cols-[1.15fr_1.15fr_1fr]">
          <div className="space-y-4">
            <Panel title="Customer journey" aside={<Mono className="text-[11px] text-faint">{lead.name} · {lead.lead_id}</Mono>}>
              <Journey lead={lead} />
            </Panel>
            <Panel title="Known facts">
              <KnownFacts facts={lead.facts} />
            </Panel>
          </div>
          <Panel title="Decision">
            <DecisionPanel lead={lead} />
          </Panel>
          <div className="space-y-4">
            <Panel title="Execution">
              <Checklist s={s} lead={lead} />
            </Panel>
            <Panel title="Proof of Sale">
              <ProofCard proof={lead.proof} />
            </Panel>
          </div>
        </div>
      )}
    </div>
  );
}
