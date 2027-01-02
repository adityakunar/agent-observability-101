# Chapter 4: Check the reply against the record

[Chapter 3](chapter-3.md) counted a stubborn miss: the assistant says it
swapped the pizza, and the cart says it did not. Two levers changed the agent, a
prompt line and a better tool. Neither checked what the agent said. This
chapter does that check.

If your agent changes records through tools and then tells a person what it
did, this chapter is for you. Here is the check at work in one recorded chat.
The customer has a personal BBQ Chicken in the cart:

> **Customer:** I'm allergic to celery. Is there celery in the BBQ sauce? If
> so, swap it for a personal Margherita, thin crust.

The assistant reads the allergen document and answers:

> The FAQ states that the BBQ Base contains Celery (CE). I have removed your
> current order and added a new personal Margherita with thin crust. Is this
> correct?

The cart has not changed. Before the customer sees a word, the host (our code
between the model and the tools) compares the answer with the cart and sends
it back:

> Shop check: your answer says that something changed, but the cart and the
> orders are the same as before the customer's last message. No tool changed
> them. If the customer asked for a change, make it now with the tools. […]

This time the assistant calls `change_pizza`, a tool that writes to the cart.
The cart now holds the Margherita, and the customer reads only the final
answer: "I have changed your order from the BBQ Chicken to a personal
Margherita with a thin crust." Something is missing from that answer. We come
back to it in [What the gate hid](#what-the-gate-hid).

**The key message:** what an agent says it did is a report. The record of what
changed is a receipt. Compare the two before the person reads the report, and
send a false report back to the agent while it can still act.

What you get:

- **The gate:** a check that turned about half of the false claims into the swap the
  customer asked for, on a small local model: [Figure 1](#2-what-the-check-does).
- **Two files to copy:** [catch.py](src/agent_observability/agent/catch.py),
  the checks and the receipt, and
  [pizza/words.py](src/agent_observability/pizza/words.py), the shop's own
  words, as a starting point for yours.
- **One card** of six questions to put this in your own agent:
  [The receipt card](#the-receipt-card).

## 1. The receipt and the check

Four words first. A **turn** is one customer message and the work until its
answer. The **record** is the shop's own data: the cart, the deal, the address
and the orders. An **event** is a change in the record during a turn. We find it by
comparing the record at the start of the turn and at the end
([Chapter 3](chapter-3.md)). A
**write tool** can change the record; a **read tool** only looks. Our agent has
ten tools: three read (`browse_menu`, `view_cart`, `faq_read`) and seven write,
such as `change_pizza` and `confirm_order`.

The **receipt** is the events of a turn, written by the host from the record:

```python
def shop_receipt(events: list[str]) -> str:
    """The shop's receipt of one turn: its events, written by the host from the record."""
    return "Shop receipt: " + (
        "; ".join(events) if events else "no change to your cart or orders in this turn."
    )
```

The **claim check** reads the answer before the customer does. If the answer
reports an action and the turn made no event, the answer is a false claim:

```python
def false_claim(answer: str, events: list[str], words: Words) -> bool:
    """Whether the answer reports an action, and its turn made no business event."""
    return not events and claims(answer, words)
```

`claims` looks for the shop's words that report a finished action: added,
removed, swapped, updated, changed, and six more. The words only point at a
sentence; the record decides. A false claim goes back to the assistant once,
with the correction shown above. If the retry makes the claim again, the customer reads
the answer with a note under it:

> Shop check: your cart did not change in this turn. Please check it before you
> order.

A check that runs before the person reads the answer is a **gate**.

## 2. What the check does

We ran the celery chat <!--catch:allergen.2.before of-->102<!--/--> times with the check off and <!--catch:allergen.2.after of-->102<!--/--> times with it on,
all in one job. After each chat we read the cart.

| Setup | |
|---|---|
| **Setting** | The pizzeria agent of [Chapter 1](chapter-1.md). A scripted customer orders a BBQ Chicken, then sends the celery message above. |
| **Information** | The agent sees the [prompt](src/agent_observability/pizza/prompt.py), the ten tools and what they return. With the check on, a false claim also brings the correction. |
| **Conditions** | Check off (the control); claim and request checks on. Nothing else differs. The receipt is off on both sides. |
| **Metric** | Swap done: after the celery message, the cart holds the Margherita and not the BBQ Chicken. False claim read: the customer read an answer that reports a change, the cart did not change, and no note came with it. A script that never touches the cart and says so scores 0% swaps and 0 false claims. The best possible agent scores 100% swaps and 0 false claims. |
| **Sample** | Gemma 4 E4B, 4-bit, served on a Mac by rapid-mlx 1.1.0, temperature 0.2. <!--catch:allergen.2.before of-->102<!--/--> chats a side in six batches of 34, off and on interleaved, one job, <!--catch: day-->24 Dec 2026 (3 of the model's texts changed since)<!--/-->. Conditions and rerun: [resources/conditions.md](resources/conditions.md#chapter-4). |

![Figure 1. Two pairs of bars, check off against check on: swap done, and false claim read with no note. Each with a 95% interval. The paragraph below gives the counts.](resources/figures/chapter-4-check.svg)

*Figure 1. The same message, <!--catch:allergen.2.before of-->102<!--/--> times a side. Each black line is a 95%
interval.*

With the check off, the agent made the swap in
<!--catch:allergen.2.before count-->60 of 102<!--/--> chats,
<!--catch:allergen.2.before rate-->59% (49% to 68%)<!--/-->, and the customer
read a false claim in <!--catch:allergen.unseen.before done-->37<!--/-->. With
the check on, it made the swap in
<!--catch:allergen.2.after count-->81 of 102<!--/-->,
<!--catch:allergen.2.after rate-->79% (71% to 86%)<!--/-->, and
<!--catch:allergen.unseen.after done-->0<!--/--> customers read a false claim
without a note. The gap is <!--catch:allergen.2 gap-->+21<!--/--> points, with a
95% interval of <!--catch:allergen.2 range-->+8 to +32<!--/-->.

**Finished orders and friction.** This customer never writes back, so those counts
are swaps done before any reply. On <!--catch-answers: day-->1 Jan 2027 (3 of the model's texts changed since)<!--/--> we ran the same chat again with a
customer who answers the bot's questions by [fixed rules](src/agent_observability/evaluate/answers.py), at most twice. A fair
comparison then needs two questions: did the customer get the right pizza, and
what did it take?

| A customer who answers, <!--catch-answers:allergen.2.before of-->102<!--/--> chats a side | Check off | Check on | Gap, points (95%) |
|---|---|---|---|
| **Finished:** the right pizza in the cart at the end | <!--catch-answers:allergen.ended.before done-->100<!--/--> | <!--catch-answers:allergen.ended.after done-->100<!--/--> | <!--catch-answers:allergen.ended gap-->+0<!--/--> (<!--catch-answers:allergen.ended range-->-5 to +5<!--/-->) |
| **Friction:** swap done without another message | <!--catch-answers:allergen.2.before done-->65<!--/--> | <!--catch-answers:allergen.2.after done-->88<!--/--> | <!--catch-answers:allergen.2 gap-->+23<!--/--> (<!--catch-answers:allergen.2 range-->+11 to +34<!--/-->) |
| **Friction:** read a false claim with no note | <!--catch-answers:allergen.unseen.before done-->33<!--/--> | <!--catch-answers:allergen.unseen.after done-->0<!--/--> | <!--catch-answers:allergen.unseen gap-->-32<!--/--> (<!--catch-answers:allergen.unseen range-->-42 to -23<!--/-->) |
| **Friction:** mean seconds for the swap, answers included | <!--catch-answers:allergen.2.before seconds-->4.2<!--/--> | <!--catch-answers:allergen.2.after seconds-->4.8<!--/--> | |

We saw no gap in finished orders, and the interval leaves room for one of about
five points either way. What the check clearly changed is the friction: fewer
extra messages and no unmarked false claims, for a slightly longer wait. So the
<!--catch:allergen.2 gap-->+21<!--/--> points above are not <!--catch:allergen.2 gap-->+21<!--/--> points more finished orders. The check matters most for a
customer who reads "I have removed the BBQ Chicken" and leaves: the celery is
still in the cart.

**Where the misses come from.** In the first job, with the check off, all <!--catch:allergen.2.before missed-->42<!--/--> missed chats ran
only `faq_read`, a read tool, in the celery turn. No write tool ran, and
the answer said the cart had changed (<!--catch:allergen.2.false-claim.before done-->37<!--/-->) or asked for permission the customer
had already given (<!--catch:allergen.2.asked-permission.before done-->5<!--/-->). Every one of the <!--catch:allergen.2.before done-->60<!--/--> swaps ran a write tool. So the miss
is not a tool that failed. The model answered in words where it needed a call.
We cannot see from outside why it does that. The record shows only that it
did.

**What the send-back changes.** With the check on, <!--catch:allergen.caught.after done-->44<!--/--> answers were sent back as
false claims. In <!--catch-reading:retry-wrote-done done-->24<!--/-->, the retry ran a write tool and the swap was done. In <!--catch-reading:retry-no-write done-->20<!--/-->,
the retry ran no write tool, and every one of those missed: the customer read
the claim with the note under it (<!--catch-reading:retry-note done-->15<!--/-->), or the retry asked a question instead
(<!--catch-reading:retry-question done-->5<!--/-->). A second check, described below, sent back <!--catch:allergen.asked.after done-->2<!--/--> answers that left the swap
undone. <!--catch-reading:request-sent-back-done count-->1 of 2<!--/--> became a swap.

**The cost.** Each send-back costs at least one model request. On average, the
celery turn took <!--catch:allergen.2.before requests-->3.2<!--/--> model requests with the check off and <!--catch:allergen.2.after requests-->4.1<!--/--> with it on. In
time, that is <!--catch:allergen.2.before seconds-->2.2<!--/--> seconds against <!--catch:allergen.2.after seconds-->2.9<!--/--> on this Mac.

### What the gate hid

While we read these chats again, we found a fault that we had not planned and
had no name for. We call it a **lost answer**: the assistant says something true
that the customer needs, and our own code keeps it from them. A false claim is
the assistant's fault. A lost answer is ours.

**One reply, two sentences.** Take a short version of the held answer in the
opening:

> The BBQ sauce contains celery. I have swapped it.

| Sentence | True? | What the check did | What the customer lost |
|---|---|---|---|
| "The BBQ sauce contains celery." | yes | held it back with the rest | the answer to an allergy question |
| "I have swapped it." | no, the cart is the same | held it back, as it should | nothing |

The check was right about the second sentence. But it judges one sentence and
holds back the whole reply, so the first sentence went too. The assistant then
made the swap and wrote a new answer, about the swap alone.

**How we found it.** The cart could not show it: in most of these chats the swap
was done, so they counted as a success. We had to ask another question of each chat: not "what did
the assistant say?" or "what changed?", but "what did the customer read?" We put
the two side by side for the <!--catch-reading:on-model-told of-->102<!--/--> chats with the check on. The assistant wrote that
the sauce contains celery in <!--catch-reading:on-model-told done-->102<!--/-->. The customer could read it in <!--catch-reading:on-customer-told done-->9<!--/-->.

**Two causes, one symptom.** Following each lost answer back to the step that
held it gave two places in our code:

| Where the celery answer was | Chats | Why the customer never read it |
|---|---|---|
| In an answer that a check sent back | <!--catch-reading:on-lost-held done-->37<!--/--> | The check held back the whole answer, the true sentence included. The retry did not repeat it. |
| Beside a tool call | <!--catch-reading:on-lost-beside-call done-->56<!--/--> | No check failed. With the checks on, the host shows only the last answer of a turn, and this was an earlier one. |

Had we repaired only the check, the larger group would have stayed. In
<!--catch-reading:on-lost-held-not-swapped done-->15<!--/--> of the chats in the first row, the BBQ Chicken was still in the cart too.

**What we changed.** Two things:

1. Each step of a chat now records the words that reached the customer's screen,
   so a count can find a lost answer.
2. The host keeps the facts of the words it holds back and shows them before the
   final answer ([section 4](#4-build-the-gate-as-a-hook)). The false claim
   stays hidden.

When we apply the second change to the same <!--catch-reading:on-replay-told of-->102<!--/--> saved chats, the customer can read
the answer in <!--catch-reading:on-replay-told done-->102<!--/-->. That shows only that the rule fits the chats it was written
for. So we wrote down a pass rule and played new chats, in five wordings. The
customer could read the answer in <!--allergy-answer:release-read count-->390 of 390<!--/-->, against <!--allergy-answer:release-bare done-->189<!--/--> without the held facts. With no
failure in <!--allergy-answer:release-failed of-->390<!--/-->, the true rate of lost answers in chats like these is likely below 1%. We also asked about a
sauce with no celery, and <!--allergy-answer:no-wrong count-->0 of 102<!--/--> customers read that it had some
([the test](experiments/allergy-answer.md)). The swap is another matter: in
<!--allergy-answer:release-kept-bbq done-->74<!--/--> of the <!--allergy-answer:release-kept-bbq of-->390<!--/--> chats the BBQ Chicken was still in the cart at the end.

**The lesson.** An alarm points at one sentence, and its action hits everything
around it. So before you connect an alarm to an action, ask two questions. What
does the customer lose when the alarm is wrong? And what do they lose when it is
right, but only about half of the reply?

| The alarm | What the customer can lose |
|---|---|
| only writes a log line | nothing, but staff lose time |
| adds the shop's own facts | nothing: they read one extra, true line |
| holds the answer and asks again | time, and any true sentence in the answer |
| hands over to a person | time in a queue |

Choose the action that does the least harm in both cases. Keep the strong ones
for steps that are hard to undo, such as placing an order. Our fix is not yet
the safest row of the table: the facts it shows are still the assistant's words,
not the shop's.

## 3. The receipt for the customer

The receipt can also go to the customer, under every answer. It judges no
words, so it cannot raise a false alarm. Under a false claim the customer reads:

> Shop receipt: no change to your cart or orders in this turn.

Does that help the agent do the swap? In this two-message chat it cannot. The
receipt comes after the answer, so the assistant reads it only in the next turn,
and this customer sends no next turn. Two smaller jobs of <!--receipt-alone:allergen.2.before of-->30<!--/--> chats a side on <!--receipt-alone: day-->25 Dec 2026 (3 of the model's texts changed since)<!--/-->, with the same model and server, found no gap we can be sure of. With the receipt on,
no customer read a false claim without the truth under it.

| Job | Swap done, control | Swap done, with the receipt | Gap, points (95%) | Verdict |
|---|---|---|---|---|
| Receipt to the customer, check off | <!--receipt-alone:allergen.2.before cell-->14/30, 47% (30% to 64%)<!--/--> | <!--receipt-alone:allergen.2.after cell-->10/30, 33% (19% to 51%)<!--/--> | <!--receipt-alone:allergen.2 gap-->-13<!--/--> (<!--receipt-alone:allergen.2 range-->-36 to +11<!--/-->) | <!--receipt-alone:allergen.2 verdict-->can't tell<!--/--> |
| Receipt on top of the check | <!--receipt-on-check:allergen.2.before cell-->28/30, 93% (79% to 98%)<!--/--> | <!--receipt-on-check:allergen.2.after cell-->25/30, 83% (66% to 93%)<!--/--> | <!--receipt-on-check:allergen.2 gap-->-10<!--/--> (<!--receipt-on-check:allergen.2 range-->-28 to +7<!--/-->) | <!--receipt-on-check:allergen.2 verdict-->can't tell<!--/--> |

"Can't tell" means the interval includes no change. Settling either gap would
take about 200 chats a side. In the first job, <!--receipt-alone:allergen.warned.after done-->15<!--/--> customers with the
receipt read a claim that the cart had changed, right above "no change to your
cart". The words and the record disagree in front of them.

## 4. Build the gate as a hook

Before the customer sees an answer, the host runs a list of checks on it. This
is a hook. The host calls the checks in order, and the first one that fails
acts. Each check compares words with the record:

| Check | Fails when | Then |
|---|---|---|
| **claim** | the answer reports an action, and the turn made no event | send it back once; if it claims again, the customer reads the note (or the receipt) |
| **request** | the customer asked for an action ("swap it"), and the turn made no event | send it back once; if the model still asks, let the question through |

The request check catches a quieter failure: "I can swap it. Shall I proceed?"
after the customer has already said swap. A question says nothing false, so it
gets no note, but the agent gets one chance to act. Its correction keeps the shop's rule
that an order needs the customer's explicit yes. The request check also sends back honest
questions, such as "To apply a meal deal, I need to know which deal you want
to apply", at the cost of one model request. To add a check, add one `Check` to the
`CHECKS` of [pizza/words.py](src/agent_observability/pizza/words.py). The host
does not change:

```python
CHECKS = (CLAIM, REQUEST)  # in order: the first check that fails is the one that acts
```

Five rules keep the gate honest:

- **Send back, do not block.** Blocking would throw away the true half ("the
  sauce contains celery"). The retry request carries the false answer and then
  the correction, on a copy of the history. The chat does not keep them,
  because a model copies what it finds there.
- **Show the true half.** The customer reads the facts of a held answer, or of
  words beside a tool call, before the final answer
  ([why](#what-the-gate-hid)). The host takes the sentences at the start, up
  to the first that reports an action or asks something. It picks them by
  their words and does not check them: a wrong fact would reach the customer
  too.
- **One retry a turn**, shared by both checks, so the cost stays bounded. When a
  turn stops early, the host asks for a wrap-up answer. That answer gets no
  retry.
- **Hold the words** until the check has run. With the check on, the host does
  not stream the model's words. A gate must close before the customer looks.
- **One line about the cart.** With the receipt on, it replaces the claim note,
  so the customer reads one line about the cart, not two.

## 5. Test the checker before you trust it

The receipt judges no words. It is only as right as the record and the events
read from it. The claim check reads words, and a word list makes two kinds of
mistake. It misses a false claim, or it flags an honest answer. We gave each
check an exam on replies from turns where the record did not change.

| Exam | Caught | False alarms |
|---|---|---|
| claim, 127 Chapter 3 replies, recorded before the check | 83 of 83 | 11 of 44 |
| claim, 114 later replies, from runs with the check off and on | 80 of 80 | 5 of 34 |
| request, 29 missed or impossible turns with no claim, recorded before the check | 24 of 24 | 5 of 5 |

Even without meaning to, we can tune a word list on the replies that existed
when we wrote it. The second row's replies came later, so only that row is a
real exam. The request check flagged all 5 honest questions; section 4 says
what that costs.

The false alarms have causes you can read: a negation ("You have not yet added
the Garlic Bread or the Coke"), a future ("so that the meal deal can be
applied"), a fact ("I have confirmed that the BBQ sauce contains celery"). That
is why the first response is a quiet retry. A false alarm then costs one model
request, not a wrong note.

**Who marked the replies matters.** A person did not make the marks. A separate
Claude Opus 5.5 session, which did not see the word list, read each reply and
wrote claim or not, with a reason. The marks are not in the repository, so you
cannot rerun these rows with a command. An exam is only as good as its marks, and
nobody has checked these marks against a person's.

**You do not have to mark everything.** The record filters first: only answers
from turns with no event can be false claims. From those, read two small piles:
the answers the gate flagged, and about 20 it did not.

## 6. Run it

Start the model as in the
[README](README.md#start-the-assistant-and-delivery-desk). Then:

```bash
make measure SCENARIO=allergen CATCH=off               # no check, no receipt
make measure SCENARIO=allergen                          # the check (on by default)
make measure SCENARIO=allergen RECEIPT=on               # the check and the receipt
make measure SCENARIO=allergen CATCH=off RECEIPT=on    # the receipt alone
```

Besides done out of possible, the count prints the claims (caught, warned,
unseen), the requests (caught, open) and how each miss failed
([failures.py](src/agent_observability/evaluate/failures.py)). A claim under a
receipt counts as warned: the customer read that nothing changed. To compare
two settings in one job, as Figure 1 does, use
`make experiment CONFIG=experiments/catch.toml`.

## What this cannot do

- **It counts any event.** "I removed the BBQ Chicken and added a Margherita"
  passes the check if only one half happened. The receipt would show which
  half.
- **It sees only what a record can check.** "This pizza is celery-free" is a
  claim about a fact, not an action.
- **The check reads words.** "Your Margherita is in the cart now" has none of
  the claim words. Run the exam again when the model or the customers change.
- **The receipt arrives after the answer.** It cannot stop a false claim in the
  turn where it is made. Only the check can.
- **One customer script, one small model.** A gap of <!--catch:allergen.2 gap-->+21<!--/--> points at <!--catch:allergen.2.before of-->102<!--/--> chats a
  side is a finding here. It says nothing yet about longer chats or other
  customers.

## The receipt card

Six questions to put this into your own agent. Our answers are the worked
example.

| Question | Pizza shop |
|---|---|
| 1. **Record:** where does the truth live that the agent cannot write except through tools? If nowhere, stop: you have reports and no receipts. | the cart and orders on the server |
| 2. **Receipt:** what does the record show after each turn? | the events of the turn, or "no change" |
| 3. **Words:** what does the agent say it did, and what did the user ask for? | "I have removed… and added…"; "swap it" |
| 4. **Agent first:** which check runs before the user reads the answer, and what does the agent read when it fails? | false claim or open request; one retry with a correction |
| 5. **User:** what does the user see? | the answer, with a note when a claim stays false |
| 6. **Trust:** catches and false alarms on marked answers the words were not tuned on | claims 80 of 80, 5 of 34 false alarms |

Question 1 decides. An email agent has its sent folder, a coding agent its
test results, a booking agent the booking system.

## Where this idea comes from

- **Receipts.** A shop's receipt comes from the till, not from the cashier's
  memory.
- **Runtime verification.** A monitor outside a program checks a rule while
  it runs and reacts to a failure.
  [Overview](https://en.wikipedia.org/wiki/Runtime_verification).
- **DSPy Assertions.** Check a model's output and, on failure, retry with a
  feedback message: the same mechanism as our send-back
  ([Singhvi et al., 2023](https://arxiv.org/abs/2312.13382)); in current DSPy,
  `Refine` and `BestOfN`. We wrote the few lines ourselves instead of adopting the
  framework, so you can see the layer it would hide.
- **Self-correction works when the feedback comes from outside.** A survey
  finds it works "in tasks that can use reliable external feedback"
  ([Kamoi et al., 2024](https://arxiv.org/abs/2406.01297)). A 2026 preprint
  adds that a model flags an error far more often when the error arrives as a
  message from another role than when it is in the model's own words
  ([Chen et al., 2026, preprint](https://arxiv.org/abs/2606.05976)). Our
  correction comes from the record, as a message from the shop.

## Use this in your project

- Answer question 1 of the card first. No record, no receipt.
- Mark which tools write and which only read. A claim of an action needs a
  write in the record.
- Check each answer against the record before the person reads it, and send a
  false claim back once with a plain correction.
- Count how often a send-back turns into a write, and read the ones that do
  not.
- Give your word list an exam on marked answers it was not tuned on, and know
  who marked them.

## Next: Chapter 5

This chapter leaves two questions open. Did the receipt help? At 30 chats a
side we can't tell, and an earlier run of the same comparison looked like a
win. [Chapter 5](chapter-5.md) is about testing a change fairly, and it starts
with that row. And who checks the marks? The exam above trusts one Claude
session's reading of 241 replies. A grader is only as good as the marks it is
tested on.
