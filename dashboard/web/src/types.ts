// Shapes returned by dashboard/server.py (GET /api/snapshot). null = not recorded by the agent or sandbox.

export type Channel = "voice" | "whatsapp" | "email";

export interface JourneyItem {
  seq: number | null;
  sub: number;
  kind: "customer" | "agent" | "system" | "noncustomer";
  channel: Channel | null;
  at: string | null;
  text: string | null;
  ref: string | null;
  act?: string | null;
  recap?: string[];
  status?: "queued" | "delivered" | "failed";
  subject?: string | null;
  in_reply_to?: string | null;
}

export interface Discussed {
  topic: string;
  raised_seq?: number;
  raised_text?: string;
  answered_seq?: number;
}

export interface Facts {
  source_note: string;
  budget: {
    usd: string;
    crm_usd: string | null;
    declared_usd: string | null;
    declared_seq: number | null;
    source: "crm" | "customer";
    asked: boolean;
    used_by: string;
  } | null;
  role: { value: string; source: "crm" } | null;
  startup: string | null;
  goal: { value: string; source: "crm" } | null;
  segment: string | null;
  interested_tier: string | null;
  crm_objections: string[];
  key_objection: string | null;
  discussed: Discussed[];
  recaps: { topic: string; seq: number; channel: Channel }[];
  language: { crm: string | null; conversation: string | null; voice_seq: number | null };
  consents: {
    crm: { voice?: boolean; whatsapp?: boolean; email?: boolean; opted_out_all?: boolean; consent_source?: string };
    suppressed: string[];
    optouts: { scope: string; seq: number; channel: Channel; text: string }[];
    switches: { seq: number; channel: Channel; text: string }[];
    active: Channel[] | null;
  };
  approval: { text: string; seq: number | null; message_id: string; explicit_yes: boolean } | null;
}

export interface Blocker {
  id: string;
  label: string;
  tracked: boolean;
  status: string;
  detail?: string;
  source?: { raised_seq: number; raised_text: string; answered_seq: number } | null;
  recap?: { topic: string; seq: number; channel: Channel }[];
}

export interface Candidate {
  id: string;
  label: string;
  allowed: boolean;
  rule: string | null;
  note?: string;
  source?: string;
  not_implemented?: boolean;
}

export interface Decision {
  selected: string | null;
  reason: string;
  candidates: Candidate[] | null;
  path: { stage: string; label: string; evidence: string | null; evidence_seq: number | null }[];
  executed: { action: string; method: string; path: string; dispatched: boolean; answered: boolean; key: string }[];
  evaluated_at: string;
}

export interface Execution {
  eligibility: { required: boolean; tier_id: string; request_id: string | null; state: string | null; seq: number | null } | null;
  reconciling: boolean;
  consent: { email_allowed: boolean | null; audit_for_lead: number; suppressed: string[] };
  quote: {
    quote_id: string;
    tier_id: string;
    quantity: number;
    campaign_code: string | null;
    base_price_usd?: number;
    discount_usd?: number;
    final_price_usd: string;
    expires_at: string;
    state?: string;
    seq: number | null;
    within_budget: boolean;
  } | null;
  hold: { hold_id: string; state?: string; expires_at: string | null; seq: number | null } | null;
  approval: {
    text: string;
    seq: number | null;
    message_id: string;
    approval_id: string | null;
    explicit_yes: boolean;
    current_answer: boolean;
    source: "dev_helper" | "sandbox event" | null;
  } | null;
  order: {
    order_id: string;
    state: string;
    payment_status: string;
    amount_usd: number;
    tier_id: string;
    quantity: number;
    seq: number | null;
  } | null;
  crm: { record_synced: boolean | null; deal_stage: string | null; next_action: string | null; pending_records: number };
  idempotency: { key: string; dispatched: boolean; answered: boolean } | null;
}

export interface Proof {
  order_id: string;
  state: string;
  tier_id: string;
  quantity: number;
  amount_usd: string;
  base_price_usd: string | null;
  discount_usd: string | null;
  campaign_code: string | null;
  quote_id: string | null;
  approval_id: string | null;
  approval_message_id: string | null;
  approval_source: string | null;
  linked_seqs: number[];
  checks: Record<string, boolean | null>; // null = pending (CRM write not yet sent, organizer approval)
  verified: boolean;
  pending: boolean;
  pending_reasons: string[];
}

export interface LeadView {
  lead_id: string;
  name: string | null;
  stage: string;
  stage_label: string;
  terminal: string | null;
  handoff: string | null;
  deal_stage: string | null;
  journey: JourneyItem[];
  facts: Facts;
  blockers: Blocker[];
  decision: Decision;
  execution: Execution;
  proof: Proof | null;
}

export interface Drill {
  fault: string;
  description: string;
  ran_at: string;
  db: string;
  run_id: string;
  lead_id: string;
  stage: string;
  terminal: string | null;
  order_id: string | null;
  orders_for_customer: number;
  order_states: string[];
  blocked_contact_attempts: number;
  confirm_requests: number;
  confirm_keys_distinct: number;
  holds: string[];
  contact_writes: number;
  events_served: number;
  events_unique: number;
  events_stored: number;
}

export interface PersonaRound {
  label: string;
  file: string;
  report: { total: number; passed: number; cases: { id: string; split: string; scenario: string; orders: number; failures: string[] }[] };
}

export interface CrmRow {
  lead_id: string;
  name: string | null;
  status: string;
  status_tr: string;
  column: "new" | "active" | "waiting" | "won" | "handoff" | "closed";
  next: string;
  due_at: string | null;
  deal_stage: string | null;
  deal_stage_tr: string | null;
  segment: string | null;
  source: string | null;
  consent_source: string | null;
  also_speaks: string[];
  contacted: boolean;
  tier: string | null;
  budget_usd: string | null;
  language: string | null;
  city: string | null;
  country: string | null;
  intent: number | null;
  key_objection: string | null;
  allowed: Channel[];
  opted_out: boolean;
  stage: string | null;
  terminal: string | null;
  handoff: string | null;
  quote_usd: string | null;
  campaign: string | null;
  order: { order_id: string; state: string; amount_usd: string | null } | null;
  eligibility: string | null;
  last_seq: number;
  worked: boolean;
  activities: { type: string; summary: string; at: string | null; due_at: string | null; synced: boolean; sequence: number | null; source: string }[];
  pending_crm: number;
}

export interface Crm {
  rows: CrmRow[];
  tasks: { lead_id: string; name: string | null; kind: "handoff" | "waiting"; text: string; due_at: string | null; status: string }[];
  kpis: {
    customers: number;
    worked: number;
    contacted: number;
    won_customers: number;
    quotes: number;
    won: number;
    revenue_usd: string;
    awaiting_approval: number;
    eligibility_review: number;
    handoffs: number;
    do_not_contact: number;
    pending_crm: number;
  };
  quotes_truncated: boolean;
  columns: { id: CrmRow["column"]; label: string }[];
  source: string;
}

export interface OrderEvidence {
  local_order_match: boolean;
  order_id: string;
  links: { field: "quote_id" | "approval_id" | "hold_id"; id: string | null; sequence: number | null; status: "matched" | "unavailable" | "conflict" }[];
  quoted_usd: string | null;
  ordered_usd: string | null;
  price_matches: boolean | null;
}

export interface Snapshot {
  meta: {
    schema: number;
    mode: "live" | "replay";
    replay_reason?: string;
    generated_at: string;
    environment: "mock" | "dev" | "hidden";
    run_id: string;
    run_kind: string;
    sandbox_clock: string;
    clock_ticks: boolean;
    business_version: number;
    db: string;
    runs_in_db: number;
    events: number;
    max_sequence: number;
    cursor: string | null;
    unknown_event_types: string[];
    sandbox_errors: string[];
  };
  metrics: {
    confirmed_orders: number;
    revenue_usd: string;
    pending_approvals: number;
    blocked_contact_attempts: number;
    agent_verified_orders: number;
    agent_matches_sandbox: boolean;
    max_orders_per_customer: number;
    customers_worked: number;
    stages: Record<string, number>;
    handoffs: number;
    opted_out_customers: number;
    contacts_after_optout: number;
  };
  optouts: {
    customers: { lead_id: string; optouts: { seq: number; scope: string; source: string; text?: string }[] }[];
    contacts_after_optout: { lead_id: string; seq: number; channel: Channel; type: string }[];
  };
  leads: { lead_id: string; name: string | null; stage: string; terminal: string | null; order_id: string | null; last_seq: number }[];
  focus_lead_id: string | null;
  lead: LeadView | null;
  ledger: { seq: number | null; type: string; lead_id: string | null; channel: Channel | null; at: string | null; summary: string; event_id: string; data: unknown; order_evidence?: OrderEvidence }[];
  writes: { rowid: number; action: string; method: string; path: string; lead_id: string | null; dispatched: boolean; answered: boolean; key: string }[];
  audit: { lead_id: string; channel: string }[];
  scores: { round: string; file: string; modified_at?: string; reports?: unknown; error?: string }[];
  persona_rounds: PersonaRound[];
  hosted_lab: {
    file: string;
    round: string;
    scenarios: { id: string; name: string; score: number }[];
    passed: number;
    total: number;
    task_success_pct: number | null;
    label: string | null;
  }[];
  drills: Drill[];
  crm?: Crm;
}
