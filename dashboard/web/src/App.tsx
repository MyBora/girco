import { useCallback, useEffect, useState } from "react";
import { useNow, useSnapshot, type Feed } from "./data";
import type { Snapshot } from "./types";
import { CommandCenter } from "./CommandCenter";
import { FaultLab, Ledger, Presentation, Scoreboard } from "./Views";
import { CrmScreen } from "./Crm";
import { Badge, Dot, FocusContext, Mono, ago, short, utcTime } from "./ui";
import { ErrorBoundary } from "./ErrorBoundary";

type Route = "command" | "crm" | "present" | "faults" | "scores" | "ledger";
const ROUTES: { id: Route; label: string }[] = [
  { id: "command", label: "Command Center" },
  { id: "crm", label: "CRM" },
  { id: "faults", label: "Fault lab" },
  { id: "scores", label: "Scoreboard" },
  { id: "ledger", label: "Event ledger" },
  { id: "present", label: "Present" },
];

function readRoute(): Route {
  const r = window.location.hash.replace(/^#\/?/, "") as Route;
  return ROUTES.some((x) => x.id === r) ? r : "command";
}

const LEAD_KEY = "girco.dashboard.lead";
function readLead(): string | null {
  // ?lead=lead_005 in the URL wins (bookmarkable for the demo), then the viewer's last choice.
  const fromUrl = new URLSearchParams(window.location.search).get("lead");
  if (fromUrl && /^[A-Za-z0-9_-]{1,128}$/.test(fromUrl)) return fromUrl;
  try {
    return localStorage.getItem(LEAD_KEY);
  } catch {
    return null;
  }
}

function ModePill({ feed, large }: { feed: Feed; large?: boolean }) {
  const size = large ? "px-3 py-1.5 text-[13px]" : "px-2.5 py-1 text-[11px]";
  if (feed.mode === "live")
    return (
      <span className={`num inline-flex items-center gap-2 rounded-full bg-ok/10 font-medium tracking-[0.06em] text-ok ring-1 ring-inset ring-ok/25 ${size}`}>
        <Dot tone="ok" pulse /> LIVE
      </span>
    );
  if (feed.mode === "replay")
    return <span className={`num inline-flex items-center gap-2 rounded-full bg-warn font-semibold tracking-[0.06em] text-bg ${size}`}>REPLAY</span>;
  return (
    <span className={`num inline-flex items-center gap-2 rounded-full font-medium tracking-[0.06em] text-muted ring-1 ring-inset ring-line ${size}`}>
      {feed.mode === "loading" ? "CONNECTING" : "NO DATA"}
    </span>
  );
}

function Mark() {
  return (
    <span className="inline-flex h-6 w-6 items-center justify-center rounded-[7px] bg-accent-strong" aria-hidden>
      <span className="h-2.5 w-2.5 rotate-45 rounded-[2px] bg-bg" />
    </span>
  );
}

function Status({ feed, s }: { feed: Feed; s: Snapshot | null }) {
  const now = useNow(1000);
  if (!s) return null;
  const fresh = feed.lastOkAt != null && now - feed.lastOkAt < 6000 && feed.mode === "live";
  const env = s.meta.environment;
  const failing = s.meta.sandbox_errors.length > 0;
  return (
    <div className="hidden items-center gap-3 text-[12px] text-faint lg:flex">
      {env === "mock" ? (
        <Badge tone="warn">Mock sandbox</Badge>
      ) : (
        <Badge tone={failing ? "warn" : "accent"}>Official · {env}</Badge>
      )}
      <span title={`run ${s.meta.run_id}`}>
        run <Mono className="text-muted">{short(s.meta.run_id, 14)}</Mono>
      </span>
      <span className="h-3 w-px bg-line" />
      <span title="Sandbox clock (UTC)">
        <Mono className="text-muted">{utcTime(s.meta.sandbox_clock)}</Mono> sandbox
      </span>
      <span className="h-3 w-px bg-line" />
      <span className="flex items-center gap-1.5" title={`last poll ${ago(feed.lastOkAt, now)}`}>
        <Dot tone={fresh ? "ok" : feed.mode === "replay" ? "warn" : "neutral"} />
        <Mono className="text-muted">#{s.meta.max_sequence}</Mono> events
      </span>
    </div>
  );
}

function Header({ feed, s, lead, setLead, route, large }: { feed: Feed; s: Snapshot | null; lead: string | null; setLead: (l: string | null) => void; route: Route; large?: boolean }) {
  return (
    <header className="sticky top-0 z-30 border-b border-line bg-bg/95 backdrop-blur-0">
      <div className="flex h-14 items-center gap-6 px-6">
        <a href="#/" className="flex items-center gap-2.5">
          <Mark />
          <span className={`font-semibold tracking-[0.18em] text-ink ${large ? "text-[17px]" : "text-[14px]"}`}>ATLAS</span>
          {large && <span className="text-[13px] text-faint">Proof of Sale</span>}
        </a>
        {!large && (
          <nav className="flex items-center gap-0.5 overflow-x-auto">
            {ROUTES.map((r) => (
              <a
                key={r.id}
                href={`#/${r.id === "command" ? "" : r.id}`}
                className={`whitespace-nowrap rounded-md px-2.5 py-1.5 text-[13px] transition-colors ${
                  route === r.id ? "bg-raised text-ink ring-1 ring-inset ring-line" : "text-faint hover:text-ink"
                }`}
              >
                {r.label}
              </a>
            ))}
          </nav>
        )}
        <div className="ml-auto flex items-center gap-4">
          <Status feed={feed} s={s} />
          {s && s.leads.length > 1 && (route === "command" || route === "present") && (
            <select
              value={lead ?? ""}
              onChange={(e) => setLead(e.target.value || null)}
              className="max-w-[240px] rounded-md bg-raised px-2 py-1.5 text-[12px] text-ink ring-1 ring-inset ring-line focus:outline-none"
              title="Customer shown"
            >
              <option value="">Latest active · {s.leads.find((l) => l.lead_id === s.focus_lead_id)?.name ?? s.focus_lead_id}</option>
              {s.leads.map((l) => (
                <option key={l.lead_id} value={l.lead_id}>
                  {l.name ?? l.lead_id} · {l.stage}
                </option>
              ))}
            </select>
          )}
          <ModePill feed={feed} large={large} />
        </div>
      </div>
      {feed.mode === "replay" && (
        <div className="flex items-center gap-2 border-t border-warn/30 bg-warn/[0.08] px-6 py-2 text-[12px] text-warn">
          <span className="font-semibold tracking-[0.06em]">REPLAY</span>
          <span className="text-warn/90">
            Not live data. {feed.replayReason}. Snapshot taken <Mono>{utcTime(s?.meta.generated_at)} UTC</Mono>.
          </span>
        </div>
      )}
    </header>
  );
}

export default function App() {
  const [route, setRoute] = useState<Route>(readRoute);
  const [lead, setLeadState] = useState<string | null>(readLead);
  const [focused, setFocused] = useState<number | null>(null);
  const feed = useSnapshot(lead);
  const s = feed.snapshot;

  useEffect(() => {
    const onHash = () => setRoute(readRoute());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && route === "present" && !document.fullscreenElement) window.location.hash = "#/";
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [route]);

  const setLead = (l: string | null) => {
    setLeadState(l);
    try {
      if (l) localStorage.setItem(LEAD_KEY, l);
      else localStorage.removeItem(LEAD_KEY);
    } catch {
      /* per-viewer convenience only */
    }
  };

  const focus = useCallback((seq: number) => {
    setFocused(seq);
    window.setTimeout(() => setFocused((cur) => (cur === seq ? null : cur)), 2500);
  }, []);

  const present = route === "present";
  return (
    <FocusContext.Provider value={{ focus, focused }}>
      <div className={`flex min-h-screen flex-col bg-bg ${present ? "h-screen" : ""}`}>
        <Header feed={feed} s={s} lead={lead} setLead={setLead} route={route} large={present} />
        <main className={`mx-auto w-full max-w-[1760px] flex-1 px-6 py-6 ${present ? "min-h-0" : ""}`}>
          {!s ? (
            <div className="py-24 text-center text-[13px] text-faint">
              {feed.mode === "loading" ? "Connecting to the read-only API…" : `No data: ${feed.error ?? "API unavailable"} and no cached snapshot.`}
            </div>
          ) : (
            <ErrorBoundary resetKey={`${route}-${s.meta.generated_at}`}>
              {route === "present" ? (
                <Presentation s={s} />
              ) : route === "crm" ? (
                <CrmScreen
                  s={s}
                  openLead={(id, presentMode) => {
                    setLead(id);
                    window.location.hash = presentMode ? "#/present" : "#/";
                  }}
                />
              ) : route === "faults" ? (
                <FaultLab s={s} />
              ) : route === "scores" ? (
                <Scoreboard s={s} />
              ) : route === "ledger" ? (
                <Ledger s={s} />
              ) : (
                <CommandCenter s={s} />
              )}
            </ErrorBoundary>
          )}
        </main>
        {present && (
          <div className="flex items-center justify-between border-t border-line px-6 py-2.5 text-[12px] text-faint">
            <span>Same data as the Command Center · Esc to exit</span>
            <div className="flex gap-3">
              <button type="button" className="hover:text-ink" onClick={() => document.documentElement.requestFullscreen?.()}>
                Full screen
              </button>
              <a href="#/" className="hover:text-ink">
                Exit
              </a>
            </div>
          </div>
        )}
      </div>
    </FocusContext.Provider>
  );
}
