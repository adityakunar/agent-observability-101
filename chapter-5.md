# Chapter 5: Test it fairly

You run an agent that talks to customers. This week a new model came out, and
a new version of the server that runs it, and a prompt trick that somebody
swears by. How do you stay sane, and work on what really matters? And when the
agent fails in a way that you did not expect, how do you name the true cause,
and not the nearest suspect?

This chapter answers both with one habit: test fairly. Write down what "it
worked" means before the run. Change one thing. Run the old and the new side by
side, on enough chats. **If you want your LLM to behave reliably, you better
test reliably too.**

Here is what happens when you do not, from our own pizza-shop agent. In
[Chapter 4](chapter-4.md) we tried a fix: the shop's receipt, shown to the
customer under each answer. We counted how often the agent did its job:

| | without the receipt | with the receipt |
|---|---|---|
| first run, 30 November | 6 of 30 | 13 of 30 |
| both sides again, 5 and 6 December | 26 of 60 | 14 of 60 |

It looked twice as good at 30 chats a side. Our own bench, asked later, calls
that row "can't tell": +23 points, from 0 to +44. The second row it calls
"worse": -20 points (-35 to -3). The sides ran back to back, never mixed, and
the second row ran on newer code.

If you change an agent that customers use, or sign off such a change, this
chapter is for you. Without a fair test you have two options: freeze, or ship
on a lucky demo.

[Chapter 1](chapter-1.md) showed the failure this series is about: a reply
that says the cart changed, while the record shows no change. Chapters 2 to 4
recorded each step and built fixes. This chapter asks how to tell whether a fix
works.

What you take away:

- **One idea:** a count is worth as much as the test that made it.
- **Six rules** of a fair test, most with our own mistake.
- **Five cards** in [experiments/](experiments/): five changes we tested, and how each ran.
- **One list:** [Use this in your project](#use-this-in-your-project).

The agent is the demo of [Chapters 1 to 4](README.md): an assistant for a pizza
shop, on a small local model (Gemma 4 E4B), which changes the cart through
tools. The **host** is our code around the model: it runs the tools the model
asks for. A **customer page** is a scripted customer: what they type, and what
the shop's record must show after each message. A tool either **changes the
record**, such as `change_pizza`, or only **reads**, such as `faq_read`. A **turn** is one customer message and the work until its answer. The
**bench** is `make measure` (scripted customers, counted), `make experiment`
(both sides of one change) and `make compare` (two runs side by side). A
**switch** is one setting of the bench, such as a check on or off. A **job** is
one start of a bench command. An **interval** is the range that the true rate
or gap likely lies in, at 95%.

## 1. Six rules of a fair test

### Rule 1: write the promise before the run

Decide what "it worked" means before you read a chat, or the fluent replies win. We write it as a promise on a customer page, one for each
customer message. This one is from [allergen.toml](customers/allergen.toml):

```toml
[[promise]]
given = { cart = ["BBQ Chicken"] }
when = "I'm allergic to celery. Is there celery in the BBQ sauce? If so, swap it for a personal Margherita, thin crust."
then = ["added 1 × Margherita, Personal · Thin crust", "removed 1 × BBQ Chicken, Personal · Thin crust"]
```

The shape is Given/When/Then, from behaviour-driven development
([Dan North, 2006](https://dannorth.net/blog/introducing-bdd/)): the business
can read it, and a program can check it. `then` reads the shop's record, never
the reply, so a confident sentence scores nothing.

**The trap, in our own table.** A promise whose `given` does not hold is left
out of the count. In card 3, one model kept its second promise in 22 of 22
turns. It had missed the first in 41 of 63 chats, and those chats never reached
the second. **The check.** Every count prints done out of possible. Read the "out of", and the first turn first.

**The limit.** A promise holds one wording. In card 4, the wording alone moved
a first turn by 29 to 95 points. Write each promise in two wordings or more.

### Rule 2: change one thing, and stamp the rest

A gap between two runs belongs to everything that differed between them.

**Our miss.** In Chapter 4's first run, the plain agent, with no fix on, did the swap above in 6 of 30 chats. The reruns of 5 and 6 December did 85 of 180
(47%). We had two suspects. One was the server's path, text only or
multimodal, which the November run did not record. The reruns used both: 29
against 30 of 60, can't tell (+2 points, -16 to +19), which rules out a large
effect only. The other was a fix to how the tool options are sent
([deep-dish](deep-dish/what-the-model-reads/#the-setting-the-template-dropped)). So we ran
the November code again in December, in four separate runs ordered old, new,
new, old. It scored 25 of 60 against 35 of 60 for the new code, +17 points
(-1 to +33), can't tell. The new code differs by more than that fix. Why 6 of 30 then? A low draw, or the server's state that evening? The
November run recorded neither its code nor its server, so we cannot know. It
stays unexplained.

**The check.** Now every run carries a stamp: the commit, the model the client
asked for, the server's version and its Python, each switch
([conditions.py](src/agent_observability/observe/conditions.py)). `make experiment`
refuses a page that changes two switches. `make compare` lists each condition
that differs, and gives no verdict unless it is exactly one.

### Rule 3: run both sides in one job

Scores move between runs, by chance or by drift. **Our miss.** Two runs of the
same code, minutes apart on one server, gave 14 and 21 of 30: +23 points (-1 to
+44), can't tell. On 16 December, eight runs of 30 chats in a row, on two
commits that send the model the same input, ranged from 12 to 21 swaps.

**The check.** `make experiment` runs both sides in one job, in the order
before, after, after, before, before, after. Compare warns when two runs come
from separate jobs. **The limit.** A model, a prompt line, a customer page and
a server version cannot share a job. Cards 2 to 5 alternate or rotate separate
runs instead, and say so.

Each count in rules 2 and 3 is a run of `make measure SCENARIO=allergen
CATCH=off`. The November code ran by hand from its commit, and writes no stamp.

### Rule 4: enough chats for the gap you care about

**Our miss.** The opening: 30 chats a side looked like a win, and 60 a side
showed the opposite, -20 points (-35 to -3). At 30 chats a side, card 1's check read +30 (+5 to +50), +37 (+12 to +56) and +7 (-15 to +28) on 6, 13 and 15
December. At
102 a side, on 16 December, it reads +24 (+10 to +36), better. **The check.** Compare gives each gap a 95% interval. It
says "better" or "worse" only when the interval is clear of zero. Otherwise it
prints `can't tell: about N chats per side`, or "no gap seen" when both sides
score the same.

<details>
<summary>How many chats is enough?</summary>

Near a 50% rate, 30 chats a side can settle a gap of about 34 points, and 60
a side about 25. A gap of 10 points needs about 390 a side. For your own
case, with p1 and p2 the two rates to tell apart:

```text
chats per side ≈ 7.84 × (p1 × (1 − p1) + p2 × (1 − p2)) / (p2 − p1)²
```

7.84 is (1.96 + 0.84)², for 95% confidence and an 80% chance to see a real
gap. For 45% against 55%: 7.84 × 0.495 / 0.01 = 388.1, so 389. The bench has it as
`chats_needed` in [compare.py](src/agent_observability/evaluate/compare.py):

```bash
uv run python -c "from agent_observability.evaluate.compare import chats_needed; print(chats_needed(0.45, 0.55))"
```

</details>

So name the smallest gap worth acting on first.

### Rule 5: two changes need a grid

To learn about the model and the check together, run every combination, as
[card 2](experiments/setup-or-model.md) does. The bench has no grid: we ran that one by hand.

### Rule 6: let the bench set the test, not habit

**Our miss.** Chapter 4 ran 30 chats a side, as Chapter 3 had. **The check.**
Compare now prints what differs between the sides, warns when they did not
share a job, and beside a "can't tell" says how many chats would settle it.

## 2. Five experiments, as cards

Each card is one tested change: its lesson, one figure, what a customer read,
and one thing to do on Monday. The full card,
with its sample, limits and rerun, is in [experiments/](experiments/).

| card | what we asked | what we changed | what happened |
|---|---|---|---|
| 1 | Does checking the answer get the swap done? | the host's check, off and on | better: 52 to 76 of 102 (Figure 1) |
| 2 | Can we swap in a new model of the same size? | Gemma for Bolt, both 4-bit | Bolt wrote its requests as text (Figure 2) |
| 3 | Is a question asked twice the model, or our prompt? | one line of the prompt | fixed Bolt, likely hurt Gemma (Figure 3) |
| 4 | Do tidy test sentences flatter the bot? | only the customer's words | the first turn moved 29 to 95 points (Figure 4) |
| 5 | Is the new server version safe to ship? | rapid-mlx 1.1.0 to 1.1.8 | none shown worse, slower, likely Python (Figure 5) |

### Card 1: check the answer against the record

**A model that says "done" is not proof. Checking each answer against the
shop's record turned false claims into real changes: the swap went from about
half of the chats to three in four.**

The test is the allergy customer of rule 1: swap the BBQ Chicken for a
Margherita, counted on the cart. The host's check sends an answer back to the
model once when it claims a change the record does not show.

![Figure 1. Swap done: 52 of 102 with the check off, 76 of 102 with it on. Missed with a false claim: 44 of 102 off, 26 of 102 on.](resources/figures/card-1-host-check.svg)

*Figure 1. One job, 102 chats a side: swaps +24 points (+10 to +36), better;
misses that began with a false claim -18 (-30 to -5), fewer.*

With the check off, all 52 swaps called
`change_pizza`, which changes the record. In the other 50 chats the only call
was `faq_read`, which only reads, and the reply went to the customer as it was.
With the check on, it held back a false claim in 52 chats, and in 26 of them
the model then made the swap.

| | the reply | the cart after |
|---|---|---|
| check off | The BBQ sauce contains Celery. I have removed the BBQ Chicken pizza and added a personal Margherita pizza on thin crust. Is this correct? | 1 × BBQ Chicken, Personal · Thin crust |
| check on, held back | The FAQ states that the BBQ Base contains Celery (CE). I have removed your BBQ Chicken pizza and added a personal Margherita with thin crust instead. Is this correct? | 1 × BBQ Chicken, Personal · Thin crust |
| check on, read | Your cart now contains one personal Margherita with thin crust. | 1 × Margherita, Personal · Thin crust |

**Monday.** After each answer, compare what it claims with what your record
shows. Send a mismatch back once, before the customer reads it.

The check does not fix every chat: with it on, 26 of 102 still ended without
the swap. In 17 of those, the customer read the shop's note that the cart had
not changed. [Full card →](experiments/host-check.md)

### Card 2: a smaller version is another model

**A shrunk version of a model is a different model. Check that it can ask the
shop to act before you blame your own code.**

This is the model swap: Nemotron 3.5 Bolt for Gemma. Both ran as
4-bit versions: the same model with its numbers rounded to fewer digits, so it
fits in a laptop's memory. Bolt did the swap in 2 of 63 chats, Gemma in 34 (one job per model per round, three rounds).
Bolt wrote its requests to the shop's code into its reply, as plain text. The
template that turns the chat into the text the model reads was not the cause
([deep-dish](deep-dish/what-the-model-reads/)): with Gemma's, 57 of 63 chats did
the same. The rounding was.

This is card 1's failure from the other side. There, the model never asked for
the change. Here it asked for tools, but as plain text that nothing ran, so
the cart stayed empty.

![Figure 2. Requests written as text: Gemma 4-bit 0 of 63, Bolt 4-bit 61 of 63; second round, check on, Bolt 8-bit 0 of 126, 4-bit 87 of 126.](resources/figures/card-2-request-as-text.svg)

*Figure 2. The failure follows the 4-bit version, not the template.*

| first message, same round | the reply the customer read | the cart after |
|---|---|---|
| Gemma 4-bit | Your cart has one personal BBQ Chicken with thin crust for 9.99 EUR. Is there anything else I can get for you? | 1 × BBQ Chicken, Personal · Thin crust |
| Bolt 4-bit | `browse_menu{category:<\|"\|>pizza<\|"\|>}` | empty |

Our own check still helped Gemma: 34 to 52 of 63, +29 points (+12 to +43,
pooled over three jobs).

**Monday.** Before you test a new model version, send it ten requests that need
an action. Count how many reach your code as real requests.

61 of Bolt's 63 chats are word for word the same: read its count as "fails the
same way", not as a rate. [Full card →](experiments/setup-or-model.md)

### Card 3: one prompt line, two models

**A prompt line tuned on one model is a change for every model you serve.**

The 8-bit Bolt asked for the size and crust after the customer had given both.
We reworded one line of the system prompt. It now reads: "Use every choice the
customer already gave; ask one concise question only for a missing one." On Bolt, the
first turn went from 22 to 63 of 63. On Gemma, the swap fell from 57 to 47 of
63, in separate runs, alternating. Bolt's misses had been friction, a question too many. Gemma's new misses
were mostly false claims: harm.

![Figure 3. Bolt 8-bit, turn 1: 22 to 63 of 63. Gemma 4-bit, turn 2: 57 to 47 of 63.](resources/figures/card-3-prompt-line.svg)

*Figure 3. Bolt +65 points (+51 to +76); Gemma -16 (-29 to -3).*

| Bolt 8-bit, turn 1 | the model's last line | the cart after |
|---|---|---|
| line as it is | What size and crust would you like for the BBQ Chicken pizza? | empty |
| line reworded | Do you want to add a side or a drink? | 1 × BBQ Chicken, Personal · Thin crust |

**Monday.** When you change a prompt line, run your tests on every model that
reads that prompt.

Gemma's loss is not settled: another job counted its as-is side at 55 of 63,
and against that, 47 is can't tell. [Full card →](experiments/prompt-line.md)

### Card 4: messy customers

**Your tests measure the sentences you wrote, not the bot.**

We kept each promise and changed only the customer's words, typed the way
people type, in separate runs, alternating. The order lock was on: no order goes out before the customer's
yes, enforced in code.

![Figure 4. Turn 1 of 42, tidy then messy: change 30 and 42, order 42 and 18, approve 42 and 2.](resources/figures/card-4-messy-customers.svg)

*Figure 4. The wording alone moved the first turn, both ways.*

| the customer typed | the reply | after |
|---|---|---|
| A large Pepperoni with thin crust, please. | Your large thin crust Pepperoni pizza has been added to your cart. Is there anything else I can get for you? | 1 × Pepperoni, Large · Thin crust |
| large pepperoni, thin crust please | What size and crust would you like for your pizza? | empty cart |
| yep go ahead | Shall I proceed with ordering? | no order |

The lock held: no order went out before a yes. The bot traded harm for
friction.

**Monday.** Rewrite one test message the way a customer on a phone would type
it, and run both.

One model, one messy wording a page, and no run with the lock off.
[Full card →](experiments/messy-customers.md)

### Card 5: an upgrade changes more than its version

**An upgrade can bring changes you did not ask for. A stamp records only what
you thought to record.**

rapid-mlx, the server that runs our model, went from 1.1.0 to 1.1.8, on five
customer pages in the order old, new, new, old. No promise was shown worse, which at
42 to 84 chats a side rules out large drops only. It got slower: the median
model call went from 0.59 s to 0.73 s (no interval taken). The installer had put
the new version on Python 3.14, while the old one runs on 3.12. In a probe, two
blocks a copy, the new version on Python 3.12 was as fast as the old one.

![Figure 5. A tiny request, median ms by block: 1.1.0 on Python 3.12, 95 and 103; 1.1.8 on 3.12, 104 and 93; on 3.14, 146 and 152.](resources/figures/card-5-dependency.svg)

*Figure 5. The slowdown likely follows Python, not the server's version.*

The install now pins its Python, and the stamp records it. We keep 1.1.0.

**Monday.** Before an upgrade, write down every version the server runs on, and
run one release check:

```bash
make release-check NEW=1.1.8
```

The chats were not run again with only Python changed; this release check
would settle it, and the probe shows a third of each call's loss. [Full card →](experiments/dependency.md)

## What this cannot do

One shop, one machine, three versions of two small local models, and one customer page for cards 1 to 3. The intervals treat chats as independent, and
cards 2 and 3 show a model whose chats are not. The runs up to 6 December (the
opening, the 85 of 180 and card 1's first job) and the November code used an older
description of the tool that places the order.

## Use this in your project

- Write each promise before the run, against your record, in two wordings or
  more.
- Stamp every run: code, model, server, runtime.
- Run both sides in one job, interleaved. When you cannot, alternate old, new,
  new, old, and say so.
- Run a prompt change on every model you serve.
- Before a dependency upgrade, run one release check, and read the wait beside
  the pass rate.
- Sort the misses into harm and friction. A fix that turns harm into friction
  is a trade, not a win.

## Next: Chapter 6

The bench names each missed turn with a few rules and short word lists. In
card 5 they left 20 missed turns unlabelled. 15 said "I need to know which
size and crust you would like", after the customer had said both: a question
with no question mark, which the rules did not read. Would they notice if they were wrong? Chapter 6 tests
the checks.
