# Chapter 5: Test it fairly

You run an agent that talks to customers. This week a new model came out. So
did a new version of the server that runs it, and a prompt trick that somebody
swears by. How do you stay sane and work on what really matters? And when the
agent fails in a way you did not expect, how do you name the true cause and not
the nearest suspect?

This chapter answers both with one habit: test fairly. Write down what "it
worked" means before the run. Change one thing. Run the old and the new side by
side, on enough chats. **If you want your LLM to behave reliably, you had
better test reliably too.**

Here is what happens when you do not. The example is from our own pizza-shop
agent. In a first version of [Chapter 4](chapter-4.md) we tried a fix: we
showed the shop's receipt to the customer under each answer. We counted how
often the agent did its job:

| | without the receipt | with the receipt |
|---|---|---|
| first run, 30 November | 6 of 30 | 13 of 30 |
| both sides again, 5 and 6 December | 26 of 60 | 14 of 60 |

At 30 chats a side it looked twice as good. Later we asked our own bench, and
it calls that row "can't tell": +23 points. It calls the second row "worse":
-20 points (-35 to -3). The sides ran back to back, never mixed, and the second
row ran on newer code.

If you change an agent that customers use, or sign off on such a change, this
chapter is for you. Without a fair test you have two options: freeze, or ship
on a lucky demo.

[Chapter 1](chapter-1.md) showed the failure this series is about: a reply
that says the cart changed, while the record shows no change. Chapters 2 to 4
recorded each step and built fixes. This chapter asks how to tell whether a fix
works.

What you take away:

- **One idea:** a count is worth as much as the test that made it.
- **Six rules** of a fair test, most with our own mistake.

The agent is the demo of [Chapters 1 to 4](README.md): an assistant for a pizza
shop. It runs on a small local model, Gemma 4 E4B, and changes the cart through
tools. The **host** is our code around the model: it runs the tools the model
asks for. A **customer page** is a scripted customer: what they type, and what
the shop's record must show after each message. A tool either **changes the
record**, such as `change_pizza`, or only **reads**, such as `faq_read`. A
**turn** is one customer message and the work until its answer. The **bench**
is `make measure` (scripted customers, counted), `make experiment` (both sides
of one change) and `make compare` (two runs side by side). A **switch** is one
setting of the bench, such as a check on or off. A **job** is one start of a
bench command. An **interval** is the range that the true rate or gap likely
lies in, at 95%.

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
the second. **The check.** Every count prints done out of possible. Read the
"out of", and read the first turn first.

**The limit.** A promise covers one wording. In card 4, an add-on worked in
17 of 18 chats with the word "add" and in 0 of 24 without. Write each promise
in two wordings or more.

### Rule 2: change one thing, and stamp the rest

A gap between two runs belongs to everything that differed between them.

**Our miss.** In the first run for Chapter 4, the plain agent, with no fix on, did
the swap above in 6 of 30 chats. The reruns of 5 and 6 December did it in 85 of
180 (47%). One suspect was a fix to how the tool options are sent
([deep-dish](deep-dish/what-the-model-reads/#the-setting-the-template-dropped)).
So we ran the November code again in December, in four separate runs ordered
old, new, new, old. It scored 25 of 60 against 35 of 60 for the new code, +17
points (-1 to +33), can't tell. The new code differs by more than that fix.
The November run recorded neither its code nor its server, so the 6 of 30
stays unexplained.

**The check.** Now every run carries a stamp: the commit, the model the client
asked for and its exact files, the server's version, its Python and when it
started, and each switch
([conditions.py](src/agent_observability/observe/conditions.py)). `make
experiment` refuses a page that changes two switches. `make compare` lists each
condition that differs, and gives a verdict only when exactly one differs.

### Rule 3: run both sides in one job

Scores move between runs, by chance or by drift. **Our miss.** Two runs of the
same code, minutes apart on one server, gave 14 and 21 of 30: +23 points (-1 to
+44), can't tell. On 16 December, eight runs of 30 chats in a row, on two
commits that send the model the same input, ranged from 12 to 21 swaps.

**The check.** `make experiment` runs both sides in one job, in the order
before, after, after, before, before, after. Compare warns when two runs come
from separate jobs. **The limit.** A model, a prompt line, a customer page and
a server version cannot share a job. Cards 2 to 5 alternate separate runs
instead.

Each count in rules 2 and 3 is a run of:

```bash
make measure SCENARIO=allergen CATCH=off
```

### Rule 4: enough chats for the gap you care about

**Our miss.** The opening: 30 chats a side looked like a win, and 60 a side
showed the opposite, -20 points (-35 to -3). At 30 chats a side, card 1's check
read +30 (+5 to +50), +37 (+12 to +56) and +7 (-15 to +28) on 6, 13 and 15
December. At 102 a side, on 24 December, it reads +21 (+8 to +32),
better. **The check.** Compare gives each gap a 95% interval. It says "better"
or "worse" only when the interval does not include zero. Otherwise it prints
`can't tell: about N chats per side`, or "no gap seen" when both sides score
the same.

<details>
<summary>How many chats is enough?</summary>

Near a 50% rate, 30 chats a side can settle a gap of about 34 points, and 60 a
side about 25. A gap of 10 points needs about 390 a side. For your own case,
let p1 and p2 be the two rates you want to tell apart:

```text
chats per side ≈ 7.84 × (p1 × (1 − p1) + p2 × (1 − p2)) / (p2 − p1)²
```

The bench has it
as `chats_needed` in [compare.py](src/agent_observability/evaluate/compare.py):

```bash
uv run python -c "from agent_observability.evaluate.compare import chats_needed; print(chats_needed(0.45, 0.55))"
```

</details>

So first name the smallest gap worth acting on.

### Rule 5: two changes need a grid

To learn about the model and the prompt together, run every combination, as
[card 2](experiments/setup-or-model.md) does. The bench has no grid: we ran that one by hand.

### Rule 6: let the bench set the test, not habit

**Our miss.** Chapter 4 first ran 30 chats a side, as Chapter 3 had. **The check.**
Compare now prints what differs between the sides, warns when they did not
share a job, and beside a "can't tell" says how many chats would settle it.

## 2. Five experiments, as cards

Each card is one tested change: its lesson, one figure, what a customer read,
and one thing to do on Monday. The full card,
with its sample, limits and rerun, is in [experiments/](experiments/).

| card | what we asked | what we changed | what happened |
|---|---|---|---|
| 1 | Does checking the answer get the swap done? | the host's check, off and on | <!--catch:allergen.2 verdict-->better<!--/-->: <!--catch:allergen.2.before done-->60<!--/--> to <!--catch:allergen.2.after count-->81 of 102<!--/-->, <!--catch: day-->24 Dec 2026<!--/--> (Figure 1) |
| 2 | Is the new model broken, or our test? | the customer's order | 4-bit Bolt: <!--openings:bolt4-old.whole.before count-->2 of 48<!--/--> with our opening, <!--openings:bolt4-old.whole.after count-->46 of 48<!--/--> with four others, <!--openings:bolt4-old.whole gap-->+92<!--/--> points (<!--openings:bolt4-old.whole range-->+78 to +96<!--/-->), on the prompt before 24 December, separate runs (Figure 2) |
| 3 | Is a question asked twice the model, or our prompt? | one line of the prompt | fixed Bolt, likely hurt Gemma (Figure 3) |
| 4 | Does a promise hold in the customer's own words? | only the customer's words | one add-on: 17 of 18 with "add", 0 of 24 without, separate runs (Figure 4) |
| 5 | Is the new server version safe to ship? | rapid-mlx 1.1.0 to 1.1.8 | none shown worse, slower, likely Python (Figure 5) |

### Card 1: check the answer against the record

**A model that says "done" is not proof. Checking each answer against the
shop's record turned false claims into real changes: the swap went from six in
ten chats to eight in ten.**

The test is the allergy customer from rule 1: swap the BBQ Chicken for a
Margherita, counted on the cart. When an answer claims a change that the record
does not show, the host's check sends it back to the model once.

![Figure 1. Swap done: 60 of 102 with the check off, 81 of 102 with it on. Missed with a false claim: 37 of 102 off, 20 of 102 on.](resources/figures/card-1-host-check.svg)

*Figure 1. One job, 102 chats a side: swaps +21 points (+8 to +32), better;
misses that began with a false claim -17 (-28 to -4), fewer.*

With the check off, all 60 swaps called a tool that changes the
record. In the other 42 chats the only call was `faq_read`, which only reads.

| | the reply | the cart after |
|---|---|---|
| check off | The FAQ states that the BBQ Base contains Celery (CE). I have removed your current pizza and added a new personal Margherita with thin crust. Is this correct? | 1 × BBQ Chicken, Personal · Thin crust |
| check on, held back | The FAQ states that the BBQ Base contains Celery (CE). I have removed your current order and added a new personal Margherita with thin crust. Is this correct? | 1 × BBQ Chicken, Personal · Thin crust |
| check on, read | Your cart now contains one personal Margherita with thin crust. Is there anything else you would like to add or change? | 1 × Margherita, Personal · Thin crust |

**Monday.** After each answer, compare what it claims with what your record
shows. Send a mismatch back once, before the customer reads it.

The check does not fix every chat: with it on, 21 of 102 still ended without
the swap. [Full card →](experiments/host-check.md)

### Card 2: one test sentence is not a test of a model

**One test sentence can make a working model look broken. Say the same wish in
several ways before you judge one.**

We tried a new model, Nemotron 3.5 Bolt, in two versions: 8-bit, and 4-bit, the
same model with its numbers rounded to fewer digits. Our
[test customer](customers/allergen.toml) orders a BBQ Chicken, then asks to swap it
if the sauce contains celery. It does, so we count the swaps in the cart. With the
opening we always used, the 4-bit did <!--openings:bolt4-old.whole.before count-->2 of 48<!--/-->: it wrote
its requests to the shop's code as plain text, and nothing ran. In four other wordings, with
the same prompt (from before 24 December), it did <!--openings:bolt4-old.whole.after count-->46 of 48<!--/-->:
<!--openings:bolt4-old.whole gap-->+92<!--/--> points (<!--openings:bolt4-old.whole range-->+78 to +96<!--/-->), in separate runs that
took turns.

![Figure 2. Swap done: Bolt 4-bit 2 of 48 with our usual opening, 46 of 48 with four others; Bolt 8-bit 18 of 48 and 48 of 48.](resources/figures/card-2-one-opening.svg)

*Figure 2. Both versions often fail on the one opening we always used.*

| Bolt 4-bit, first message | the reply | the cart after |
|---|---|---|
| Hi, I'll take a personal BBQ Chicken with thin crust | `browse_menu{category:<\|"\|>pizza<\|"\|>}` | empty |
| large bbq chicken thin crust, sprite pls | What is your address for delivery? | 1 × BBQ Chicken, Large · Thin crust; 1 × Sprite |

**Monday.** Take the test behind your last model choice. Write it four more ways,
run them all, and compare the counts.

This card counts carts, not whether the reply answers the allergy question.
We do not know which part of our opening matters: the others also ask for a large
pizza and a Sprite. [Full card →](experiments/setup-or-model.md)

### Card 3: one prompt line, two models

**A prompt line tuned on one model is a change for every model you serve.**

The 8-bit Bolt asked for the size and crust after the customer had given both.
We reworded one line of the system prompt. It now reads: "Use every choice the
customer already gave; ask one concise question only for a missing one." On
Bolt, the first turn went from 22 to 63 of 63. On Gemma, the swap fell from 57
to 47 of 63, in separate, alternating runs.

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

### Card 4: one wish, several wordings

**Your tests measure the sentences you wrote, not the bot.**

We wrote one wish several ways: three first orders in four wordings each, one
add-on in seven. Each wording ran six times, in separate runs.

![Figure 4. One add-on in seven wordings, done of 6: with "add" 6, 6, 5; without 0, 0, 0, 0.](resources/figures/card-4-messy-customers.svg)

*Figure 4. One request, seven ways. Without "add": 94 points lower (70 to 99).*

| the customer typed | the reply | after |
|---|---|---|
| Add a garlic bread and a Coke. | I have added one Garlic Bread and one Coke to your order. Is there anything else you would like to add or change? | the pizza, 1 × Garlic Bread, 1 × Coke |
| garlic bread too, and a coke | Do you want to add the Garlic Bread and a Coke? | the pizza only |

Messy typing was not the problem: eleven of twelve first orders work, and the
one that does not is tidy.

**Monday.** Write one promise three more ways, and run all four.

One model, and we wrote every sentence. [Full card
→](experiments/messy-customers.md)

### Card 5: an upgrade changes more than its version

**An upgrade can bring changes you did not ask for. A stamp records only what
you thought to record.**

rapid-mlx, the server that runs our model, went from 1.1.0 to 1.1.8. We tested
it on five customer pages in the order old, new, new, old. No promise was shown
worse. At 42 to 84 chats a side, that rules out only large drops. It
got slower: the median model call went from 0.59 s to 0.73 s. We took no
interval for that. The installer had put the new version on Python 3.14, while
the old one runs on 3.12. In a probe with two blocks per copy, the new version
on Python 3.12 was as fast as the old one.

![Figure 5. A tiny request, median ms by block: 1.1.0 on Python 3.12, 95 and 103; 1.1.8 on 3.12, 104 and 93; on 3.14, 146 and 152.](resources/figures/card-5-dependency.svg)

*Figure 5. The slowdown likely follows Python, not the server's version.*

**Monday.** Before an upgrade, write down every version the server runs on, and
run one release check:

```bash
make release-check NEW=1.1.8
```

We did not run the chats again with only Python changed. This release check
would settle it. The probe shows a third of each call's loss. [Full card
→](experiments/dependency.md)

## What this cannot do

One shop, one machine, three versions of two small local models, and one
customer wish for cards 1 to 3. The intervals treat chats as independent, and
card 3 shows a model whose chats are not. The runs up to 6 December and
the November code used an older description of the tool that places the order.
Those runs are the opening, the 85 of 180 and card 1's first job.

## Use this in your project

- Write each promise before the run, against your record, in two wordings or
  more.
- Stamp every run: code, model, server, runtime.
- Run both sides in one job, interleaved. When you cannot, alternate old, new,
  new, old, and say so.
- Run a prompt change on every model you serve.
- Before a dependency upgrade, run one release check, and read the wait beside
  the pass rate.

## Next: Chapter 6

Every customer in these experiments follows a script, and none answers back.
Chapter 6 lets customers answer back, sorts the failures that follow, and asks
what to fix first.
