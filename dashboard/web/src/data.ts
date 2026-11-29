import { useEffect, useState } from "react";
import type { Snapshot } from "./types";

const POLL_MS = 2000;
const TIMEOUT_MS = 10000;
const CACHE_KEY = "girco.dashboard.snapshot";
export const SCHEMA = 7; // must match dashboard/snapshot.py SCHEMA

export interface Feed {
  snapshot: Snapshot | null;
  /** live = this poll succeeded; replay = server or client is serving cached data */
  mode: "live" | "replay" | "loading" | "unavailable";
  replayReason: string | null;
  lastOkAt: number | null;
  lastAttemptAt: number | null;
  error: string | null;
}

function cacheKey(lead: string | null) {
  return CACHE_KEY + (lead ? ".lead." + lead : ".latest");
}

function readCache(lead: string | null): Snapshot | null {
  try {
    const raw = localStorage.getItem(cacheKey(lead));
    const snap = raw ? (JSON.parse(raw) as Snapshot) : null;
    return snap?.meta?.schema === SCHEMA ? snap : null; // never render a snapshot from another app version
  } catch {
    return null;
  }
}

function writeCache(lead: string | null, s: Snapshot) {
  try {
    localStorage.setItem(cacheKey(lead), JSON.stringify(s));
  } catch {
    /* storage full or blocked: live view still works */
  }
}

function initialFeed(lead: string | null): Feed & { selection: string | null } {
  const cached = readCache(lead);
  return {
    selection: lead, snapshot: cached, mode: cached ? "replay" : "loading",
    replayReason: cached ? "Cached snapshot shown until the first live poll returns" : null,
    lastOkAt: null, lastAttemptAt: null, error: null,
  };
}

export function useSnapshot(lead: string | null): Feed {
  const [feed, setFeed] = useState<Feed & { selection: string | null }>(() => initialFeed(lead));
  useEffect(() => {
    let stopped = false;
    let timer: number | undefined;

    setFeed(initialFeed(lead));
    async function poll() {
      const attempt = Date.now();
      const q = lead ? `?lead=${encodeURIComponent(lead)}` : "";
      try {
        const res = await fetch(`/api/snapshot${q}`, { signal: AbortSignal.timeout(TIMEOUT_MS), cache: "no-store" });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const snap = (await res.json()) as Snapshot;
        if (stopped) return;
        if (snap.meta.mode === "live") writeCache(lead, snap);
        setFeed({
          selection: lead,
          snapshot: snap,
          mode: snap.meta.mode,
          replayReason: snap.meta.mode === "replay" ? snap.meta.replay_reason ?? "Server replay" : null,
          lastOkAt: attempt,
          lastAttemptAt: attempt,
          error: null,
        });
      } catch (e) {
        if (stopped) return;
        const msg = e instanceof Error ? e.message : String(e);
        setFeed((prev) => {
          const snap = prev.selection === lead ? prev.snapshot : readCache(lead);
          return {
            selection: lead,
            snapshot: snap,
            mode: snap ? "replay" : "unavailable",
            replayReason: snap ? `API unreachable (${msg}); showing last good snapshot` : null,
            lastOkAt: prev.lastOkAt,
            lastAttemptAt: attempt,
            error: msg,
          };
        });
      } finally {
        if (!stopped) timer = window.setTimeout(poll, POLL_MS);
      }
    }
    poll();
    return () => {
      stopped = true;
      window.clearTimeout(timer);
    };
  }, [lead]);

  return feed.selection === lead ? feed : initialFeed(lead);
}

export function useNow(intervalMs = 1000) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    const t = window.setInterval(() => setNow(Date.now()), intervalMs);
    return () => window.clearInterval(t);
  }, [intervalMs]);
  return now;
}
