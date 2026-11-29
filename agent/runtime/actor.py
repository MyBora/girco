"""One resumable ticket journey. Each stage commits after the sandbox accepts it."""
import asyncio
import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from pydantic import ValidationError

from agent.adapters.sandbox import SandboxError, pages
from agent.core.acceptance import (SHORT_YES, accepts_quote_invitation, asks_about_coverage, asks_for_email, asks_for_time, asks_ticket_price,
                                   asks_for_whatsapp, content_language, explicit_quote_request, explicit_yes, normalize,
                                   offers_program, only_wants_information, opt_out, permanent_language, program_request,
                                   quote_withheld, requests_email_details, requires_guarantee, resolution_candidate, whatsapp_only)
from agent.core.channels import closing_prompt, journey_message, message_language, offer_channel
from agent.core.compliance import (WORKSPACE_VOICE, Blocked, Context, EligibilityChanged, OverBudget, SupersededAnswer, SupersededQuantity,
                                   TicketPreferenceChanged, budget_limit, can_start_journey, channel_allowed, check_budget, eligibility_state,
                                   path_id, require)
from agent.core.crm import contact_review_reason, handoff_reason
from agent.core.event_facts import UnverifiedEventFact, event_questions, published_facts
from agent.core.idempotency import key
from agent.core.models import Lead, OrderReceipt, Quote, TicketHold, matching_order
from agent.core.offers import (REVIEW_TIERS, TICKET_NAMES, better_quoted_campaign, campaign_for_founder,
                               mentions_other_pass, requested_quantity, serves, stated_budget)
from agent.runtime.event_loop import (collect, current_customer_answer, customer_inbound, outbound_id,
                                     recent_customer_reply, reply_on_other_channel)
from agent.runtime.crm import publish
from agent.runtime import learning
from agent.runtime.inherited_checkout import CheckoutLocated, checkout_snapshot, confirmed_intent, index_holds, inherited_start


OFFER_STATE_FIELDS = ("stage", "quote", "quantity", "quantity_text", "asked_quote", "closing_channel",
                      "offer_channel", "reply_to", "reply_channel", "act")


async def bootstrap(api, expected_run=None, only_lead=None):
    me = await api.read("me")
    run = await api.read("runs/current")
    current = api.verify_run(run)
    require(expected_run is None or expected_run == current, "Active run changed")
    require(me.get("run_id", current) == current, "Active run changed")
    api.run = current
    api.store.clock(current, api.environment, run["clock"]["now"])
    # Capture the server's published facts alongside the run, before any outbound.
    api.knowledge = {"event": await api.read("event"), "policies": await api.read("policies")}
    for name in ("agenda", "faq", "meeting-slots"):
        api.knowledge[name] = await pages(api, name)
    api.knowledge["event_facts"] = published_facts(api.knowledge["event"], api.knowledge["faq"], run["business_version"])
    leads = await load_leads(api, only_lead)
    orders = await pages(api, "orders")
    snapshot = await api.read("runs/" + current + "/state")
    api.verify_run(snapshot["run"])
    api.initial_holds = index_holds(snapshot, datetime.fromisoformat(snapshot["as_of"]), include_history=True)
    api.verify_run(await api.read("runs/current"))
    api.store.remember_bookings(current, orders, leads.values())
    return run, leads, await pages(api, "tickets"), await pages(api, "campaigns")


async def load_leads(api, only_lead=None):
    rows = [await api.read("leads/" + path_id(only_lead))] if only_lead else await pages(api, "leads", limit=200)
    leads = {v["id"]: Lead.model_validate(v) for v in rows}
    api.store.profiles(api.run, leads.values())
    for lid, lead in leads.items():
        if lead.permissions.opted_out_all:
            api.store.suppress(api.run, lid, "all")
    return leads


class Journey:
    def __init__(self, api, perception, run, lead, tickets, campaigns, helper=False, wait_seconds=30, open_scenario=None):
        self.api, self.perception = api, perception
        self.campaigns, self.tickets = campaigns, tickets
        self.wait_seconds = wait_seconds
        self.lead_id = lead.id
        self.open_scenario = None
        if open_scenario is not None:
            require(api.expected_kind == run["kind"] == "dev" and open_scenario.get("visibility") == "open"
                    and open_scenario.get("lead_id") == lead.id, "Scenario is not open for this dev lead")
            self.open_scenario = path_id(open_scenario["id"])
        s = api.store.state(api.run, lead.id)
        if not s:
            ticket = next((row for row in tickets if row["id"] == lead.interested_tier), {})
            s = dict(stage="start", turns=0, touches=0, dnc=[],
                language=lead.preferred_language, tier=lead.interested_tier, round=0, threads={}, observed=[],
                known=lead.details or {}, lead_market=lead.lead_market, copy_version=4,
                ticket_includes=ticket.get("includes") or [], catalog_version=run["business_version"],
                list_price=str(ticket["price_usd"]) if "price_usd" in ticket else None,
                travel_pilot=api.travel_pilot and run["kind"] == "dev")
        if self.open_scenario:
            s["open_scenario"] = self.open_scenario
        self.ctx = Context(lead, run["kind"], datetime.fromisoformat(run["clock"]["now"]),
                           run["business_version"], s, Quote.model_validate(s["quote"]) if s.get("quote") else None,
                           dev_helper=helper and api.expected_kind == "dev", expected_kind=api.expected_kind,
                           agenda=api.knowledge["agenda"], event_facts=api.knowledge["event_facts"])
        self.s = s
        self.poll_delay = 1

    def save(self, stage, *, record=None, **changes):
        self.s.update(changes, stage=stage)
        reason = STOP_REASONS.get(changes.get("terminal"))
        if stage == "stopped" and reason and not record and not self.s.get("handoff") and not self.s["dnc"]:
            source = self.s.get("session_id") or self.s["intro_message"]["message_id"]
            record = self.record("stop-" + source, "touchpoint", reason, "Otomatik satış takibi kapalı")
        self.api.store.save(self.api.run, self.lead_id, self.s, stage, record)

    def record(self, source, kind, summary, next_action, *, sequence=None, **fields):
        fields["next_action"] = next_action
        if sequence is None:
            sequence = self.latest_sequence()
        baseline = {name: getattr(self.ctx.lead, name) for name in fields}
        if baseline.get("budget_usd") is not None:
            baseline["budget_usd"] = str(baseline["budget_usd"])
        # A delivery and its reply can queue two CRM records against the same card snapshot.
        for pending in self.api.store.pending_crm(self.api.run, self.lead_id):
            if pending["baseline"].get("next_action") == baseline["next_action"]:
                baseline["next_action"] = pending["fields"]["next_action"]
        record = dict(source=source, type=kind, summary=" ".join(summary.split())[:4000],
                      at=self.ctx.now.isoformat(), sequence=sequence, fields=fields,
                      baseline=baseline)
        if kind == "follow_up_task":
            record["due_at"] = (self.ctx.now + timedelta(days=1)).isoformat()
        return record

    def handoff(self, reason, text, source, channel=None):
        if self.s.get("handoff") or self.s.get("order_id") or "all" in self.s["dnc"]:
            return
        summary = f"HUMAN_HANDOFF: {reason}. Kaynak {source}."
        if text and reason != "Ödeme sorusunu ekip değerlendirsin":
            summary += f" Müşteri: {text[:800]}"
        quantity = requested_quantity(text)
        if quantity is None:
            quantity = self.s.get("quantity")
        if quantity is not None and 1 <= quantity <= 10:
            summary += f" Adet: {quantity}."
        if channel in {"email", "whatsapp"} and channel_allowed(self.ctx, channel):
            summary += f" İzinli yanıt kanalı: {channel}."
        record = self.record("handoff-" + source, "follow_up_task", summary,
                             "Human handoff: " + reason)
        self.save(self.s["stage"], record=record, handoff=reason, terminal=reason)

    def history(self):
        return self.api.store.history(self.api.run, self.lead_id)

    def latest_sequence(self):
        return max((e["sequence"] for e in self.history() if type(e.get("sequence")) is int), default=0)

    def customer_preferences(self, text, source, sequence, channel):
        s = self.s
        changes = {}
        facts = []
        budget = stated_budget(text)
        prior = s.get("budget_evidence") or {}
        if budget is not None and type(sequence) is int and sequence > prior.get("sequence", -1):
            changes["budget_usd"] = float(budget)
            s["budget_evidence"] = dict(source=source, sequence=sequence, amount=str(budget),
                                        crm_value=str(float(budget)), channel=channel)
            facts.append(f"Müşterinin belirttiği toplam bütçe {budget} USD")
        language = permanent_language(text)
        if language and type(sequence) is int and sequence > s.get("language_sequence", -1):
            s.pop("quote_translation", None)
            changes["preferred_language"] = language
            s.update(requested_language=language, language_sequence=sequence, language=language)
            facts.append("Görüşme dili " + language)
        if changes:
            note = f'{channel} · {source} · ' + ". ".join(facts)
            record = self.record("preference-" + source, "touchpoint", note,
                                 self.ctx.lead.next_action or "Güncel taleple devam et", sequence=sequence, **changes)
            self.save(s["stage"], record=record)

    async def refresh(self):
        run = await self.api.read("runs/current")
        self.api.verify_run(run)
        self.ctx.now = datetime.fromisoformat(run["clock"]["now"])
        self.api.store.clock(self.api.run, self.api.environment, run["clock"]["now"])
        self.ctx.version = run["business_version"]
        self.poll_delay = await collect(self.api)
        self.ctx.lead = Lead.model_validate(await self.api.read("leads/" + path_id(self.lead_id)))
        if self.s.get("eligibility_id") and not self.s.get("order_id"):
            # Events wake the worker. The request resource also covers missed or out-of-order delivery.
            rows = await pages(self.api, "eligibility-requests", lead_id=self.lead_id)
            matches = [r for r in rows if r.get("request_id") == self.s["eligibility_id"]
                       and r.get("lead_id") == self.lead_id and r.get("tier_id") == self.s["tier"]
                       and r.get("kind") == "eligibility"]
            self.s["eligibility"] = matches[0] if len(matches) == 1 else None
        self.api.store.profiles(self.api.run, [self.ctx.lead])
        assigned = self.ctx.lead.next_action or ""
        if assigned.casefold().startswith("human handoff:") and not self.s.get("handoff") and not self.s.get("order_id"):
            self.s.update(handoff=assigned, terminal="assigned to human in CRM")
        history = self.history()
        dnc = self.api.store.suppressed(self.api.run, self.lead_id)
        if self.ctx.lead.permissions.opted_out_all:
            dnc.add("all")
        self.s["dnc"] = sorted(set(self.s["dnc"]) | dnc)
        for e in history:
            if e.get("invalid_message"):
                self.handoff("İletişim kaydının içeriğini ve konuşma eşleşmesini ekip doğrulasın", "", e["event_id"])
                continue
            msg = customer_inbound(e)
            if not msg:
                continue
            observed = e["event_id"] in self.s["observed"]
            if observed and self.s.get("contact_history_checked"):
                continue
            contact_review = contact_review_reason(msg["text"])
            if contact_review and not self.s.get("contact_review") and not self.s.get("order_id"):
                self.stop_for_contact_review(contact_review, e["event_id"])
            if observed or self.s.get("contact_review"):
                if not observed:
                    self.s["observed"].append(e["event_id"])
                continue
            self.customer_preferences(msg["text"], msg.get("message_id") or e["event_id"], e.get("sequence"), e.get("channel"))
            reason = handoff_reason(msg["text"])
            obs = await self.perception.observe(msg["text"], e.get("channel", "email"), self.s["language"], self.s.get("act", ""))
            if (not reason and obs.intent != "decline" and self.s["stage"] != "budget_choice"
                    and mentions_other_pass(msg["text"], self.s.get("tier", "pass_founder"))):
                reason = "Talep edilen bilet türünü netleştir"
            if obs.suppression != "none":
                self.s["dnc"] = sorted(set(self.s["dnc"]) | {obs.suppression})
            if obs.intent == "decline":
                self.s["terminal"] = "declined"
            if reason and obs.suppression == "none" and not self.s.get("handoff"):
                self.handoff(reason, msg["text"], e["event_id"], e.get("channel"))
            elif obs.intent == "decline" and not self.s.get("handoff") and obs.suppression == "none" and "all" not in self.s["dnc"]:
                self.save(self.s["stage"], record=self.record(e["event_id"], "touchpoint",
                          f'Müşteri teklifi reddetti: {msg["text"][:800]}', "Satış takibi kapalı",
                          deal_stage="not_interested"))
            if self.s.get("evidence") and e.get("sequence", 0) > self.s.get("accept_seq", 0):
                self.s["accepted_label"] = False
            self.s["observed"].append(e["event_id"])
        self.save(self.s["stage"], contact_history_checked=True)

    def stop_for_contact_review(self, reason, source):
        self.s.update(contact_review=True, accepted_label=False)
        if "all" in self.s["dnc"]:
            self.s["terminal"] = "all contact suppressed"
        else:
            # The source ID is enough to investigate. Do not put a third party's details on this card.
            self.handoff(reason, "", source)

    async def write(self, action, body, intent):
        if action not in {"end", "release"}:
            await publish(self.api, self.ctx, self.lead_id)
        if action == "start" or action == "message" and self.s.get("act") == "written_intro":
            async def refresh_first_contact():
                await self.refresh()
                if (not self.s.get("terminal") and not self.s["dnc"]
                        and await inherited_start(self)):
                    raise CheckoutLocated
            return await self.api.write(action, body, self.ctx, intent, refresh=refresh_first_contact)
        if action == "confirm" and self.s.get("inherited_hold"):
            async def refresh_inherited():
                await self.refresh()
                snapshot = await checkout_snapshot(self)
                if (self.api.store.attempted(key(self.api.run, self.lead_id, "confirm", intent))
                        and matching_order(snapshot["orders"]["items"], self.lead_id, body["quote_id"], intent)):
                    return  # The server already recorded this exact checkout.
                evidence = await confirmed_intent(self, snapshot, intent, self.ctx.now)
                if not evidence or any(self.s.get(k) != value for k, value in evidence.items()):
                    raise Blocked("Inherited checkout evidence changed")
            return await self.api.write(action, body, self.ctx, intent, refresh=refresh_inherited)
        return await self.api.write(action, body, self.ctx, intent, refresh=self.refresh)

    async def poll_reply(self, channel, msg, *, other_channels=False, original_offer=None):
        until = asyncio.get_running_loop().time() + self.wait_seconds
        while True:
            await self.refresh()
            if "all" in self.s["dnc"] or self.s.get("terminal"):
                return None
            candidates = []
            active_message = None
            delivery = None
            failed = None
            history = self.history()
            for e in history:
                if e.get("thread_id") != msg["thread_id"] or e.get("channel") != channel:
                    continue
                # Some event versions omit in_reply_to. Use a sequenced, observed
                # outbound in this exact thread. A later outbound supersedes it.
                if e.get("event_type") == "message.queued":
                    active_message = (e.get("message_id") or (e.get("message") or {}).get("message_id")) if e.get("sequence") is not None else None
                    candidates.clear()
                if outbound_id(e) == msg["message_id"]:
                    if e["event_type"] == "message.delivered":
                        delivery, failed = e, None
                    elif e["event_type"] == "message.failed":
                        failed, delivery = e, None
                m = customer_inbound(e)
                referenced = m.get("in_reply_to") or e.get("in_reply_to") or (active_message if e.get("sequence") is not None else None)
                explicit_parent = m.get("in_reply_to") or e.get("in_reply_to")
                if m and (referenced == msg["message_id"] or original_offer and explicit_parent == original_offer["message_id"]):
                    candidates.append((e, m))
            alternate = reply_on_other_channel(history, msg) if other_channels else None
            if not channel_allowed(self.ctx, channel):
                if alternate and channel_allowed(self.ctx, alternate[0]["channel"]):
                    return alternate
                other = "email" if channel == "whatsapp" else "whatsapp"
                asked = asks_for_email if other == "email" else asks_for_whatsapp
                if candidates and channel_allowed(self.ctx, other):
                    text = candidates[-1][1]["text"]
                    if asked(text) or program_request(text) == other:
                        return candidates[-1]
                return None
            if (msg["message_id"] == closing_prompt(self.s).get("message_id") and (delivery or candidates)
                    and self.s.get("asked_quote") and self.s.get("delivered_quote") != self.s["asked_quote"]):
                quote_id = self.s["asked_quote"]
                name = "E-posta" if channel == "email" else "WhatsApp"
                record = self.record("offer-" + quote_id, "touchpoint",
                    f'{name} ile teklif iletildi. {quote_id}, {self.ctx.quote.final_price_usd:.2f} USD. Mesaj {msg["message_id"]}.',
                    "Teklif için müşteri yanıtı bekleniyor", sequence=(delivery or candidates[0][0]).get("sequence", 0),
                    deal_stage="proposal_sent")
                self.save(self.s["stage"], record=record, delivered_quote=quote_id)
            if alternate and channel_allowed(self.ctx, alternate[0]["channel"]):
                return alternate
            if candidates:
                return candidates[-1]
            if failed and not delivery:
                # A queued 202 already has a durable receipt. Replaying its HTTP key
                # returns that receipt; a different key would create another message.
                self.handoff("İletilemeyen mesajın teslim durumunu ekip doğrulasın", "", msg["message_id"], channel)
                return None
            remaining = until - asyncio.get_running_loop().time()
            if remaining <= 0:
                return None
            await asyncio.sleep(min(remaining, self.poll_delay))

    async def voice(self):
        s = self.s
        if s["stage"] == "start":
            body = {"lead_id": self.lead_id, "mode": "ai_to_ai_voice"}
            if s.get("open_scenario"):
                body["scenario_id"] = s["open_scenario"]
            while True:
                fixture = s.get("voice_fixture") and self.ctx.run_kind == "dev"
                try:
                    result = await self.write("start", dict(WORKSPACE_VOICE) if fixture else body,
                                              "workspace-session-1" if fixture else "session-1")
                    break
                except SandboxError as exc:
                    if (exc.status != 404 or exc.code != "PERSONA_NOT_FOUND" or exc.uncertain
                            or self.ctx.run_kind == "dev" and not s.get("open_scenario")):
                        raise
                    s.setdefault("voice_start_errors", {})["workspace" if fixture else "default"] = {
                        "status": exc.status, "error": exc.code, "request_id": self.api.last_request_id}
                    if (not fixture and self.ctx.run_kind == "dev" and body["lead_id"] == WORKSPACE_VOICE["lead_id"]
                            and body.get("scenario_id") == WORKSPACE_VOICE["scenario_id"]):
                        self.save("start", voice_fixture=True)
                        continue
                await self.refresh()
                if not can_start_journey(self.ctx.lead, s["dnc"]) or s.get("terminal"):
                    self.save("stopped", terminal=s.get("terminal") or "no permitted first contact")
                    return
                channel = "whatsapp" if channel_allowed(self.ctx, "whatsapp") else "email"
                if not channel_allowed(self.ctx, channel):
                    self.save("stopped", terminal="no permitted written contact")
                    return
                self.save("written_intro", voice_failure="PERSONA_NOT_FOUND", intro_channel=channel)
                return
            self.save("voice", session_id=path_id(result["simulation_id"]), next_turn=result.get("next"),
                      voice_input_sequence=self.latest_sequence(),
                      voice_started=datetime.now(timezone.utc).isoformat())
        while s["stage"] == "voice":
            turn = s["next_turn"]
            if (not isinstance(turn, dict) or turn.get("speaker") != "customer"
                    or not isinstance(turn.get("text"), str) or not turn["text"].strip()):
                self.save("end_voice", after_voice="stopped", disposition="completed",
                          terminal="voice reply lacks customer evidence")
                break
            if s.get("voice_echoes", 0) >= 2:
                self.save("end_voice", after_voice="stopped", disposition="completed", terminal="voice echo loop")
                break
            if s.get("voice_echoes"):
                # Keep the actual transcript in next_turn. Our own words supply no customer intent.
                turn = {**turn, "text": ""}
            source = turn.get("turn_id") or f'{s["session_id"]}-{s["turns"]}'
            if contact_review := contact_review_reason(turn["text"]):
                scope = opt_out(turn["text"], "voice")
                if scope:
                    s["dnc"] = sorted(set(s["dnc"]) | {scope})
                self.stop_for_contact_review(contact_review, source)
                disposition = "follow_up_requested" if s.get("handoff") else "not_interested"
                self.save("end_voice", after_voice="stopped", disposition=disposition)
                break
            if stated_budget(turn["text"]) is not None or permanent_language(turn["text"]):
                seq = s.get("voice_input_sequence", 0)
                self.customer_preferences(turn["text"], source, seq, "voice")
            obs = await self.perception.observe(turn["text"], "voice", s["language"], s.get("act", ""))
            if obs.language != "mixed":
                s["language"] = obs.language
            suppression = opt_out(turn["text"], "voice") or (obs.suppression if obs.suppression != "none" else None)
            different_pass = mentions_other_pass(turn["text"], s.get("tier", "pass_founder"))
            alternate_program = (obs.intent == "program" and obs.channel in {"email", "whatsapp"}
                                 and suppression in {"whatsapp", "email"} and obs.channel != suppression)
            alternate_offer = ((suppression == "whatsapp" and asks_for_email(turn["text"])
                                or suppression == "email" and asks_for_whatsapp(turn["text"]))
                               and s.get("act") in {"fit", "matching"})
            if (alternate_program or alternate_offer) and not different_pass and channel_allowed(self.ctx, obs.channel):
                s["dnc"] = sorted(set(s["dnc"]) | {suppression})
                suppression = None
            reason = handoff_reason(turn["text"])
            if reason and not suppression:
                self.handoff(reason, turn["text"], s["session_id"])
                self.save("end_voice", after_voice="stopped", disposition="follow_up_requested")
                break
            if suppression or obs.intent == "decline":
                self.save("end_voice", after_voice="stopped", disposition="not_interested",
                          dnc=sorted(set(s["dnc"]) | ({suppression} if suppression else set())), terminal="voice declined")
                break
            event_info = event_questions(turn["text"])
            if event_info and s.get("voice_event_answers", 0) >= 3:
                self.handoff("Tekrarlanan etkinlik sorusunu ekip netleştirsin", turn["text"], source)
                self.save("end_voice", after_voice="stopped", disposition="follow_up_requested")
                break
            if asks_for_time(turn["text"]) and not event_info:
                self.save("end_voice", after_voice="stopped", disposition="completed", terminal="customer considering")
                break
            if s.get("facts_only") and normalize(turn["text"]) in SHORT_YES:
                self.save("end_voice", after_voice="stopped", disposition="completed")
                break
            quantity = requested_quantity(turn["text"])
            if quantity is not None:
                if not 1 <= quantity <= 10:
                    self.handoff("Grup bilet adedini ekip ile netleştir", turn["text"], s["session_id"])
                    self.save("end_voice", after_voice="stopped", disposition="follow_up_requested")
                    break
                s.update(quantity=quantity, quantity_text=turn["text"])
            if different_pass:
                self.handoff("Talep edilen bilet türünü netleştir", turn["text"], s["session_id"])
                self.save("end_voice", after_voice="stopped", disposition="follow_up_requested")
                break
            requested = obs.channel if obs.channel in {"email", "whatsapp"} else (
                "whatsapp" if channel_allowed(self.ctx, "whatsapp") else "email")
            if not event_info and obs.intent == "program" and obs.channel in {"email", "whatsapp"}:
                self.save("end_voice", after_voice="program", disposition="follow_up_requested",
                          program_source=s["session_id"] + "-" + str(s["turns"]), program_channel=obs.channel,
                          program_text=turn["text"], program_language=content_language(turn["text"]),
                          interest=False, open_issue=True)
                break
            t = normalize(turn["text"])
            withheld = quote_withheld(t)
            asked = not withheld and (obs.intent == "offer_requested" or (
                obs.intent in {"accept", "channel"} and s.get("act") in {"fit", "matching"}))
            price_question = re.search(r"fiyat[ıi] (?:ne|kaç)|bilet (?:ne kadar|kaç (?:dolar|usd))|"
                                       r"how much (?:is|does)|(?:what.s|what is) the (?:ticket )?price", t)
            if s.get("act") == "budget_question" and t in {"bilet", "bilet fiyatı", "bilet tutarı", "the ticket", "ticket price"}:
                price_question = True
            price_objection = re.search(r"\b(?:pahalı|too expensive|too pricey)\b", t)
            response_act = None
            if event_info:
                response_act = "event_info"
            elif (price_question and obs.channel == "none" and s.get("list_price")
                    and s.get("catalog_version") == self.ctx.version and s.get("act") != "list_price"):
                response_act = "list_price"
            elif price_objection and not s.get("budget_question_asked") and obs.intent != "travel" and not asked:
                response_act = "budget_question"
                s["budget_question_asked"] = True
            elif obs.intent not in s.get("discussed", ()) and asks_about_coverage(turn["text"], obs.intent):
                # A new factual question can arrive on the usual final voice turn.
                response_act = obs.intent
            elif (s["turns"] >= 3 and s.get("act") == "travel" and not s.get("facts_only")
                  and not s.get("travel_offer_turn") and turn.get("speaker") == "customer"
                  and t.replace("’", "'") in {"evet", "ilgileniyorum", "evet, ilgileniyorum", "yes",
                                             "i'm still interested", "yes, i'm still interested"}):
                # A yes to continued interest earns one offer question. It cannot authorize a quote or order.
                response_act = "fit"
                s["travel_offer_turn"] = s["turns"] + 1
            if withheld and not response_act and obs.intent != "program":
                self.save("end_voice", after_voice="stopped", disposition="completed", terminal="quote withheld")
                break
            direct_request = s["turns"] >= 1 and explicit_quote_request(turn["text"])
            if not response_act and (s["turns"] >= 3 or (asked and (direct_request or s["turns"] >= 2 or obs.channel in {"email", "whatsapp"}))):
                requested_wa_quote = direct_request and asks_for_whatsapp(turn["text"])
                direct_wa = requested == "whatsapp" and (
                    not channel_allowed(self.ctx, "email") or whatsapp_only(turn["text"]) or requested_wa_quote)
                if asked:
                    self.request_quote_language(turn["text"], requested)
                can_send = asked and channel_allowed(self.ctx, requested)
                self.save("end_voice", after_voice="quote" if can_send else "stopped",
                          disposition="follow_up_requested" if can_send else "completed", interest=asked, open_issue=not asked,
                          offer_channel=requested, closing_channel="whatsapp" if direct_wa else "email")
                break
            act = response_act or {"travel": "travel", "matching": "matching", "program": "program"}.get(obs.intent, "fit" if s["turns"] else "open")
            hotel_inquiry = (s.get("travel_pilot") and self.api.travel_pilot and self.ctx.run_kind == "dev"
                             and learning.hotel_question(turn["text"]))
            if hotel_inquiry and obs.intent in {"unclear", "question"}:
                act = "travel"
            if act == "program":
                s.update(program_source=s["session_id"] + "-" + str(s["turns"]), program_channel="voice",
                         program_language=content_language(turn["text"]))
            if act in {"travel", "matching"}:
                s["discussed"] = sorted(set(s.get("discussed", [])) | {act})
            s["repeat"] = s.get("repeat", 0) + 1 if s.get("act") == act else 0
            s["act"] = act
            s["facts_only"] = act == "event_info" or act in {"travel", "matching"} and (withheld or only_wants_information(turn["text"]))
            turn_no = s["turns"] + 1
            if act == "travel" and hotel_inquiry and not s["facts_only"] and not s.get("travel_trial"):
                cohort = (self.api.run, s["tier"], s["language"], turn_no)
                assignment = learning.assign(self.api.store.db, cohort, self.lead_id, turn)
                if assignment:
                    phase, arm = assignment
                    s["travel_trial"] = {"turn": turn_no, "arm": arm, "phase": phase}
            try:
                async with asyncio.timeout(20):
                    text = journey_message(act, s, agenda=self.ctx.agenda, business_version=self.ctx.version,
                                           event_facts=self.ctx.event_facts)
                    result = await self.write("turn", {"text": text}, str(s["turns"] + 1))
            except TimeoutError:
                self.save("stopped", terminal="voice turn timed out; inspect transcript")
                return
            reply = result.get("next")
            customer_text = reply.get("text") if isinstance(reply, dict) and reply.get("speaker") == "customer" else None
            echo = isinstance(customer_text, str) and normalize(customer_text) == normalize(text)
            if s.get("travel_trial", {}).get("turn") == turn_no and isinstance(customer_text, str) and customer_text:
                s["travel_trial"]["outcome"] = "missing" if echo else learning.outcome(reply["text"], s["language"])
                learning.finish(self.api.store.db, self.api.run, self.lead_id, turn_no, reply["text"],
                                s["travel_trial"]["outcome"], sent=text, reply_id=reply.get("turn_id"))
            self.save("voice", turns=turn_no, next_turn=reply, voice_input_sequence=self.latest_sequence(),
                      voice_event_answers=s.get("voice_event_answers", 0) + int(act == "event_info"),
                      voice_echoes=s.get("voice_echoes", 0) + 1 if echo else 0)
        if s["stage"] == "end_voice":
            await self.write("end", {"disposition": s["disposition"]}, "session-1")
            stage = "stopped" if s.get("terminal") or "all" in s["dnc"] else s["after_voice"]
            record = None
            if "all" not in s["dnc"]:
                next_action = "Otomatik takip kapalı"
                if s.get("terminal") == "customer considering":
                    next_action = "Müşteri süre istedi, otomatik takip planlanmadı"
                if s.get("handoff"):
                    next_action = "Human handoff: " + s["handoff"]
                elif stage == "quote":
                    next_action = f'Teklif takibi ({s.get("offer_channel", "whatsapp")})'
                elif stage == "program":
                    next_action = f'İstenen programı gönder ({s["program_channel"]})'
                topics = {"travel": "Seyahat giderleri", "matching": "Yatırımcı görüşmesi koşulları"}
                discussed = ", ".join(topics[t] for t in s.get("discussed", []) if t in topics)
                fields = {"key_objection": discussed} if discussed else {}
                if s["disposition"] == "not_interested" and not s["dnc"]:
                    fields["deal_stage"] = "not_interested"
                elif stage == "quote":
                    fields["deal_stage"] = "interested"
                if s.get("terminal") == "voice reply lacks customer evidence" or s.get("voice_echoes"):
                    last_reply = "Son turda doğrulanabilir müşteri yanıtı alınamadı."
                else:
                    last_reply = "Son müşteri sözü: " + s["next_turn"]["text"][:800]
                summary = (discussed + ". " if discussed else "") + last_reply
                if trial := s.get("travel_trial"):
                    observed = learning.OUTCOMES.get(trial.get("outcome"), "Yanıt kaydı yok")
                    summary += f' · Seyahat itirazı deneyi ({learning.ARMS[trial["arm"]]}). Sonraki tur: {observed}.'
                record = self.record(s["session_id"], "call_summary", summary, next_action, **fields)
            self.save(stage, record=record)

    async def ticket_review(self):
        s = self.s
        route = s["offer_channel"]
        tier = s["tier"]
        name = TICKET_NAMES[tier]
        prefix = tier.removeprefix("pass_")
        if not s.get("eligibility_id"):
            row = await self.write("eligibility", {"lead_id": self.lead_id, "tier_id": s["tier"]}, s["tier"])
            require(row.get("kind") == "eligibility" and row.get("lead_id") == self.lead_id
                    and row.get("tier_id") == s["tier"] and row.get("state") in {"requested", "approved", "rejected"},
                    "Unexpected eligibility receipt")
            rid = path_id(row.get("request_id"))
            act = prefix + "_requested"
            summary = f"{name} uygunluk başvurusu iletildi. {rid}."
            if tier == "pass_student" and not self.ctx.lead.student_verified:
                act = "student_documents"
                summary += " Kayıtta öğrenci belgesi veya .edu doğrulaması eksik."
            if s.get("closing_channel") == "whatsapp":
                act += "_here"
            record = self.record("requested-" + rid, "touchpoint", summary,
                                 f"{name} uygunluk kararı bekleniyor")
            self.save("eligibility_wait", record=record, eligibility_id=rid, eligibility=row, review_act=act)
            await self.refresh()
        rid = s["eligibility_id"]
        decision = eligibility_state(self.ctx)
        if decision == "approved":
            if not s.get("review_approved"):
                record = self.record("approved-" + rid, "touchpoint", f"{name} uygunluğu onaylandı. {rid}.",
                                     "Güncel teklifi ilet ve sipariş onayını bekle")
                self.save("quote", record=record, review_approved=True)
            return True
        if decision == "rejected":
            record = self.record("rejected-" + rid, "touchpoint", f"{name} uygunluk başvurusu reddedildi. {rid}.",
                                 f"{name} için satış takibi kapalı")
            self.save("eligibility_wait", record=record)
            if not s.get("terminal") and channel_allowed(self.ctx, route) and s["touches"] < 3:
                await self.send(route, prefix + "_rejected")
            self.save("stopped", terminal=prefix + " eligibility rejected")
        elif (decision == "requested" and not s.get("review_notice") and not s.get("terminal")
              and channel_allowed(self.ctx, route)):
            try:
                self.save("eligibility_wait", review_notice=await self.send(route, s["review_act"]))
            except EligibilityChanged:
                # The organizer decided between reading the request and dispatching the notice.
                # The next sweep reconciles that decision without sending a stale status.
                return False
        return False

    async def quote(self):
        await self.refresh()
        s = self.s
        route = offer_channel(s)
        tier = next((t for t in self.tickets if t["id"] == self.ctx.lead.interested_tier), None)
        if not serves(self.ctx.lead) or self.ctx.lead.interested_tier != s.get("tier", "pass_founder"):
            raise TicketPreferenceChanged("Ticket preference changed")
        review_required = s["tier"] in REVIEW_TIERS
        require(tier and tier.get("requires_approval") is review_required, "Unexpected ticket approval policy")
        # An existing application still needs its CRM decision if the customer withdraws channel consent.
        if review_required and (s.get("eligibility_id") or channel_allowed(self.ctx, route)):
            if not await self.ticket_review():
                return
        if not channel_allowed(self.ctx, route):
            self.save("stopped", terminal="requested M1 channels unavailable")
            return
        s["tier"] = tier["id"]
        quantity = s.get("quantity", 1)
        s["campaign"] = (campaign_for_founder(self.campaigns, self.ctx.lead, self.ctx.now, tier["price_usd"], quantity)
                         if s["tier"] == "pass_founder" else None)
        body = {"lead_id": self.lead_id, "tier_id": s["tier"], "quantity": quantity}
        if s["campaign"]:
            body["campaign_code"] = s["campaign"]
        try:
            raw = await self.write("quote", body, str(s["round"]))
        except SandboxError as err:
            if err.code != "CAMPAIGN_NOT_ELIGIBLE":
                raise
            body.pop("campaign_code")
            raw = await self.write("quote", body, f'base-{s["round"]}')
        require(raw.get("lead_id") == self.lead_id and raw.get("tier_id") == s["tier"] and raw.get("quantity") == quantity,
                "Unexpected quote")
        better = better_quoted_campaign(raw)
        if better and better != body.get("campaign_code"):
            s["campaign"] = body["campaign_code"] = better
            raw = await self.write("quote", body, f'best-{s["round"]}-{better}')
        q = Quote.model_validate(raw)
        require(q.lead_id == self.lead_id and q.tier_id == s["tier"] and q.quantity == quantity, "Unexpected quote")
        check_budget(q, self.ctx.lead, s)
        path_id(q.quote_id)
        require(q.campaign_code == body.get("campaign_code"), "Unknown campaign")
        self.ctx.quote = q
        if s.get("closing_channel") == "whatsapp":
            self.save("wa_close", quote=q.model_dump(mode="json"))
        elif route == "whatsapp" and s.get("review_notice"):
            self.save("wa_reply", quote=q.model_dump(mode="json"), wa=s["review_notice"])
        else:
            self.save(route, quote=q.model_dump(mode="json"))

    async def send(self, channel, act):
        s = self.s
        s["act"] = act
        body = {"lead_id": self.lead_id, "channel": channel,
                "text": journey_message(act, s, self.ctx.quote, agenda=self.ctx.agenda,
                                      business_version=self.ctx.version, event_facts=self.ctx.event_facts)}
        if channel == "email":
            language = message_language(act, s)
            body["subject"] = "Your Istanbul event quote" if language.startswith("en") else "İstanbul etkinliği teklifiniz"
            if act == "written_intro":
                body["subject"] = "Global Connect Istanbul" if language.startswith("en") else "Global Connect İstanbul"
            elif act == "program":
                body["subject"] = "Istanbul event program" if language.startswith("en") else "İstanbul etkinlik programı"
            elif act == "community_option":
                body["subject"] = "Community Pass"
            elif act.startswith(("student_", "investor_")):
                suffix = " application" if s["language"].startswith("en") else " başvurunuz"
                body["subject"] = TICKET_NAMES[s["tier"]] + suffix
        if channel in s["threads"]:
            body["thread_id"] = s["threads"][channel]
        if s.get("reply_to") and channel == s.get("reply_channel", "email") and channel in s["threads"]:
            body["in_reply_to"] = s["reply_to"]
        intent = f'{channel}-{s["round"]}-{act}'
        if act == "offer" and s.get("switch_source"):
            intent += "-" + s["switch_source"]
        replying_to_fact = act == "clarify" and closing_prompt(s).get("fact_replies")
        cross_channel = act == "clarify" and s.get("cross_channel_source") == body.get("in_reply_to")
        if act in {"travel", "matching", "event_info"}:
            intent += "-" + s["reply_to"]
        elif body.get("in_reply_to") and (replying_to_fact or cross_channel):
            intent += "-" + body["in_reply_to"]
        try:
            result = await self.write("message", body, intent)
        except SandboxError as err:
            revision_source = (s.get("quantity_revision") or {}).get("source")
            requested_offer = (act == "offer" and body.get("in_reply_to")
                               and body["in_reply_to"] in {s.get("invited_request"), revision_source})
            if err.code != "MESSAGE_RECEIPT_UNKNOWN" or not (act == "quote_invite" or requested_offer):
                raise
            source = body["in_reply_to"]
            sequence = next((e.get("sequence") for e in self.history() if customer_inbound(e).get("message_id") == source), None)
            result = await self.recover_reply_receipt(channel, source, body["text"], body["thread_id"], sequence)
            if not result:
                raise
            self.api.store.finish(key(self.api.run, self.lead_id, "message", intent), result)
        require(result.get("lead_id") == self.lead_id and result.get("channel") == channel
                and ("thread_id" not in body or result.get("thread_id") == body["thread_id"]), "Unexpected message receipt")
        path_id(result["message_id"])
        s["threads"][channel] = path_id(result["thread_id"])
        s["touches"] += 1
        if act in {"follow", "offer"} and "travel" in s.get("discussed", ()) and s.get("copy_version", 1) >= 3:
            s["travel_recap_sent"] = True
        return result

    def request_quote_language(self, text, channel, *, round_no=None):
        language = content_language(text)
        if language:
            self.s["quote_translation"] = dict(language=language, round=self.s["round"] if round_no is None else round_no,
                                               channel=channel)

    def request_program(self, msg, source_channel, requested_channel):
        source = path_id(msg["message_id"])
        target = requested_channel if requested_channel in {"email", "whatsapp"} else source_channel
        self.save("program", program_channel=target, program_source=source, program_text=msg["text"],
                  program_language=content_language(msg["text"]),
                  reply_to=source, reply_channel=source_channel, open_issue=True, accepted_label=False, accept_quote=None)

    def queue_fact(self, topic, text, parent, target, event, source):
        fact = dict(topic=topic, text=text, parent=parent, target=target, language=self.s["language"],
                    sequence=event.get("sequence") or 0, origin=self.s["stage"])
        self.save("answer_fact", pending_fact=fact, facts_only=True, reply_to=source, reply_channel=event["channel"],
                  accepted_label=False, accept_quote=None, evidence="")

    async def written_intro(self):
        s = self.s
        channel = s["intro_channel"]
        if s["stage"] == "written_intro":
            receipt = await self.send(channel, "written_intro")
            record = self.record("intro-" + receipt["message_id"], "touchpoint",
                                 f'{TICKET_NAMES[s["tier"]]} için ilk yazılı davet {channel} kuyruğuna alındı.',
                                 "Müşteri yanıtını bekle", deal_stage="contacted")
            self.save("intro_wait", record=record, intro_message=receipt)
            await publish(self.api, self.ctx, self.lead_id)
        reply = await self.poll_reply(channel, s["intro_message"])
        if not reply:
            if not channel_allowed(self.ctx, channel) or s.get("terminal"):
                self.save("stopped", terminal=s.get("terminal") or "written first contact suppressed")
            return
        event, msg = reply
        source, text = path_id(msg["message_id"]), msg["text"]
        history = self.history()
        invited_price = bool(s.get("quote_invitation") and accepts_quote_invitation(text))
        if ((s.get("intro_reviewed") == source and not invited_price)
                or not current_customer_answer(history, source, s["intro_message"])):
            return
        event_info = event_questions(text)
        if not event_info and self.waits_for_decision(msg):
            return
        after_fact = s.get("intro_fact") and not s.get("quote_invitation")
        obs = await self.perception.observe(text, channel, s["language"], "information" if after_fact else "fit")
        if obs.language != "mixed":
            s["language"] = obs.language
        other = "email" if channel == "whatsapp" else "whatsapp"
        switch = asks_for_email if other == "email" else asks_for_whatsapp
        route = (other if switch(text) else channel) if event_info else (
            obs.channel if obs.channel in {"whatsapp", "email"} else channel)
        if not channel_allowed(self.ctx, route):
            return
        if event_info:
            s["intro_fact"] = True
            self.queue_fact("event_info", text, s["intro_message"], route, event, source)
        elif program_request(text) or obs.intent == "program":
            self.request_program(msg, channel, route)
        elif quote_withheld(text):
            self.save("stopped", terminal="quote withheld")
        elif requested_quantity(text) == 0 and obs.intent == "offer_requested":
            self.handoff("Grup bilet adedini ekip ile netleştir", text, source, route)
        elif explicit_quote_request(text) or (accepts_quote_invitation(text) and not after_fact):
            if not recent_customer_reply(history, source, self.ctx.now):
                self.save("intro_wait", intro_reviewed=source)
                return
            quantity = requested_quantity(text)
            if quantity is not None and not 1 <= quantity <= 10:
                self.handoff("Grup bilet adedini ekip ile netleştir", text, source, channel)
                return
            if s["touches"] >= 3 and (not s.get("quote_invitation") or channel != route):
                self.handoff("İstenen fiyatı izinli kanaldan ekip iletsin", text, source, route)
                return
            self.request_quote_language(text, route)
            self.save("quote", interest=True, open_issue=False, facts_only=False, quantity=quantity or 1, quantity_text=text,
                      invited_request=source,
                      offer_channel=route, closing_channel=route, reply_to=source, reply_channel=channel)
        elif obs.intent in {"matching", "travel"} and asks_about_coverage(text, obs.intent) and not s.get("intro_fact"):
            s["intro_fact"] = True
            self.queue_fact(obs.intent, text, s["intro_message"], route, event, source)
        elif (after_fact and obs.intent == "resolved" and resolution_candidate(text) and s["touches"] < 3
              and not s.get("resolved_source") and s["tier"] not in REVIEW_TIERS):
            original = next((m.get("text") for e in history if (m := customer_inbound(e))
                             and m.get("message_id") == s.get("reply_to")), None)
            if (original and not only_wants_information(original) and not quote_withheld(original)
                    and recent_customer_reply(history, source, self.ctx.now)):
                self.save("invite_after_answer", interest=False, open_issue=False, resolved_source=source,
                          reply_to=source, reply_channel=channel)
                return
            self.save("intro_wait", intro_reviewed=source)
        else:
            self.save("intro_wait", intro_reviewed=source)

    def revise_quantity(self, msg, channel, requested_channel):
        quantity = requested_quantity(msg["text"])
        if quantity is None or quantity == self.ctx.quote.quantity:
            return False
        s = self.s
        source = path_id(msg["message_id"])
        history = self.history()
        if not current_customer_answer(history, source) or not recent_customer_reply(history, source, self.ctx.now):
            return True
        route = requested_channel if requested_channel in {"email", "whatsapp"} else channel
        if not 1 <= quantity <= 10 or s["touches"] >= 3:
            self.handoff("Grup bilet talebini ekip ile netleştir", msg["text"], source)
        elif channel_allowed(self.ctx, route):
            # Keep the last customer-visible offer until its replacement is actually sent.
            previous = {k: s[k] for k in OFFER_STATE_FIELDS if k in s}
            self.request_quote_language(msg["text"], route, round_no=s["round"] + 1)
            self.save("quote", quantity=quantity, quantity_text=msg["text"], round=s["round"] + 1,
                      quantity_revision={"source": source, "previous": previous},
                      closing_channel=route, offer_channel=route, reply_to=source, reply_channel=channel,
                      asked_quote=None, accept_quote=None, evidence="", approval_id=None, accepted_label=False)
        else:
            self.save("stopped", terminal="requested M1 channels unavailable")
        return True

    async def share_program(self):
        s = self.s
        channel = s["program_channel"]
        if channel_allowed(self.ctx, channel) and s["touches"] < 3:
            receipt = await self.send(channel, "program")
            summary = f'Etkinlik programı {channel} gönderim kuyruğuna alındı. Mesaj {receipt["message_id"]}.'
            record = self.record("program-" + s["program_source"], "touchpoint", summary, "Program teslimi bekleniyor")
            self.save("program_delivery", record=record, program_receipt=receipt)
            return
        else:
            summary = "İstenen kanalda gönderim izni veya takip hakkı kalmadığı için program gönderilemedi."
        record = self.record("program-" + s["program_source"], "touchpoint",
                             f'{summary} Müşteri: {s["program_text"][:800]}', "Müşteriden yeni talep bekleniyor")
        self.save("stopped", record=record, terminal="program request handled")

    async def program_delivery(self):
        self.api.verify_run(await self.api.read("runs/current"))
        await collect(self.api)
        receipt = self.s["program_receipt"]
        events = [e for e in self.history() if e.get("channel") == self.s["program_channel"]
                  and e.get("thread_id") == receipt["thread_id"] and outbound_id(e) == receipt["message_id"]
                  and e.get("event_type") in {"message.delivered", "message.failed"}]
        if not events:
            return
        delivered = events[-1]["event_type"] == "message.delivered"
        note = "Etkinlik programı teslim edildi." if delivered else "Etkinlik programı teslim edilemedi."
        action = "Müşteriden yeni talep bekleniyor" if delivered else "Ekip program teslim hatasını incelesin"
        record = self.record("delivery-" + receipt["message_id"], "touchpoint" if delivered else "follow_up_task",
                             note + " Mesaj " + receipt["message_id"], action)
        self.save("stopped", record=record, terminal="program request handled", program_delivered=delivered)

    async def ask_order(self, act):
        s = self.s
        channel = s.get("closing_channel", "email")
        prompt = await self.send(channel, act)
        key = "email" if channel == "email" else "wa_offer"
        self.save("accept", asked_quote=self.ctx.quote.quote_id, reconfirmed=act == "clarify", quantity_revision=None,
                  **{key: {**prompt, "channel": channel, "quote_id": self.ctx.quote.quote_id}})

    async def recover_reply_receipt(self, channel, source, expected, thread, sequence):
        if type(sequence) is not int:
            return None
        queued = {outbound_id(e) for e in self.history() if e.get("event_type") == "message.queued"
                  and e.get("channel") == channel and e.get("thread_id") == thread
                  and type(e.get("sequence")) is int and e["sequence"] > sequence}
        messages = []
        for mid in queued:
            try:
                messages.append(await self.api.read("messages/" + path_id(mid)))
            except SandboxError as exc:
                if exc.status != 404:
                    raise
        matches = [m for m in messages if m.get("in_reply_to") == source and m.get("text") == expected
                   and m.get("lead_id") == self.lead_id and m.get("channel") == channel and m.get("thread_id") == thread
                   and m.get("direction", "outbound") == "outbound" and m.get("message_id") in queued]
        if len(matches) == 1:
            return {k: matches[0][k] for k in ("message_id", "thread_id", "channel", "lead_id")}

    async def answer_quote_question(self):
        s = self.s
        fact = s["pending_fact"]
        channel, source = fact["target"], s["reply_to"]
        if not channel_allowed(self.ctx, channel):
            self.save("stopped", terminal=channel + " suppressed", pending_fact=None)
            return
        if s["touches"] >= 3:
            self.handoff("Takip sınırına ulaşıldı. Yazılı bilet sorusunu ekip değerlendirsin", fact["text"], source, channel)
            return
        try:
            receipt = await self.send(channel, fact["topic"])
        except SandboxError as exc:
            if exc.code != "MESSAGE_RECEIPT_UNKNOWN":
                raise
            # New input arrived after a dispatch with no local receipt. Recover the
            # outbound by its exact parent and content without sending another message.
            receipt = None
            if channel == fact["parent"]["channel"]:
                expected = journey_message(fact["topic"], s, self.ctx.quote, business_version=self.ctx.version,
                                           event_facts=self.ctx.event_facts)
                receipt = await self.recover_reply_receipt(channel, source, expected, fact["parent"]["thread_id"], fact["sequence"])
            if not receipt:
                if channel_allowed(self.ctx, channel) and not s.get("terminal"):
                    self.handoff("Bilgi yanıtının gönderim kaydını ekip doğrulasın", fact["text"], source, channel)
                else:
                    self.save("stopped", terminal=s.get("terminal") or channel + " suppressed")
                return
            s["touches"] += 1
        except SupersededAnswer:
            origin = fact.get("origin") or ("intro_wait" if s.get("intro_fact") and not self.ctx.quote else "accept")
            self.save(origin, pending_fact=None)
            return
        except Blocked:
            if not channel_allowed(self.ctx, channel) or s.get("terminal"):
                self.save("stopped", terminal=s.get("terminal") or channel + " suppressed", pending_fact=None)
                return
            raise
        topic = {"travel": "seyahat masrafları", "matching": "yatırımcı görüşmesi koşulları",
                 "event_info": "yayımlanan etkinlik bilgisi"}[fact["topic"]]
        summary = f'Yazılı görüşmede {topic} soruldu. Bilgi yanıtı gönderim kuyruğunda. Mesaj {receipt["message_id"]}.'
        fields = {}
        intro_answer = s.get("intro_fact") and not self.ctx.quote
        if intro_answer and len(fact["text"]) <= 500:
            fields["key_objection"] = fact["text"]
            summary += " Müşteri: " + fact["text"]
        record = self.record("fact-" + source, "touchpoint", summary, "Müşterinin kararını bekle", **fields)
        if fact.get("origin") == "wa_reply":
            self.save("wa_reply", record=record, pending_fact=None, follow_fact=receipt)
            return
        if intro_answer:
            record["objection_message_id"] = source
            self.save("intro_wait", record=record, pending_fact=None, intro_message=receipt,
                      intro_channel=channel, quote_invitation=None)
            return
        offer = closing_prompt(s)
        offer["fact_replies"] = [*offer.get("fact_replies", ()), {**receipt, "source": source}]
        self.save("accept", record=record, pending_fact=None)

    async def other_yes_purpose(self, history, event, msg):
        """Identify the question before interpreting a short affirmative on the other channel."""
        channel, thread = event["channel"], event["thread_id"]
        conversation = [e for e in history if e.get("thread_id") == thread and e.get("channel") == channel]
        last = next((e for e in reversed(conversation) if e.get("event_type") == "message.queued"), None)
        referenced = msg.get("in_reply_to") or event.get("in_reply_to")
        if last is None:
            return None if referenced else "clarify"
        parent = {"message_id": outbound_id(last), "channel": channel, "thread_id": thread}
        if not current_customer_answer(history, msg["message_id"], parent):
            return None
        if any(all(r.get(k) == v for k, v in parent.items()) for r in closing_prompt(self.s).get("fact_replies", ())):
            return "clarify" if explicit_yes(msg["text"]) and normalize(msg["text"]) not in SHORT_YES else None
        if not referenced and any(customer_inbound(e) and type(e.get("sequence")) is int
                                  and last["sequence"] < e["sequence"] < event["sequence"] for e in conversation):
            # The earlier question already received an answer. This new unthreaded yes needs its own context.
            return "clarify"
        try:
            question = await self.api.read("messages/" + path_id(parent["message_id"]))
        except SandboxError as exc:
            if exc.status == 404:
                return None
            raise
        if (question.get("lead_id") == self.lead_id and question.get("direction", "outbound") == "outbound"
                and all(question.get(k) == v for k, v in parent.items())
                and offers_program(question.get("text") or "") and normalize(msg["text"]) in SHORT_YES):
            return "program"
        return None

    async def handle_other_channel(self, event, msg) -> bool:
        """Return true only when this reply belongs to a known closing prompt for the current quote."""
        s = self.s
        channel, thread = event["channel"], path_id(event["thread_id"])
        source = path_id(msg["message_id"])
        history = self.history()
        previous = s.get("wa_offer" if channel == "whatsapp" else "email") or {}
        if (previous.get("quote_id") == self.ctx.quote.quote_id and previous.get("channel") == channel
                and current_customer_answer(history, source, previous)):
            self.save("accept", closing_channel=channel, offer_channel=channel)
            return True

        obs = await self.perception.observe(msg["text"], channel, s["language"], "")
        request_here = asks_for_whatsapp if channel == "whatsapp" else asks_for_email
        if obs.intent == "program":
            purpose = "program"
        elif quote_withheld(msg["text"]):
            return False
        elif ((obs.intent == "offer_requested" and obs.channel in {"none", channel}) or request_here(msg["text"])
              or normalize(msg["text"]) in {"buradan devam edelim", "let's continue here", "let’s continue here"}):
            purpose = "clarify"
        elif explicit_yes(msg["text"]) or normalize(msg["text"]) in SHORT_YES:
            purpose = await self.other_yes_purpose(history, event, msg)
        else:
            return False
        if not purpose or s["touches"] >= 3:
            return False
        if purpose == "clarify" and s.get("channel_clarified_quote") == s["asked_quote"]:
            return False
        if obs.language != "mixed":
            s["language"] = obs.language
        s["threads"][channel] = thread
        if purpose == "program":
            self.request_program(msg, channel, obs.channel)
            return False
        if self.revise_quantity(msg, channel, channel):
            return False
        self.request_quote_language(msg["text"], channel)
        self.save("reconfirm", closing_channel=channel, offer_channel=channel, channel_clarified_quote=s["asked_quote"],
                  cross_channel_source=source,
                  reply_to=source, reply_channel=channel, accepted_label=False, accept_quote=None, evidence="")
        await self.ask_order("clarify")
        return False

    def waits_for_decision(self, msg):
        if not asks_for_time(msg["text"]):
            return False
        source = path_id(msg["message_id"])
        if self.s.get("decision_wait_id") != source:
            record = self.record("wait-" + source, "touchpoint", f'Müşteri karar için süre istedi: {msg["text"][:800]}',
                                 "Müşterinin kararını bekle")
            self.save(self.s["stage"], record=record, decision_wait_id=source, accepted_label=False,
                      accept_quote=None, evidence="")
        return True

    async def messaging(self):
        s = self.s
        if s["stage"] == "whatsapp":
            self.save("wa_reply", wa=await self.send("whatsapp", "follow"))
        if s["stage"] == "wa_reply":
            parent = s.get("follow_fact") or s["wa"]
            follow_channel = parent.get("channel", "whatsapp")
            reply = await self.poll_reply(follow_channel, parent)
            if not reply:
                if s.get("terminal") or not channel_allowed(self.ctx, follow_channel):
                    self.save("stopped", terminal=s.get("terminal") or "WhatsApp suppressed")
                return
            event, msg = reply
            text = msg["text"]
            event_info = event_questions(text)
            if not event_info and self.waits_for_decision(msg):
                return
            obs = await self.perception.observe(text, follow_channel, s["language"], "information" if s.get("follow_fact") else "follow")
            if obs.language != "mixed":
                s["language"] = obs.language
            if event_info or s.get("follow_fact"):
                other = "email" if follow_channel == "whatsapp" else "whatsapp"
                switch = asks_for_email if other == "email" else asks_for_whatsapp
                route = other if switch(text) else follow_channel
                if not channel_allowed(self.ctx, route) or not current_customer_answer(self.history(), msg["message_id"], parent):
                    return
                if event_info:
                    self.queue_fact("event_info", text, parent, route, event, path_id(msg["message_id"]))
                    await self.answer_quote_question()
                    return
                if obs.intent == "program":
                    self.request_program(msg, follow_channel, obs.channel)
                    return
                if quote_withheld(text) or not (explicit_quote_request(text) or asks_ticket_price(text)):
                    return
                if self.revise_quantity(msg, follow_channel, route):
                    return
                if s["touches"] >= 3:
                    self.handoff("İstenen fiyatı izinli kanaldan ekip iletsin", text, msg["message_id"], follow_channel)
                    return
                self.request_quote_language(text, route)
                self.save("wa_close" if route == "whatsapp" else "email", facts_only=False,
                          closing_channel=route, reply_channel=follow_channel, reply_to=path_id(msg["message_id"]),
                          follow_price_request=msg["message_id"])
                await self.ask_order("offer")
                return
            if obs.intent == "program":
                self.request_program(msg, "whatsapp", obs.channel)
                return
            if quote_withheld(msg["text"]):
                self.save("stopped", terminal="quote withheld")
                return
            if self.revise_quantity(msg, "whatsapp", obs.channel):
                return
            if asks_for_whatsapp(msg["text"]) and channel_allowed(self.ctx, "whatsapp"):
                self.request_quote_language(msg["text"], "whatsapp")
                self.save("wa_close", closing_channel="whatsapp", reply_to=path_id(msg["message_id"]), reply_channel="whatsapp")
            elif (obs.intent in {"channel", "offer_requested"} and obs.channel == "email" and channel_allowed(self.ctx, "email")
                  and (asks_for_email(msg["text"]) or requests_email_details(msg["text"])
                       or normalize(msg["text"]) in SHORT_YES and s.get("act") == "follow")):
                self.request_quote_language(msg["text"], "email")
                record = self.record(path_id(msg["message_id"]), "touchpoint",
                                     f'WhatsApp üzerinden e-posta takibi istendi: {msg["text"][:800]}',
                                     "Güncel teklifi e-posta ile gönder")
                self.save("email", record=record, closing_channel="email")
            elif not self.answer_wa_price(msg):
                self.save("stopped", terminal="email follow-up not requested")
                return
        if s["stage"] in {"email", "wa_close"}:
            await self.ask_order("offer")
        if s["stage"] == "accept":
            channel = s.get("closing_channel", "email")
            offer = closing_prompt(s)
            facts = [r for r in offer.get("fact_replies", ()) if r["channel"] == channel]
            prompt = facts[-1] if facts else offer
            reply = await self.poll_reply(channel, prompt, other_channels=True, original_offer=offer if facts else None)
            if not reply:
                if s.get("terminal") or not channel_allowed(self.ctx, channel):
                    self.save("stopped", terminal=s.get("terminal") or channel + " suppressed")
                return
            event, msg = reply
            if any(r.get("source") == msg["message_id"] for r in offer.get("fact_replies", ())):
                return
            budget = s.get("budget_evidence") or {}
            if budget.get("source") == msg["message_id"] and not program_request(msg["text"]):
                s["budget_channel"] = event["channel"]
                s["threads"][event["channel"]] = path_id(event["thread_id"])
                s.update(reply_to=msg["message_id"], reply_channel=event["channel"])
                check_budget(self.ctx.quote, self.ctx.lead, s)
            if event["channel"] != channel:
                if not await self.handle_other_channel(event, msg):
                    return
                channel = s["closing_channel"]
                prompt = offer = closing_prompt(s)
            elif facts and (msg.get("in_reply_to") or event.get("in_reply_to")) == offer["message_id"]:
                prompt = offer
            if not current_customer_answer(self.history(), msg["message_id"], prompt):
                return
            event_info = event_questions(msg["text"])
            if not event_info and self.waits_for_decision(msg):
                return
            answered_fact = prompt is not offer
            obs = await self.perception.observe(msg["text"], channel, s["language"], "information" if answered_fact else "confirm_order")
            if obs.language != "mixed":
                s["language"] = obs.language
            if not event_info and obs.intent == "program":
                self.request_program(msg, channel, obs.channel)
                return
            other = "whatsapp" if channel == "email" else "email"
            switch = asks_for_whatsapp if other == "whatsapp" else asks_for_email
            if event_info or asks_about_coverage(msg["text"], obs.intent):
                source = path_id(msg["message_id"])
                self.queue_fact("event_info" if event_info else obs.intent, msg["text"], prompt,
                                other if switch(msg["text"]) else channel, event, source)
                await self.answer_quote_question()
                return
            if quote_withheld(msg["text"]):
                return
            if self.revise_quantity(msg, channel, obs.channel):
                return
            if explicit_quote_request(msg["text"]):
                self.request_quote_language(msg["text"], obs.channel if obs.channel in {"email", "whatsapp"} else channel)
            if switch(msg["text"]) and channel_allowed(self.ctx, other) and s["touches"] < 3:
                self.request_quote_language(msg["text"], other)
                self.save("wa_close" if other == "whatsapp" else "email", closing_channel=other, switch_source=path_id(msg["message_id"]),
                          accepted_label=False, accept_quote=None, reply_to=None)
                await self.ask_order("offer")
                return
            if answered_fact:
                # An affirmative to information cannot authorize checkout. Show the priced offer
                # again only when the buyer explicitly asks to purchase or requests a quote.
                wants_offer = obs.intent == "offer_requested" or (explicit_yes(msg["text"]) and normalize(msg["text"]) not in SHORT_YES)
                if wants_offer and s["touches"] < 3:
                    self.save("reconfirm", reply_to=path_id(msg["message_id"]), reply_channel=channel)
                    await self.ask_order("clarify")
                elif wants_offer:
                    self.handoff("Takip sınırına ulaşıldı. Satın alma talebini ekip netleştirsin",
                                 msg["text"], path_id(msg["message_id"]), channel)
                return
            if requires_guarantee(msg["text"]):
                self.handoff("Satın alma koşulu için garanti verilemeyeceğini ekip açıklasın",
                             msg["text"], path_id(msg["message_id"]), channel)
                return
            if channel == "whatsapp" and s.get("wa_price_source") and asks_ticket_price(msg["text"]):
                # The current question already displays the price in this thread.
                # Another price question cannot authorize checkout or justify a repeated close.
                return
            if obs.intent != "accept" or not explicit_yes(msg["text"], quantity=self.ctx.quote.quantity):
                if s.get("reconfirmed") or s["touches"] >= 3 or obs.intent == "decline" or s.get("terminal"):
                    self.save("stopped", terminal="no unconditional approval")
                    return
                s.update(reply_to=path_id(msg["message_id"]), reply_channel=channel)
                await self.ask_order("clarify")
                return
            self.save("approval", accept_quote=s["asked_quote"], answer=msg["text"], accepted_label=True,
                      accept_seq=event.get("sequence", 0), evidence=path_id(msg["message_id"]))

    def answer_wa_price(self, msg):
        s, quote = self.s, self.ctx.quote
        source = msg.get("message_id")
        if (not source or not asks_ticket_price(msg.get("text", "")) or not quote or not s.get("wa")
                or s.get("facts_only") or s.get("handoff") or s.get("asked_quote") or s["touches"] >= 3
                or self.ctx.lead.deal_stage in {"booked", "not_interested"} or s.get("booking_observed")
                or s.get("terminal") not in {None, "email follow-up not requested"}
                or not channel_allowed(self.ctx, "whatsapp") or not quote.valid(self.ctx.now, self.ctx.version)):
            return False
        history = self.history()
        if not current_customer_answer(history, source, s["wa"]) or not recent_customer_reply(history, source, self.ctx.now):
            return False
        self.request_quote_language(msg["text"], "whatsapp")
        self.save("wa_close", terminal=None, closing_channel="whatsapp", wa_price_source=source,
                  reply_to=source, reply_channel="whatsapp")
        return True

    async def recover_order(self):
        rows = await pages(self.api, "orders", lead_id=self.lead_id)
        return matching_order(rows, self.lead_id, self.ctx.quote.quote_id, self.s["hold_id"])

    async def budget_alternative(self):
        s = self.s
        route = s.get("budget_channel") or offer_channel(s)
        eligible = (s.get("tier") != "pass_community" and not s.get("terminal") and not s.get("hold_id")
                    and not s.get("accepted_label") and channel_allowed(self.ctx, route) and s["touches"] < 3)
        if eligible:
            current = await self.api.read("runs/current")
            self.api.verify_run(current)
            community = next((t for t in await pages(self.api, "tickets") if t["id"] == "pass_community"), {})
            price = Decimal(str(community.get("price_usd", 0)))
            budget = budget_limit(self.ctx.lead, s)
            quantity = s.get("quantity", 1)
            available = (community.get("availability") or community).get("available", 0)
            if (set(community.get("includes", ())) >= {"Main Stage", "Open Sessions"}
                    and available >= quantity and budget is not None and 0 < price * quantity <= budget):
                self.save("budget_option", community_price=str(price), community_version=current["business_version"],
                          budget_channel=route)
                return
        self.save(s["stage"], terminal="over budget")

    async def discuss_alternative(self):
        s = self.s
        channel = s["budget_channel"]
        if s["stage"] == "budget_option":
            receipt = await self.send(channel, "community_option")
            record = self.record("option-" + receipt["message_id"], "touchpoint",
                                 "Teklif bütçeyi aştı. Community Pass kapsamı paylaşıldı.",
                                 "Alternatif bilet için müşterinin tercihini bekle")
            self.save("budget_choice", record=record, option_receipt=receipt)
        reply = await self.poll_reply(channel, s["option_receipt"])
        if reply:
            event, msg = reply
            if current_customer_answer(self.history(), msg["message_id"], s["option_receipt"]):
                if explicit_yes(msg["text"]) or normalize(msg["text"]) in {"community pass istiyorum", "i want community pass"}:
                    self.handoff("Müşterinin Community Pass tercihini ve yeni teklifini değerlendir",
                                 msg["text"], msg["message_id"])
                elif self.waits_for_decision(msg):
                    return
                self.save("stopped", terminal=s.get("terminal") or "over budget")

    def order_review(self):
        hid = self.s["hold_id"]
        record = self.record("review-order-" + hid, "follow_up_task",
                             f"Sipariş makbuzu doğrulanamadı. Rezervasyon {hid}.",
                             "Ekip sipariş makbuzunu sunucu kayıtlarıyla karşılaştırsın")
        self.save("stopped", record=record, recovery_review=True, handoff="Sipariş makbuzu doğrulanamadı",
                  terminal="unverified order receipt")

    def review_inherited(self):
        reason = "Mevcut rezervasyon ve müşteri onayı ekipçe doğrulanmalı"
        record = self.record("inherited-hold-review", "follow_up_task", reason, "Human handoff: " + reason)
        self.save("stopped", record=record, recovery_review=True, handoff=reason, terminal="inherited hold review")

    async def release_hold(self):
        if self.s.get("inherited_hold"):
            return
        hid = self.s.get("hold_id")
        if hid and not self.s.get("order_id") and self.ctx.lead.deal_stage != "booked":
            try:
                await self.write("release", {}, hid)
            except SandboxError as exc:
                if exc.code not in {"HOLD_EXPIRED", "HOLD_NOT_ACTIVE"}:
                    raise

    async def checkout(self):
        s = self.s
        qid = self.ctx.quote.quote_id
        if s["stage"] == "approval":
            await self.refresh()
            aid = None
            rejected = s.get("rejected_approval_id")
            for e in self.history():
                if e["event_type"] != "customer.approval_recorded":
                    continue
                detail = e.get("payload") or e
                if (detail.get("quote_id") == qid and detail.get("lead_id", self.lead_id) == self.lead_id
                        and e.get("quote_id", qid) == qid and detail.get("kind") not in {"eligibility", "matchmaking"}
                        and detail.get("approval_id") and detail.get("message_id", s["evidence"]) == s["evidence"]
                        and type(e.get("sequence")) is int and e["sequence"] >= s["accept_seq"]
                        and (detail["approval_id"] != rejected or detail.get("message_id") == s["evidence"])):
                    aid = detail["approval_id"]
            if not aid and not self.ctx.dev_helper:
                # Some run versions attach the purchase receipt to the inbound message.
                # Only structured metadata for the exact accepted message and quote counts.
                for row in await pages(self.api, "leads/" + path_id(self.lead_id) + "/timeline", order="desc"):
                    data = row.get("data") or {}
                    if row.get("kind") != "message" or row.get("id") != s["evidence"]:
                        continue
                    if (data.get("message_id", s["evidence"]) != s["evidence"] or
                            data.get("lead_id", self.lead_id) != self.lead_id or data.get("direction", "inbound") != "inbound"):
                        continue
                    approval = data.get("approval", data)
                    if (isinstance(approval, dict) and approval.get("quote_id") == qid
                            and approval.get("lead_id", self.lead_id) == self.lead_id
                            and approval.get("kind", "purchase") in {"purchase", "customer_approval"}
                            and approval.get("approval_id")):
                        aid = approval["approval_id"]
                        break
            if not aid and self.ctx.dev_helper:
                result = await self.write("approval", {"lead_id": self.lead_id, "quote_id": qid}, qid + "-" + s["evidence"])
                aid = result.get("approval_id") or result.get("id")
            if not aid:
                return
            self.save("hold", approval_id=path_id(aid))
        if s["stage"] == "hold":
            raw = await self.write("hold", {"quote_id": qid}, qid + "-" + str(s.get("hold_attempt", 0)))
            try:
                hold = TicketHold.model_validate(raw)
            except ValidationError:
                hold = None
            if (hold is None or hold.quote_id != qid or hold.tier_id != self.ctx.quote.tier_id
                    or hold.quantity != self.ctx.quote.quantity):
                self.handoff("Rezervasyon yanıtı teklifle eşleşmedi", s["answer"], qid)
                self.save("stopped", terminal="unverified hold receipt")
                return
            self.save("confirm", hold_id=hold.hold_id, hold_expires=hold.expires_at.isoformat())
        if s["stage"] == "confirm":
            try:
                order = await self.write("confirm", {"quote_id": qid, "hold_id": s["hold_id"],
                                         "approval_id": s["approval_id"]}, s["hold_id"])
            except (Blocked, SandboxError) as exc:
                if str(exc) == "Active run changed":
                    raise
                if isinstance(exc, SandboxError) and (not exc.uncertain or exc.status == 401 or
                        exc.status == 403 and exc.code not in {"OPTED_OUT", "CHANNEL_CONSENT_REQUIRED"}):
                    raise
                confirm_key = key(self.api.run, self.lead_id, "confirm", s["hold_id"])
                if (not self.api.store.attempted(confirm_key) and self.ctx.lead.deal_stage != "booked"
                        and not self.api.store.booking_observed(self.api.run, self.lead_id)):
                    raise
                record = self.record("pending-order-" + s["hold_id"], "touchpoint",
                                     "Sipariş onayı gönderildi, sonuç henüz doğrulanamadı.",
                                     "Sipariş sonucu araştırılıyor; sunucu kaydını yeniden kontrol et")
                self.save("reconcile_order", record=record, terminal=None)
        if s["stage"] == "reconcile_order":
            current = await self.api.read("runs/current")
            self.api.verify_run(current)
            self.ctx.now = datetime.fromisoformat(current["clock"]["now"])
            try:
                order = await self.recover_order()
            except SandboxError as exc:
                if exc.status not in {0, 429, 500, 502, 503, 504}:
                    raise
                order = None
            if not order:
                reads = s.get("receipt_reads", 0) + 1
                if reads >= 3:
                    self.order_review()
                else:
                    self.save("reconcile_order", receipt_reads=reads)
                return
        if s["stage"] in {"confirm", "reconcile_order"}:
            try:
                receipt = OrderReceipt.model_validate(order)
            except ValidationError:
                receipt = None
            expected_state = "pending_approval" if self.ctx.quote.tier_id in REVIEW_TIERS else "confirmed_mock"
            if (receipt is None or receipt.state != expected_state or receipt.lead_id != self.lead_id or receipt.quote_id not in {None, qid}
                    or receipt.hold_id not in {None, s["hold_id"]} or receipt.tier_id != self.ctx.quote.tier_id
                    or receipt.quantity != self.ctx.quote.quantity or receipt.amount_usd != self.ctx.quote.final_price_usd):
                # The server may already have committed. Leave one review task and never rebook.
                self.order_review()
                return
            self.save("crm", order_id=receipt.order_id, order_state=receipt.state)
        if s["stage"] == "crm":
            result = "Sipariş onay bekliyor" if s.get("order_state") == "pending_approval" else "Sipariş doğrulandı"
            record = self.record(s["order_id"], "touchpoint",
                f'{result}. {s["order_id"]}, {qid}, {self.ctx.quote.final_price_usd:.2f} USD. Onay mesajı {s["evidence"]}.',
                result + ", satış takibi kapalı")
            self.save("done", record=record)

    async def run(self):
        async with self.api.actor_locks[self.api.run, self.lead_id]:
            saved = self.api.store.state(self.api.run, self.lead_id)
            if saved:
                if self.open_scenario:
                    unstarted = saved["stage"] == "start" and not saved.get("open_scenario") and not saved.get("session_id")
                    require(unstarted or saved.get("open_scenario") == self.open_scenario,
                            "Existing journey belongs to another test")
                    saved["open_scenario"] = self.open_scenario
                self.s = self.ctx.state = saved
                self.ctx.quote = Quote.model_validate(saved["quote"]) if saved.get("quote") else None
                # Older revisions persisted the buyer's text and message ID but no rollback snapshot.
                if ("quantity_revision" not in saved and saved["stage"] in {"quote", "email", "wa_close"}
                        and saved.get("round", 0) > 0 and not saved.get("asked_quote") and saved.get("reply_to")
                        and saved.get("quantity_text") and any(
                            m.get("message_id") == saved["reply_to"] and m["text"] == saved["quantity_text"]
                            for e in self.history() if (m := customer_inbound(e)))):
                    saved["quantity_revision"] = {"source": saved["reply_to"]}
            self.s["dnc"] = sorted(set(self.s["dnc"]) | self.api.store.suppressed(self.api.run, self.lead_id))
            await publish(self.api, self.ctx, self.lead_id)
            try:
                try:
                    await self._advance()
                except CheckoutLocated:
                    # First contact was never dispatched. The checkpoint now holds
                    # the verified reservation or the team's review task.
                    await self._advance()
            except UnverifiedEventFact:
                fact = self.s.get("pending_fact") or self.s.get("next_turn") or {}
                source = self.s.get("reply_to") if self.s.get("pending_fact") else self.s.get("session_id")
                self.handoff("Sorulan etkinlik bilgisini güncel kaynaktan ekip doğrulasın", fact.get("text", ""), source)
            except SupersededQuantity:
                revision = self.s["quantity_revision"]
                if previous := revision.get("previous"):
                    self.ctx.quote = Quote.model_validate(previous["quote"])
                    # Keep the allocated round: an interrupted quote write may already own its key.
                    for field in OFFER_STATE_FIELDS:
                        if field not in previous:
                            self.s.pop(field, None)
                    self.save(**previous, quantity_revision=None, quote_translation=None)
                else:
                    self.handoff("Önceki teklifte müşterinin gördüğü adedi ekip doğrulasın", "", revision["source"])
            except OverBudget:
                self.s.pop("quantity_revision", None)
                await self.budget_alternative()
            except TicketPreferenceChanged:
                self.handoff("CRM bilet tercihi değişti", self.ctx.lead.interested_tier,
                             self.s.get("session_id", "intake"))
                self.save(self.s["stage"], terminal="ticket preference changed")
            except SupersededAnswer:
                self.save(self.s["stage"], accepted_label=False, terminal="approval superseded")
            except EligibilityChanged:
                rid = self.s.get("eligibility_id", self.lead_id)
                decision = "reddedildi" if eligibility_state(self.ctx) == "rejected" else "doğrulanamadı"
                reason = f'{TICKET_NAMES[self.s["tier"]]} uygunluğu {decision}'
                self.handoff(reason, "", rid)
            except Blocked:
                if not self.s.get("terminal"):
                    raise
            if self.s.get("terminal") and self.s["stage"] not in {"done", "stopped"}:
                if self.s["stage"] in {"voice", "end_voice"}:
                    disposition = "follow_up_requested" if self.s.get("handoff") else "not_interested"
                    self.save("end_voice", after_voice="stopped", disposition=disposition)
                    await self.voice()
                await self.release_hold()
                self.save("stopped", terminal=self.s["terminal"])
            await publish(self.api, self.ctx, self.lead_id)
            return self.s

    async def resume_buyer_confirmation(self):
        """A stopped follow-up can still receive a new, explicit reply to its valid priced offer."""
        s, quote = self.s, self.ctx.quote
        if (s.get("terminal") != "no unconditional approval" or not quote or s.get("handoff")
                or s.get("hold_id") or s.get("order_id") or s.get("facts_only")
                or s.get("asked_quote") != quote.quote_id):
            return
        await self.refresh()
        prompt = closing_prompt(s)
        if (s.get("terminal") != "no unconditional approval" or self.ctx.lead.deal_stage in {"booked", "not_interested"}
                or self.api.store.booking_observed(self.api.run, self.lead_id)
                or not channel_allowed(self.ctx, prompt.get("channel", "email"))
                or prompt.get("quote_id") != quote.quote_id or not quote.valid(self.ctx.now, self.ctx.version)):
            return
        history = self.history()
        for event in reversed(history):
            if event.get("event_type") != "message.received":
                continue
            msg = customer_inbound(event)
            source, text = msg.get("message_id"), msg.get("text", "")
            if (not explicit_yes(text, quantity=quote.quantity) or normalize(text) in SHORT_YES
                    or not current_customer_answer(history, source, prompt)
                    or not recent_customer_reply(history, source, self.ctx.now)):
                return
            obs = await self.perception.observe(text, event["channel"], s["language"], "confirm_order")
            if obs.intent == "accept" and obs.suppression == "none":
                self.save("approval", terminal=None, accept_quote=quote.quote_id, answer=text, accepted_label=True,
                          accept_seq=event.get("sequence", 0), evidence=source)
            return

    async def _advance(self):
        s = self.s
        if s["stage"] == "stopped" and s.get("terminal") == "email follow-up not requested":
            await self.refresh()
            msg = next((m for e in reversed(self.history()) if (m := customer_inbound(e))), {})
            self.answer_wa_price(msg)
        if s["stage"] == "stopped" and s.get("terminal") == "no unconditional approval":
            await self.resume_buyer_confirmation()
        if s["stage"] in {"done", "stopped"}:
            return s
        if s["stage"] == "start" and (self.api.store.booking_observed(self.api.run, self.lead_id)
                                      or self.ctx.lead.deal_stage in {"booked", "not_interested"}
                                      or not can_start_journey(self.ctx.lead, s["dnc"])):
            self.save("stopped", terminal="ineligible for this journey")
            return s
        if s["stage"] == "start" and not self.ctx.lead.permissions.voice:
            channel = "whatsapp" if channel_allowed(self.ctx, "whatsapp") else "email"
            self.save("written_intro", intro_channel=channel)
        if s["stage"] in {"start", "voice", "end_voice"}:
            try:
                await self.voice()
            except SandboxError as err:
                if err.code != "SIMULATION_NOT_ACTIVE":
                    raise
                self.save("stopped", terminal="voice session expired; inspect transcript")
                return s
        try:
            if s["stage"] in {"written_intro", "intro_wait"}:
                await self.written_intro()
            if s["stage"] == "invite_after_answer":
                invitation = await self.send(s["intro_channel"], "quote_invite")
                self.save("intro_wait", quote_invitation=invitation, intro_message=invitation)
            if s["stage"] in {"quote", "eligibility_wait"}:
                await self.quote()
            if s["stage"] in {"budget_option", "budget_choice"}:
                await self.discuss_alternative()
            if s["stage"] == "reconfirm":
                await self.ask_order("clarify")
            if s["stage"] == "answer_fact":
                await self.answer_quote_question()
            if s["stage"] in {"whatsapp", "wa_reply", "wa_close", "email", "accept"}:
                await self.messaging()
                if s["stage"] == "accept" and s.get("reconfirmed"):
                    await self.messaging()
            if s["stage"] == "program":
                await self.share_program()
            if s["stage"] == "program_delivery":
                await self.program_delivery()
            if s["stage"] in {"approval", "hold", "confirm", "reconcile_order", "crm"}:
                await self.checkout()
        except (Blocked, SandboxError) as exc:
            code = getattr(exc, "code", "")
            if s.get("inherited_hold") and (isinstance(exc, Blocked) and str(exc) != "Active run changed"
                    or code in {"OPTED_OUT", "CHANNEL_CONSENT_REQUIRED", "HOLD_EXPIRED", "HOLD_NOT_ACTIVE",
                                "QUOTE_STALE", "ELIGIBILITY_NOT_MET", "GUEST_CONFIRMATION_MISSING", "TIER_SOLD_OUT"}):
                self.review_inherited()
                return s
            if code == "MESSAGE_RECEIPT_UNKNOWN":
                self.handoff("Yanıtın gönderim kaydını ekip doğrulasın", "", s["reply_to"], s.get("reply_channel"))
            elif (s["stage"] in {"approval", "hold", "confirm"}
                    and (code in {"OPTED_OUT", "CHANNEL_CONSENT_REQUIRED"} or isinstance(exc, Blocked)
                         and str(exc) in {"Consent withdrawn during checkout", "All contact suppressed", "Channel suppressed"})):
                self.save(s["stage"], terminal="consent withdrawn")
            elif code == "TIER_SOLD_OUT":
                self.save(s["stage"], terminal="sold out")
            elif code == "ELIGIBILITY_NOT_MET":
                self.handoff("Sunucu bu bilet için uygunluğu doğrulamadı", s.get("answer", ""),
                             s.get("eligibility_id") or s.get("session_id", self.lead_id))
                self.save(s["stage"], terminal="ticket eligibility not met")
            elif code == "QUOTE_STALE" or (isinstance(exc, Blocked) and str(exc) in {
                    "Stale price", "Missing current unconditional customer approval"}
                    and self.ctx.quote and not self.ctx.quote.valid(self.ctx.now, self.ctx.version)
                    and not s.get("terminal")):
                if s["round"] >= 1 or s["touches"] >= 3:
                    self.save(s["stage"], terminal="expired quote; follow-up limit")
                else:
                    await self.release_hold()
                    self.save("quote", round=s["round"] + 1, evidence="", accepted_label=False,
                              hold_id=None, approval_id=None, accept_quote=None, asked_quote=None)
                    return await self._advance()
            elif code == "HOLD_EXPIRED" or str(exc) == "Invalid hold":
                if s.get("hold_attempt", 0) < 1:
                    self.save("hold", hold_attempt=1, hold_id=None)
                    return await self._advance()
                self.save("stopped", terminal="hold expired twice")
            elif code == "GUEST_CONFIRMATION_MISSING":
                await self.write("release", {}, s["hold_id"])
                if not s.get("reconfirmed") and s["touches"] < 3:
                    self.save("reconfirm", accepted_label=False, accept_quote=None, approval_id=None,
                              rejected_approval_id=s["approval_id"], hold_id=None, hold_expires=None,
                              reply_to=s["evidence"], reply_channel=s.get("closing_channel", "email"),
                              evidence="", hold_attempt=s.get("hold_attempt", 0) + 1)
                    return await self._advance()
                self.handoff("Onay kaydı doğrulanamadı", s["answer"], s["evidence"])
                self.save("stopped", terminal="approval not recognized; human review", accepted_label=False)
            else:
                raise
        return s


STOP_REASONS = {
    "hold expired twice": "İki rezervasyonun süresi doldu. Sipariş tamamlanmadı.",
    "over budget": "Güncel teklif müşterinin kayıtlı bütçesini aşıyor.",
    "approval superseded": "Son müşteri mesajı değişti. Güncel sipariş onayı doğrulanamadı.",
    "sold out": "Teklif edilen bilet tükendi.",
    "expired quote; follow-up limit": "Teklifin süresi doldu ve takip sınırına ulaşıldı.",
    "no unconditional approval": "Sipariş için açık ve koşulsuz onay alınamadı.",
    "requested M1 channels unavailable": "Takip için gereken kanal izni bulunmuyor.",
    "email follow-up not requested": "Müşteri e-posta ile teklif istemedi.",
}
