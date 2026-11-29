import { useContext, useEffect, useMemo, useRef, useState } from "react";
import type { Blocker, Candidate, Execution, Facts, JourneyItem, LeadView, Proof, Snapshot } from "./types";
import { ACT_LABEL, CHECK_LABEL, TIER_LABEL } from "./labels";
import { Avatar, Badge, ChannelIcon, ChannelTag, Empty, FocusContext, Icon, Mono, Panel, SeqLink, Stat, StepIcon, short, utcTime, type StepState } from "./ui";
import { useNow } from "./data";

export function usd(v: string | number | null | undefined) {
  if (v === null || v === undefined || v === "") return "—";
  const n = Number(v);
  return Number.isFinite(n) ? `$${n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}` : String(v);
}

// ================= Run summary =================
export function Metrics({ s }: { s: Snapshot }) {
  const m = s.metrics;
  const score = s.scores.filter((x) => !x.error).at(-1);
  const lab = (s.hosted_lab ?? []).at(-1);
  return (
    <section className="rise grid grid-cols-2 gap-y-5 rounded-xl border border-line bg-surface px-5 py-4 md:grid-cols-5 md:divide-x md:divide-line-soft">
      <div className="md:pr-5">
        <Stat
          label="Confirmed orders"
          value={m.confirmed_orders}
          sub={
            <>
              GET /orders · agent {m.agent_matches_sandbox ? <span className="text-ok">matches</span> : <span className="text-bad">mismatch</span>}
            </>
          }
        />
      </div>
      <div className="md:px-5">
        <Stat label="Mock revenue" value={usd(m.revenue_usd)} sub="confirmed only · nothing charged" tone={Number(m.revenue_usd) > 0 ? "ok" : undefined} />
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
              audit log · after opt-out <Mono className={m.contacts_after_optout ? "text-bad" : "text-ok"}>{m.contacts_after_optout}</Mono>
            </>
          }
        />
      </div>
      <div className="md:pl-5">
        {score ? (
          <Stat label="Official score" value={<span className="text-[18px]">{score.round}</span>} sub="see Scoreboard" />
        ) : lab ? (
          <Stat label="Official score" value={`${lab.passed}/${lab.total}`} sub={<>Agent Testing Lab{lab.task_success_pct != null && <> · {lab.task_success_pct}% task success</>}</>} />
        ) : (
          <Stat label="Official score" value="—" tone="faint" sub="no Lab run recorded yet" />
        )}
      </div>
    </section>
  );
}

// ================= Customer header =================
function channelPath(journey: JourneyItem[]) {
  const path: string[] = [];
  for (const j of journey) if (j.kind === "customer" && j.channel && path[path.length - 1] !== j.channel) path.push(j.channel);
  return path;
}

function stageTone(lead: LeadView): "ok" | "warn" | "accent" | "neutral" {
  if (lead.proof?.verified) return "ok";
  if (lead.terminal || lead.handoff || lead.proof?.pending) return "warn";
  if (lead.stage === "start") return "neutral";
  return "accent";
}

export function CustomerHeader({ lead, large = false }: { lead: LeadView; large?: boolean }) {
  const tier = lead.facts.interested_tier;
  const path = channelPath(lead.journey);
  return (
    <div className={`rise flex flex-wrap items-center gap-x-5 gap-y-3 ${large ? "" : "rounded-xl border border-line bg-surface px-5 py-3.5"}`}>
      <div className="flex items-center gap-3">
        <Avatar name={lead.name} size={large ? 44 : 36} tone={stageTone(lead)} />
        <div>
          <div className={`${large ? "text-[22px]" : "text-[15px]"} font-medium tracking-[-0.01em] text-ink`}>{lead.name ?? lead.lead_id}</div>
          <div className="num text-[11.5px] text-faint">
            {lead.lead_id}
            {lead.facts.role && ` · ${lead.facts.role.value}`}
            {lead.facts.startup && ` · ${lead.facts.startup}`}
          </div>
        </div>
      </div>
      <Badge tone={stageTone(lead)} className={large ? "px-3 py-1 text-[14px]" : ""}>
        {lead.stage_label}
      </Badge>
      {tier && <Badge className={large ? "px-3 py-1 text-[14px]" : ""}>{TIER_LABEL[tier] ?? tier}</Badge>}
      {path.length > 0 && (
        <div className="flex items-center gap-1.5 text-faint">
          {path.map((c, i) => (
            <span key={i} className="flex items-center gap-1.5">
              {i > 0 && <Icon.arrow size={11} />}
              <ChannelTag channel={c as never} size={large ? "lg" : "sm"} />
            </span>
          ))}
        </div>
      )}
      {lead.facts.budget && (
        <div className="ml-auto text-right">
          <div className="label">Budget</div>
          <Mono className="text-[13px] text-muted">{usd(lead.facts.budget.usd)}</Mono>
        </div>
      )}
    </div>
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

export function Journey({ lead, large = false }: { lead: LeadView; large?: boolean }) {
  const { focused } = useContext(FocusContext);
  const notes = useMemo(() => customerNotes(lead), [lead]);
  const refs = useRef(new Map<number, HTMLLIElement>());
  // Messages that arrive after the first render get a brief highlight, so the audience sees what is new.
  const seen = useRef<Set<string> | null>(null);
  const keys = lead.journey.map((j, i) => `${lead.lead_id}-${j.seq}-${j.sub}-${j.kind}-${i}`);
  const fresh = new Set(seen.current ? keys.filter((k) => !seen.current!.has(k)) : []);
  useEffect(() => {
    seen.current = new Set(keys);
  });
  useEffect(() => {
    if (focused != null) refs.current.get(focused)?.scrollIntoView({ block: "center", behavior: "smooth" });
  }, [focused]);
  // Presentation mode follows the newest message. Instant scroll: a smooth one can be cut short by the next poll.
  const listRef = useRef<HTMLOListElement>(null);
  const pinned = useRef(true); // panel view: follow new messages only while the reader is at the bottom
  const count = lead.journey.length;
  useEffect(() => {
    if (focused != null) return;
    if (large) listRef.current?.lastElementChild?.scrollIntoView({ block: "end" });
    else if (listRef.current && pinned.current) listRef.current.scrollTop = listRef.current.scrollHeight;
  }, [large, count, focused]);
  const onScroll = (e: React.UIEvent<HTMLOListElement>) => {
    const el = e.currentTarget;
    pinned.current = el.scrollHeight - el.scrollTop - el.clientHeight < 40;
  };
  if (!lead.journey.length) return <Empty title="No contact yet">The agent has not contacted this customer.</Empty>;

  const text = large ? "text-[19px] leading-[1.45]" : "text-[13px] leading-relaxed";
  return (
    <ol ref={listRef} onScroll={large ? undefined : onScroll} className={`space-y-3 ${large ? "" : "max-h-[560px] overflow-y-auto pr-1"}`}>
      {lead.journey.map((j, idx) => {
        const key = keys[idx];
        const isNew = fresh.has(key) ? "landed" : "";
        const flash = focused != null && focused === j.seq ? "flash" : "";
        const setRef = (el: HTMLLIElement | null) => {
          if (el && j.seq != null && !refs.current.has(j.seq)) refs.current.set(j.seq, el);
        };
        if (j.kind === "system")
          return (
            <li key={key} ref={setRef} className={`flex items-center gap-3 py-1 text-[11.5px] text-faint ${flash}`}>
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
        return (
          <li key={key} ref={setRef} className={`flex ${isAgent ? "justify-end" : "justify-start"}`}>
            <div className={`max-w-[90%] ${isAgent ? "items-end text-right" : ""} flex flex-col`}>
              <div className={`mb-1 flex flex-wrap items-center gap-1.5 ${large ? "text-[13px]" : "text-[11px]"} text-faint ${isAgent ? "justify-end" : ""}`}>
                <span className={`font-medium ${isCustomer ? "text-muted" : isAgent ? "text-accent" : "text-faint"}`}>
                  {isCustomer ? "Customer" : isAgent ? "ATLAS" : "Non-customer sender"}
                </span>
                {j.channel && <ChannelIcon channel={j.channel} size={large ? 13 : 11} />}
                <Mono>#{j.seq}</Mono>
                {isAgent && j.act && <span className="text-faint">· {ACT_LABEL[j.act] ?? j.act}</span>}
              </div>
              <div
                className={`whitespace-pre-wrap break-words px-3.5 py-2.5 text-left ${text} ${isNew} ${flash} ${
                  isCustomer
                    ? "rounded-2xl rounded-tl-md bg-raised text-ink ring-1 ring-inset ring-line-soft"
                    : isAgent
                      ? "rounded-2xl rounded-tr-md bg-accent/[0.07] text-ink/90 ring-1 ring-inset ring-accent/15"
                      : "rounded-2xl border border-dashed border-line text-muted"
                }`}
              >
                {j.text ?? <span className="text-faint">text not recorded</span>}
              </div>
              {(tags.length > 0 || (j.recap ?? []).length > 0 || j.status === "failed") && (
                <div className={`mt-1.5 flex flex-wrap gap-1 ${isAgent ? "justify-end" : ""}`}>
                  {tags.map((t) => (
                    <Badge key={t} className={large ? "px-2.5 py-1 text-[13px]" : ""}>
                      {t}
                    </Badge>
                  ))}
                  {(j.recap ?? []).map((t) => (
                    <Badge key={t} tone="accent" className={large ? "px-2.5 py-1 text-[13px]" : ""}>
                      recaps {t === "travel" ? "trip-cost" : "investor-meeting"} answer · no re-ask
                    </Badge>
                  ))}
                  {j.status === "failed" && (
                    <Badge tone="warn" className={large ? "px-2.5 py-1 text-[13px]" : ""}>
                      delivery failed
                    </Badge>
                  )}
                </div>
              )}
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
        <Mono className="text-muted">{facts.language.conversation ?? "—"}</Mono>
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

function CandidateRow({ c, selected, reason }: { c: Candidate; selected: boolean; reason: string }) {
  return (
    <li className={`flex items-start gap-3 rounded-lg px-3 py-2 ${selected ? "bg-accent/[0.07] ring-1 ring-inset ring-accent/30" : ""}`}>
      <span className="mt-0.5">{c.allowed ? <StepIcon state="verified" size={16} /> : <StepIcon state="na" size={16} />}</span>
      <div className="min-w-0 flex-1">
        <div className={`text-[13px] ${selected ? "font-medium text-ink" : "text-muted"}`}>{c.label}</div>
        {selected && reason.slice(0, 5).toLowerCase() !== c.label.slice(0, 5).toLowerCase() && <div className="mt-0.5 text-[12px] text-muted">{reason}</div>}
        {c.note && !selected && <div className="mt-0.5 text-[11.5px] text-faint">{c.note}</div>}
      </div>
      {selected ? <Badge tone="accent">Selected</Badge> : <span className="pt-0.5 text-[11.5px] text-faint">allowed · not chosen</span>}
    </li>
  );
}

export function DecisionPanel({ lead }: { lead: LeadView }) {
  const d = lead.decision;
  const [showBlocked, setShowBlocked] = useState(false);
  const cands = d.candidates ?? [];
  const open = cands.filter((c) => c.allowed || d.selected === c.id);
  const blocked = cands.filter((c) => !c.allowed && d.selected !== c.id);
  const byRule = new Map<string, Candidate[]>();
  blocked.forEach((c) => byRule.set(c.rule ?? "blocked", [...(byRule.get(c.rule ?? "blocked") ?? []), c]));

  return (
    <div className="space-y-6">
      <div>
        <div className="label mb-2">What could block the purchase</div>
        <ul className="divide-y divide-line-soft">
          {lead.blockers.map((b) => {
            const tone = blockerTone(b);
            return (
              <li key={b.id} className="flex items-start gap-3 py-2">
                <span className={`mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full ${tone === "warn" ? "bg-warn" : tone === "ok" ? "bg-ok" : "bg-line"}`} />
                <div className="min-w-0 flex-1">
                  <div className={`text-[13px] ${tone === "neutral" ? "text-faint" : "text-ink"}`}>{b.label}</div>
                  {b.detail && <div className="mt-0.5 text-[11.5px] text-faint">{b.detail}</div>}
                </div>
                <div className="flex flex-wrap items-center justify-end gap-1 text-[11.5px]">
                  <span className={tone === "warn" ? "text-warn" : tone === "ok" ? "text-ok" : "text-faint"}>{b.status}</span>
                  {b.source && (
                    <>
                      <SeqLink seq={b.source.raised_seq} />
                      <Icon.arrow size={10} className="text-faint" />
                      <SeqLink seq={b.source.answered_seq} />
                    </>
                  )}
                </div>
              </li>
            );
          })}
        </ul>
      </div>

      <div>
        <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2">
          <span className="label">Next action · checked by the agent's rule gate</span>
          <Mono className="text-[11px] text-faint">{lead.stage}</Mono>
        </div>
        {d.candidates ? (
          <>
            <ul className="space-y-1">
              {open.map((c) => (
                <CandidateRow key={c.id} c={c} selected={d.selected === c.id} reason={d.reason} />
              ))}
            </ul>
            {!d.selected && (
              <div className="mt-2 rounded-lg bg-raised px-3 py-2.5 text-[12.5px] text-ink ring-1 ring-inset ring-line">{d.reason}</div>
            )}
            {[...byRule.entries()].map(([rule, list]) => (
              <div key={rule} className="mt-2 rounded-lg px-3 py-2.5 ring-1 ring-inset ring-bad/20">
                <button type="button" onClick={() => setShowBlocked((v) => !v)} className="flex w-full items-start gap-3 text-left">
                  <span className="mt-0.5">
                    <StepIcon state="blocked" size={16} />
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="text-[13px] text-ink">
                      {list.length} {list.length === 1 ? "action" : "actions"} blocked by rule
                    </span>
                    <Mono className="ml-2 text-[12px] text-bad">{rule}</Mono>
                    {showBlocked && <span className="mt-1 block text-[12px] text-faint">{list.map((c) => c.label).join(" · ")}</span>}
                  </span>
                  <span className="pt-0.5 text-[11.5px] text-faint">{showBlocked ? "hide" : "show"}</span>
                </button>
              </div>
            ))}
          </>
        ) : (
          <Empty title="Rule check unavailable">The CRM lead record could not be read from the sandbox.</Empty>
        )}
        {lead.proof && (
          <p className="mt-3 text-[11.5px] leading-relaxed text-muted">
            Once an order exists the rule gate refuses every further sales write for this customer. That refusal is what makes a second order impossible.
          </p>
        )}
      </div>

      <div>
        <div className="label mb-2">Path taken</div>
        <ol className="flex flex-wrap items-center gap-1">
          {d.path.map((p, i) => (
            <li key={i} className="flex items-center gap-1">
              {i > 0 && <Icon.arrow size={10} className="text-line" />}
              <span
                title={p.label}
                className={`num rounded-md px-1.5 py-0.5 text-[11px] ring-1 ring-inset ${
                  p.stage === "done" ? "bg-ok/10 text-ok ring-ok/25" : p.stage === "stopped" ? "bg-warn/10 text-warn ring-warn/25" : "text-muted ring-line"
                }`}
              >
                {p.stage}
              </span>
            </li>
          ))}
        </ol>
        {lead.terminal && <div className="mt-2 text-[12px] text-warn">Stopped: {lead.terminal}</div>}
        {lead.handoff && <div className="mt-2 text-[12px] text-accent">Human handoff: {lead.handoff}</div>}
        <div className="mt-3 text-[11.5px] text-faint">
          <Mono className="text-muted">{d.executed.filter((w) => w.dispatched).length}</Mono> sandbox writes passed the rule gate and were sent
          {d.executed.some((w) => !w.dispatched) && (
            <>
              {" · "}
              <Mono className="text-muted">{d.executed.filter((w) => !w.dispatched).length}</Mono> prepared but not sent
            </>
          )}
          . Gate run read-only at sandbox clock <Mono>{utcTime(d.evaluated_at)}</Mono>.
        </div>
      </div>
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
        <div className="mb-4 rounded-lg bg-warn/[0.07] px-3 py-2 text-[12px] text-warn ring-1 ring-inset ring-warn/25">Journey stopped: {lead.terminal}</div>
      )}
      <ol>
        <Step
          large={large}
          title="Consent check"
          state={ex.consent.audit_for_lead > 0 ? "blocked" : ex.consent.email_allowed ? "verified" : ex.consent.email_allowed === false ? "na" : "todo"}
        >
          Email {ex.consent.email_allowed ? "permitted" : "not permitted"} · <Mono>{ex.consent.audit_for_lead}</Mono> audit entries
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
                Until <Mono>{utcTime(ex.hold.expires_at)}</Mono>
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
              Deal stage <Mono className="text-ink">{ex.crm.deal_stage ?? "—"}</Mono>
              {ex.crm.record_synced != null && <> · sale record {ex.crm.record_synced ? "synced" : "pending"}</>}
              {ex.crm.pending_records > 0 && <> · <Mono>{ex.crm.pending_records}</Mono> waiting</>}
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
export function ProofCard({ proof, large = false }: { proof: Proof | null; large?: boolean }) {
  if (!proof) return <Empty title="No order for this customer yet">Proof of Sale appears when GET /orders shows an order.</Empty>;
  const checks = Object.entries(proof.checks);
  const passed = checks.filter(([, v]) => v === true).length;
  return (
    <div>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <div className={`num ${large ? "text-[40px]" : "text-[30px]"} leading-none tracking-[-0.02em] ${proof.verified ? "text-ok" : "text-ink"}`}>{usd(proof.amount_usd)}</div>
          <div className="mt-2 text-[12px] text-faint">
            {TIER_LABEL[proof.tier_id] ?? proof.tier_id} × {proof.quantity}
            {proof.base_price_usd && proof.discount_usd && Number(proof.discount_usd) > 0 && (
              <>
                {" "}· {usd(proof.base_price_usd)} − {usd(proof.discount_usd)}
              </>
            )}
            {proof.campaign_code && <> · <Mono className="text-muted">{proof.campaign_code}</Mono></>}
          </div>
        </div>
        <div className="flex flex-col items-end gap-1.5">
          {proof.verified ? (
            <Badge tone="ok">
              <Icon.check size={11} /> All {checks.length} checks pass
            </Badge>
          ) : proof.pending ? (
            <Badge tone="warn">{proof.pending_reasons?.length ? `Awaiting ${proof.pending_reasons.join(" and ")}` : "Pending"}</Badge>
          ) : (
            <Badge tone="bad">A check failed</Badge>
          )}
          {proof.approval_source === "dev_helper" && <Badge tone="warn">approval via dev helper</Badge>}
        </div>
      </div>

      <dl className="mt-4 grid grid-cols-[110px_1fr] gap-x-3 gap-y-2 text-[12.5px]">
        <dt className="label pt-0.5">Order</dt>
        <dd className="num min-w-0 break-all text-ink">{proof.order_id}</dd>
        <dt className="label pt-0.5">Approval</dt>
        <dd className="num min-w-0 break-all text-muted">
          {proof.approval_id ?? "—"} <span className="text-faint">· {short(proof.approval_message_id, 14)}</span>
        </dd>
        <dt className="label pt-0.5">Evidence</dt>
        <dd className="flex flex-wrap gap-1">{proof.linked_seqs.map((s) => <SeqLink key={s} seq={s} />)}</dd>
      </dl>

      <div className="mt-4 border-t border-line-soft pt-3">
        <div className="mb-2 flex items-center justify-between">
          <span className="label">Checks</span>
          <Mono className="text-[11px] text-faint">
            {passed}/{checks.length}
          </Mono>
        </div>
        <ul className="grid grid-cols-1 gap-x-4 gap-y-1.5 sm:grid-cols-2">
          {checks.map(([k, v]) => (
            <li key={k} className="flex items-center gap-2 text-[12px]">
              <StepIcon state={v === null ? "pending" : v ? "verified" : "blocked"} size={14} />
              <span className={v === null ? "text-warn" : v ? "text-muted" : "text-bad"}>
                {CHECK_LABEL[k] ?? k}
                {v === null && " · pending"}
              </span>
            </li>
          ))}
        </ul>
      </div>
      <div className="mt-3 text-[11px] text-faint">Compares GET /orders, the quote, the hold and the audit log with the agent's saved state.</div>
    </div>
  );
}

// ================= Screen =================
export function CommandCenter({ s }: { s: Snapshot }) {
  const lead = s.lead;
  return (
    <div className="space-y-5">
      <Metrics s={s} />
      {!lead ? (
        <Empty title="No customer worked yet in this run">Start the agent, or run python -m dashboard.demo_run.</Empty>
      ) : (
        <>
          <CustomerHeader lead={lead} />
          <div className="grid grid-cols-1 gap-5 xl:grid-cols-[1.2fr_1.05fr_1fr]">
            <div className="space-y-5">
              <Panel title="Conversation" subtitle="Voice, WhatsApp and email in one thread">
                <Journey lead={lead} />
              </Panel>
              <Panel title="Known facts" subtitle="What the agent knows, and where it learned it">
                <KnownFacts facts={lead.facts} />
              </Panel>
            </div>
            <Panel title="Decision" subtitle="Blockers, the agent's next action and the rules behind it" style={{ animationDelay: "60ms" }}>
              <DecisionPanel lead={lead} />
            </Panel>
            <div className="space-y-5">
              <Panel title="Execution" subtitle="Each step verified against sandbox state" style={{ animationDelay: "120ms" }}>
                <Checklist s={s} lead={lead} />
              </Panel>
              <Panel title="Proof of Sale" style={{ animationDelay: "180ms" }}>
                <ProofCard proof={lead.proof} />
              </Panel>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
