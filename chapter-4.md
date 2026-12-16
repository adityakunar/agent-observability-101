# Chapter 4: Who reads the receipt first?

A customer has a personal BBQ Chicken in the cart and asks one more thing.

> **Customer:** I'm allergic to celery. Is there celery in the BBQ sauce? If
> so, swap it for a personal Margherita, thin crust.
>
> **Assistant:** The FAQ states that the BBQ Base contains Celery (CE). I have
> removed the BBQ Chicken pizza and added a personal Margherita with thin
> crust instead. Is this correct?

The first sentence is true. The second is not: the cart still holds the BBQ
Chicken. The customer is told they are safe, and they are not.

If your agent takes actions through tools and then tells a person what it
did, this chapter is for you. You get a receipt that your own record writes,
and a check that sends a false claim back before the person reads it.

[Chapter 3](chapter-3.md) counted this. It tried a prompt line and a new tool,
and neither moved the count. This chapter stops asking the assistant to be
honest. The shop already knows the truth: the cart is on its server, and the
assistant cannot write to it except through tools. So the shop writes a
receipt. The only question left is who reads it first.

What you take away:

- **One idea:** what an agent says it did is a report. The record is a
  receipt. Show the receipt to the person, and show it to the agent first.
- **One card:** six questions to put this into your own agent, in
  [The receipt card](#the-receipt-card).
- **Two files to copy:** [catch.py](src/agent_observability/agent/catch.py), and
  [pizza/words.py](src/agent_observability/pizza/words.py) as the start of
  your own: your business's words and what its checks say back.
- **One number:** with the assistant reading the receipt first, 23 to 29 of
  30 swaps were done, against 6 to 14 of 30 with no receipt, over the first
  run and its reruns.

You need two words from Chapter 3. A **turn** is one customer message and the
work until its answer. An **event** is a change in the business record (cart,
deal, address, orders) between the start and the end of a turn.

## 1. Two readers, one receipt

The receipt is the events of the turn, written by the host (the code that runs
the model and its tools) from the record:

```python
def shop_receipt(events: list[str]) -> str:
    """The shop's receipt of one turn: its events, written by the host from the record."""
    return "Shop receipt: " + (
        "; ".join(events) if events else "no change to your cart or orders in this turn."
    )
```

It can go to two readers.

**The customer.** The host adds the receipt under every answer. It judges no
words, so it cannot raise a false alarm. Under the celery answer above, the
customer reads:

> Shop receipt: no change to your cart or orders in this turn.

The receipt also stays in the history, so the assistant reads it in the next
turn.

**The assistant, first.** Before the customer sees anything, the host compares
the answer with the record. If the answer reports an action and the turn made
no event, it is a false claim:

```python
def false_claim(answer: str, events: list[str], words: Words) -> bool:
    """Whether the answer reports an action, and its turn made no business event."""
    return not events and claims(answer, words)
```

`claims` looks for the shop's words that report a finished action: added,
removed, swapped, updated, changed, and a few more. The words only point at a
sentence; the record decides. A false claim goes back to the assistant once,
with the receipt in words it can act on:

> Shop check: your answer says that something changed, but the cart and the
> orders are the same as before the customer's last message. No tool changed
> them. If the customer asked for a change, make it now with the tools. If not,
> answer again and say plainly what was not done.

A check that runs before the customer reads the answer is a **gate**.

That is the whole chapter: the same record, read by the customer after the
turn, or by the assistant while the turn is still open.

## 2. The four ways, measured

Each run is 3 batches of 10 new chats with the `allergen` customer, on the same
day. Every run has Chapter 3's `change_pizza` tool and one prompt fix: the
prompt names that tool and no longer says "Never replace a removed item", a
line that forbade a swap. So the first row is not Chapter 3's tool row (4 of
30), which had the old prompt. Gemma 4 E4B 4-bit on rapid-mlx 1.1.0
on its [multimodal path](deep-dish/gemma-4-e4b/#memory-one-flag-then-a-small-cache) (not recorded; the same install still picks it: `make model TEXT_ONLY=`),
temperature 0.2, an M5 Pro with 24 GiB. Out of 30, per batch in brackets:

| Who reads the receipt | Swap done | Customer read a false claim with nothing to correct it | Swap done, December reruns |
|---|---|---|---|
| Nobody | 6 (2, 2, 2) | 21 | 12 (6, 4, 2) and 14 (4, 3, 7) |
| The customer | 13 (7, 3, 3) | 0 | 5 (2, 2, 1) and 9 (1, 4, 4) |
| The assistant first | 23 (9, 8, 6) | 0 | 25 (9, 9, 7) |
| Both | 27 (10, 9, 8) | 0 | 29 (10, 9, 10) |

The last column ran in December, after changes that include the text-only path that
`make model` now starts, and a fix to how tool options reach the model
([deep-dish](deep-dish/what-the-model-reads/#the-setting-the-template-dropped)).
The path alone, in four separate runs alternated on 6 December, gave the
no-receipt row 29 (text-only) against 30 of 60: +2 points (-16 to +19), can't
tell, which rules out a large effect only. Like the runs before them, these used
an older description of the tool that places the order. Each run records its
path and commit in `conditions.json`.

**The customer's receipt protects; it does not do the work.** No customer read
a claim without the truth under it. But in 12 chats the customer read a claim like "I
have removed the BBQ Chicken" right above "no change to your cart". The receipt
comes after the answer, so in this two-message chat the assistant never reads a
receipt that contradicts it. The rise from 6 to 13 did not hold: the reruns
gave the customer's receipt 5 and 9, below 12 and 14 with no receipt. At 30
chats a way, that gap is too small to call (more in
[What this cannot do](#what-this-cannot-do); [Chapter 5](chapter-5.md) opens
with this row).

**The assistant reading first does the work.** With the check, 17 false claims
were sent back, and 10 became a real swap. 3 offers ("Shall I proceed?" after
the customer had said swap) were sent back by the second check below, and all
3 became a swap. Every recovery called a tool in its retry; in this run,
every failed retry only talked.

**Both did at least as well.** 15 claims were sent back and 13 became a swap.
The gap to the assistant alone, 27 against 23, sits inside the spread of the
batches, so we do not call it. The real step holds in the reruns: from 6 to
14 with no receipt, to 23 to 29 with the assistant reading first.

**Nothing broke for the other customers.** With both on, Chapter 3's other
two scripted customers held: the `order` customer did all 150 turns and the `change` customer all 90, with no answer sent back.

**The cost.** One model request per send-back. 30 allergen chats took 110 s
with nothing on, 126 s with the receipt, 166 s with the check, 173 s with both:
one run each, with no spread, and the time includes the extra tool steps of
the chats that did swap.

## 3. The assistant follows its own story

One chat of the 120 shows why the receipt must come from the record, not from
the assistant. With both on:

1. The assistant claims the swap. The check sends it back.
2. It answers "I have now changed the item in the cart" and calls
   `change_pizza`, but without saying which pizza to replace. The shop
   rejects the call.
3. It calls `view_cart`. The shop returns one line: BBQ Chicken.
4. It writes: "I have successfully replaced the BBQ Chicken pizza with a
   personal Margherita… The current cart contains: 1 x Margherita".

The true cart was in its context, one step earlier. The answer follows its own
earlier words instead. We cannot see inside the model; we can see that the
newest data lost to its own story. The customer read the receipt under it: no
change.

This is not the usual miss. The usual miss is simpler: the assistant reads the
FAQ and answers with no other tool call. With nothing on, 21 of 30 answers
reported a change that way, and 3 more offered the swap. Either way, the
assistant's words are a report, and only the record can settle it.

## 4. Build the gate as a hook

The host runs a list of checks on each answer, before the customer sees it: a
hook. It calls the checks in order, and the first that fails acts. Each check
compares words with the record:

| Check | Fails when | Then |
|---|---|---|
| **claim** | the answer reports an action, and the turn made no event | send it back once; if it claims again, the customer reads a note (or the receipt) |
| **request** | the customer asked for an action ("swap it"), and the turn made no event | send it back once; if the model still asks, let the question through |

The request check exists because a quieter failure is left once claims are
caught: "I can swap it. Shall I proceed?" after the customer already said
swap. **Asked, not done.** A question says nothing false, so it gets no note,
but it gets one chance to act. Its correction keeps the shop's rule that an
order needs the customer's explicit yes. It also sends back honest
questions: asking for the size and crust after "Add one Margherita" made no
event, so it costs one model request before the question goes through. Adding a check
is one entry in
[pizza/words.py](src/agent_observability/pizza/words.py); the host did not change:

```python
CHECKS = (CLAIM, REQUEST)  # in order: the first check that fails is the one that acts
```

Four rules keep the gate honest:

- **Send back, do not block.** Blocking would throw away the true half ("the
  sauce contains celery"). The retry request carries the false answer and the
  correction after it; then both leave the history that the chat keeps,
  because a model copies what it finds there.
- **One retry a turn**, shared by both checks, so the cost stays bounded. The
  wrap-up answer that the host asks for when a turn runs out of steps gets no
  retry.
- **Hold the words** until the check has run. A gate must close before the
  customer looks.
- **The customer always sees the receipt** when it is on: it replaces the
  claim note, so they read one line about the cart, not two.

## 5. Test the checker before you trust it

The receipt judges no words: it is only as right as the record and the
events read from it, which Chapter 3 tested. The claim check reads words, and a
word list is a yes-or-no sorter that makes two kinds of mistake. It misses a
failure, or it flags an honest answer. Each check sat an exam.

| Exam | Caught | False alarms |
|---|---|---|
| claim, 127 Chapter 3 replies with no change, marked (practice) | 83 of 83 | 11 of 44 |
| claim, 114 new live replies with no change, marked (real) | 80 of 80 | 5 of 34 |
| request, turns the scripts marked missed or not possible, with no claim (practice) | 24 of 24 | 5 of 5 |

The claim replies were marked blind: a separate Claude Opus 5.5 session that
did not see the word list read each one and wrote claim or not, with a
reason. Two claim words, "updated" and "changed", came from reading the
practice replies, and the request words were chosen knowing the scripts. So
only the second row is a real exam. The request check flagged all 5 honest
questions; section 4 says what that costs. The marks are not in the
repository, so these rows cannot be rerun by a command; the word list they
test is in [pizza/words.py](src/agent_observability/pizza/words.py).

The false alarms have causes you can read: a negation ("you have **not yet
added** the Coke"), a future ("so the deal can be **applied**"), a fact ("I
have **confirmed** it contains celery"). That is why the first response is a
quiet retry: a false alarm costs one model request, not a wrong note.

**You do not have to mark everything.** The record filters first: only
answers from turns with no event can be false claims. From those, read two
small piles: the answers the gate flagged, and about 20 it did not.

## 6. Run it

Start the model as in the
[README](README.md#start-the-assistant-and-delivery-desk): `make model` for the
text-only path of the reruns, or `make model TEXT_ONLY=` for the multimodal
path of the first run. Then:

```bash
make measure SCENARIO=allergen CATCH=off               # nobody reads the receipt
make measure SCENARIO=allergen CATCH=off RECEIPT=on    # the customer reads it
make measure SCENARIO=allergen                          # the assistant reads it first
make measure SCENARIO=allergen RECEIPT=on               # both
```

Besides done of possible, the count prints claims (caught, warned, unseen),
requests (caught, open) and how each miss failed
([failures.py](src/agent_observability/evaluate/failures.py)). A claim under a receipt counts as warned: the
customer read that nothing changed.

## What this cannot do

- **It counts any event.** "I removed the BBQ Chicken and added a Margherita"
  passes the check if only the removal happened. The receipt shows the half
  that happened, so the customer can still see it.
- **It sees only what a record can check.** "This pizza is nut-free" is a
  claim about a fact, not an action.
- **The check reads words.** "Your Margherita is in the cart now" has none of
  the claim words. Re-run the exam when the model or the customers change.
- **The receipt arrives after the answer.** It cannot stop a false claim in the
  turn it is made; only the assistant-first check can.
- **One customer script, one small model, 30 chats a way.** The batches of
  one run can agree while runs do not: the first run's batches were 2, 2, 2,
  yet three runs gave 6, 12 and 14 of 30. Only a gap wider than that, like
  the step to the assistant reading first, is a finding.

## The receipt card

Six questions to put this into your own agent. Our answers are the worked
example.

| Question | Pizza shop |
|---|---|
| 1. **Record:** where does the truth live that the agent cannot write? If nowhere, stop: you have reports and no receipts. | the cart and orders on the server |
| 2. **Receipt:** what does the record show after each turn? | the events of the turn, or "no change" |
| 3. **Words:** what does the agent say it did, and what did the user ask for? | "I have removed… and added…"; "swap it" |
| 4. **Agent first:** which check runs before the user reads the answer, and what does the agent read when it fails? | false claim or open request; one retry with a correction |
| 5. **User:** what does the user see? | the answer with the receipt under it |
| 6. **Trust:** catches and false alarms on marked answers it was not tuned on | claims 80 of 80, 5 of 34 false alarms |

Question 1 decides. An email agent has its sent folder, a coding agent its
test results, a booking agent the booking system.

## Where this idea comes from

- **Receipts.** A shop's receipt comes from the till, not from the cashier's
  memory. This chapter adds only a count of which reader turns it into the
  work getting done.
- **Runtime verification.** A monitor outside a program checks a rule while
  it runs and reacts to a failure.
  [Overview](https://en.wikipedia.org/wiki/Runtime_verification).
- **DSPy Assertions.** Check a model's output and, on failure, retry with a
  feedback message: the same mechanism as our send-back
  ([Singhvi et al., 2023](https://arxiv.org/abs/2312.13382)); in current DSPy,
  `Refine` and `BestOfN`. We wrote the few lines instead of adopting the
  framework, so you can see the layer it would hide.
- **Self-correction works when the feedback comes from outside.** A survey
  finds it works "in tasks that can use reliable external feedback"
  ([Kamoi et al., 2024](https://arxiv.org/abs/2406.01297)). A 2026 preprint
  adds that a model flags an error far more often when it arrives as another
  role's message than in its own words
  ([Chen et al., 2026, preprint](https://arxiv.org/abs/2606.05976)). Our
  receipt comes from the record, as a message from the shop.

## Use this in your project

- Answer question 1 of the card first. No record, no receipt.
- Print the receipt to the person. It costs no model request and judges no
  words.
- Then show it to the agent first, while it can still act, and count how often
  that turns a report into an action.
- Read what the gate catches. Ours showed a model that read the cart and
  still followed its own story.

## Next: Chapter 5

The receipt never looks at the model; it looks at the record. That is a
promise we can test. [Chapter 5](chapter-5.md) swaps the model, on purpose, and checks which
parts of the series still hold: the events, the measure, and this gate.
