import { EVENT_LABEL } from "./labels";
import { useCallback, useEffect, useState } from "react";
import { useNow, useSnapshot, type Feed } from "./data";
import type { JourneyItem, Snapshot } from "./types";
import { CommandCenter } from "./CommandCenter";
import { FaultLab, Ledger, Presentation, Scoreboard } from "./Views";
import { CaseIndex } from "./CaseIndex";
import { CaseReplay } from "./CaseReplay";
import { CrmScreen } from "./Crm";
import { Badge, Dot, FocusContext, Icon, Mono, ago, short, utcTime } from "./ui";
import { ErrorBoundary } from "./ErrorBoundary";

type Route = "command" | "crm" | "present" | "faults" | "scores" | "ledger" | "replay";
const ROUTES: { id: Route; label: string }[] = [
  { id: "command", label: "Command Center" },
  { id: "crm", label: "CRM" },
  { id: "faults", label: "Fault lab" },
  { id: "scores", label: "Scoreboard" },
  { id: "ledger", label: "Event ledger" },
  { id: "present", label: "Present" },
];

function readRoute(): Route {
  const r = window.location.hash.replace(/^#\/?/, "").split("?", 1)[0] as Route;
  if (r === "replay") return r;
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
      <span className={`inline-flex items-center gap-2 rounded-md border border-line bg-inset font-semibold text-ink ${size}`}>
        <Dot tone="ok" /> Live
      </span>
    );
  if (feed.mode === "replay")
    return <span className={`inline-flex items-center gap-2 rounded-md bg-warn font-semibold text-bg ${size}`}>REPLAY</span>;
  return (
    <span className={`inline-flex items-center gap-2 rounded-md border border-line font-medium text-muted ${size}`}>
      {feed.mode === "loading" ? "Connecting" : "No data"}
    </span>
  );
}

function Brand({ presentation = false }: { presentation?: boolean }) {
  return (
    <a href="#/" aria-label="ATLAS" className="brand rounded-md">
      <span className="brand-name">Atlas<span aria-hidden="true">.</span></span>
      {presentation && <span className="stage-brand-label">Presentation</span>}
    </a>
  );
}

function WorkspaceNavigation({ route }: { route: Route }) {
  return (
    <aside className="workspace-nav">
      <div className="workspace-brand"><Brand /></div>
      <nav aria-label="Dashboard">
        {ROUTES.map(({ id, label }) => (
          <a key={id} href={`#/${id === "command" ? "" : id}`} aria-current={route === id ? "page" : undefined}>
            {label}{id === "present" && <Icon.arrow size={15} />}
          </a>
        ))}
      </nav>
    </aside>
  );
}

function Status({ feed, s, compact = false }: { feed: Feed; s: Snapshot | null; compact?: boolean }) {
  const now = useNow(1000);
  if (!s) return null;
  const fresh = feed.lastOkAt != null && now - feed.lastOkAt < 6000 && feed.mode === "live";
  const env = s.meta.environment;
  const failing = s.meta.sandbox_errors.length > 0;
  return (
    <div className="feed-environment flex min-w-0 items-center gap-3 text-xs text-faint">
      {env === "mock" ? (
        <span className="whitespace-nowrap text-muted">Mock sandbox</span>
      ) : (
        <Badge tone={failing ? "warn" : "accent"}>Official · {env}</Badge>
      )}
      {!compact && <>
        <span title={`run ${s.meta.run_id}`} className="hidden whitespace-nowrap min-[1640px]:inline">
          run <Mono className="text-muted">{short(s.meta.run_id, 14)}</Mono>
        </span>
        <span title="Sandbox clock (UTC)" className="hidden whitespace-nowrap min-[1640px]:inline">
          <span className="text-muted">{utcTime(s.meta.sandbox_clock)}</span> UTC
        </span>
        <span className="hidden h-3 w-px bg-line lg:inline" />
        <span className="hidden lg:inline-flex"><Ticker s={s} fresh={fresh} title={`last poll ${ago(feed.lastOkAt, now)}`} replay={feed.mode === "replay"} /></span>
      </>}
    </div>
  );
}

// The newest sandbox event, so the screen visibly moves while the agent works.
function Ticker({ s, fresh, title, replay }: { s: Snapshot; fresh: boolean; title: string; replay: boolean }) {
  const last = s.ledger.reduce<Snapshot["ledger"][number] | null>((m, r) => (r.seq != null && (m?.seq == null || r.seq > m.seq) ? r : m), null);
  const name = last?.lead_id ? (s.crm?.rows.find((r) => r.lead_id === last.lead_id)?.name ?? last.lead_id) : null;
  const win = last?.type?.startsWith("order.confirmed");
  return (
    <span className="flex min-w-0 items-center gap-2" title={`${title}${last ? ` · ${last.type}` : ""}`}>
      <Dot tone={fresh ? "accent" : replay ? "warn" : "neutral"} pulse={fresh} />
      <Mono className="text-muted">#{s.meta.max_sequence}</Mono>
      {last ? (
        <span key={last.seq ?? last.event_id} className="rise flex min-w-0 max-w-[300px] items-center gap-1.5">
          <span className={`whitespace-nowrap ${win ? "text-ok" : "text-ink"}`}>{EVENT_LABEL[last.type] ?? last.type}</span>
          {name && <span className="truncate text-faint">· {name}</span>}
        </span>
      ) : (
        <span>no events yet</span>
      )}
    </span>
  );
}

function Header({ feed, s, lead, setLead, route, large }: { feed: Feed; s: Snapshot | null; lead: string | null; setLead: (l: string | null) => void; route: Route; large?: boolean }) {
  return (
    <header className="workspace-header">
      <div className="workspace-toolbar">
        {large ? <Brand presentation /> : <Status feed={feed} s={s} compact={route === "replay"} />}
        <div className="ml-auto flex shrink-0 items-center gap-3">
          {large && <Status feed={feed} s={s} compact />}
          {s && s.leads.length > 0 && (route === "command" || route === "present") &&
            <CaseIndex s={s} selected={lead} onSelect={setLead} />}
          <ModePill feed={feed} large={large} />
        </div>
      </div>
      {feed.mode === "replay" && (
        <div className="flex items-center gap-2 border-t border-warn/30 bg-warn/[0.08] px-6 py-2 text-[12px] text-warn">
          <span className="text-warn/90" title={feed.replayReason ?? undefined}>
            {s?.meta.environment === "mock" ? "Recorded mock sandbox" : "Recorded official sandbox"} · {utcTime(s?.meta.generated_at)} UTC
          </span>
        </div>
      )}
    </header>
  );
}

export default function App() {
  const [route, setRoute] = useState<Route>(readRoute);
  const [lead, setLeadState] = useState<string | null>(readLead);
  const [focused, setFocused] = useState<{ seq: number; kind?: JourneyItem["kind"] } | null>(null);
  const feed = useSnapshot(lead);
  const s = feed.snapshot;

  useEffect(() => {
    const onHash = () => setRoute(readRoute());
    const onHistory = () => { setLeadState(readLead()); setFocused(null); };
    window.addEventListener("hashchange", onHash);
    window.addEventListener("popstate", onHistory);
    return () => {
      window.removeEventListener("hashchange", onHash);
      window.removeEventListener("popstate", onHistory);
    };
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !document.querySelector("dialog[open]") && route === "present" && !document.fullscreenElement) window.location.hash = "#/";
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [route]);

  const setLead = (l: string | null) => {
    setLeadState(l);
    setFocused(null);
    const url = new URL(window.location.href);
    if (l) url.searchParams.set("lead", l);
    else url.searchParams.delete("lead");
    window.history.replaceState(window.history.state, "", url);
    try {
      if (l) localStorage.setItem(LEAD_KEY, l);
      else localStorage.removeItem(LEAD_KEY);
    } catch {
      /* per-viewer convenience only */
    }
  };

  const focus = useCallback((seq: number, kind?: JourneyItem["kind"]) => setFocused({ seq, kind }), []);
  useEffect(() => {
    if (!focused) return;
    const timer = window.setTimeout(() => setFocused(null), 2500);
    return () => window.clearTimeout(timer);
  }, [focused]);

  const present = route === "present";
  return (
    <FocusContext.Provider value={{ focus, focused: focused?.seq ?? null, focusedKind: focused?.kind }}>
      <div className={present ? "atlas-presentation" : "atlas-app"}>
        {!present && <WorkspaceNavigation route={route} />}
        <div className="atlas-content">
          <Header feed={feed} s={s} lead={lead} setLead={setLead} route={route} large={present} />
          <main className={present ? "atlas-stage" : route === "command" ? "atlas-workspace atlas-case" : "atlas-workspace"}>
            {!s ? (
              <div className="py-24 text-center text-[13px] text-faint">
                {feed.mode === "loading" ? "Connecting to the read-only API…" : `No data: ${feed.error ?? "API unavailable"} and no cached snapshot.`}
              </div>
            ) : (
              <ErrorBoundary resetKey={`${route}-${s.meta.generated_at}`}>
                {route === "present" ? (
                  <Presentation s={s} />
                ) : route === "replay" ? (
                  <CaseReplay s={s} requested={lead} choose={setLead} />
                ) : route === "crm" ? (
                  <CrmScreen
                    s={s}
                    replay={feed.mode === "replay"}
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
            <div className="stage-footer flex items-center justify-between text-[12px] text-muted">
              <span>Esc to exit</span>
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
      </div>
    </FocusContext.Provider>
  );
}
