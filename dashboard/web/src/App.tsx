import { EVENT_LABEL } from "./labels";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useNow, useSnapshot, type Feed } from "./data";
import type { JourneyItem, Snapshot } from "./types";
import { CommandCenter } from "./CommandCenter";
import { FaultLab, Ledger, Presentation, Scoreboard } from "./Views";
import { CaseIndex } from "./CaseIndex";
import { CaseReplay } from "./CaseReplay";
import { CrmScreen } from "./Crm";
import { Dot, FocusContext, Icon, Mono, ago, short, utcTime } from "./ui";
import { withSandboxTurns } from "./sandboxTurns";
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

// One compact source status: what the screen shows (live or recorded) and where it comes from.
// The snapshot time, run and clock stay one click away instead of competing with the case.
function SourceStatus({ feed, s, ticker = false }: { feed: Feed; s: Snapshot | null; ticker?: boolean }) {
  const now = useNow(1000);
  const ref = useRef<HTMLDetailsElement>(null);
  useEffect(() => {
    const close = (e: Event) => {
      const el = ref.current;
      if (!el?.open) return;
      if (e instanceof KeyboardEvent) {
        if (e.key !== "Escape") return;
        e.stopPropagation(); // Escape closes the details first, and does not also leave the presentation
        el.open = false;
        el.querySelector("summary")?.focus();
      } else if (!el.contains(e.target as Node)) el.open = false;
    };
    window.addEventListener("keydown", close, true);
    document.addEventListener("pointerdown", close);
    return () => {
      window.removeEventListener("keydown", close, true);
      document.removeEventListener("pointerdown", close);
    };
  }, []);
  if (!s) return <span className="source-status-plain">{feed.mode === "loading" ? "Connecting…" : "No data"}</span>;
  const official = s.meta.environment !== "mock";
  // Three different reasons a snapshot is not live, each said plainly:
  // the server was started on a saved recording; the API stopped answering; or the first poll is still out.
  const served = feed.mode === "replay" && !feed.error && s.meta.mode === "replay";
  // dashboard/server.py marks its own fallback with this reason; a --replay recording has a different one.
  const serverFallback = served && /^Live read failed/.test(s.meta.replay_reason ?? "");
  const recorded = served && !serverFallback;
  const offline = (feed.mode === "replay" && !!feed.error) || serverFallback;
  const connecting = feed.mode === "loading" || (feed.mode === "replay" && !feed.error && !recorded);
  const replay = recorded || offline;
  const fresh = feed.mode === "live" && feed.lastOkAt != null && now - feed.lastOkAt < 6000;
  const failing = s.meta.sandbox_errors.length > 0;
  const state = recorded ? "Recorded" : offline ? "Offline" : connecting ? "Connecting" : feed.mode === "live" ? "Live" : "No data";
  const tone = replay || failing ? "warn" : fresh ? "ok" : "neutral";
  const generated = s.meta.generated_at ? new Date(s.meta.generated_at) : null;
  const day = generated && !Number.isNaN(generated.getTime())
    ? generated.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }) : null;
  const last = latestEvent(s);
  return (
    <div className="source-cluster">
      <details ref={ref} className="source-status" data-tone={tone}>
        <summary aria-label={`${state} · ${official ? "Official sandbox" : "Mock sandbox"}. Show source details`}>
          <Dot tone={tone} pulse={fresh} />
          <span className="source-state">{state}</span>
          <span className="source-sep" aria-hidden="true">·</span>
          <span>{official ? "Official sandbox" : "Mock sandbox"}</span>
          <i aria-hidden="true" />
        </summary>
        <div className="source-details">
          <dl>
            {offline && <div><dt>Connection</dt><dd className="text-warn">{serverFallback ? "The server could not read live data" : `API not responding · last live poll ${ago(feed.lastOkAt, now)}`}</dd></div>}
            <div><dt>{replay ? "Snapshot" : "Last update"}</dt>
              <dd>{replay ? <>{day} · <Mono>{utcTime(s.meta.generated_at)}</Mono> UTC</> : ago(feed.lastOkAt, now)}</dd></div>
            <div><dt>Source</dt><dd>{official ? `Official sandbox · ${s.meta.environment}` : "Local mock sandbox"}</dd></div>
            <div><dt>Run</dt><dd><Mono>{short(s.meta.run_id, 14)}</Mono></dd></div>
            <div><dt>Sandbox clock</dt><dd><Mono>{utcTime(s.meta.sandbox_clock)}</Mono> UTC</dd></div>
            <div><dt>Latest event</dt><dd>{last ? <><Mono>#{last.seq}</Mono> {last.label}{last.name ? ` · ${last.name}` : ""}</> : "None yet"}</dd></div>
            {failing && <div><dt>Sandbox errors</dt><dd className="text-warn">{s.meta.sandbox_errors.length}</dd></div>}
          </dl>
          {recorded && <p>A saved recording. Nothing on screen changes until the dashboard is started on live data.</p>}
          {offline && <p>The connection dropped. This is the last snapshot received; the page reconnects by itself.</p>}
        </div>
      </details>
      {ticker && feed.mode === "live" && <span className="hidden lg:inline-flex"><Ticker s={s} /></span>}
    </div>
  );
}

function latestEvent(s: Snapshot) {
  const last = s.ledger.reduce<Snapshot["ledger"][number] | null>((m, r) => (r.seq != null && (m?.seq == null || r.seq > m.seq) ? r : m), null);
  if (!last) return null;
  const name = last.lead_id ? (s.crm?.rows.find((r) => r.lead_id === last.lead_id)?.name ?? last.lead_id) : null;
  return { seq: last.seq, type: last.type, key: last.seq ?? last.event_id, label: EVENT_LABEL[last.type] ?? last.type, name };
}

// The newest sandbox event, shown only while live so the screen visibly moves as the agent works.
function Ticker({ s }: { s: Snapshot }) {
  const last = latestEvent(s);
  if (!last) return null;
  return (
    <span key={last.key} className="rise source-ticker" title={last.type}>
      <Mono>#{last.seq}</Mono>
      <span className={last.type.startsWith("order.confirmed") ? "text-ok" : "text-ink"}>{last.label}</span>
      {last.name && <span className="truncate text-faint">· {last.name}</span>}
    </span>
  );
}

function Header({ feed, s, lead, setLead, route, large }: { feed: Feed; s: Snapshot | null; lead: string | null; setLead: (l: string | null) => void; route: Route; large?: boolean }) {
  const picker = s && s.leads.length > 0 && (route === "command" || route === "present" || route === "replay");
  return (
    <header className="workspace-header">
      <div className="workspace-toolbar">
        {large && <Brand presentation />}
        <SourceStatus feed={feed} s={s} ticker={!large} />
        {picker && <div className="toolbar-picker"><CaseIndex s={s} selected={lead} onSelect={setLead} /></div>}
      </div>
    </header>
  );
}

export default function App() {
  const [route, setRoute] = useState<Route>(readRoute);
  const [lead, setLeadState] = useState<string | null>(readLead);
  const [focused, setFocused] = useState<{ seq: number; kind?: JourneyItem["kind"] } | null>(null);
  const feed = useSnapshot(lead);
  const s = useMemo(() => (feed.snapshot ? withSandboxTurns(feed.snapshot) : null), [feed.snapshot]);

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
                  <CaseReplay s={s} requested={lead} />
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
