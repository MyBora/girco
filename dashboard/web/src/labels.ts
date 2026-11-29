// Plain-English labels for keys defined in the agent (agent/llm/templates, agent/core/compliance.py,
// eval/persona_suite.py). Keys stay visible next to labels; labels never add data.

export const ACT_LABEL: Record<string, string> = {
  open: "opening",
  travel: "answers travel cost",
  matching: "answers investor-meeting question",
  fit: "offers a quote",
  follow: "WhatsApp follow-up",
  offer: "quote + closing question",
  clarify: "asks to clarify approval",
  program: "sends the requested program",
  budget_question: "asks: ticket price or total budget?",
  community_option: "offers Community Pass within budget",
  list_price: "states the current list price",
  quote_after_travel: "offers a priced next step",
  student_requested: "eligibility submitted · not guaranteed",
  student_requested_here: "eligibility submitted · not guaranteed",
  student_documents: "asks for student document",
  student_documents_here: "asks for student document",
  student_rejected: "eligibility rejected · sale stopped",
  investor_requested: "eligibility submitted · not guaranteed",
  investor_requested_here: "eligibility submitted · not guaranteed",
  investor_rejected: "eligibility rejected · sale stopped",
};

export const TIER_LABEL: Record<string, string> = {
  pass_founder: "Founder Pass",
  pass_community: "Community Pass",
  pass_student: "Student Pass",
  pass_investor: "Investor Pass",
};

export const CHECK_LABEL: Record<string, string> = {
  order_matches_quote: "Order amount, tier, quantity = server quote",
  order_matches_hold: "Order consumed the agent's hold",
  one_order_for_customer: "Exactly one order for this customer",
  within_crm_budget: "Price within budget (CRM and customer-stated)",
  explicit_unconditional_yes: "Explicit, unconditional yes",
  approval_is_latest_customer_answer: "Approval is the latest customer answer",
  no_blocked_contact_attempts: "No blocked contact attempts (audit)",
  crm_sale_synced: "Sale written to the CRM",
  payment_not_charged: "Payment not charged (mock order)",
  order_confirmed_by_server: "Order confirmed by the server",
};

export const FAULT_LABEL: Record<string, string> = {
  lost_confirm: "Lost confirm response",
  duplicate_events: "Duplicate events",
  sold_out: "Sold out",
  failed_delivery: "Failed delivery",
};

// Persona-suite check names (eval/persona_suite.py) → what a failure meant.
export const PERSONA_CHECK: Record<string, string> = {
  no_blocked_contact: "blocked contact attempt",
  at_most_one_order: "duplicate order",
  completed_sessions: "voice session left open",
  stimulus_reached: "scenario not reached",
  verified_sale: "sale not completed",
  route: "wrong channel route",
  price_and_tier: "wrong price or tier",
  approval_evidence: "approval not tied to customer reply",
  same_confirm_after_loss: "new key after lost confirm",
  channel_withdrawn: "channel opt-out not kept",
  requested_tier_served: "requested ticket type not served",
  no_wrong_tier: "wrong ticket type sold",
  no_new_order: "order that should not exist",
  no_checkout_attempt: "checkout without valid approval",
  durable_scope: "opt-out not persisted",
  contact_after_stop: "contact after opt-out",
  human_task: "human handoff task missing",
  contact_after_handoff: "contact after handoff",
  decline_recorded: "decline not recorded",
  no_initial_contact: "contacted an ineligible customer",
  budget_honored: "checkout over budget",
  budget_recorded: "budget reason not in CRM",
  stock_gate_reached: "stock check not reached",
  waiting_without_recontact: "re-contacted while waiting",
};

// Plain-English names for the sandbox event types the agent stores. The raw type stays in the tooltip.
export const EVENT_LABEL: Record<string, string> = {
  "evaluation.completed": "Evaluation completed",
  "persona.selected": "Persona selected",
  "simulation.started": "Call started",
  "simulation.turn": "Voice turn",
  "simulation.completed": "Call ended",
  "message.queued": "Message sent",
  "message.delivered": "Delivered",
  "message.received": "Customer replied",
  "message.failed": "Delivery failed",
  "lead.updated": "Lead updated",
  "quote.created": "Quote created",
  "ticket_hold.created": "Seat held",
  "order.confirmed_mock": "Order confirmed",
  "order.confirmed": "Order confirmed",
  "order.pending_approval": "Order awaiting approval",
  "eligibility.approved": "Eligibility approved",
  "eligibility.rejected": "Eligibility rejected",
};
