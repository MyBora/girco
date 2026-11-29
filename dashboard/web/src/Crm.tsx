import { useEffect, useMemo, useRef, useState } from "react";
import type { Channel, Crm, CrmRow, Snapshot } from "./types";
import { TIER_LABEL } from "./labels";
import { Avatar, Badge, ChannelIcon, Empty, Icon, Mono, Panel, Segmented, Stat } from "./ui";
import { CrmTimeline } from "./CrmTimeline";
import galata from "./assets/galata.jpg";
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
// Segment fills for the pipeline bar: same meaning as the dots, distinguishable side by side.
const SEGMENT: Record<CrmRow["column"], string> = {
  new: "bg-faint/45",
  active: "bg-accent",
  waiting: "bg-warn",
  won: "bg-ok",
  handoff: "bg-accent/45",
  closed: "bg-line",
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

// How far a deal got, from the CRM row only: contacted → server quote → order → confirmed.
function progress(r: CrmRow) {
  return [
    { label: "Contacted", done: r.contacted },
    { label: "Server quote", done: !!r.quote_usd || !!r.order },
    { label: "Order placed", done: !!r.order },
    { label: "Order confirmed", done: r.order?.state === "confirmed_mock" },
  ];
}

function Progress({ row }: { row: CrmRow }) {
  const steps = progress(row);
  const n = steps.filter((x) => x.done).length;
  const won = steps[3].done;
  return (
    <span className="inline-flex items-center gap-[3px]" title={`${steps.map((x) => `${x.done ? "✓" : "·"} ${x.label}`).join("\n")}`} aria-label={`${n} of 4 steps`}>
      {steps.map((x) => (
        <span key={x.label} className={`h-[5px] w-3 rounded-full ${x.done ? (won ? "bg-ok" : "bg-accent") : "bg-line"}`} />
      ))}
    </span>
  );
}

// Won counts confirmed orders only; other columns sum the server quote or order amount on each card.
function columnValue(items: CrmRow[], won: boolean) {
  return items.reduce((sum, r) => sum + Number(won ? (r.order?.state === "confirmed_mock" ? r.order.amount_usd : 0) : (r.order?.amount_usd ?? r.quote_usd ?? 0)) || sum, 0);
}

function DirectoryCover({ rows, city, choose }: { rows: CrmRow[]; city: string; choose: (city: string) => void }) {
  const markets = useMemo(() => {
    const counts = new Map<string, number>();
    for (const row of rows) if (row.city) counts.set(row.city, (counts.get(row.city) ?? 0) + 1);
    return [...counts].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).slice(0, 3);
  }, [rows]);
  return <header className="directory-cover">
    <div className="directory-title">
      <img src={galata} alt="" />
      <div className="directory-edition">Global Connect <span>2027</span></div>
      <h1>Customer directory</h1>
      <p>İstanbul <span>15–16 May 2027</span></p>
    </div>
    {markets.length > 0 && <section className="directory-markets" aria-label="Top cities by customer count">
      <div className="market-heading"><h2>Top cities</h2><span>Customers</span></div>
      {markets.map(([name, count]) => <button type="button" key={name} aria-pressed={city === name}
        aria-label={`Filter by ${name}, ${count} customers`} onClick={() => choose(city === name ? "" : name)}>
        <span>{name}</span><i aria-hidden="true"><i style={{width: `${100 * count / markets[0][1]}%`}} /></i><strong>{count}</strong>
      </button>)}
    </section>}
  </header>;
}

function PipelineStages({ crm, rows, selected, choose }: { crm: Crm; rows: CrmRow[]; selected: string; choose: (id: string) => void }) {
  const counts = new Map<string, number>();
  for (const row of rows) counts.set(row.column, (counts.get(row.column) ?? 0) + 1);
  return <div className="directory-stages" aria-label="Filter by pipeline stage">
    {[{ id: "" as const, label: "All stages" }, ...crm.columns].map(c =>
      <button key={c.id} type="button" aria-pressed={selected === c.id} onClick={() => choose(c.id)}>
        {c.id && <i className={SEGMENT[c.id]} aria-hidden="true" />}
        {c.label}<b>{c.id ? counts.get(c.id) ?? 0 : rows.length}</b>
      </button>)}
  </div>;
}

// ---------- funnel ----------
function Funnel({ crm }: { crm: Crm }) {
  const k = crm.kpis;
  const steps = [
    { label: "In CRM", n: k.customers },
    { label: "Contact observed", n: k.contacted },
    { label: "Customers quoted", n: k.quotes },
    { label: "Customers with confirmed orders", n: k.won_customers },
  ];
  const max = Math.max(1, k.customers);
  return (
    <div>
      <ul className="space-y-3">
        {steps.map((st, i) => (
          <li key={st.label}>
            <div className="mb-1.5 flex items-baseline justify-between text-[12.5px]">
              <span className="text-muted">{st.label}</span>
              <span className={`tabular-nums ${i === steps.length - 1 ? "text-ok" : "text-ink"}`}>{st.n}</span>
            </div>
            <div className="h-1.5 rounded-full bg-inset">
              <div className={`h-1.5 rounded-full ${i === steps.length - 1 ? "bg-ok" : "bg-accent/70"}`} style={{ width: `${(st.n / max) * 100}%` }} />
            </div>
          </li>
        ))}
      </ul>

    </div>
  );
}

// ---------- board and list ----------
function Card({ row, onOpen, index }: { row: CrmRow; onOpen: () => void; index: number }) {
  const a = amount(row);
  const c = COLUMN[row.column];
  const secondary = [row.tier ? TIER_LABEL[row.tier] ?? row.tier : null, row.next === "—" ? null : row.next].filter(Boolean).join(" · ");
  return (
    <button type="button" onClick={onOpen}
      className="rise group block w-full rounded-lg border border-line bg-surface px-3 py-3 text-left transition-colors hover:border-accent/60 hover:bg-raised"
      aria-label={`${row.name ?? "Customer"} · ${row.lead_id}`} title={secondary || undefined} style={{ animationDelay: `${Math.min(index, 8) * 20}ms` }}>
      <span className="flex items-center gap-2">
        <Avatar name={row.name} size={24} tone={c.tone} />
        <span className="min-w-0 truncate text-[14px] font-semibold text-ink">{row.name ?? row.lead_id}</span>
      </span>
      <small className="text-faint">{row.city ? row.city + " · " : ""}{row.lead_id}</small>
      <span className="mt-2 flex min-w-0 flex-wrap items-baseline justify-between gap-x-2 gap-y-0.5">
        <span className={`min-w-0 text-[12px] ${c.text}`}>{row.status}</span>
        {a && <Mono title={a.note} className={`shrink-0 text-[13px] font-medium ${a.won ? "text-ok" : row.order?.state === "pending_approval" ? "text-warn" : "text-ink"}`}>{a.value}</Mono>}
      </span>
    </button>
  );
}

function Board({ crm, rows, open }: { crm: Crm; rows: CrmRow[]; open: (id: string) => void }) {
  const [limits, setLimits] = useState<Record<string, number>>({});
  return (
    <div className="overflow-x-auto pb-1">
      <div className="grid min-w-[1060px] grid-cols-6 gap-2">
        {crm.columns.map((col) => {
          const items = rows.filter((r) => r.column === col.id).sort((x, y) => y.last_seq - x.last_seq);
          const c = COLUMN[col.id];
          const value = columnValue(items, col.id === "won");
          return (
            <div key={col.id} className="min-w-0 rounded-lg border border-line bg-inset px-2 pb-3">
              <div className="mb-3 border-b border-line px-1.5 pt-3 pb-2.5">
                <div className="flex items-center justify-between">
                  <span className="flex items-center gap-2 text-[13px] font-medium text-muted">
                    <span className={`h-1.5 w-1.5 rounded-full ${c.dot}`} />
                    {col.label}
                  </span>
                  <span className="tabular-nums text-xs text-faint">{items.length}</span>
                </div>
                <div className="mt-1 h-4 pl-3.5 text-[11.5px]" title={col.id === "won" ? "Confirmed orders in this column" : "Server quotes and orders in this column"}>
                  {value > 0 ? (
                    <>
                      <Mono className={col.id === "won" ? "text-ok" : "text-muted"}>{usd(String(value))}</Mono>
                      <span className="text-faint"> {col.id === "won" ? "confirmed" : "quoted"}</span>
                    </>
                  ) : (
                    <span className="text-faint">No quotes</span>
                  )}
                </div>
              </div>
              <div className="space-y-2">
                {items.slice(0, limits[col.id] ?? 12).map((r, i) => (
                  <Card key={r.lead_id} row={r} index={i} onOpen={() => open(r.lead_id)} />
                ))}
                {items.length > (limits[col.id] ?? 12) && <button className="crm-more" onClick={() => setLimits(prev => ({ ...prev, [col.id]: (prev[col.id] ?? 12) + 24 }))}>Show more {col.label.toLowerCase()}</button>}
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
  const [page, setPage] = useState(0);
  const [reverse, setReverse] = useState(false);
  const [allColumns, setAllColumns] = useState(false);
  const lastPage = Math.max(0, Math.ceil(rows.length / 25) - 1);
  const current = Math.min(lastPage, page);
  const sorted = useMemo(() => {
    const val = (r: CrmRow) => Number(r.order?.amount_usd ?? r.quote_usd ?? 0);
    const by: Record<SortKey, (a: CrmRow, b: CrmRow) => number> = {
      name: (a, b) => (a.name ?? "").localeCompare(b.name ?? ""),
      status: (a, b) => a.status.localeCompare(b.status),
      tier: (a, b) => (a.tier ?? "").localeCompare(b.tier ?? ""),
      value: (a, b) => val(b) - val(a),
      last: (a, b) => b.last_seq - a.last_seq,
    };
    const ordered = [...rows].sort(by[sort]);
    return reverse ? ordered.reverse() : ordered;
  }, [rows, sort, reverse]);
  const th = (k: SortKey, label: string) => (
    <th className="px-3 py-2 font-medium" aria-sort={sort === k ? ((["last", "value"].includes(k) !== reverse) ? "descending" : "ascending") : "none"}>
      <button type="button" onClick={() => { setReverse(sort === k && !reverse); setSort(k); setPage(0); }} className={sort === k ? "text-accent" : "hover:text-muted"}>
        {label}
        {sort === k && (["last", "value"].includes(k) !== reverse ? " ↓" : " ↑")}
      </button>
    </th>
  );
  return (
    <>
    <button type="button" className="directory-density" aria-pressed={allColumns} onClick={() => setAllColumns(!allColumns)}>
      {allColumns ? "Show customer and status" : "Show all columns"}
    </button>
    <div className="overflow-x-auto rounded-lg ring-1 ring-inset ring-line-soft">
      <table data-expanded={allColumns} className="directory-table w-full text-left text-[12.5px]">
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
          {sorted.slice(current * 25, (current + 1) * 25).map((r) => {
            const a = amount(r);
            const c = COLUMN[r.column];
            return (
              <tr key={r.lead_id} onClick={() => open(r.lead_id)} className="cursor-pointer border-t border-line-soft align-middle transition-colors hover:bg-raised">
                <td className="px-3 py-2.5">
                  <div className="flex items-center gap-2.5">
                    <Avatar name={r.name} size={26} tone={c.tone} />
                    <div>
                      <button type="button" aria-label={`${r.name ?? "Customer"} · ${r.lead_id}`} className="text-ink font-semibold hover:underline" onClick={e => { e.stopPropagation(); open(r.lead_id); }}>{r.name ?? r.lead_id}</button>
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
    <nav className="crm-pagination" aria-label="Customer pages"><span aria-live="polite">{current * 25 + 1}–{Math.min(rows.length, (current + 1) * 25)} of {rows.length.toLocaleString("en-US")}</span>
      <button disabled={current === 0} onClick={() => setPage(current - 1)}>Previous</button>
      <button disabled={current === lastPage} onClick={() => setPage(current + 1)}>Next</button>
    </nav></>
  );
}

// ---------- tasks and drawer ----------
function Tasks({ crm, open }: { crm: Crm; open: (id: string) => void }) {
  return (
    <Panel title="Agent tasks" subtitle="Handoffs and follow-ups recorded by this agent" aside={<span className="tabular-nums text-xs text-muted">{crm.tasks.length}</span>}>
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
                  {t.due_at && <div className="mt-0.5 text-xs text-faint">due {when(t.due_at)}</div>}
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

function Drawer({ row, run, replay, close, openJourney }: { row: CrmRow; run: string; replay: boolean; close: () => void; openJourney: (present: boolean) => void }) {
  const drawer = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const modal = drawer.current;
    modal?.showModal();
    return () => modal?.close();
  }, []);
  const a = amount(row);
  const c = COLUMN[row.column];
  const facts: [string, React.ReactNode][] = [
    ["Ticket", row.tier ? TIER_LABEL[row.tier] ?? row.tier : "—"],
    ["Budget", <Mono>{usd(row.budget_usd)}</Mono>],
    ["Quote / order", a ? <><Mono className={a.won ? "text-ok" : "text-ink"}>{a.value}</Mono> <span className="text-faint">· {a.note}</span></> : "—"],
    ["Eligibility", row.eligibility ?? (row.tier === "pass_student" || row.tier === "pass_investor" ? "not requested yet" : "not needed")],
    ["Progress", <Progress row={row} />],
    ["Permitted channels", row.opted_out ? "Opted out of all contact" : row.allowed.join(" · ") || "None recorded"],
    ["Consent source", row.consent_source ?? "—"],
    ["Lead source", row.source ?? "—"],
    ["CRM stage", row.deal_stage ?? "—"],
    ["Languages", Array.from(new Set([row.language, ...row.also_speaks].filter(Boolean))).join(" · ") || "—"],
    ["Location", row.city ? `${row.city}, ${row.country}` : "—"],
    ["Intent score", row.intent ?? "—"],
    ["Key objection", row.key_objection ?? "—"],
    ["Agent stage", <>{row.stage ?? "not started"}{row.terminal && <span className="text-muted"> · {row.terminal}</span>}</>],
  ];
  return (
    <dialog ref={drawer} onCancel={(event) => { event.preventDefault(); close(); }}
      className="fixed inset-0 m-0 h-full max-h-none w-full max-w-none overflow-hidden bg-transparent text-ink backdrop:bg-bg/80"
      aria-label={`CRM record ${row.lead_id}`}>
      <div className="flex h-full justify-end">
      <button type="button" aria-label="Close backdrop" tabIndex={-1} onClick={close} className="absolute inset-0" />
      <aside className="record-sheet rise relative h-full w-full max-w-[540px] overflow-y-auto border-l border-line bg-surface">
        <div className="sticky top-0 z-10 flex items-center justify-between gap-3 border-b border-line bg-surface px-7 py-5">
          <div className="flex items-center gap-3">
            <Avatar name={row.name} size={44} tone={c.tone} />
            <div>
              <h2 className="text-[25px] leading-tight font-semibold tracking-tight text-ink">{row.name ?? row.lead_id}</h2>
              <p className="mt-1 text-xs text-faint"><Mono>{row.lead_id}</Mono>{row.segment && ` · ${row.segment}`}</p>
            </div>
          </div>
          <button type="button" onClick={close} autoFocus aria-label="Close customer record" className="rounded-md border border-line p-2 text-muted hover:text-ink">
            <Icon.x size={15} />
          </button>
        </div>
        <div className="px-7 py-5">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={c.tone}>{row.status}</Badge>
            {row.handoff && <Badge tone="accent">handoff</Badge>}
            {row.pending_crm > 0 && <Badge tone="warn">{row.pending_crm} CRM writes pending</Badge>}
          </div>
          <div className="mt-4 rounded-lg bg-raised px-4 py-3 ring-1 ring-inset ring-line-soft">
            <div className="label">Next step</div>
            <div className="mt-1 text-[15px] font-medium text-ink">{row.next || "No next step recorded"}</div>
            {row.due_at && <div className="mt-1 text-xs text-faint">due {when(row.due_at)}</div>}
          </div>
          {row.last_seq > 0 && <a className="case-play-link" href={`?lead=${encodeURIComponent(row.lead_id)}#/replay`}>Replay this case <Icon.arrow size={14} /></a>}
          {row.worked && <div className="mt-4 flex gap-2">
            <button type="button" onClick={() => openJourney(false)} className="inline-flex items-center gap-1.5 rounded-md bg-accent px-3 py-2 text-[13px] font-semibold text-bg transition-colors hover:bg-accent/85">
              Open journey <Icon.arrow size={12} />
            </button>
            <button type="button" onClick={() => openJourney(true)} className="rounded-md px-3 py-1.5 text-[12.5px] text-muted ring-1 ring-inset ring-line transition-colors hover:text-ink">
              Present this customer
            </button>
          </div>}
          <dl className="mt-6 divide-y divide-line-soft">
            {facts.map(([k, v]) => (
              <div key={k} className="grid grid-cols-[120px_minmax(0,1fr)] gap-3 py-2.5 text-[13px]">
                <dt className="text-faint">{k}</dt>
                <dd className="min-w-0 break-words text-muted">{v}</dd>
              </div>
            ))}
          </dl>
          {replay ? <p className="text-sm text-muted">The customer timeline is available when the sandbox reconnects.</p> : <CrmTimeline key={run + row.lead_id} run={run} lead={row.lead_id} revision={row.last_seq} />}
          {row.activities.length > 0 && <h3 className="panel-title mt-7 mb-4">Agent notes</h3>}
          {row.activities.length === 0 ? (
            null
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
        </div>
      </aside>
      </div>
    </dialog>
  );
}

// ---------- screen ----------
const fold = (s: string) => s.toLocaleLowerCase("tr").normalize("NFD").replace(/\p{M}/gu, "").replaceAll("ı", "i");

export function CrmScreen({ s, replay, openLead }: { s: Snapshot; replay: boolean; openLead: (id: string, present: boolean) => void }) {
  const crm = s.crm;
  const [view, setView] = useState<"board" | "list">("list");
  const [q, setQ] = useState("");
  const [city, setCity] = useState("");
  const [tier, setTier] = useState("");
  const [consent, setConsent] = useState("");
  const [column, setColumn] = useState("");
  // ?open=lead_012 opens that customer's CRM card (shareable link).
  const [openId, setOpenId] = useState<string | null>(() => new URLSearchParams(window.location.search).get("open"));
  if (!crm) return <Empty title="No CRM data in this snapshot" />;
  const k = crm.kpis;
  const matching = crm.rows.filter(
    (r) => (!tier || r.tier === tier) && (!city || r.city === city)
      && (!consent || (consent === "optout" ? r.opted_out : r.allowed.includes(consent as Channel)))
      && fold([r.name, r.lead_id, r.city, r.country, r.status, r.next].join(" ")).includes(fold(q.trim())),
  );
  const rows = column ? matching.filter(r => r.column === column) : matching;
  const filtered = !!(q || tier || city || column || consent);
  function clearFilters() { setCity(""); setTier(""); setConsent(""); setColumn(""); setQ(""); }
  const open = crm.rows.find((r) => r.lead_id === openId) ?? null;
  function selectRecord(id: string | null) {
    setOpenId(id);
    const url = new URL(window.location.href);
    if (id) url.searchParams.set("open", id); else url.searchParams.delete("open");
    window.history.replaceState(window.history.state, "", url);
  }
  const control = "rounded-md border border-line bg-inset px-3 py-2 text-[13px] text-ink";
  const waiting = k.eligibility_review + k.awaiting_approval;

  return (
    <div className="space-y-5">
      <DirectoryCover rows={crm.rows} city={city} choose={setCity} />
      <section className="directory-metrics grid grid-cols-2 gap-y-4 md:grid-cols-4">
        <div className="md:pr-5"><Stat label="Customers" value={k.customers.toLocaleString("en-US")} sub={`${k.contacted} with recorded contact`} /></div>
        <div className="md:px-5"><Stat label="Customers quoted" value={crm.quotes_truncated ? `${k.quotes}+` : k.quotes} sub={`${k.handoffs} human handoffs`} /></div>
        <div className="md:px-5"><Stat label="Confirmed orders" value={k.won} sub={<><Mono>{usd(k.revenue_usd)}</Mono> mock revenue</>} /></div>
        <div className="md:pl-5"><Stat label="Awaiting review" value={waiting} tone={waiting ? "warn" : undefined} sub={`${k.eligibility_review} eligibility · ${k.awaiting_approval} order approval`} /></div>
      </section>

      <div className="space-y-5">
        <Panel
          className="directory-panel" title="Pipeline"
          aside={
            <div className="directory-tools">
              <label className={`${control} flex w-56 items-center gap-2`}>
                <Icon.search size={12} className="text-faint" />
                <input className="w-full bg-transparent placeholder:text-faint focus:outline-none" aria-label="Search customers" placeholder="Search customers" value={q} onChange={(e) => setQ(e.target.value)} />
              </label>
              <select aria-label="Filter by ticket" className={control} value={tier} onChange={(e) => setTier(e.target.value)}>
                <option value="">All tickets</option>
                {Object.entries(TIER_LABEL).map(([id, label]) => (
                  <option key={id} value={id}>
                    {label}
                  </option>
                ))}
              </select>

              <select aria-label="Filter by permission" className={control} value={consent} onChange={e => setConsent(e.target.value)}><option value="">All permissions</option><option value="optout">Opted out</option>{["voice","whatsapp","email"].map(c => <option key={c} value={c}>{c === "whatsapp" ? "WhatsApp" : c === "email" ? "Email" : "Voice"} permitted</option>)}</select>
              <Segmented label="Customer view" value={view} onChange={setView} options={[{ id: "board", label: "Board" }, { id: "list", label: "List" }]} />
            </div>
          }
        >
          <PipelineStages crm={crm} rows={matching} selected={column} choose={setColumn} />
          {filtered && <div className="directory-filter-status"><span aria-live="polite">{rows.length.toLocaleString("en-US")} matching customers{city && ` · ${city}`}</span>
            <button type="button" onClick={clearFilters}>Clear filters <Icon.x size={11} /></button></div>}
          {rows.length === 0 ? <Empty title="No customer matches" /> : view === "board" ? <Board crm={crm} rows={rows} open={selectRecord} /> : <List key={[q,city,tier,column,consent].join("|")} rows={rows} open={selectRecord} />}
        </Panel>
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-[1.4fr_1fr]">
          <Tasks crm={crm} open={selectRecord} />
          <Panel title="Funnel" style={{ animationDelay: "60ms" }}>
            <Funnel crm={crm} />
          </Panel>
        </div>
      </div>
      <p className="text-[11px] text-faint">{crm.source}</p>
      {open && <Drawer key={open.lead_id} row={open} run={s.meta.run_id} replay={replay} close={() => selectRecord(null)} openJourney={(present) => { selectRecord(null); openLead(open.lead_id, present); }} />}
    </div>
  );
}
