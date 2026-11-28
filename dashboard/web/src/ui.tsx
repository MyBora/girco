import { createContext, useContext, type ReactNode } from "react";
import type { Channel } from "./types";

// ---------- formatting ----------
export function money(minor: number, currency: string, exponent = 2) {
  const value = (minor / 10 ** exponent).toFixed(exponent);
  return currency === "USD" ? `$${value}` : `${value} ${currency}`;
}

export function utcTime(iso: string | null | undefined) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return d.toISOString().slice(11, 19);
}

export function ago(ms: number | null, now: number) {
  if (ms == null) return "never";
  const s = Math.max(0, Math.round((now - ms) / 1000));
  return s < 60 ? `${s}s ago` : `${Math.floor(s / 60)}m ${s % 60}s ago`;
}

export function short(id: string | null | undefined, n = 8) {
  if (!id) return "—";
  return id.length > n + 3 ? `${id.slice(0, n)}…` : id;
}

// ---------- focus: clicking an event reference highlights it in the journey ----------
export const FocusContext = createContext<{ focus: (seq: number) => void; focused: number | null }>({
  focus: () => {},
  focused: null,
});

export function SeqLink({ seq, label }: { seq: number | null | undefined; label?: string }) {
  const { focus } = useContext(FocusContext);
  if (seq == null) return <span className="num text-faint">—</span>;
  return (
    <button
      type="button"
      onClick={() => focus(seq)}
      title={`Highlight event #${seq}`}
      className="num rounded border border-line px-1.5 py-px text-[11px] text-accent hover:border-accent"
    >
      {label ?? `#${seq}`}
    </button>
  );
}

// ---------- primitives ----------
export function Panel({
  title,
  aside,
  children,
  className = "",
}: {
  title: ReactNode;
  aside?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`rounded-lg border border-line bg-surface ${className}`}>
      <header className="flex items-center justify-between gap-3 border-b border-line px-4 py-2.5">
        <h2 className="text-[12px] font-medium uppercase tracking-[0.08em] text-muted">{title}</h2>
        {aside}
      </header>
      <div className="p-4">{children}</div>
    </section>
  );
}

type Tone = "ok" | "warn" | "bad" | "accent" | "neutral";
const toneClass: Record<Tone, string> = {
  ok: "text-ok border-ok/40",
  warn: "text-warn border-warn/40",
  bad: "text-bad border-bad/50",
  accent: "text-accent border-accent/40",
  neutral: "text-muted border-line",
};

export function Badge({ tone = "neutral", children, className = "" }: { tone?: Tone; children: ReactNode; className?: string }) {
  return (
    <span className={`inline-flex items-center gap-1.5 rounded border px-1.5 py-px text-[11px] font-medium ${toneClass[tone]} ${className}`}>
      {children}
    </span>
  );
}

export function Dot({ tone }: { tone: Tone }) {
  const bg = { ok: "bg-ok", warn: "bg-warn", bad: "bg-bad", accent: "bg-accent", neutral: "bg-faint" }[tone];
  return <span className={`inline-block h-1.5 w-1.5 rounded-full ${bg}`} />;
}

export type StepState = "verified" | "pending" | "blocked" | "na";
export function StepIcon({ state, size = 20 }: { state: StepState; size?: number }) {
  const common = { width: size, height: size, viewBox: "0 0 20 20", fill: "none", strokeWidth: 1.8 };
  if (state === "verified")
    return (
      <svg {...common} className="shrink-0 text-ok" stroke="currentColor" aria-label="verified">
        <circle cx="10" cy="10" r="8.5" />
        <path d="M6 10.5l2.6 2.5L14 7.5" />
      </svg>
    );
  if (state === "blocked")
    return (
      <svg {...common} className="shrink-0 text-bad" stroke="currentColor" aria-label="blocked">
        <circle cx="10" cy="10" r="8.5" />
        <path d="M7 7l6 6M13 7l-6 6" />
      </svg>
    );
  if (state === "pending")
    return (
      <svg {...common} className="shrink-0 text-warn" stroke="currentColor" aria-label="pending">
        <circle cx="10" cy="10" r="8.5" strokeDasharray="3 3" />
      </svg>
    );
  return (
    <svg {...common} className="shrink-0 text-faint" stroke="currentColor" aria-label="not applicable">
      <circle cx="10" cy="10" r="8.5" />
      <path d="M6.5 10h7" />
    </svg>
  );
}

const channelLabel: Record<Channel, string> = { voice: "VOICE", whatsapp: "WHATSAPP", email: "EMAIL" };
export function ChannelTag({ channel, size = "sm" }: { channel: Channel | null | undefined; size?: "sm" | "lg" }) {
  if (!channel) return null;
  return (
    <span
      className={`num inline-block rounded border border-line text-muted ${
        size === "lg" ? "px-2 py-0.5 text-sm" : "px-1.5 py-px text-[10px]"
      }`}
    >
      {channelLabel[channel]}
    </span>
  );
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="rounded-md border border-dashed border-line px-4 py-5 text-center">
      <div className="text-sm text-muted">{title}</div>
      {children && <div className="mt-1 text-[12px] leading-relaxed text-faint">{children}</div>}
    </div>
  );
}

export function Mono({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <span className={`num ${className}`}>{children}</span>;
}
