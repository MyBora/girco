import { useEffect, useMemo, useState } from "react";
import type { Channel, Crm, CrmRow, Snapshot } from "./types";
import { TIER_LABEL } from "./labels";
import { Avatar, Badge, ChannelIcon, Empty, Icon, Mono, Panel, Stat } from "./ui";
import { usd } from "./CommandCenter";

// ---------- helpers ----------
type Tone = "ok" | "warn" | "accent" | "neutral";
const COLUMN: Record<CrmRow["column"], { tone: Tone; dot: string; text: string }> = {
  new: { tone: "neutral", dot: "bg-faint", text: "text-muted" },
  active: { tone: "accent", dot: "bg-accent", text: "text-accent" },
  waiting: { tone: "warn", dot: "bg-warn", text: "text-warn" },
  won: { tone: "ok", dot: "bg-ok", text: "text-ok" },
  handoff: { tone: "accent", dot: "bg-accent", text: "text-accent" },
  closed: { tone: "neutral", dot: "bg-line", text: "text-faint" },
};

function when(iso: string | null | undefined) {
  if (!iso) return null;
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return `${d.toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" })} · ${d.toISOString().slice(11, 16)} UTC`;
}

function amount(r: CrmRow) {
  if (r.order) return { value: usd(r.order.amount_usd), note: r.order.state === "pending_approval" ? "order · awaiting approval" : "order", won: r.order.state === "confirmed_mock" };
  if (r.quote_usd) return { value: usd(r.quote_usd), note: r.campaign ? `quote · ${r.campaign}` : "quote", won: false };
  return null;
}

function Channels({ row }: { row: CrmRow }) {
  const all: Channel[] = ["voice", "whatsapp", "email"];
  return (
    <span className="inline-flex items-center gap-1.5" title={row.opted_out ? "Do not contact" : `Allowed: ${row.allowed.join(", ") || "none"}`}>
      {all.map((c) => {
        const ok = row.allowed.includes(c);
        return (
          <span key={c} className={`relative inline-flex ${ok ? "text-muted" : "text-line"}`}>
            <ChannelIcon channel={c} size={12} />
            {!ok && <span className="absolute top-1/2 left-[-1px] h-px w-[14px] -rotate-45 bg-faint" />}
          </span>
        );
      })}
    </span>
  );
}

function Tier({ tier }: { tier: string | null }) {
  if (!tier) return null;
  return <span className="text-[11.5px] text-faint">{(TIER_LABEL[tier] ?? tier).replace(" Pass", "")}</span>;
}

// ---------- funnel ----------
function Funnel({ crm }: { crm: Crm }) {
  const k = crm.kpis;
  const steps = [
    { label: "In CRM", n: k.customers },
    { label: "Worked by the agent", n: k.worked },
    { label: "Server quote sent", n: k.quotes },
    { label: "Won", n: k.won },
  ];
  const max = Math.max(1, k.customers);
  return (
    <div>
      <ul className="space-y-3">
        {steps.map((st, i) => (
          <li key={st.label}>
            <div className="mb-1.5 flex items-baseline justify-between text-[12.5px]">
              <span className="text-muted">{st.label}</span>
              <Mono className={i === steps.length - 1 ? "text-ok" : "text-ink"}>{st.n}</Mono>
            </div>
            <div className="h-1.5 rounded-full bg-inset">
              <div className={`h-1.5 rounded-full ${i === steps.length - 1 ? "bg-ok" : "bg-accent/70"}`} style={{ width: `${(st.n / max) * 100}%` }} />
            </div>
          </li>
        ))}
      </ul>
      <div className="mt-4 border-t border-line-soft pt-3 text-[11.5px] text-faint">
        <Mono className="text-muted">{k.worked ? Math.round((k.won / k.worked) * 100) : 0}%</Mono> of worked customers won this run · mock sandbox, not a conversion forecast
      </div>
    </div>
  );
}

// ---------- board and list ----------
function Card({ row, onOpen, index }: { row: CrmRow; onOpen: () => void; index: number }) {
  const a = amount(row);
  const c = COLUMN[row.column];
  return (
    <button
      type="button"
      onClick={onOpen}
      className="rise group w-full rounded-lg bg-raised px-3 py-2.5 text-left ring-1 ring-inset ring-line-soft transition-[box-shadow,transform] hover:-translate-y-px hover:ring-accent/40"
      style={{ animationDelay: `${Math.min(index, 12) * 25}ms` }}
    >
      <div className="flex items-start gap-2.5">
        <Avatar name={row.name} size={28} tone={c.tone} />
        <div className="min-w-0 flex-1">
          <div className="flex items-baseline justify-between gap-2">
            <span className="truncate text-[13px] text-ink">{row.name ?? row.lead_id}</span>
            {a && (
              <Mono
                title={a.note}
                className={`shrink-0 text-[12.5px] ${a.won ? "text-ok" : row.order?.state === "pending_approval" ? "text-warn" : "text-muted"}`}
              >
                {a.value}
              </Mono>
            )}
          </div>
          <div className="mt-0.5 flex items-center gap-2">
            <Tier tier={row.tier} />
            <span className="h-2.5 w-px bg-line" />
            <Channels row={row} />
            {a && !a.won && <span className="ml-auto text-[10.5px] text-faint">{row.order ? "order" : "quote"}</span>}
          </div>
        </div>
      </div>
      <div className="mt-2 flex items-center gap-1.5 text-[11.5px]">
        <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${c.dot}`} />
        <span className={`truncate ${c.text}`}>{row.status}</span>
        {row.eligibility && row.eligibility !== "requested" && (
          <span className={`ml-auto shrink-0 whitespace-nowrap text-[10.5px] ${row.eligibility === "approved" ? "text-ok" : row.eligibility === "rejected" ? "text-faint" : "text-warn"}`}>
            eligibility {row.eligibility}
          </span>
        )}
      </div>
      {row.next && row.next !== "—" && <div className="mt-1 line-clamp-2 pl-3 text-[11.5px] leading-snug text-faint">{row.next}</div>}
    </button>
  );
}

function Board({ crm, rows, open }: { crm: Crm; rows: CrmRow[]; open: (id: string) => void }) {
  return (
    <div className="overflow-x-auto pb-1">
      <div className="grid min-w-[1320px] grid-cols-6 gap-3">
        {crm.columns.map((col) => {
          const items = rows.filter((r) => r.column === col.id).sort((x, y) => y.last_seq - x.last_seq);
          const c = COLUMN[col.id];
          return (
            <div key={col.id} className="min-w-0 rounded-xl bg-inset/60 p-2 ring-1 ring-inset ring-line-soft">
              <div className="mb-2 flex items-center justify-between px-1.5 pt-1">
                <span className="flex items-center gap-2 text-[12px] font-medium text-muted">
                  <span className={`h-1.5 w-1.5 rounded-full ${c.dot}`} />
                  {col.label}
                </span>
                <Mono className="rounded-full bg-raised px-1.5 text-[11px] text-faint ring-1 ring-inset ring-line-soft">{items.length}</Mono>
              </div>
              <div className="space-y-2">
                {items.map((r, i) => (
                  <Card key={r.lead_id} row={r} index={i} onOpen={() => open(r.lead_id)} />
                ))}
                {items.length === 0 && <div className="px-2 py-6 text-center text-[11.5px] text-faint">Empty</div>}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

type SortKey = "name" | "status" | "tier" | "value" | "last";
function List({ rows, open }: { rows: CrmRow[]; open: (id: string) => void }) {
  const [sort, setSort] = useState<SortKey>("last");
  const sorted = useMemo(() => {
    const val = (r: CrmRow) => Number(r.order?.amount_usd ?? r.quote_usd ?? 0);
    const by: Record<SortKey, (a: CrmRow, b: CrmRow) => number> = {
      name: (a, b) => (a.name ?? "").localeCompare(b.name ?? ""),
      status: (a, b) => a.status.localeCompare(b.status),
      tier: (a, b) => (a.tier ?? "").localeCompare(b.tier ?? ""),
      value: (a, b) => val(b) - val(a),
      last: (a, b) => b.last_seq - a.last_seq,
    };
    return [...rows].sort(by[sort]);
  }, [rows, sort]);
  const th = (k: SortKey, label: string) => (
    <th className="px-3 py-2 font-medium">
      <button type="button" onClick={() => setSort(k)} className={sort === k ? "text-accent" : "hover:text-muted"}>
        {label}
        {sort === k && " ↓"}
      </button>
    </th>
  );
  return (
    <div className="overflow-x-auto rounded-lg ring-1 ring-inset ring-line-soft">
      <table className="w-full text-left text-[12.5px]">
        <thead className="bg-inset">
          <tr className="label">
            {th("name", "Customer")}
            {th("status", "Status")}
            {th("tier", "Ticket")}
            <th className="px-3 py-2 font-medium">Budget</th>
            {th("value", "Quote / order")}
            <th className="px-3 py-2 font-medium">Channels</th>
            <th className="px-3 py-2 font-medium">Next step</th>
            {th("last", "Last event")}
          </tr>
        </thead>
        <tbody>
          {sorted.map((r) => {
            const a = amount(r);
            const c = COLUMN[r.column];
            return (
              <tr key={r.lead_id} onClick={() => open(r.lead_id)} className="cursor-pointer border-t border-line-soft align-middle transition-colors hover:bg-raised">
                <td className="px-3 py-2.5">
                  <div className="flex items-center gap-2.5">
                    <Avatar name={r.name} size={26} tone={c.tone} />
                    <div>
                      <div className="text-ink">{r.name}</div>
                      <div className="num text-[11px] text-faint">
                        {r.lead_id}
                        {r.city && ` · ${r.city}`}
                      </div>
                    </div>
                  </div>
                </td>
                <td className="px-3 py-2.5">
                  <span className="inline-flex items-center gap-1.5">
                    <span className={`h-1.5 w-1.5 rounded-full ${c.dot}`} />
                    <span className={c.text}>{r.status}</span>
                  </span>
                </td>
                <td className="px-3 py-2.5 text-muted">{r.tier ? TIER_LABEL[r.tier] ?? r.tier : "—"}</td>
                <td className="num px-3 py-2.5 text-muted">{usd(r.budget_usd)}</td>
                <td className="px-3 py-2.5">{a ? <Mono className={a.won ? "text-ok" : "text-ink"}>{a.value}</Mono> : <span className="text-faint">—</span>}</td>
                <td className="px-3 py-2.5">
                  <Channels row={r} />
                </td>
                <td className="max-w-[280px] px-3 py-2.5 text-faint">{r.next}</td>
                <td className="num px-3 py-2.5 text-faint">{r.last_seq ? `#${r.last_seq}` : "—"}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

// ---------- tasks and drawer ----------
function Tasks({ crm, open }: { crm: Crm; open: (id: string) => void }) {
  return (
    <Panel title="Tasks" subtitle="Handoffs first, then customers waiting on someone" aside={<Mono className="text-[11px] text-faint">{crm.tasks.length}</Mono>}>
      {crm.tasks.length === 0 ? (
        <Empty title="Nothing waiting" />
      ) : (
        <ul className="-mx-2 grid grid-cols-1 gap-x-4 md:grid-cols-2">
          {crm.tasks.map((t) => (
            <li key={t.lead_id}>
              <button type="button" onClick={() => open(t.lead_id)} className="flex w-full items-start gap-2.5 rounded-md border-b border-line-soft px-2 py-2.5 text-left transition-colors hover:bg-raised">
                <Avatar name={t.name} size={24} tone={t.kind === "handoff" ? "accent" : "warn"} />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate text-[12.5px] text-ink">{t.name}</span>
                    <Badge tone={t.kind === "handoff" ? "accent" : "warn"}>{t.kind === "handoff" ? "Human" : "Waiting"}</Badge>
                  </div>
                  <div className="mt-0.5 text-[11.5px] text-faint">{t.text}</div>
                  {t.due_at && <div className="num mt-0.5 text-[10.5px] text-faint">due {when(t.due_at)}</div>}
                </div>
              </button>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

const ACTIVITY_LABEL: Record<string, string> = { call_summary: "Call summary", touchpoint: "Touchpoint", follow_up_task: "Follow-up task" };

function Drawer({ row, close, openJourney }: { row: CrmRow; close: () => void; openJourney: (present: boolean) => void }) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && close();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [close]);
  const a = amount(row);
  const c = COLUMN[row.column];
  const facts: [string, React.ReactNode][] = [
    ["Ticket", row.tier ? TIER_LABEL[row.tier] ?? row.tier : "—"],
    ["Budget", <Mono>{usd(row.budget_usd)}</Mono>],
    ["Quote / order", a ? <><Mono className={a.won ? "text-ok" : "text-ink"}>{a.value}</Mono> <span className="text-faint">· {a.note}</span></> : "—"],
    ["Eligibility", row.eligibility ?? (row.tier === "pass_student" || row.tier === "pass_investor" ? "not requested yet" : "not needed")],
    ["Channels", <Channels row={row} />],
    ["CRM stage", <Mono>{row.deal_stage ?? "—"}</Mono>],
    ["Language", <Mono>{row.language ?? "—"}</Mono>],
    ["Location", row.city ? `${row.city}, ${row.country}` : "—"],
    ["Intent score", row.intent != null ? <Mono>{row.intent}</Mono> : "—"],
    ["Key objection", row.key_objection ?? "—"],
    ["Agent stage", <><Mono>{row.stage ?? "not started"}</Mono>{row.terminal && <span className="text-warn"> · {row.terminal}</span>}</>],
  ];
  return (
    <div className="fixed inset-0 z-40 flex justify-end" role="dialog" aria-label={`CRM record ${row.lead_id}`}>
      <button type="button" aria-label="Close" onClick={close} className="absolute inset-0 bg-bg/75" />
      <aside className="rise relative h-full w-full max-w-[500px] overflow-y-auto border-l border-line bg-surface">
        <div className="sticky top-0 z-10 flex items-start justify-between gap-3 border-b border-line-soft bg-surface px-6 py-5">
          <div className="flex items-center gap-3">
            <Avatar name={row.name} size={44} tone={c.tone} />
            <div>
              <div className="text-[18px] font-medium tracking-[-0.01em] text-ink">{row.name}</div>
              <div className="num text-[11.5px] text-faint">
                {row.lead_id}
                {row.segment && ` · ${row.segment}`}
              </div>
            </div>
          </div>
          <button type="button" onClick={close} className="rounded-md px-2 py-1 text-[11px] text-faint ring-1 ring-inset ring-line hover:text-ink">
            Esc
          </button>
        </div>
        <div className="px-6 py-5">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={c.tone}>{row.status}</Badge>
            {row.handoff && <Badge tone="accent">handoff</Badge>}
            {row.pending_crm > 0 && <Badge tone="warn">{row.pending_crm} CRM writes pending</Badge>}
          </div>
          <div className="mt-4 rounded-lg bg-raised px-4 py-3 ring-1 ring-inset ring-line-soft">
            <div className="label">Next step</div>
            <div className="mt-1 text-[13px] text-ink">{row.next || "—"}</div>
            {row.due_at && <div className="num mt-1 text-[11px] text-faint">due {when(row.due_at)}</div>}
          </div>
          <div className="mt-4 flex gap-2">
            <button type="button" onClick={() => openJourney(false)} className="inline-flex items-center gap-1.5 rounded-md bg-accent-strong px-3 py-1.5 text-[12.5px] font-medium text-white transition-colors hover:bg-accent">
              Open journey <Icon.arrow size={12} />
            </button>
            <button type="button" onClick={() => openJourney(true)} className="rounded-md px-3 py-1.5 text-[12.5px] text-muted ring-1 ring-inset ring-line transition-colors hover:text-ink">
              Present this customer
            </button>
          </div>
          <dl className="mt-6 divide-y divide-line-soft">
            {facts.map(([k, v]) => (
              <div key={k} className="grid grid-cols-[120px_1fr] gap-3 py-2 text-[12.5px]">
                <dt className="text-faint">{k}</dt>
                <dd className="min-w-0 break-words text-muted">{v}</dd>
              </div>
            ))}
          </dl>
          <div className="label mt-7 mb-3">CRM activity</div>
          {row.activities.length === 0 ? (
            <p className="text-[12px] text-faint">No CRM activity written in this run.</p>
          ) : (
            <ol className="relative space-y-4 border-l border-line pl-5">
              {[...row.activities].reverse().map((act, i) => (
                <li key={i} className="relative">
                  <span className={`absolute top-1.5 -left-[24.5px] h-2 w-2 rounded-full ring-4 ring-surface ${act.type === "follow_up_task" ? "bg-accent" : act.synced ? "bg-faint" : "bg-warn"}`} />
                  <div className="flex flex-wrap items-center gap-2 text-[11px] text-faint">
                    <span className="font-medium text-muted">{ACTIVITY_LABEL[act.type] ?? act.type}</span>
                    {act.sequence != null && <Mono>#{act.sequence}</Mono>}
                    {!act.synced && <Badge tone="warn">not yet sent</Badge>}
                    {act.due_at && <span>due {when(act.due_at)}</span>}
                  </div>
                  <p className="mt-1 whitespace-pre-wrap break-words text-[12.5px] leading-relaxed text-ink/90">{act.summary}</p>
                </li>
              ))}
            </ol>
          )}
          <p className="mt-6 text-[10.5px] text-faint">Agent-written CRM text is shown as recorded (Turkish). Status from the team's crm_view.status().</p>
        </div>
      </aside>
    </div>
  );
}

// ---------- screen ----------
export function CrmScreen({ s, openLead }: { s: Snapshot; openLead: (id: string, present: boolean) => void }) {
  const crm = s.crm;
  const [view, setView] = useState<"board" | "list">("board");
  const [q, setQ] = useState("");
  const [tier, setTier] = useState("");
  // ?open=lead_012 opens that customer's CRM card (shareable link).
  const [openId, setOpenId] = useState<string | null>(() => new URLSearchParams(window.location.search).get("open"));
  if (!crm) return <Empty title="No CRM data in this snapshot" />;
  const k = crm.kpis;
  const rows = crm.rows.filter(
    (r) => (!tier || r.tier === tier) && (!q || `${r.name} ${r.lead_id} ${r.city ?? ""} ${r.status} ${r.next}`.toLowerCase().includes(q.toLowerCase())),
  );
  const open = crm.rows.find((r) => r.lead_id === openId) ?? null;
  const control = "rounded-md bg-raised px-2.5 py-1.5 text-[12px] text-ink ring-1 ring-inset ring-line focus:outline-none";
  const waiting = k.eligibility_review + k.awaiting_approval;

  return (
    <div className="space-y-5">
      <section className="rise grid grid-cols-2 gap-y-5 rounded-xl border border-line bg-surface px-5 py-4 md:grid-cols-4 xl:grid-cols-7 xl:divide-x xl:divide-line-soft">
        <div className="xl:pr-5">
          <Stat label="Customers" value={k.customers} sub="in the CRM" />
        </div>
        <div className="xl:px-5">
          <Stat label="Worked" value={k.worked} sub="contacted by the agent" />
        </div>
        <div className="xl:px-5">
          <Stat label="Quotes sent" value={k.quotes} sub="server-priced" />
        </div>
        <div className="xl:px-5">
          <Stat label="Won" value={k.won} sub="confirmed orders" tone="ok" />
        </div>
        <div className="xl:px-5">
          <Stat label="Revenue" value={usd(k.revenue_usd)} sub="mock · nothing charged" tone="ok" />
        </div>
        <div className="xl:px-5">
          <Stat label="Waiting" value={waiting} tone={waiting ? "warn" : undefined} sub={`${k.eligibility_review} eligibility · ${k.awaiting_approval} order approval`} />
        </div>
        <div className="xl:pl-5">
          <Stat label="Human handoff" value={k.handoffs} tone={k.handoffs ? "accent" : undefined} sub={`${k.do_not_contact} do-not-contact`} />
        </div>
      </section>

      <div className="space-y-5">
        <Panel
          title="Pipeline"
          subtitle="Every customer, grouped by the team's CRM status"
          aside={
            <div className="flex flex-wrap items-center gap-2">
              <label className={`${control} flex w-56 items-center gap-2`}>
                <Icon.search size={12} className="text-faint" />
                <input className="w-full bg-transparent placeholder:text-faint focus:outline-none" placeholder="Search customer, city, step" value={q} onChange={(e) => setQ(e.target.value)} />
              </label>
              <select className={control} value={tier} onChange={(e) => setTier(e.target.value)}>
                <option value="">All tickets</option>
                {Object.entries(TIER_LABEL).map(([id, label]) => (
                  <option key={id} value={id}>
                    {label}
                  </option>
                ))}
              </select>
              <div className="flex overflow-hidden rounded-md ring-1 ring-inset ring-line">
                {(["board", "list"] as const).map((v) => (
                  <button key={v} type="button" onClick={() => setView(v)} className={`px-3 py-1.5 text-[12px] transition-colors ${view === v ? "bg-raised text-ink" : "text-faint hover:text-ink"}`}>
                    {v === "board" ? "Board" : "List"}
                  </button>
                ))}
              </div>
            </div>
          }
        >
          {rows.length === 0 ? <Empty title="No customer matches" /> : view === "board" ? <Board crm={crm} rows={rows} open={setOpenId} /> : <List rows={rows} open={setOpenId} />}
        </Panel>
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-[1.4fr_1fr]">
          <Tasks crm={crm} open={setOpenId} />
          <Panel title="Funnel" subtitle="This run" style={{ animationDelay: "60ms" }}>
            <Funnel crm={crm} />
          </Panel>
        </div>
      </div>
      <p className="text-[11px] text-faint">{crm.source}</p>
      {open && <Drawer row={open} close={() => setOpenId(null)} openJourney={(present) => openLead(open.lead_id, present)} />}
    </div>
  );
}
