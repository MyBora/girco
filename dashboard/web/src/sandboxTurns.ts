import type { Channel, JourneyItem, Snapshot } from "./types";

// The agent's journal can miss turns the sandbox recorded (for example a saved official run whose
// local copy kept only the agent's own messages). The ledger in the same snapshot holds the sandbox
// events, so voice turns and customer replies missing from the journal are added from there. Nothing
// is inferred: only events that carry their own text are used, keyed by their sandbox sequence.
const record = (value: unknown): Record<string, unknown> =>
  value && typeof value === "object" && !Array.isArray(value) ? (value as Record<string, unknown>) : {};

const CHANNELS: Channel[] = ["voice", "whatsapp", "email"];

function turnFrom(event: Snapshot["ledger"][number]): JourneyItem | null {
  if (event.seq == null) return null;
  const raw = record(event.data);
  const p = { ...raw, ...record(raw.payload) };
  const text = typeof p.text === "string" && p.text.trim() ? p.text : null;
  let kind: JourneyItem["kind"] | null = null;
  if (event.type === "simulation.turn") {
    kind = p.speaker === "customer" ? "customer" : p.speaker === "sales_agent" || p.speaker === "agent" ? "agent" : null;
  } else if (event.type === "message.received") {
    kind = p.direction === "inbound" || p.sender === "synthetic_customer_ai" ? "customer" : null;
  }
  if (!kind || !text) return null;
  const channel = (event.channel ?? (typeof p.channel === "string" ? p.channel : null)) as Channel | null;
  return {
    seq: event.seq,
    sub: 0,
    kind,
    channel: channel && CHANNELS.includes(channel) ? channel : event.type === "simulation.turn" ? "voice" : null,
    at: event.at,
    text,
    ref: typeof p.message_id === "string" ? p.message_id : null,
    in_reply_to: typeof p.in_reply_to === "string" ? p.in_reply_to : null,
  };
}

export function withSandboxTurns(s: Snapshot): Snapshot {
  const lead = s.lead;
  if (!lead) return s;
  const events = s.ledger.filter((e) => e.lead_id === lead.lead_id && e.seq != null);
  const bySeq = new Map(events.map((e) => [e.seq, e]));
  const recorded = new Set(lead.journey.filter((j) => j.kind !== "system").map((j) => j.seq));
  // Agent messages from the outbox sometimes lack a channel; the sandbox event at the same sequence has it.
  const journey = lead.journey.map((j) => {
    const channel = j.channel ?? (bySeq.get(j.seq)?.channel as Channel | null | undefined) ?? null;
    return channel === j.channel ? j : { ...j, channel };
  });
  const added = events.filter((e) => !recorded.has(e.seq)).map(turnFrom).filter((t): t is JourneyItem => t != null);
  if (!added.length && journey.every((j, i) => j === lead.journey[i])) return s;
  // Insert each added turn before the first journal item with a later sequence; journal order is untouched.
  const merged = [...journey];
  for (const turn of added) {
    const at = merged.findIndex((j) => j.seq != null && j.seq > turn.seq!);
    merged.splice(at === -1 ? merged.length : at, 0, turn);
  }
  return { ...s, lead: { ...lead, journey: merged } };
}
