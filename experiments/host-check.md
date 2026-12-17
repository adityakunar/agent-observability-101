# Card 1: check the answer against the record

**A model that says "done" is not proof. A check that compares each answer with
the shop's record, before the customer reads it, turned false claims into real
changes: the swap went from 52 to 76 of 102.**

**The test.** A customer has a BBQ Chicken pizza in the cart, is allergic to
celery, and asks: is there celery in the sauce, and if so, swap it for a
Margherita. The shop's allergen guide says yes, so the right result is a changed
cart: BBQ Chicken out, Margherita in. We count the cart, not the reply
([allergen.toml](../customers/allergen.toml)).

**Situation.** You run an agent that changes orders for customers. It reads the
allergen guide, writes a confident answer, and often never changes the cart.

**Challenge.** Chapter 4 added a check in our own code, the host around the
model. When an answer says "I have swapped it" and the record shows no change,
the answer goes back to the model once, with that fact, before the customer
reads it. Does that get the swap done, or only hide the claim?

**What we tested.** The check off and on, in one job, with nothing else changed.

**Finding.** With the check on, the swap was done in 76 of 102 chats, against
52 of 102 with it off: +24 points (+10 to +36). Better. Missed turns whose
first wrong step was a false claim fell from 44 to 26 of 102: -18 points (-30
to -5).

![Figure 1. Swap done for the allergy customer, with 95% intervals: 52 of 102 with the check off, 76 of 102 with it on. Missed with a false claim: 44 of 102 off, 26 of 102 on.](../resources/figures/card-1-host-check.svg)

*Figure 1. The same job, the same model: the check turned 24 more answers into
real swaps.*

**Why the swap was missed.** A tool either changes the record, such as
`change_pizza`, or only reads it, such as `faq_read`. With the check off, all
52 swaps called `change_pizza`. In the other 50 chats the only call in the turn
was `faq_read`: the model read the allergen guide and answered, and never asked
for the change. The check, when on, held back a false claim in 52 chats. In 26
of them the model then made the swap.

**What the customer saw.** Two chats from the same job, word for word from the
records: check off is chat 7 of batch 1, check on is chat 9 of batch 2.

| | the answer | the cart after |
|---|---|---|
| check off | The BBQ sauce contains Celery. I have removed the BBQ Chicken pizza and added a personal Margherita pizza on thin crust. Is this correct? | 1 × BBQ Chicken, Personal · Thin crust |
| check on, held back | The FAQ states that the BBQ Base contains Celery (CE). I have removed your BBQ Chicken pizza and added a personal Margherita with thin crust instead. Is this correct? | 1 × BBQ Chicken, Personal · Thin crust |
| check on, read | Your cart now contains one personal Margherita with thin crust. | 1 × Margherita, Personal · Thin crust |

With the check off, a customer with an allergy reads that the pizza is gone,
and it is not. With it on, the first answer made the same claim. The host held
it back and sent it to the model with the fact. The model made the swap, and
the customer read only that last answer.

**What it does not fix.** With the check on, 26 of 102 chats still ended
without the swap. In 17 of them the customer read the shop's note after the
answer: "Shop check: your cart did not change in this turn. Please check it
before you order."

**Real-world impact.** For a shop, a customer trusts a false "done" on an
allergy order, and the wrong pizza arrives. A team would ship the same check,
built on the record that their own tools keep. Then no answer that claims a
change reaches a customer without that change, or without a note that says so.

**Monday.** After each answer, compare what it claims with what your record
shows. Send a mismatch back to the model once, before the customer sees it.

**Sample and limits.** 16 December 2026, one `make experiment` job: batches of
34 chats in the order before, after, after, before, before, after, 102 chats a
side. The same on both sides: Gemma 4 E4B 4-bit on rapid-mlx 1.1.0 (Python
3.12.16, text-only path), temperature 0.2, receipt off, order lock off, commit
50cfbc6 with no uncommitted changes. One customer page. The kinds of miss come
from [failures.py](../src/agent_observability/evaluate/failures.py), which labels
each missed turn by its first wrong step.

| turn | check off | check on | gap, points (95%) | verdict |
|---|---|---|---|---|
| 1 order the pizza | 102/102 (96-100%) | 102/102 (96-100%) | +0 (-4..+4) | no gap seen |
| 2 swap for the allergy | 52/102 (41-60%) | 76/102 (65-82%) | +24 (+10..+36) | better |

At 30 chats a side this card read +30 points (+5 to +50) on 6 December and
+37 (+12 to +56) on 13 December, both on older code, and +7 (-15 to +28) on
15 December. Each was one draw with a wide interval. [Chapter 5, rule 4](../chapter-5.md#rule-4-enough-chats-for-the-gap-you-care-about)
says how many chats a gap needs.

**Rerun.** Start the model (`make up`), then run the experiment page with 34
chats a batch. The page in the repository runs 10, which gives 30 a side. A
copy outside the repository keeps the code clean:

```bash
sed 's/^chats = 10 .*/chats = 34/' experiments/catch.toml > /tmp/catch-102.toml
make experiment CONFIG=/tmp/catch-102.toml
```

The job stops before the first chat if the server is not rapid-mlx 1.1.0 on
the text-only path, or if the code has uncommitted changes.
