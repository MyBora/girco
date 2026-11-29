import { useEffect, useRef, useState } from "react";
import type { JourneyItem, OrderEvidence, Proof, Snapshot } from "./types";
import { EVENT_LABEL, TIER_LABEL } from "./labels";
import { ChannelIcon, Icon } from "./ui";

type Entry = Snapshot["ledger"][number];
type Frame = { event: Entry; title: string; lines: { speaker: string; text: string }[]; detail: string; ticket: string | null; price: string; campaign: string | null };
const orderTypes = ["order.confirmed_mock", "order.confirmed", "order.pending_approval"];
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
  const campaign = typeof p.campaign_code === "string" ? p.campaign_code : null;
  const terms = [ticket, price, campaign].filter(Boolean).join(" · ");
  let detail = terms || (typeof p.summary === "string" ? p.summary : event.summary);
  if (event.type === "customer.approval_recorded" && typeof p.source === "string") detail = "Approval source · " + p.source.replaceAll("_", " ");
  return {event, title, lines, detail, ticket, price, campaign};
}

const referenceNames = { quote_id: "Quote", approval_id: "Approval", hold_id: "Hold" };
const dollars = new Intl.NumberFormat("en-US", {style: "currency", currency: "USD"});

function OrderSources({ evidence }: { evidence?: OrderEvidence }) {
  if (!evidence) return <p className="order-source-empty">The order record is unavailable in this snapshot.</p>;
  const matched = evidence.links.filter(link => link.status === "matched").length;
  return <details className="order-sources">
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

function highlights(frames: Frame[], approvalMessage: string | null | undefined) {
  const order = [...frames].reverse().find(frame => orderTypes.includes(frame.event.type));
  const journey = (order ? frames.slice(0, frames.indexOf(order)) : [...frames]).reverse();
  const voice = journey.find(frame => frame.event.type === "simulation.turn" && frame.lines.some(line => line.speaker === "Customer"));
  const approval = (approvalMessage && journey.find(frame => {
    const raw = object(frame.event.data);
    const payload = object(raw.payload);
    return frame.event.type === "message.received"
      && (payload.message_id ?? raw.message_id ?? object(raw.message).message_id) === approvalMessage;
  })) || journey.find(frame => frame.event.type === "customer.approval_recorded");
  const quoteSequence = order?.event.order_evidence?.links.find(link => link.field === "quote_id" && link.status === "matched")?.sequence;
  const offer = journey.find(frame => frame.event.type === "quote.created" && (quoteSequence != null
    ? frame.event.seq === quoteSequence
    : !approval || frame.event.seq! < approval.event.seq!));
  return [
    { frame: voice, label: "Voice call" },
    { frame: offer, label: "Server quote" },
    { frame: approval || undefined, label: "Customer approval" },
    { frame: order, label: order?.event.type === "order.pending_approval" ? "Order pending" : "Order" },
  ].flatMap(({ frame, label }) => frame ? [{ frame, label }] : []);
}

function payload(frame: Frame) {
  const raw = object(frame.event.data);
  return { ...raw, ...object(raw.payload) };
}

function ConversationContext({ frames, current, customer }: { frames: Frame[]; current: Frame; customer: string }) {
  const before = frames.slice(0, frames.indexOf(current));
  const record = payload(current);
  const context = current.event.type === "simulation.turn"
    ? before.filter(f => f.event.type === "simulation.turn" && record.simulation_id && payload(f).simulation_id === record.simulation_id && f.lines.length).slice(-2)
    : before.filter(f => f.event.type === "message.queued" && record.in_reply_to && payload(f).message_id === record.in_reply_to).slice(-1);
  return <>{context.map(f => <div className="scene-context" key={f.event.event_id}>
    {f.lines.map((line, i) => <figure key={i}><figcaption>{line.speaker === "Customer" ? customer : line.speaker} <a href={`#/ledger?seq=${f.event.seq}`}>#{f.event.seq}</a></figcaption>
      <blockquote>{line.text}</blockquote></figure>)}
  </div>)}</>;
}

function Playback({ frames, customer, proof }: { frames: Frame[]; customer: string; proof?: Proof | null }) {
  const stops = highlights(frames, proof?.approval_message_id);
  const [showAll, setShowAll] = useState(false);
  const [selected, setSelected] = useState<string>();
  const [linkedSequence, setLinkedSequence] = useState(() => new URLSearchParams(location.hash.split("?")[1]).get("seq"));

  useEffect(() => {
    function syncLink() {
      setLinkedSequence(new URLSearchParams(location.hash.split("?")[1]).get("seq"));
      setSelected(undefined);
    }
    window.addEventListener("hashchange", syncLink);
    return () => window.removeEventListener("hashchange", syncLink);
  }, []);

  const linked = frames.find(frame => String(frame.event.seq) === linkedSequence);
  const allEvents = showAll || !stops.length || (!selected && !!linked && !stops.some(step => step.frame === linked));
  const sequence = allEvents ? frames : stops.map(step => step.frame);
  const current = sequence.find(frame => frame.event.event_id === selected) ?? (linked && sequence.includes(linked) ? linked : sequence[0]);
  const index = sequence.indexOf(current);
  const { event, lines, title, detail, ticket } = current;
  const evidence = orderTypes.includes(event.type) ? event.order_evidence : undefined;
  const amount = evidence?.ordered_usd;
  const quoteMatches = event.type === "quote.created" && !!proof?.quote_id && payload(current).quote_id === proof.quote_id;
  const chapter = event.type === "simulation.turn" ? "The conversation"
    : event.type === "message.received" ? "The customer’s answer"
    : event.type === "customer.approval_recorded" ? "The approval record"
    : event.type === "quote.created" ? "The offer" : "The checkout";
  const list = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const panel = list.current;
    const active = panel?.querySelector<HTMLElement>('[aria-current="step"]');
    if (panel && active && allEvents) {
      const top = active.offsetTop;
      if (top < panel.scrollTop || top + active.offsetHeight > panel.scrollTop + panel.clientHeight) {
        panel.scrollTop = top;
      }
    }
  }, [allEvents, current.event.event_id]);

  function select(frame: Frame) {
    setShowAll(allEvents);
    setSelected(frame.event.event_id);
  }

  return <div className="playback-desk">
    <div className="playback-scene">
      <article className="scene-paper" key={event.event_id}>
        <header className="scene-byline">
          <span>{event.channel && <ChannelIcon channel={event.channel} size={16} />}
            {event.channel === "whatsapp" ? "WhatsApp" : event.channel === "email" ? "Email" : event.channel === "voice" ? "Voice" : "Sandbox record"}
          </span>
          <a href={`#/ledger?seq=${event.seq}`}>Event #{event.seq} ↗</a>
        </header>
        {!allEvents && <div className="scene-chapter"><small>{customer}</small><h2>{chapter}</h2></div>}
        {amount != null ? <div className="scene-order">
          <h2>{title}</h2>
          <p className="replay-amount">{dollars.format(Number(amount))}</p>
          {ticket && <p>{ticket}</p>}
          {payload(current).payment_status === "not_charged" && <p>Sandbox transaction · No payment collected</p>}
          {evidence && <div className="receipt-chain">{evidence.links.map(link => <div key={link.field}><small>{referenceNames[link.field]}</small>
            {link.sequence != null ? <a href={`#/ledger?seq=${link.sequence}`}>{link.status === "matched" ? "Matched" : link.status} · #{link.sequence}</a> : <span>Unavailable</span>}</div>)}</div>}
          <p className="journal-status"><Icon.receipt size={17} />{evidence?.local_order_match ? "Order ID matches the agent journal" : "Order ID missing from the agent journal"}</p>
        </div> : event.type === "quote.created" && current.price ? <div className="scene-order">
          <h2>Server quote</h2>
          <p className="quote-amount">{current.price}</p>
          <p>{[ticket, current.campaign].filter(Boolean).join(" · ")}</p>
          {quoteMatches && proof.base_price_usd != null && proof.discount_usd != null && <dl className="offer-breakdown">
            <div><dt>Base price</dt><dd>{dollars.format(Number(proof.base_price_usd))}</dd></div>
            <div><dt>Discount</dt><dd>{dollars.format(Number(proof.discount_usd))}</dd></div>
          </dl>}
        </div> : <div className="scene-reading">
          {!allEvents && lines.length > 0 && <ConversationContext frames={frames} current={current} customer={customer} />}
          {lines.length ? lines.map((line, i) => <figure key={i}>
            <figcaption>{line.speaker === "Customer" ? customer : line.speaker}</figcaption>
            <blockquote>{line.text}</blockquote>
          </figure>) : <><h2>{title}</h2>{detail && detail !== event.type && <p>{detail}</p>}</>}
        </div>}
        {orderTypes.includes(event.type) && <OrderSources evidence={evidence} />}
      </article>
      <div className="scene-controls">
        <button type="button" disabled={index === 0} onClick={() => select(sequence[index - 1])}>← Previous</button>
        <span>{index + 1} / {sequence.length}</span>
        <button type="button" disabled={index === sequence.length - 1} onClick={() => select(sequence[index + 1])}>Next →</button>
      </div>
    </div>
    <nav className="scene-index" aria-label="Replay navigation">
      <header><h2>{allEvents ? "Event log" : "Key moments"}</h2></header>
      <div className="replay-nav-items" ref={list}>
        {sequence.map((frame, i) => <button type="button" key={frame.event.event_id}
          aria-current={frame === current ? "step" : undefined} onClick={() => select(frame)}>
          <span>{allEvents ? frame.title : stops[i].label}</span><small>#{frame.event.seq}</small>
        </button>)}
      </div>
      {stops.length > 0 && <button type="button" className="replay-toggle" onClick={() => {
        setShowAll(!allEvents);
        setSelected(current.event.event_id);
        if (list.current) list.current.scrollTop = 0;
      }}>{allEvents ? "Show key moments" : `All ${frames.length} events`}</button>}
    </nav>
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
    {frames.length ? <Playback key={s.meta.run_id + "/" + id} frames={frames} proof={s.lead?.lead_id === id ? s.lead.proof : null} customer={(id && names.get(id)) || "Customer"} /> :
      <p className="scene-empty">No customer events in the current ledger for this selection.</p>}
  </section>;
}
