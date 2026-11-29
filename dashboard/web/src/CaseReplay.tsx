import { useEffect, useRef, useState } from "react";
import type { JourneyItem, OrderEvidence, Snapshot } from "./types";
import { EVENT_LABEL, TIER_LABEL } from "./labels";
import { ChannelIcon, Icon } from "./ui";

type Entry = Snapshot["ledger"][number];
type Frame = { event: Entry; title: string; lines: { speaker: string; text: string }[]; detail: string; ticket: string | null };
const milestones = [
  { title: "Quote", types: ["quote.created"] },
  { title: "Approval", types: ["customer.approval_recorded"] },
  { title: "Hold", types: ["ticket_hold.created"] },
  { title: "Order", types: ["order.confirmed_mock", "order.confirmed", "order.pending_approval"] },
];
const titles: Record<string, string> = {
  ...EVENT_LABEL, "message.queued": "Message queued", "customer.approval_recorded": "Approval recorded",
  "order.confirmed_mock": "Mock order confirmed", "ticket_hold.released": "Hold released",
  "ticket_hold.expired": "Hold expired", "eligibility.requested": "Eligibility requested",
};
const object = (value: unknown): Record<string, unknown> =>
  value && typeof value === "object" && !Array.isArray(value) ? value as Record<string, unknown> : {};

function frame(event: Entry, turns: JourneyItem[]): Frame {
  const raw = object(event.data);
  const p = { ...raw, ...object(raw.payload) };
  const title = titles[event.type] ?? event.type.replace(/[._]/g, " ");
  const lines = turns.filter(t => (t.kind === "customer" || t.kind === "agent") && t.text)
    .map(t => ({speaker: t.kind === "customer" ? "Customer" : "ATLAS", text: t.text!}));
  if (!lines.length && typeof p.text === "string" && p.text) {
    const customer = p.speaker === "customer" || p.sender === "synthetic_customer_ai";
    lines.push({speaker: customer ? "Customer" : p.speaker === "sales_agent" || p.speaker === "agent" || p.direction === "outbound" ? "Sales agent" : "Recorded turn", text: p.text});
  }
  const amount = event.type === "quote.created" ? p.final_price_usd : p.amount_usd;
  const price = (typeof amount === "number" || (typeof amount === "string" && amount.trim())) && Number.isFinite(Number(amount))
    ? new Intl.NumberFormat("en-US", {style: "currency", currency: "USD"}).format(Number(amount)) : "";
  const ticket = typeof p.tier_id === "string" ? TIER_LABEL[p.tier_id] ?? p.tier_id : null;
  const terms = [ticket, price,
    typeof p.campaign_code === "string" && p.campaign_code].filter(Boolean).join(" · ");
  let detail = terms || (typeof p.summary === "string" ? p.summary : event.summary);
  if (event.type === "customer.approval_recorded" && typeof p.source === "string") detail = "Approval source · " + p.source.replaceAll("_", " ");
  return {event, title, lines, detail, ticket};
}

const referenceNames = { quote_id: "Quote", approval_id: "Approval", hold_id: "Hold" };
const dollars = new Intl.NumberFormat("en-US", {style: "currency", currency: "USD"});

function OrderSources({ evidence, pause }: { evidence?: OrderEvidence; pause: () => void }) {
  if (!evidence) return <p className="order-source-empty">The order record is unavailable in this snapshot.</p>;
  const matched = evidence.links.filter(link => link.status === "matched").length;
  return <details className="order-sources" onToggle={e => { if (e.currentTarget.open) pause(); }}>
    <summary>Inspect order references <span>{matched} / {evidence.links.length} matched</span></summary>
    <p>GET /orders · {evidence.order_id}</p>
    <dl>{evidence.links.map(link => <div key={link.field}><dt>{referenceNames[link.field]}</dt>
      <dd><code>{link.id || "ID absent from order"}</code>
        {link.sequence != null ? <a href={`#/ledger?seq=${link.sequence}`}>{link.status === "conflict" ? "Quote conflict" : "Matched"} · #{link.sequence} ↗</a> :
          <span>Source event unavailable</span>}</dd></div>)}</dl>
    <div className="source-amount"><span>{evidence.price_matches === null ? "Price evidence incomplete" : evidence.price_matches ? "Amounts match" : "Amounts differ"}</span>
      <small>Quote {evidence.quoted_usd == null ? "—" : dollars.format(Number(evidence.quoted_usd))} · Order {evidence.ordered_usd == null ? "—" : dollars.format(Number(evidence.ordered_usd))}</small></div>
    <div className="source-amount"><span>Local agent journal</span><small>{evidence.local_order_match ? "Matching order ID recorded" : "No matching order ID recorded"}</small></div>
  </details>;
}

function Playback({ frames, customer }: { frames: Frame[]; customer: string }) {
  const [selected, setSelected] = useState(() => {
    const seq = new URLSearchParams(window.location.hash.split("?")[1]).get("seq");
    const linked = frames.find(f => String(f.event.seq) === seq);
    return (linked ?? frames.find(f => f.lines.some(l => l.speaker === "Customer")) ?? frames[0]).event.event_id;
  });
  const [playing, setPlaying] = useState(false);
  const index = Math.max(0, frames.findIndex(f => f.event.event_id === selected));
  const current = frames[index];
  const next = frames[index + 1]?.event.event_id;
  const list = useRef<HTMLOListElement>(null);
  useEffect(() => {
    if (!playing) return;
    if (!next) { setPlaying(false); return; }
    const timer = window.setTimeout(() => setSelected(next), 5000);
    return () => window.clearTimeout(timer);
  }, [playing, next]);
  useEffect(() => {
    const panel = list.current;
    const button = panel?.querySelector<HTMLElement>('[aria-current="step"]');
    if (!panel || !button) return;
    const top = button.getBoundingClientRect().top - panel.getBoundingClientRect().top;
    if (top < 0 || top + button.offsetHeight > panel.clientHeight) panel.scrollTop += top - panel.clientHeight / 2;
  }, [selected]);
  function seek(i: number) { setPlaying(false); setSelected(frames[i].event.event_id); }
  const { event, lines, title, detail } = current;
  const evidence = event.order_evidence;
  return <div className="playback-desk">
    <div className="playback-scene">
      <div className="scene-paper">
        <div className="scene-byline"><span>{event.channel && <ChannelIcon channel={event.channel} size={16} />}
          {event.channel === "whatsapp" ? "WhatsApp" : event.channel === "email" ? "Email" : event.channel === "voice" ? "Voice" : "Sandbox record"}</span><a href={`#/ledger?seq=${event.seq}`}>Event #{event.seq} ↗</a></div>
        <div className="scene-reading" key={event.event_id}>
          {lines.length ? lines.map((line, i) => <figure key={i}><figcaption>{line.speaker === "Customer" ? customer : line.speaker}</figcaption>
            <blockquote>“{line.text}”</blockquote></figure>) : evidence && evidence.ordered_usd != null ? (
            <div className="replay-receipt">
              <h2>{title}{current.ticket && <span className="replay-tier"> · {current.ticket}</span>}</h2>
              <p className="replay-amount">{dollars.format(Number(evidence.ordered_usd))}</p>
              <p className="journal-status"><Icon.receipt size={16} />{evidence.local_order_match ? "Order ID matches the agent journal" : "Order ID missing from the agent journal"}</p>
            </div>
          ) : <><h2>{title}</h2>
              {detail && detail !== event.type && <p>{detail}</p>}</>}
        </div>
        {milestones[3].types.includes(event.type) && <OrderSources key={event.event_id} evidence={event.order_evidence} pause={() => setPlaying(false)} />}
        <div className="scene-register"><h3>{milestones[3].types.includes(event.type) ? "Events linked to this order" : `Records through event #${event.seq}`}</h3><dl>{milestones.map(m => {
          const isOrder = milestones[3].types.includes(event.type);
          const linked = event.order_evidence?.links.find(l => referenceNames[l.field] === m.title && l.status === "matched");
          const seq = isOrder ? (m.title === "Order" ? event.seq : linked?.sequence) :
            frames.slice(0,index + 1).reverse().find(f => m.types.includes(f.event.type))?.event.seq;
          return <div key={m.title} data-seen={seq != null}><dt>{m.title}</dt><dd>{seq != null
            ? <a href={`#/ledger?seq=${seq}`}>#{seq}</a> : <span aria-label="No event in this view yet">—</span>}</dd></div>;
        })}</dl></div>
      </div>
      <div className="scene-controls">
        <button type="button" className="play-button" disabled={frames.length < 2} onClick={() => {
          if (!playing && !next) setSelected(frames[0].event.event_id);
          setPlaying(!playing);
        }}>{playing ? "Pause" : !next && frames.length > 1 ? "Play again" : "Play"}</button>
        <button type="button" disabled={index === 0} aria-label="Previous event" onClick={() => seek(index - 1)}>←</button>
        <input type="range" aria-label="Replay position" aria-valuetext={`Event ${event.seq}: ${title}`}
          min={0} max={frames.length - 1} value={index} onChange={e => seek(Number(e.target.value))} />
        <button type="button" disabled={!next} aria-label="Next event" onClick={() => seek(index + 1)}>→</button>
        <span>{index + 1} / {frames.length}</span>
      </div>
    </div>
    <section className="scene-index"><header><h2>Event index</h2><span>Sequence</span></header>
      <ol ref={list}>{frames.map((f,i) => <li key={f.event.event_id}><button type="button" aria-current={i === index ? "step" : undefined} onClick={() => seek(i)}>
        <span className="index-entry">{f.event.channel ? <ChannelIcon channel={f.event.channel} size={14} /> : <span className="index-tick" aria-hidden="true" />}{f.event.type === "simulation.turn" && f.lines.length === 1 ? `Voice · ${f.lines[0].speaker}` : f.title}</span><small>#{f.event.seq}</small></button></li>)}</ol>
    </section>
  </div>;
}

export function CaseReplay({ s, requested, choose }: { s: Snapshot; requested: string | null; choose: (id: string) => void }) {
  const events = s.ledger.filter(e => e.seq != null && e.lead_id && e.type !== "persona.selected" && e.type !== "message.delivered")
    .sort((a,b) => a.seq! - b.seq!);
  const ids = [...new Set(events.map(e => e.lead_id!))];
  const id = requested ?? s.focus_lead_id ?? ids[0];
  const names = new Map(s.crm?.rows.map(r => [r.lead_id, r.name]));
  const turns = new Map<number | null, JourneyItem[]>();
  if (s.lead?.lead_id === id) for (const turn of s.lead.journey) {
    const group = turns.get(turn.seq) ?? [];
    group.push(turn); turns.set(turn.seq, group);
  }
  const frames = events.filter(e => e.lead_id === id).map(e => frame(e, turns.get(e.seq) ?? []));
  return <section className="case-playback">
    <header className="playback-heading"><div><h1 className="page-title">Case replay</h1>
      {id && <a className="return-to-case" href={`?lead=${encodeURIComponent(id)}#/`}>← Customer file</a>}</div>
      {id && <label>Customer<select value={id} onChange={e => choose(e.target.value)}>
        {(ids.includes(id) ? ids : [id,...ids]).map(lid => <option key={lid} value={lid}>{names.get(lid) ?? lid} · {lid}</option>)}
      </select></label>}</header>
    {frames.length ? <Playback key={s.meta.run_id + "/" + id} frames={frames} customer={(id && names.get(id)) || "Customer"} /> :
      <p className="scene-empty">No customer events in the current ledger for this selection.</p>}
  </section>;
}
