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
[Chapter 4](chapter-4.md) we tried a fix and counted how often the agent did
its job:

| | without the fix | with the fix |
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

Chapter 4 ended on a promise: swap the model on purpose, and see which parts of
this series still hold. That swap is here, as one of five experiments.

What you take away:

- **One idea:** a count is worth as much as the test that made it.
- **Six rules** of a fair test, most with our own mistake.
- **Five cards** in [experiments/](experiments/): five changes we tested, and how each ran.
- **One list:** [Use this in your project](#use-this-in-your-project).

The agent is the demo of [Chapters 1 to 4](README.md): an assistant for a pizza
shop, on a small local model (Gemma 4 E4B), which changes the cart through
tools. A **turn** is one customer message and the work until its answer. The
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
new, old: 25 of 60 against 35 of 60, +17 points (-1 to +33), can't tell, and
the new code differs by more than that fix. The old code itself now scored 25
of 60, not 6 of 30. A low draw, or the server's state that evening? The
November run recorded neither its code nor its server, so we cannot know. It
stays unexplained.

**The check.** Now every run carries a stamp: the commit, the model the client
asked for, the server's version and its Python, each switch
([conditions.py](src/agent_observability/conditions.py)). `make experiment`
refuses a page that changes two switches. `make compare` lists each condition
that differs, and gives no verdict unless it is exactly one.

### Rule 3: run both sides in one job

Scores move between runs, by chance or by drift. **Our miss.** Two runs of the
same code, minutes apart on one server, gave 14 and 21 of 30: +23 points (-1 to
+44), can't tell.

**The check.** `make experiment` runs both sides in one job, in the order
before, after, after, before, before, after. Compare warns when two runs come
from separate jobs. **The limit.** A model, a prompt line, a customer page and
a server version cannot share a job. Cards 2 to 5 alternate or rotate separate
runs instead, and say so.

Each count in rules 2 and 3 is a run of `make measure SCENARIO=allergen
CATCH=off`. The November code ran by hand from its commit, and writes no stamp.

### Rule 4: enough chats for the gap you care about

**Our miss.** The opening: 30 chats a side looked like a win, and 60 a side
showed the opposite, -20 points (-35 to -3). **The check.** Compare gives each gap a 95% interval. It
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
`chats_needed` in [compare.py](src/agent_observability/compare.py):

```bash
uv run python -c "from agent_observability.compare import chats_needed; print(chats_needed(0.45, 0.55))"
```

</details>

So name the smallest gap worth acting on first.

### Rule 5: two changes need a grid

To learn about the model and the check together, run every combination, as
card 2 does. The bench has no grid: we ran that one by hand.

### Rule 6: let the bench set the test, not habit

**Our miss.** Chapter 4 ran 30 chats a side, as Chapter 3 had. **The check.**
Compare now prints what differs between the sides, warns when they did not
share a job, and beside a "can't tell" says how many chats would settle it.

## 2. Five experiments, as cards

A card is one tested change: the question, the change, the result with its
interval, a verdict, and how to run it again, by one command or by hand. The
full cards are in [experiments/](experiments/).

### Card 1: the host check

Chapter 4 added a check in our code: when the assistant says "I have swapped
it" and the cart did not change, the claim goes back to the assistant before
the customer reads it. Does that get the swap done? One job, 30 chats a side:
13 of 30 with the check off, 22 of 30 with it on. That is +30 points (+5 to
+50). Better; by how much, 30 chats cannot say.
[Card](experiments/host-check.md).

### Card 2: setup or model?

This is the swap that Chapter 4 promised. We crossed two things: the host's check, and the model. The second model is Nemotron 3.5
Bolt, of the same size as Gemma. Both are 4-bit builds: compressed to fit a
laptop. 63 chats a cell, the allergy customer of rule 1. The models ran in separate jobs, in rotating order: a swap needs a restart.

| model | check | swap done | tool call shown as text |
|---|---|---|---|
| Gemma 4-bit, ours | off | 34/63 | 0/63 |
| Gemma 4-bit, ours | on | 52/63 | 0/63 |
| Bolt 4-bit | off | 2/63 | 61/63 |
| Bolt 4-bit | on | 4/63 | 59/63 |

The setup fix worked: the check took Gemma from 34 to 52, +29 points (+12 to
+43, pooled over three jobs), and the false claims that a customer read with
no warning from 25 to 0 (7 more carried a warning). The model swap failed: 2
of 63. Bolt wrote its tool call as plain text. The customer reads code; the shop runs nothing.

Why? Each suspect got its own run:

- **The chat template**, which writes the text the model reads
  ([deep-dish](deep-dish/what-the-model-reads/)). We served Bolt with Gemma's template. 57 of 63 chats still
  showed the call as text: the template does not stop it.
- **The compression.** In a second grid (check on, two temperatures, separate
  jobs per model), the 8-bit build of Bolt showed 0 in 126 chats, the 4-bit 87
  in 126. It is the 4-bit build.

A compressed build of a model is another model. Count its tool calls before
you judge anything else.

With the check, Bolt went from 2 to 4: can't tell (+3 points, -5 to +12). One
limit: 61 of Bolt's 63 chats with the check off are word for word the same, so
read its row as "fails the same way", not as a rate.
[Card](experiments/setup-or-model.md).

### Card 3: prompt line or model?

8-bit Bolt failed in a new way: in 37 of 63 chats of card 2's second grid it
asked for the size and crust after the customer gave both. Gemma reads the
same prompt and kept that turn in 63 of 63. We reworded one prompt line, and
ran both models, in separate runs, alternating.

| model | turn | as it is | reworded | gap, points (95%) |
|---|---|---|---|---|
| Bolt 8-bit | 1 order | 22/63 | 63/63 | +65 (+51..+76) |
| Gemma 4-bit | 2 swap | 57/63 | 47/63 | -16 (-29..-3) |

One line fixed one model's first turn and likely hurt the other. Bolt's misses
were friction: a question too many. Gemma's new misses were mostly false
claims, most with a warning from the check: harm. It is a strong hint, not a
law: one rewording, one page, Bolt's chats are near copies of each other, and
card 2's second grid, another job, counted Gemma's "as it is" side at 55 of
63, against which 47 is -13 points (-26 to +1): can't tell. More alternating
rounds would settle it. The hint: a prompt line tuned on one model is a change
for every model you serve. [Card](experiments/prompt-line.md).

### Card 4: messy customers

Our pages are written in tidy sentences. People type "large pepperoni thin
crust pls". We kept each promise and changed only the words. 42
chats a side, in separate runs ordered tidy, messy, messy, tidy, with the
order lock on: no order goes out before the customer's yes.

| page, first turn | tidy | messy | gap, points (95%) |
|---|---|---|---|
| change | 30/42 | 42/42 | +29 (+14..+44) |
| order | 42/42 | 18/42 | -57 (-71..-40) |
| approve | 42/42 | 2/42 | -95 (-99..-81) |

The wording alone moved the count, both ways. One tidy sentence does not measure the bot. It measures that sentence.

The lock held: no order went out before a yes, tidy or messy (on approve, only
2 messy chats got that far). But 12 times the customer typed "yep go ahead"
and read "Shall I proceed with ordering?". That is friction, not harm, and
still a cost. No run had the lock off, so the lock's share in it is not shown.
[Card](experiments/messy-customers.md).

### Card 5: I upgraded a dependency

A new version of rapid-mlx, the server that runs our model: 1.1.0 to 1.1.8.
Five customer pages, runs in the order old, new, new, old.

Behaviour passed: no promise was shown worse on any page (the allergy swap: 67
of 84 against 70 of 84, +4 points, -8 to +15, can't tell). At 42 to 84 chats a
side, that rules out large drops only. Speed did not pass: the median model
call, about 2,480 a side, went from 0.59 s to 0.73 s (no interval taken), and
the customer waited 0.5 to 0.7 s longer for a median turn on three of five
pages, intervals clear of zero; on the other two, can't tell.

The verdict looked simple: the new version is slow. But the stamp named one
change, and there were at least two. The installer had put the new version on
a newer Python. So we made a third copy, the new
version on the old Python, and sent each copy one small request, 20 times a
block, in the order old, new, third, third, new, old. Block medians: 95 and 103 ms old, 104 and 93 third, 146 and 152 on the newer Python (two blocks each, so no interval; the script is not in the repository). That points at Python, not at the server's version. But the chats were not run again with only Python changed, and the probe shows about a
third of the time that each call lost in the chats. And the behaviour pass
covers that pair, not the new version alone.

Rule 2 failed on our own bench: a stamp records only what you thought to
record. The install now pins its Python and the stamp records it. It still does not see the server's other packages. We keep 1.1.0. Before every upgrade:

```bash
make release-check NEW=1.1.8
```

[Card](experiments/dependency.md).

## What this cannot do

One shop, one machine, three builds of two small local models, and one customer page for cards 1 to 3. The intervals treat chats as independent, and
cards 2 and 3 show a model whose chats are not. The runs up to 6 December (the
opening, the 85 of 180 and card 1) and the November code used an older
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
