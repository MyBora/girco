"""The write boundary accepts only milestone operations, with positive evidence."""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
import re

from agent.core.acceptance import asks_for_email, asks_for_whatsapp, explicit_yes
from agent.core.channels import journey_message, offer_channel
from agent.core.crm import advance_stage, valid_activity
from agent.core.models import Lead, Quote
from agent.core.offers import REVIEW_TIERS, TICKET_NAMES, requested_quantity, serves


class Blocked(ValueError):
    pass


class OverBudget(Blocked):
    pass


class SupersededAnswer(Blocked):
    pass


class SupersededQuantity(Blocked):
    pass


class TicketPreferenceChanged(Blocked):
    pass


class EligibilityChanged(Blocked):
    pass


def budget_limit(lead, state=None):
    declared = (state or {}).get("budget_evidence")
    limits = [lead.budget_usd] if lead.budget_usd is not None else []
    if declared:
        limits.append(Decimal(declared["amount"]))
    return min(limits, default=None)


def check_budget(quote, lead, state=None):
    limit = budget_limit(lead, state)
    if limit is not None and quote.final_price_usd > limit:
        raise OverBudget("Quote exceeds stated budget")


def require(condition, reason):
    if not condition:
        raise Blocked(reason)


@dataclass
class Context:
    lead: Lead
    run_kind: str
    now: datetime
    version: int
    state: dict = field(default_factory=dict)
    quote: Quote | None = None
    dev_helper: bool = False
    expected_kind: str = "dev"
    agenda: list[dict] = field(default_factory=list)
    event_facts: dict = field(default_factory=dict)


def path_id(value):
    require(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,128}", value), "Invalid resource ID")
    return value


def channel_allowed(ctx, channel):
    p = ctx.lead.permissions
    return (channel in {"voice", "whatsapp", "email"} and getattr(p, channel)
            and not p.opted_out_all and not {"all", channel}.intersection(ctx.state.get("dnc", [])))


def can_start_journey(lead, dnc):
    p = lead.permissions
    # A previously recorded stop never initiates a new cold call on another channel.
    return serves(lead) and not dnc and not p.opted_out_all and (p.voice or p.whatsapp or p.email)


def eligibility_state(ctx):
    row = ctx.state.get("eligibility") or {}
    if (row.get("kind") == "eligibility" and row.get("lead_id") == ctx.lead.id
            and row.get("tier_id") == ctx.lead.interested_tier in REVIEW_TIERS
            and row.get("request_id") and row["request_id"] == ctx.state.get("eligibility_id")):
        return row.get("state")
    return None


OPEN_SCENARIOS = ("sc_01", "sc_02", "sc_03", "sc_04", "sc_05", "sc_06", "sc_07", "sc_08", "sc_13", "sc_14")
# The sole explicit voice request published in the organizer's Developer Workspace.
WORKSPACE_VOICE = {"lead_id": "lead_014", "persona_id": "persona_0001", "scenario_id": "sc_13", "mode": "ai_to_ai_voice"}
BOOKING_CHECK = {
    "tr": "Merhaba, etkinlik kaydınız biletli görünüyor fakat sipariş numaranızı bulamadım. Daha önce bu etkinlik için bir bilet onayı aldınız mı?",
    "en": "Hello, your event registration shows a booking, but I couldn't find the order number. Have you already received a ticket confirmation for this event?",
}
BOOKING_EMAIL = {
    "tr": ("Bilet kaydınız hakkında", "Etkinliğin kayıt kartında biletiniz onaylı görünüyor. Sipariş listesinde adınıza eşleşen bir numara bulamadım. Daha önce bilet aldıysanız etkinlik sipariş numaranızı paylaşır mısınız? Hiç bilet almadıysanız bunu belirtmeniz yeterli."),
    "en": ("About your ticket registration", "The event registration shows a booking, but I couldn't match it to an order in your name. If you already bought a ticket, could you share the event order number? If you have never purchased a ticket, please let me know."),
}


def authorize_evaluation(kind, scenario):
    require(kind == "dev" and (scenario is None or scenario in OPEN_SCENARIOS), "Invalid dev evaluation")


def authorize(action, body, ctx, *, replay_confirm=False, requested_price_reply=False):
    s = ctx.state
    lead = ctx.lead
    require(ctx.run_kind == ctx.expected_kind and ctx.run_kind in {"dev", "hidden"}, "Active run changed")
    if action == "approval":
        require(ctx.run_kind == "dev" and ctx.dev_helper, "Dev approval helper disabled")
    require(body.get("lead_id", lead.id) == lead.id, "Mismatched lead")
    require("to" not in body and "team_id" not in body, "Virtual lead addressing only")
    if action == "evaluate":
        authorize_evaluation(ctx.run_kind, body.get("scenario_id"))
        return
    if action == "end":
        require(s.get("session_id") and body.get("disposition") in {"completed", "follow_up_requested", "not_interested", "callback_requested"}, "Invalid session closure")
        return
    if action == "release":
        require(s.get("hold_id") and not body, "Invalid release")
        return
    if action in {"booking_check", "booking_email"}:
        lang = "en" if lead.preferred_language.startswith("en") else "tr"
        channel = "whatsapp" if action == "booking_check" else "email"
        expected = {"lead_id": lead.id, "channel": channel, "text": BOOKING_CHECK[lang]}
        if channel == "email":
            expected["subject"], expected["text"] = BOOKING_EMAIL[lang]
        require(ctx.run_kind == "dev" and s.get("open_scenario") in OPEN_SCENARIOS and s.get("booking_discrepancy")
                and lead.deal_stage == "booked" and not s.get("booking_observed") and not s.get("dnc")
                and channel_allowed(ctx, channel) and body == expected,
                "Booking check requires an unresolved, permitted open dev record")
        return
    if action == "start" and "persona_id" in body:
        require(ctx.run_kind == "dev" and body == WORKSPACE_VOICE and s.get("open_scenario") == body["scenario_id"],
                "Persona override outside published open dev fixture")
    if action in {"activity", "patch"}:
        if action == "patch":
            limits = {"notes": 4000, "next_action": 500, "key_objection": 500, "deal_stage": 32}
            for k, v in body.items():
                if k == "budget_usd":
                    evidence = s.get("budget_evidence") or {}
                    require(type(v) in {int, float} and str(v) == evidence.get("crm_value"), "Unverified CRM budget")
                elif k == "preferred_language":
                    require(v in {"tr", "en"} and v == s.get("requested_language"), "Unverified CRM language")
                else:
                    require(k in limits and isinstance(v, str) and 0 < len(v) <= limits[k], "Unwritable CRM field")
            require(body, "Empty CRM patch")
            if "deal_stage" in body:
                require(advance_stage(lead.deal_stage, body["deal_stage"]), "Invalid CRM stage transition")
        else:
            require(valid_activity(body), "Invalid CRM activity")
        return
    require(not lead.permissions.opted_out_all and "all" not in s.get("dnc", []), "All contact suppressed")
    booked_replay = action == "confirm" and replay_confirm and (lead.deal_stage == "booked" or s.get("booking_observed"))
    require(((lead.deal_stage not in {"booked", "not_interested"} and not s.get("booking_observed"))
             or booked_replay) and not s.get("order_id")
            and not s.get("terminal"), "Sales already stopped")
    channel = {"start": "voice", "turn": "voice", "end": "voice", "message": body.get("channel")}.get(action)
    if not booked_replay and (not serves(lead) or lead.interested_tier != s.get("tier", "pass_founder")):
        raise TicketPreferenceChanged("Ticket preference changed")
    if channel is not None:
        require(channel_allowed(ctx, channel), "Channel suppressed")
    if action == "message":
        requested_fourth = (requested_price_reply and s.get("act") == "offer" and s["touches"] == 3
                            and body.get("in_reply_to") and not s.get("asked_quote"))
        require(channel in {"whatsapp", "email"} and (s["touches"] < 3 or requested_fourth), "Follow-up limit or channel")
        require(isinstance(body.get("text"), str) and 0 < len(body["text"]) <= 4000, "Invalid message length")
        require(body.get("thread_id") == s.get("threads", {}).get(channel), "Unverified conversation thread")
        if "in_reply_to" in body:
            require(body["in_reply_to"] == s.get("reply_to") and channel == s.get("reply_channel", "email")
                    and body.get("thread_id"), "Unverified reply reference")
        if "subject" in body:
            name = TICKET_NAMES[s.get("tier", "pass_founder")]
            require(channel == "email" and body["subject"] in {"Your Istanbul event quote", "İstanbul etkinliği teklifiniz",
                    "Istanbul event program", "İstanbul etkinlik programı", "Community Pass",
                    name + " application", name + " başvurunuz", "Global Connect İstanbul", "Global Connect Istanbul"}, "Unverified subject")
    if action in {"turn", "message"}:
        act = s.get("act")
        if act == "written_intro":
            unassigned_voice = (s.get("voice_failure") == "PERSONA_NOT_FOUND"
                                and (ctx.run_kind == "hidden" or s.get("open_scenario")))
            require(action == "message" and s["stage"] == "written_intro"
                    and (not lead.permissions.voice or unassigned_voice)
                    and not s.get("session_id") and not s.get("dnc") and s["touches"] == 0
                    and channel == s.get("intro_channel"), "Unexpected written first contact")
        elif act == "quote_invite":
            require(action == "message" and s["stage"] == "invite_after_answer" and s.get("intro_fact")
                    and not s.get("quote_invitation") and not ctx.quote and not s.get("open_issue")
                    and channel == s.get("intro_channel") and body.get("in_reply_to") == s.get("resolved_source")
                    and s.get("resolved_source"), "Unexpected invitation after factual answer")
        elif act in {"student_requested", "student_documents", "student_rejected", "investor_requested", "investor_rejected",
                   "student_requested_here", "student_documents_here", "investor_requested_here"}:
            allowed = {"rejected"} if act.endswith("_rejected") else {"requested", "approved"}
            require(action == "message" and lead.interested_tier == "pass_" + act.split("_")[0],
                    "Invalid eligibility notice")
            if eligibility_state(ctx) not in allowed:
                raise EligibilityChanged("Eligibility notice no longer current")
        elif act == "community_option":
            price = Decimal(s["community_price"])
            limit = budget_limit(lead, s)
            require(action == "message" and s.get("stage") == "budget_option"
                    and channel == s.get("budget_channel") and s.get("community_version") == ctx.version
                    and limit is not None and 0 < price * s.get("quantity", 1) <= limit,
                    "Alternative no longer available for this budget")
        elif act == "list_price":
            require(action == "turn" and s.get("catalog_version") == ctx.version and s.get("list_price"),
                    "Unverified current list price")
        else:
            require(act in {"open", "travel", "matching", "event_info", "fit", "follow", "offer", "clarify", "program", "budget_question"}, "Unknown template")
        if act == "program":
            require(s.get("program_channel") == channel and s.get("program_source"), "Missing program request")
        if action == "message" and act in {"travel", "matching", "event_info"}:
            fact = s.get("pending_fact") or {}
            parent = fact.get("parent") or {}
            requested = asks_for_whatsapp if channel == "whatsapp" else asks_for_email
            same_thread = channel == parent.get("channel")
            destination_ok = (body.get("in_reply_to") and parent.get("thread_id") == body.get("thread_id")
                              if same_thread else "in_reply_to" not in body and requested(fact.get("text", "")))
            require(s.get("stage") == "answer_fact" and fact.get("topic") == act and s.get("facts_only")
                    and parent.get("channel") == s.get("reply_channel") and s.get("reply_to")
                    and channel == fact.get("target") and destination_ok, "Missing written ticket question")
        require(body["text"] == journey_message(act, s, ctx.quote, agenda=ctx.agenda, business_version=ctx.version,
                                                event_facts=ctx.event_facts),
                "Unverified outgoing text")
        if act in {"offer", "clarify"}:
            require(ctx.quote and ctx.quote.lead_id == lead.id and ctx.quote.valid(ctx.now, ctx.version), "Stale price")
            check_budget(ctx.quote, lead, s)
        if action == "turn":
            require(s["turns"] < 16 and s.get("repeat", 0) < 3, "Voice turn budget")
            require(s.get("voice_started") and (datetime.now(timezone.utc) - datetime.fromisoformat(s["voice_started"])).total_seconds() < 600,
                    "Voice session expired")
    if action in {"eligibility", "quote"}:
        require(body.get("tier_id") == s.get("tier") == lead.interested_tier
                and s.get("interest") and not s.get("open_issue")
                and channel_allowed(ctx, offer_channel(s)), "Offer gate")
    if action == "eligibility":
        require(lead.interested_tier in REVIEW_TIERS and body == {"lead_id": lead.id, "tier_id": lead.interested_tier}
                and not s.get("eligibility_id"), "Invalid eligibility application")
    if (lead.interested_tier in REVIEW_TIERS and not booked_replay
            and (action in {"quote", "approval", "hold", "confirm"}
                 or action == "message" and s.get("act") in {"offer", "clarify", "follow"})
            and eligibility_state(ctx) != "approved"):
        raise EligibilityChanged("Ticket eligibility is not approved")
    if action == "quote":
        quantity = body["quantity"]
        require(type(quantity) is int and 1 <= quantity <= 10 and quantity == s.get("quantity", 1)
                and (quantity == 1 or requested_quantity(s.get("quantity_text", "")) == quantity), "Offer gate")
        require(body.get("campaign_code") in {None, s.get("campaign")}, "Unverified campaign")
    if action in {"approval", "hold", "confirm"}:
        q = ctx.quote
        if q and not booked_replay:
            check_budget(q, lead, s)
        require(channel_allowed(ctx, s.get("closing_channel", "email")), "Consent withdrawn during checkout")
        require(q and q.lead_id == lead.id and q.tier_id == s.get("tier", "pass_founder") and q.quantity == s.get("quantity", 1)
                and (q.valid(ctx.now, ctx.version) or booked_replay)
                and q.quote_id == body["quote_id"] == s.get("asked_quote")
                and s.get("accept_quote") == q.quote_id and s.get("evidence")
                and s.get("accepted_label") and explicit_yes(s.get("answer", ""), quantity=q.quantity)
                and not s.get("open_issue"), "Missing current unconditional customer approval")
        if action != "approval":
            require(s.get("approval_id"), "No recorded approval")
        if action == "confirm":
            require(body["hold_id"] == s.get("hold_id") and body["approval_id"] == s["approval_id"]
                    and (datetime.fromisoformat(s["hold_expires"]) > ctx.now or booked_replay), "Invalid hold")
