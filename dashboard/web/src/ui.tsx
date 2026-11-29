import { createContext, useContext, type ReactNode } from "react";
import type { Channel, JourneyItem } from "./types";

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

// ---------- icons (functional, 1.6px stroke, currentColor) ----------
type IconProps = { size?: number; className?: string };
const base = (size: number) => ({ width: size, height: size, viewBox: "0 0 16 16", fill: "none", stroke: "currentColor", strokeWidth: 1.6, strokeLinecap: "round" as const, strokeLinejoin: "round" as const });

export const Icon = {
  voice: ({ size = 12, className = "" }: IconProps) => (
    <svg {...base(size)} className={className} aria-hidden>
      <path d="M5.2 2.5 3.4 3.1c-.6.2-1 .8-.9 1.4.6 4.3 4.1 7.8 8.4 8.4.6.1 1.2-.3 1.4-.9l.6-1.8-2.5-1.3-1.2 1.2a6.2 6.2 0 0 1-3.2-3.2l1.2-1.2z" />
    </svg>
  ),
  whatsapp: ({ size = 12, className = "" }: IconProps) => (
    <svg {...base(size)} className={className} aria-hidden>
      <path d="M2.8 13.2 3.6 10.6A5.5 5.5 0 1 1 5.6 12.5z" />
    </svg>
  ),
  email: ({ size = 12, className = "" }: IconProps) => (
    <svg {...base(size)} className={className} aria-hidden>
      <rect x="2" y="3.5" width="12" height="9" rx="1.6" />
      <path d="m2.6 4.4 5.4 4.1 5.4-4.1" />
    </svg>
  ),
  check: ({ size = 12, className = "" }: IconProps) => (
    <svg {...base(size)} className={className} aria-hidden>
      <path d="m3.5 8.3 2.8 2.7 6.2-6.3" />
    </svg>
  ),
  x: ({ size = 12, className = "" }: IconProps) => (
    <svg {...base(size)} className={className} aria-hidden>
      <path d="m4.5 4.5 7 7m0-7-7 7" />
    </svg>
  ),
  arrow: ({ size = 12, className = "" }: IconProps) => (
    <svg {...base(size)} className={className} aria-hidden>
      <path d="M3 8h10m-3.5-3.5L13 8l-3.5 3.5" />
    </svg>
  ),
  clock: ({ size = 12, className = "" }: IconProps) => (
    <svg {...base(size)} className={className} aria-hidden>
      <circle cx="8" cy="8" r="5.6" />
      <path d="M8 5v3.2l2 1.3" />
    </svg>
  ),
  tag: ({ size = 12, className = "" }: IconProps) => (
    <svg {...base(size)} className={className} aria-hidden>
      <path d="M2.5 8.2V3.4c0-.5.4-.9.9-.9h4.8l5.3 5.3-5.7 5.7z" />
      <circle cx="5.6" cy="5.6" r="0.9" />
    </svg>
  ),
  receipt: ({ size = 12, className = "" }: IconProps) => (
    <svg {...base(size)} className={className} aria-hidden>
      <path d="M4 2.5h8v11l-2-1.2-2 1.2-2-1.2-2 1.2z" />
      <path d="M6 6h4M6 8.5h4" />
    </svg>
  ),
  shield: ({ size = 12, className = "" }: IconProps) => (
    <svg {...base(size)} className={className} aria-hidden>
      <path d="M8 2.2 12.8 4v3.6c0 3-2 5.2-4.8 6.2-2.8-1-4.8-3.2-4.8-6.2V4z" />
    </svg>
  ),
  database: ({ size = 12, className = "" }: IconProps) => (
    <svg {...base(size)} className={className} aria-hidden>
      <ellipse cx="8" cy="4" rx="4.8" ry="1.8" />
      <path d="M3.2 4v8c0 1 2.1 1.8 4.8 1.8s4.8-.8 4.8-1.8V4M3.2 8c0 1 2.1 1.8 4.8 1.8s4.8-.8 4.8-1.8" />
    </svg>
  ),
  hand: ({ size = 12, className = "" }: IconProps) => (
    <svg {...base(size)} className={className} aria-hidden>
      <path d="M3 8.5 6.2 11.7 13 4.9" />
      <path d="M3 4.5h4" />
    </svg>
  ),
  search: ({ size = 12, className = "" }: IconProps) => (
    <svg {...base(size)} className={className} aria-hidden>
      <circle cx="7" cy="7" r="4.2" />
      <path d="m10.2 10.2 3 3" />
    </svg>
  ),
};

// ---------- focus: clicking an event reference highlights it in the journey ----------
export const FocusContext = createContext<{ focus: (seq: number, kind?: JourneyItem["kind"]) => void; focused: number | null; focusedKind?: JourneyItem["kind"] }>({
  focus: () => {},
  focused: null,
});

export function SeqLink({ seq, label, kind }: { seq: number | null | undefined; label?: ReactNode; kind?: JourneyItem["kind"] }) {
  const { focus } = useContext(FocusContext);
  if (seq == null) return <span className="num text-faint">—</span>;
  return (
    <button
      type="button"
      onClick={() => focus(seq, kind)}
      title={`Show event #${seq} in the journey`}
      className="rounded-md px-1.5 py-px text-xs text-accent transition-colors hover:bg-accent/15"
    >
      {label ?? <Mono>#{seq}</Mono>}
    </button>
  );
}

// ---------- primitives ----------
export function Panel({
  title,
  aside,
  subtitle,
  children,
  className = "",
  style,
}: {
  title: ReactNode;
  aside?: ReactNode;
  subtitle?: ReactNode;
  children: ReactNode;
  className?: string;
  style?: React.CSSProperties;
}) {
  return (
    <section className={`workspace-panel rise min-w-0 rounded-xl border border-line bg-surface ${className}`} style={style}>
      <header className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2 px-5 pt-5 pb-4">
        <div className="min-w-0">
          <h2 className="panel-title text-ink">{title}</h2>
          {subtitle && <p className="mt-1 text-[13px] text-faint">{subtitle}</p>}
        </div>
        {aside}
      </header>
      <div className="panel-body px-5 pb-5">{children}</div>
    </section>
  );
}

export function PageHeading({ title, children, aside }: { title: string; children?: ReactNode; aside?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-4 pb-1">
      <div>
        <h1 className="page-title">{title}</h1>
        {children && <p className="mt-2 text-[14px] text-muted">{children}</p>}
      </div>
      {aside}
    </div>
  );
}

export function Segmented<T extends string>({ label, value, onChange, options }: {
  label: string; value: T; onChange: (value: T) => void; options: { id: T; label: ReactNode }[];
}) {
  return (
    <div role="group" aria-label={label} className="inline-flex flex-wrap gap-1 rounded-lg border border-line bg-inset p-1">
      {options.map(({ id, label }) => (
        <button key={id} type="button" onClick={() => onChange(id)} aria-pressed={value === id}
          className={`rounded-md px-2.5 py-1 text-[13px] font-medium transition-colors ${value === id ? "bg-raised text-ink" : "text-muted hover:text-ink"}`}>
          {label}
        </button>
      ))}
    </div>
  );
}
type Tone = "ok" | "warn" | "bad" | "accent" | "neutral";
const toneClass: Record<Tone, string> = {
  ok: "bg-ok/10 text-ok ring-ok/20",
  warn: "bg-warn/10 text-warn ring-warn/25",
  bad: "bg-bad/10 text-bad ring-bad/25",
  accent: "bg-accent/10 text-accent ring-accent/25",
  neutral: "bg-white/[0.03] text-muted ring-line",
};

export function Badge({ tone = "neutral", children, className = "" }: { tone?: Tone; children: ReactNode; className?: string }) {
  return (
    <span className={`inline-flex items-center gap-1 whitespace-nowrap rounded-full px-2 py-0.5 text-[11px] font-medium ring-1 ring-inset ${toneClass[tone]} ${className}`}>
      {children}
    </span>
  );
}

export function Dot({ tone, pulse = false }: { tone: Tone; pulse?: boolean }) {
  const bg = { ok: "bg-ok", warn: "bg-warn", bad: "bg-bad", accent: "bg-accent", neutral: "bg-faint" }[tone];
  return (
    <span className="relative inline-flex h-1.5 w-1.5">
      {pulse && <span className={`ping absolute inline-flex h-full w-full rounded-full ${bg}`} />}
      <span className={`relative inline-flex h-1.5 w-1.5 rounded-full ${bg}`} />
    </span>
  );
}

export type StepState = "verified" | "pending" | "blocked" | "failed" | "na";
export function StepIcon({ state, size = 20 }: { state: StepState; size?: number }) {
  const inner = Math.round(size * 0.6);
  if (state === "verified")
    return (
      <span role="img" aria-label="Verified" className="verification-mark" style={{ fontSize: Math.max(10, Math.round(size * .43)) }}>OK</span>
    );
  if (state === "blocked" || state === "failed")
    return (
      <span className="inline-flex shrink-0 items-center justify-center rounded-full bg-bad/15 text-bad ring-1 ring-inset ring-bad/30" style={{ width: size, height: size }} aria-label={state}>
        <Icon.x size={inner} />
      </span>
    );
  if (state === "pending")
    return (
      <span className="relative inline-flex shrink-0 items-center justify-center rounded-full bg-warn/10 ring-1 ring-inset ring-warn/40" style={{ width: size, height: size }} aria-label="pending">
        <span className="ping absolute inset-0 rounded-full bg-warn/20" />
        <span className="h-1.5 w-1.5 rounded-full bg-warn" />
      </span>
    );
  return (
    <span className="inline-flex shrink-0 items-center justify-center rounded-full ring-1 ring-inset ring-line text-faint" style={{ width: size, height: size }} aria-label="not applicable">
      <span className="h-px w-2 bg-faint" />
    </span>
  );
}

const channelLabel: Record<Channel, string> = { voice: "Voice", whatsapp: "WhatsApp", email: "Email" };
export function ChannelIcon({ channel, size = 12, className = "" }: { channel: Channel; size?: number; className?: string }) {
  const C = Icon[channel];
  return <C size={size} className={className} />;
}

export function ChannelTag({ channel, size = "sm" }: { channel: Channel | null | undefined; size?: "sm" | "lg" }) {
  if (!channel) return null;
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-md bg-raised text-muted ring-1 ring-inset ring-line-soft ${
        size === "lg" ? "px-2 py-1 text-[13px]" : "px-1.5 py-0.5 text-[11px]"
      }`}
    >
      <ChannelIcon channel={channel} size={size === "lg" ? 14 : 11} />
      {channelLabel[channel]}
    </span>
  );
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="rounded-lg border border-dashed border-line px-4 py-6 text-center">
      <div className="text-[15px] font-medium text-ink">{title}</div>
      {children && <div className="mx-auto mt-1 max-w-md text-[13px] leading-relaxed text-faint">{children}</div>}
    </div>
  );
}

export function Mono({ children, className = "", title }: { children: ReactNode; className?: string; title?: string }) {
  return (
    <span className={`num ${className}`} title={title}>
      {children}
    </span>
  );
}

export function Avatar({ name, size = 28, tone = "neutral" }: { name: string | null | undefined; size?: number; tone?: Tone }) {
  const initials = (name ?? "?")
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0]?.toLocaleUpperCase("tr-TR"))
    .join("");
  const ring = { ok: "ring-ok/40", warn: "ring-warn/40", bad: "ring-bad/40", accent: "ring-accent/50", neutral: "ring-line" }[tone];
  return (
    <span
      className={`inline-flex shrink-0 items-center justify-center rounded-full bg-raised font-medium text-muted ring-1 ring-inset ${ring}`}
      style={{ width: size, height: size, fontSize: Math.round(size * 0.38) }}
      aria-hidden
    >
      {initials}
    </span>
  );
}

export function Stat({ label, value, sub, tone }: { label: string; value: ReactNode; sub?: ReactNode; tone?: "ok" | "warn" | "accent" | "faint" }) {
  const color = { ok: "text-ok", warn: "text-warn", accent: "text-accent", faint: "text-faint" }[tone ?? "faint"] ?? "";
  return (
    <div className="min-w-0">
      <div className="label">{label}</div>
      <div className={`display-value mt-1.5 text-[24px] ${typeof value === "string" && value.startsWith("$") ? "num" : ""} ${tone ? color : "text-ink"}`}>{value}</div>
      {sub && <div className="mt-2 text-xs leading-snug text-faint">{sub}</div>}
    </div>
  );
}
