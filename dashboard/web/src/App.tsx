import { useCallback, useEffect, useState } from "react";
import { useNow, useSnapshot, type Feed } from "./data";
import type { Snapshot } from "./types";
import { CommandCenter } from "./CommandCenter";
import { FaultLab, Ledger, Presentation, Scoreboard } from "./Views";
import { Badge, Dot, FocusContext, Mono, ago, utcTime } from "./ui";
import { ErrorBoundary } from "./ErrorBoundary";

type Route = "command" | "present" | "faults" | "scores" | "ledger";
const ROUTES: { id: Route; label: string }[] = [
  { id: "command", label: "Command Center" },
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
  const size = large ? "px-3 py-1 text-base" : "px-2 py-0.5 text-[12px]";
  if (feed.mode === "live")
    return (
      <span className={`num inline-flex items-center gap-2 rounded border border-ok/50 font-medium text-ok ${size}`}>
        <Dot tone="ok" /> LIVE
      </span>
    );
  if (feed.mode === "replay") return <span className={`num inline-flex items-center gap-2 rounded bg-warn font-semibold text-bg ${size}`}>REPLAY</span>;
  return <span className={`num rounded border border-line text-muted ${size}`}>{feed.mode === "loading" ? "CONNECTING" : "NO DATA"}</span>;
}

function SandboxBadge({ s }: { s: Snapshot | null }) {
  if (!s) return null;
  const env = s.meta.environment;
  const failing = s.meta.sandbox_errors.length > 0;
  return (
    <span className="flex items-center gap-1.5">
      {env === "mock" ? <Badge tone="warn">MOCK SANDBOX</Badge> : <Badge tone="accent">OFFICIAL · {env.toUpperCase()}</Badge>}
      <span className="text-faint">{env === "mock" ? "offline fixture" : failing ? "sandbox reads failing" : "connected"}</span>
      {failing && <Dot tone="warn" />}
    </span>
  );
}

function Header({ feed, s, lead, setLead, route, large }: { feed: Feed; s: Snapshot | null; lead: string | null; setLead: (l: string | null) => void; route: Route; large?: boolean }) {
  const now = useNow(1000);
  const fresh = feed.lastOkAt != null && now - feed.lastOkAt < 6000 && feed.mode === "live";
  return (
    <header className="border-b border-line bg-bg">
      <div className="flex flex-wrap items-center gap-x-5 gap-y-2 px-5 py-3">
        <div className="flex items-baseline gap-3">
          <span className={`font-semibold tracking-[0.22em] text-ink ${large ? "text-2xl" : "text-lg"}`}>ATLAS</span>
          <span className="text-[12px] text-faint">{route === "present" ? "Proof of Sale" : "Command Center"}</span>
        </div>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[12px] text-muted">
          <span>
            run <Mono className="text-ink">{s?.meta.run_id ?? "—"}</Mono>
          </span>
          <SandboxBadge s={s} />
          <span>
            sandbox clock <Mono className="text-ink">{utcTime(s?.meta.sandbox_clock)}</Mono>
          </span>
          <span className="flex items-center gap-1.5">
            <Dot tone={fresh ? "ok" : feed.mode === "replay" ? "warn" : "neutral"} />
            events <Mono className="text-ink">#{s?.meta.max_sequence ?? 0}</Mono>
            <span className="text-faint">· polled {ago(feed.lastOkAt, now)}</span>
          </span>
        </div>
        <div className="ml-auto flex items-center gap-3">
          {s && s.leads.length > 1 && route !== "ledger" && route !== "faults" && route !== "scores" && (
            <select
              value={lead ?? ""}
              onChange={(e) => setLead(e.target.value || null)}
              className="num max-w-[260px] rounded border border-line bg-inset px-2 py-1 text-[12px] text-ink"
              title="Customer shown"
            >
              <option value="">latest active · {s.focus_lead_id}</option>
              {s.leads.map((l) => (
                <option key={l.lead_id} value={l.lead_id}>
                  {l.lead_id} · {l.name ?? ""} · {l.stage}
                </option>
              ))}
            </select>
          )}
          <ModePill feed={feed} large={large} />
        </div>
      </div>
      {feed.mode === "replay" && (
        <div className="border-t border-warn/40 bg-warn/10 px-5 py-1.5 text-[12px] text-warn">
          REPLAY — not live data. {feed.replayReason}. Snapshot taken <Mono>{utcTime(s?.meta.generated_at)} UTC</Mono>.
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
        {!present && (
          <nav className="flex gap-1 overflow-x-auto border-b border-line px-5">
            {ROUTES.map((r) => (
              <a
                key={r.id}
                href={`#/${r.id === "command" ? "" : r.id}`}
                className={`-mb-px whitespace-nowrap border-b-2 px-3 py-2 text-[13px] ${route === r.id ? "border-accent text-ink" : "border-transparent text-muted hover:text-ink"}`}
              >
                {r.label}
              </a>
            ))}
          </nav>
        )}
        <main className={`flex-1 px-5 py-4 ${present ? "min-h-0" : ""}`}>
          {!s ? (
            <div className="py-20 text-center text-muted">
              {feed.mode === "loading" ? "Connecting to the read-only API…" : `No data: ${feed.error ?? "API unavailable"} and no cached snapshot.`}
            </div>
          ) : (
            <ErrorBoundary resetKey={`${route}-${s.meta.generated_at}`}>
              {route === "present" ? (
                <Presentation s={s} />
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
          <div className="flex items-center justify-between border-t border-line px-5 py-2 text-[12px] text-faint">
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
