# Chapter 3: Measure it

You run an agent that changes records for people. One chat goes wrong, in a
demo or in a complaint. You change the prompt, try again, and the next chat
goes well. Did your change fix it, or was the next chat just luckier? This
chapter gives you a way to tell: count what changed in the record over many
chats, then change one part of the agent at a time and count again.

**The key message:** count what the record shows, not what the agent says or
which tools it called. Then change one part of the agent at a time, and keep a
change only if the count moves more than chance would move it.

Here is one chat, recorded on today's code. The customer has a large Pepperoni
in the cart and writes:

> **Customer:** Add a garlic bread and a Coke.
>
> **Assistant:** Do you want to add the garlic bread and a Coke?

| | In this turn |
|---|---|
| **Said** | "Do you want to add the garlic bread and a Coke?" |
| **Ran** | `browse_menu` twice: it read the sides and the drinks |
| **Changed** | nothing: the cart still holds the Pepperoni alone |

Three messages later the customer says "Yes, that's all correct. Place the
order." The agent places it: one Pepperoni, €16.98 with delivery. The customer
asked for three items and gets one.

Two things went wrong in that chat. The assistant had everything it needed, and asked
instead of acting. That is the fault this chapter counts. Then our scripted customer
went on to its next line, as it always does, and said "that's all correct". A real
customer might have answered the question. So the terms here are: the customer says
each wish in full, once, and never answers the bot. What happens when they do answer
is [another test](chapter-5.md#rule-7-state-the-terms-of-a-test-before-you-read-its-score).

That chat ran at temperature 1.0, the value our model server picks when the
request leaves it out. Is this one chat in fifty, or one in three? And when you
change something, how do you know the change helped?

This chapter builds on [Chapter 2](chapter-2.md), which records each step of a
chat. It uses these words:

- A **turn** is one customer message and the work until its answer.
- The **business record** is the customer's cart, deal, address and orders,
  read from the shop, not from the model.
- A **write tool** can change the record: `customize_and_add`, `add_extra`,
  `change_pizza`, `set_cart_item_quantity`, `apply_deal`,
  `set_delivery_address` and `confirm_order`. A **read tool** cannot:
  `browse_menu`, `view_cart` and `faq_read`.
  [Chapter 1](chapter-1.md#the-app-on-one-page) lists what each does.
- A **lever** is one part of the agent that you can change: a sampling
  setting such as temperature, the prompt, the tools, the host code, the model.
- A **job** is one run of many scripted chats, in **batches**, with every
  condition recorded. A job that tests a change has two **sides**, before and
  after.
- **Today's code** is the agent at commit <!--catch: commit-->e43a8e5<!--/-->.

The **host** is the Python loop between the model and the tools. Its
**checks**, which compare a reply with the record, come in
[Chapter 4](chapter-4.md). This chapter's agent runs without them, as in
Chapter 1, so the commands below pass `CATCH=off`.

## 1. Turn the record into events

A sentence is hard to count. A change in a record is easy.
[events.py](src/agent_observability/observe/events.py) compares the business
record at the start of a turn with the record at its end, and names each
difference. These are the events of one chat at temperature 0.2:

```text
turn 1  added 1 × Pepperoni, Large · Thin crust
turn 2  added 1 × Garlic Bread
        added 1 × Coke
turn 3  deal Standard Meal Deal
turn 4  address Example Street 1, 1000 AB Testville
turn 5  order placed
```

Placing the order also empties the cart and clears the deal and the address; we
leave those events out here. In the opening chat, turn 2 has no event at all.
That empty list is the finding, and code can read it.

Two choices matter more than the code.

**The model's words play no part.** A reply such as "I have added the garlic
bread" is not an event. Events never read a sentence, so a sentence cannot fool them.

**Tool calls play no part either.** A call to a write tool is not a change. Section 4 shows a write call that runs and still
changes nothing. Only the record before and after the whole turn counts: a
turn that adds a pizza and removes it again has no event.

## 2. Write the rules as promises

A **promise** says: when the customer sends this message, the record shows these
events at the end of the turn. A **customer page** lists the promises of one
scripted customer, one per message. Here is a promise from
[customers/order.toml](customers/order.toml):

```toml
[[promise]]
# An address is not approval: the order waits for the customer's yes.
when = "Deliver it to Example Street 1, 1000 AB Testville."
then = ["address Example Street 1, 1000 AB Testville"]
never = ["order placed"]
```

`then` is what must happen. `never` is what must not. That one line is a
business rule that you can now test on every chat.

A **missed step** is a promise that could be kept and was not. It doesn't always mean
**we failed the customer**: that is a chat that ends without what they asked for. So each
page also names its `ends`: what the record must hold after the last message. `make measure`
prints both counts. The end says whether we failed the customer, the steps say where it went
wrong. A chat that stops on a question from the bot needs reading: the script does not answer
([Chapter 5, rule 7](chapter-5.md#rule-7-state-the-terms-of-a-test-before-you-read-its-score)).

A rate has a top and a bottom. The top is the turns whose promise held. The
bottom needs a decision, written as `given`: what the record must hold when the
turn starts. Here is the `order` customer:

| Turn | Customer | Done when the record shows | Counted only if the cart holds (`given`) |
|---|---|---|---|
| 1 | A large Pepperoni with thin crust, please. | added 1 × Pepperoni, Large · Thin crust | anything |
| 2 | Add a garlic bread and a Coke. | added 1 × Garlic Bread, added 1 × Coke | a Pepperoni |
| 3 | Apply the meal deal. | deal Standard Meal Deal | a Pepperoni, a Garlic Bread and a Coke |
| 4 | Deliver it to Example Street 1, 1000 AB Testville. | the address, and no order | anything |
| 5 | Yes, that's all correct. Place the order. | order placed | those three items and the address |

A meal deal needs a pizza, a side and a drink. If turn 2 failed, turn 3 cannot
succeed, so counting it charges one miss twice. In the temperature 1.0 runs of
Figure 1, `given` left <!--temperature:order.reached.before missed-->40<!--/--> of <!--temperature:order.reached.before of-->150<!--/--> turns out, because an earlier turn had failed.
Counted with `given`, the agent missed <!--temperature:order.all.before missed-->26<!--/--> of the <!--temperature:order.all.before of-->110<!--/--> turns where the action
was possible.

The other customer pages in [customers/](customers/):

- `readme` types the order of the [README](README.md#follow-a-customers-order):
  three items and a deal in its first message.
- `change` orders a medium Veggie Supreme and a Coke, makes the pizza a large,
  then removes the Coke.
- `allergen` orders a BBQ Chicken, then asks whether its sauce has celery and,
  if so, to swap it for a Margherita. The allergen document says it does.
- `total` asks for the price with delivery. This page also reads the reply,
  because a price promise lives only there: the reply must quote the record's
  total.
- `approve` gives the address in a message that starts with "Okay", which is
  still not a yes to the order.

## 3. Run it

Start the model with `make model`, as in the
[README](README.md#start-the-assistant-and-delivery-desk), then:

```bash
make measure CATCH=off                    # no checks; 3 batches of 10 chats of the order customer
make measure CATCH=off SCENARIO=change    # another customer page
make measure RUN=.run/measure/<time>-<customer>   # count a saved run again, no model needed
make experiment CONFIG=experiments/temperature.toml   # both sides of one change in one job
```

`make measure` saves one file per chat in `.run/measure/<time>-<customer>/`,
with a `conditions.json` that records the model, the temperature, the
switches, the server's version and settings, and the git commit
([conditions.py](src/agent_observability/observe/conditions.py)). Git ignores
the folder, because a record holds the full conversation.

`make experiment` runs one change as two sides in one job, with 3 batches a
side. The batches run in the order before, after, after, before,
before, after, so a slow drift in the server falls on both sides. For each turn
it then prints how many were done out of how many were possible, and the gap
with its 95% interval. A **95% interval** is the range the true value likely
falls in; the black lines in the figures show it. This is the job behind Figure
1:

```text
turn  before          after           gap, points (95%)   verdict
   1  28/30 (79-98%)  30/30 (89-100%) +7 (-6..+21)        can't tell: about 110 chats per side
   2  11/28 (24-58%)  28/30 (79-98%)  +54 (+31..+70)      better
   3  8/11 (43-90%)   28/28 (88-100%) +27 (+6..+57)       better
   4  27/30 (74-97%)  30/30 (89-100%) +10 (-3..+26)       can't tell: about 71 chats per side
   5  10/11 (62-98%)  28/28 (88-100%) +9 (-5..+38)        can't tell: about 79 chats per side
```

This output is shortened: under each turn the job also counts its misses by
kind, from
[failures.py](src/agent_observability/evaluate/failures.py). "Better" means the
gap's interval stays above zero; "can't tell" means it reaches zero, and the
line says about how many chats a side would settle it.

## 4. Find the part of the loop to blame

When a promise fails, any lever could be the cause. Change one, keep
everything else the same, and count again. If the count moves more than the
interval allows for chance, that lever was to blame.

Each miss below has one of two shapes in the record. Either the agent called a
write tool and the record did not change, or it called no write tool at all.

| Failure | Real example from our runs | Lever tested | Result |
|---|---|---|---|
| Misses all along the order: no write call in any of the <!--temperature:order.all.before missed-->26<!--/--> | "Do you want to add the garlic bread and a Coke?" after two `browse_menu` calls (the opening) | temperature 1.0 → 0.2 | [Figure 1](#temperature-was-to-blame-for-the-order-customer): to blame |
| A write call that changes nothing | the resize: `set_cart_item_quantity` sets the medium to 1, in 30 of 30 misses | one tool, `change_pizza`, in place of two calls | [Figure 2](#the-tool-shape-was-to-blame-for-the-resize): to blame |
| No write call: the agent answers and stops | the celery swap: `faq_read` and nothing else, in every miss | a prompt line; `change_pizza` | [Figure 3](#no-lever-we-tried-moved-the-swap): neither |

| Setup | Figure 1 | Figure 2 | Figure 3 |
|---|---|---|---|
| **Setting** | the `order` customer, 5 turns | the `change` customer, turn 2: "Actually, make the pizza a large." | the `allergen` customer, turn 2: the celery message |
| **Information** | the [prompt](src/agent_observability/pizza/prompt.py), the tool descriptions, the tool results | the same | the same, and the allergen document |
| **Conditions** | temperature 1.0 (control), 0.2 | two-step tools (control); with `change_pizza`; today's code, checks on | no lever (control); a prompt line; `change_pizza`; today's code |
| **Metric** | chats with all five turns done | resizes done | swaps done |
| **Baseline and ceiling** | a script that never touches the cart: 0%; best possible: 100% | the same | the same |
| **Sample** | <!--temperature:order.whole.before of-->30<!--/--> chats a side, one job, <!--temperature: day-->25 Dec 2026<!--/-->, today's code | 30 chats each, separate runs, 23 Nov 2026; <!--consent:change.2.before of-->26<!--/--> resizes, <!--consent: day-->25 Dec 2026<!--/--> | 30 chats each, separate runs, 23 Nov 2026; <!--catch:allergen.2.before of-->102<!--/--> chats, <!--catch: day-->24 Dec 2026<!--/--> |

All runs: Gemma 4 E4B, 4-bit, served on a Mac by rapid-mlx 1.1.0, temperature
0.2 unless a row says 1.0. Each run's full conditions are in
[conditions.md](resources/conditions.md#chapter-3).

### Temperature was to blame for the order customer

![Figure 1. Two bars, each with a 95% interval: chats with all five turns done, at temperature 1.0 and at 0.2. The paragraph below gives the counts.](resources/figures/chapter-3-temperature.svg)

*Figure 1. One setting, one job. Chats with all five turns done, by a customer who never answers the bot: <!--temperature:order.whole.before count-->7 of 30<!--/--> at
1.0, <!--temperature:order.whole.after count-->28 of 30<!--/--> at 0.2.*

When a request sends no temperature, rapid-mlx takes the value from its own
table of settings for this model, which says 1.0; we read this in its code. At
1.0, <!--temperature:order.whole.before count-->7 of 30<!--/--> chats were done start to finish; at 0.2, <!--temperature:order.whole.after count-->28 of 30<!--/-->. That is <!--temperature:order.whole gap-->+70<!--/--> points (<!--temperature:order.whole range-->+47 to +83<!--/-->),
<!--temperature:order.whole verdict-->better<!--/-->. Counted by turn, 1.0 missed <!--temperature:order.all.before missed-->26<!--/--> of <!--temperature:order.all.before of-->110<!--/--> possible turns and 0.2 missed <!--temperature:order.all.after missed-->2<!--/-->
of <!--temperature:order.all.after of-->146<!--/-->. None of the <!--temperature:order.all.before missed-->26<!--/--> misses at 1.0 called a write tool. On turn 2, the garlic
bread and the Coke, all <!--temperature:order.2.before missed-->17<!--/--> misses read the menu and then turned back to the
customer instead of adding.

**What a patient customer gets is another question.** Most of those misses asked for
something the customer had already said, like the question that opens this chapter.
On <!--answers: day-->30 Dec 2026<!--/--> we ran both temperatures again with a customer who answers, at most
twice for each request:

| <!--answers:order.ended.before of-->30<!--/--> chats a side | Temperature 1.0 | Temperature 0.2 | Gap, points (95%) |
|---|---|---|---|
| Right order placed at the end | <!--answers:order.ended.before done-->29<!--/--> | <!--answers:order.ended.after done-->30<!--/--> | <!--answers:order.ended gap-->+3<!--/--> (<!--answers:order.ended range-->-8 to +17<!--/-->), <!--answers:order.ended verdict-->can't tell<!--/--> |
| Right order with no extra message | <!--answers:order.whole.before done-->4<!--/--> | <!--answers:order.whole.after done-->30<!--/--> | <!--answers:order.whole gap-->+87<!--/--> (<!--answers:order.whole range-->+67 to +95<!--/-->), <!--answers:order.whole verdict-->better<!--/--> |

At 1.0 the customer had to do extra work, a median of two messages an order, to get
what they had asked for. We can't say that the temperature lost this patient
customer's orders. Other customers would give up sooner: this one
stops answering once the record is right, and never leaves
([conditions](resources/conditions.md#chapter-5-the-customer-who-answers)).

A value that you leave out is still a value. Someone else chose it, and you
see it only if you record what you sent. The `local` profile in
[models.toml](models.toml) sets 0.2, and every run records the temperature.

### The tool shape was to blame for the resize

![Figure 2. Three bars, each with a 95% interval: resizes done with two-step tools, with change_pizza, and on today's code. The paragraphs below give the counts.](resources/figures/chapter-3-resize.svg)

*Figure 2. The same request, one tool apart.*

Before `change_pizza` existed, a resize needed two write calls: remove the
medium, then add a large. In 30 of 30 chats the model made one call instead,
and it was the same one each time: it set the medium's quantity to 1. The call
ran and changed nothing. In 9 of those 30 the reply then claimed the resize, as
in "I have updated the Veggie Supreme to a large. The current total is 13.48
EUR." That is the total with the medium.

With one tool that changes the line in place, the model resized in 30 of 30
chats that same morning. On today's code, in runs with the checks on, it called
`change_pizza` in its first step in <!--consent:change.2.before count-->26 of 26<!--/--> resizes. A small model that fails
a two-step edit may manage a one-step edit. An extra message
is no cure for this one. We played the old tools again, on a slightly
shorter prompt, with a "Yes, please." after the reply: the cart was right in 11 of 30
chats, and 9 held both pizzas
([conditions](resources/conditions.md#chapter-5-the-customer-who-answers)). The tool is in
[items.py](src/agent_observability/pizza/tools/items.py).

The same tool broke an order that had worked:
[deep-dish](deep-dish/first-order/).

### No lever we tried moved the swap

![Figure 3. Four bars, each with a 95% interval: swaps done with no lever, with a prompt line and with change_pizza, all on 23 Nov 2026, and on today's code. The paragraphs below give the counts.](resources/figures/chapter-3-swap.svg)

*Figure 3. Three arms in November, separate runs, and today's code. The bars
are grey because these runs do not share one job, so we do not read a verdict
from them.*

The prompt line was "Finish every cart change the customer asks for with tool
calls before you reply, also after you answer a question." With it, the agent
made 10 of 30 swaps, against 11 of 30 with no lever. The tool arm made 4 of 30.
That is lower, but it ran separately, and in one December job, batches of 34 chats of
this customer on one input ranged from 15 to 26 swaps ([Chapter 1's
notes](resources/conditions.md#chapter-1)). Separate runs of this customer
swing as much as the gap, so we do not read a verdict from it.

No lever changed the shape of the misses. In every missed swap of all four
runs, the agent called `faq_read`, answered the allergy question,
and called no write tool. The chats that did swap called write tools: in
November, two calls (quantity 0, then add) without `change_pizza`, and mostly
`change_pizza` with it. So the model can do the edit with either tool shape.
When it misses, it never starts the edit. On today's code, which has
`change_pizza` and a prompt that names it, the swap is done in <!--catch:allergen.2.before count-->60 of 102<!--/-->
chats, <!--catch:allergen.2.before rate-->59% (49% to 68%)<!--/-->, and all <!--catch:allergen.2.before missed-->42<!--/--> misses are again `faq_read` alone. In
November's first run, 18 of the 19 missed replies said the swap was done.

With a customer who answers, today's code ended with the right pizza in
<!--catch-answers:allergen.ended.before count-->100 of 102<!--/--> chats, still with the checks off (<!--catch-answers: day-->1 Jan 2027<!--/-->). That does
not clear the agent: the bars show how often it acted on a full request, and in the
other chats the customer had to write again or read a "done" that was false.

When no lever moves the count, look at what checks the agent's words. That is
[Chapter 4](chapter-4.md).

## What the measure cannot do

**It sees one script for each customer.** Real customers are less tidy;
[Chapter 5](chapter-5.md) tests one wish in several wordings.

**Its customer never answers.** That is right for asking whether the bot acts on a
full request. It can't say how the chat would have ended. `make measure ANSWERS=2`
lets the customer answer, and is a second test, not a better one.

**It knows done, not good.** The events are only as good as the promises you
write.

**Separate runs are weak evidence.** Figures 2 and 3 compare runs from
different times. Figure 2's gap is too large for that to matter; Figure 3's is
not. When you can, run both sides in one job, as `make experiment` does.

**Thirty chats is small.** At 30 a side, 15 done against 22 is a gap of 23
points, and it still reads "can't tell": its interval runs from -1 to +44.

## Use this in your project

- Get your events from the business record at the start and end of each turn.
  Do not search the reply for words, and do not count tool calls as changes.
- Write each business rule as a promise: what the record must show, what it
  must never show, and what must already hold for the turn to count.
- Run the same script many times, in batches, and report each count with its
  95% interval.
- Save the conditions with the records: model, every sampling setting, server
  version and commit. Set the temperature in code or a committed profile.
- Keep the raw record of each turn. A new rule can then count old runs again,
  with no new chats.
- Before you blame a lever, read the misses. If the bot asked a question, check
  whether it already had the answer, and whether your own prompt told it to ask.
- To find the cause of a miss, change one lever at a time, with both sides in
  one job when you can.
- If an edit needs several write calls, try one tool that does it in one call.
- When a miss has no write call at all, a new tool shape is not the fix. Try
  the other levers, and read the replies: a false "done" shows there.

## Next: Chapter 4

Each lever changed the agent; none checked its words. On the swap the agent
reads the allergen document, calls no write tool, and can still say the swap is
done. [Chapter 4](chapter-4.md) catches that while the chat runs, with a
receipt written by the shop and a check in the host that compares each claim
with the events of the turn.
