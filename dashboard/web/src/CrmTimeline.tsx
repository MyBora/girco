import { useEffect, useState } from "react";
import { usd } from "./CommandCenter";

type Entry = {
  id: string; at: string | null; type: string; kind: string; description: string; channel: string | null;
  direction: string | null; state: string | null; amount: number | string | null; due_at: string | null;
};

const labels: Record<string, string> = { call: "Voice call", activity: "Activity", call_summary: "Call summary",
  follow_up_task: "Follow-up task", touchpoint: "Touchpoint", quote: "Quote", hold: "Seat hold", order: "Order", message: "Message" };
const utc = new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeStyle: "short", timeZone: "UTC" });

export function CrmTimeline({ run, lead, revision }: { run: string; lead: string; revision: number }) {
  const [entries, setEntries] = useState<Entry[] | null>(null);
  const [error, setError] = useState(false);
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    let active = true;
    setError(false);
    fetch(`/api/crm/${encodeURIComponent(run)}/${encodeURIComponent(lead)}/timeline`, { signal: controller.signal })
      .then(async r => {
        if (!r.ok) throw new Error();
        const result = await r.json();
        if (result.run_id !== run || result.lead_id !== lead || !Array.isArray(result.items)) throw new Error();
        if (active) setEntries(result.items.slice().reverse());
      }).catch(() => { if (active) setError(true); });
    return () => { active = false; controller.abort(); };
  }, [run, lead, revision, retry]);
  return <section className="crm-timeline"><h3>Customer timeline</h3>
    {error ? <p role="status">Timeline unavailable. <button onClick={() => setRetry(n => n + 1)}>Retry</button></p>
      : !entries ? <p role="status">Loading sandbox history…</p>
      : !entries.length ? <p>No history recorded for this customer in this run.</p>
      : <ol>{entries.map(e => <li key={e.kind + e.id}><div><b>{labels[e.type] ?? e.type}</b>
        {e.at && <time dateTime={e.at}>{utc.format(new Date(e.at))} UTC</time>}</div>
        <small>{[e.channel, e.direction, e.state?.replaceAll("_", " "), e.amount != null ? usd(e.amount) : null].filter(Boolean).join(" · ")}</small>
        {e.description && <p>{e.description}</p>}
        {e.due_at && <small>Due {utc.format(new Date(e.due_at))} UTC</small>}
      </li>)}</ol>}
  </section>;
}
