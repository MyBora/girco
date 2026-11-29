# Atlas in five minutes

Four slides, including the demo. Rehearse to 4:45 and leave 15 seconds for switching screens.

| Clock | Slide | On screen | What to say |
| --- | --- | --- | --- |
| 0:00–0:20 | 1 · A sale can break when the channel changes | **Atlas** · Sales agent for Global Connect | “The customer moves from a call to WhatsApp. Atlas carries the context into the next conversation and closes only when the customer and the sandbox agree.” |
| 0:20–0:45 | 2 · From conversation to order | **Permission → Server quote → Customer approval → One order** | “Atlas checks permission before sending. It uses the sandbox price, waits for an explicit yes, and ties checkout to that quote and approval.” |
| 0:45–4:00 | 3 · Show the sale | **Live official sandbox**, switching directly to Presentation | “Watch how the customer moves from voice to WhatsApp. Here’s their approval, the official quote and the confirmation. This order ID is the one Atlas recorded.” |
| 4:00–4:45 | 4 · Show the evidence | **One order · $231.20 · Matching order ID** | “In this recorded official dev run, Atlas started with zero orders and finished with one confirmed mock Founder Pass. The organizer recorded approval from the customer’s message. The audit returned zero entries.” |

## Demo sequence

1. Start the official sandbox run at 0:45 if the team has rehearsed the live path on an authorized dev run. Keep the presentation view open. Point to one exchange from the call and one from WhatsApp. Skip greetings and read only the approval line.
2. Once the sale completes, walk the receipt on the right of the presentation: price, the customer’s answer, the order. Then open **Order evidence**. Point at the amount and the journal match. Expand **Inspect order references** only to show the matched quote, approval, and hold. Use the returned order ID for the live run. Slide 4’s figures refer to the previously recorded run.
3. If the run stalls or the session fails, switch to the saved fallback by 2:00. Say “This is a recording of an official dev run.” The organizer’s presentation criterion calls for a live API demo. [Scoring notes](../06-sandbox-bulgulari.md)
4. Keep CRM, Fault Lab, Scoreboard, and the email path ready for questions. This recorded sale demonstrates voice and WhatsApp. Use the saved evidence for the exact price and order ID. [Verification record](../../eval/rounds/attribution-fc3f135c-ffb5-4dbd-8f53-316ba0da26c9/proof.json)

## Four beats for the recorded replay

| Moment | What the jury can inspect | Presenter cue |
| --- | --- | --- |
| The conversation | Eylül raises a price concern in English and later asks in Turkish for details on WhatsApp. | Read the concern aloud, then point to the channel she chose. |
| The offer | The server quote identifies the Founder Pass, EARLY20 and the final price. | Show how the base price and discount produce the offer. |
| The customer’s answer | The outgoing message asks for confirmation against a specific quote. The linked reply explicitly accepts. | Read the question and answer together. |
| The checkout | The sandbox order links to the quote, approval and seat hold. The agent journal carries the same order ID. | Open one reference, then end on the receipt. Explain that the sandbox collected no payment. |

## Stage tabs

- [Official dev presentation](http://127.0.0.1:8128/?lead=lead_014#/present)
- [Saved official order at event 20](http://127.0.0.1:8129/?lead=lead_014#/replay?seq=20)

Start the read-only official dashboard with `uv run --frozen python -m dashboard.launch --official`. Start the saved replay with `uv run --frozen python -m dashboard.server --replay dashboard/replays/founder-sale.json --port 8129`. Rehearse with the same two tabs and operator before going on stage.

For the live segment, set `DEV_RUN_ID` in the operator’s terminal to the active, team-approved dev run ID. Rehearse on a separate dev run, then use a fresh authorized run for the stage. This command writes to the official sandbox and uses the same journal as the dashboard:

```sh
uv run --frozen python -m agent.runtime.main --m1 --live-dev --expect-run "$DEV_RUN_ID" --open-scenario sc_08 --lead lead_014 --db .runtime/dev.sqlite
```
