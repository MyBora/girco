"""Publish checkpointed CRM observations without replaying customer contact."""
from agent.adapters.sandbox import SandboxError
from agent.core.compliance import path_id, require
from agent.core.crm import card_patch
from agent.core.models import Lead
from agent.runtime.event_loop import customer_inbound


async def publish(api, ctx, lead_id):
    route = "leads/" + path_id(lead_id)

    async def current_run():
        run = await api.read("runs/current")
        api.verify_run(run)

    for record in api.store.pending_crm(api.run, lead_id):
        source = record["source"]
        activity = {"lead_id": lead_id, "type": record["type"], "summary": record["summary"]}
        if "due_at" in record:
            activity["due_at"] = record["due_at"]
        await api.write("activity", activity, ctx, source, refresh=current_run)
        question = None
        if record.get("objection_message_id"):
            for event in api.store.history(api.run, lead_id):
                msg = customer_inbound(event)
                if msg.get("message_id") == record["objection_message_id"] and msg.get("sender") == "synthetic_customer_ai":
                    question = msg.get("text")
                    break
        for attempt in range(3):
            ctx.lead = Lead.model_validate(await api.read(route))
            patch = card_patch(ctx.lead, record, question)
            if "budget_usd" in patch and str(patch["budget_usd"]) != (ctx.state.get("budget_evidence") or {}).get("crm_value"):
                del patch["budget_usd"]
            if "preferred_language" in patch and patch["preferred_language"] != ctx.state.get("requested_language"):
                del patch["preferred_language"]
            if not patch:
                break
            etag = api.etags.get(route)
            require(etag, "CRM patch requires its source ETag")
            try:
                updated = await api.write("patch", patch, ctx, f"{source}/{etag}", refresh=current_run, if_match=etag)
            except SandboxError as exc:
                if exc.status != 412 or attempt == 2:
                    raise
            else:
                if "permissions" not in updated or "deal_stage" not in updated:
                    updated = await api.read(route)
                ctx.lead = Lead.model_validate(updated)
                break
        api.store.profiles(api.run, [ctx.lead])
        api.store.synced(api.run, lead_id, source)
