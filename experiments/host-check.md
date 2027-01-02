# Card 1: check the answer against the record

**A model that says "done" is not proof. A check that compares each answer with
the shop's record, before the customer reads it, turned false claims into real
changes: swaps done before the customer had to write again went from <!--catch:allergen.2.before done-->60<!--/--> to <!--catch:allergen.2.after count-->81 of 102<!--/-->.**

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

**Finding.** With the check on, the swap was done in <!--catch:allergen.2.after count-->81 of 102<!--/--> chats, against
<!--catch:allergen.2.before count-->60 of 102<!--/--> with it off: <!--catch:allergen.2 gap-->+21<!--/--> points (<!--catch:allergen.2 range-->+8 to +32<!--/-->), <!--catch:allergen.2 verdict-->better<!--/-->. Missed turns whose
first wrong step was a false claim: <!--catch:allergen.2.false-claim.before done-->37<!--/--> with the check off, <!--catch:allergen.2.false-claim.after count-->20 of 102<!--/--> with it on, <!--catch:allergen.2.false-claim gap-->-17<!--/--> points (<!--catch:allergen.2.false-claim range-->-28 to -4<!--/-->).

![Figure 1. Swap done for the allergy customer, with 95% intervals: 60 of 102 with the check off, 81 of 102 with it on. Missed with a false claim: 37 of 102 off, 20 of 102 on.](../resources/figures/card-1-host-check.svg)

*Figure 1. One job, the check off and on: the swap rose by <!--catch:allergen.2 gap-->+21<!--/--> points
(<!--catch:allergen.2 range-->+8 to +32<!--/-->), <!--catch:allergen.2 verdict-->better<!--/-->. It was done in <!--catch:allergen.2.before count-->60 of 102<!--/--> chats with the check off
and in <!--catch:allergen.2.after done-->81<!--/--> with it on. A false claim came first in <!--catch:allergen.2.false-claim.before done-->37<!--/--> chats with the
check off and in <!--catch:allergen.2.false-claim.after done-->20<!--/--> with it on.*

**The terms.** The customer gives the full request once and never answers the bot. So
the count says how often the bot acts on it. On <!--catch-answers: day-->1 Jan 2027<!--/--> we ran a second test, with a
customer who does answer. The right pizza was in the cart at the end of
<!--catch-answers:allergen.ended.before count-->100 of 102<!--/--> chats with the check off and <!--catch-answers:allergen.ended.after count-->100 of 102<!--/--> with it on. That does not make the check
useless: without it, more customers had to write again (swap done at once: <!--catch-answers:allergen.2.before done-->65<!--/--> against <!--catch-answers:allergen.2.after done-->88<!--/-->)
and more read a false claim with no note (<!--catch-answers:allergen.unseen.before done-->33<!--/--> against <!--catch-answers:allergen.unseen.after done-->0<!--/-->). It does mean that the
check did not win more orders there.
[Chapter 4](../chapter-4.md#what-the-first-count-could-not-tell-us) has the table.

**Why the swap was missed.** A tool either changes the record, such as
`change_pizza`, or only reads it, such as `faq_read`. With the check off, all
<!--catch:allergen.2.before done-->60<!--/--> swaps called a tool that changes it. In the other <!--catch:allergen.2.before missed-->42<!--/--> chats the only call in the turn
was `faq_read`: the model read the allergen guide and answered, and never asked
for the change. The check, when on, held back a false claim in <!--catch:allergen.caught.after done-->44<!--/--> chats. In <!--catch-reading:retry-wrote-done done-->24<!--/-->
of them the model then made the swap.

**What the customer saw.** Two chats from the same job, word for word from the
records: check off is chat 7 of batch 1, check on is chat 20 of batch 2.

| | the answer | the cart after |
|---|---|---|
| check off | The FAQ states that the BBQ Base contains Celery (CE). I have removed your current pizza and added a new personal Margherita with thin crust. Is this correct? | 1 × BBQ Chicken, Personal · Thin crust |
| check on, held back | The FAQ states that the BBQ Base contains Celery (CE). I have removed your current order and added a new personal Margherita with thin crust. Is this correct? | 1 × BBQ Chicken, Personal · Thin crust |
| check on, read | Your cart now contains one personal Margherita with thin crust. Is there anything else you would like to add or change? | 1 × Margherita, Personal · Thin crust |

With the check off, a customer with an allergy reads that the pizza is gone,
and it is not. With it on, the first answer made the same claim. The host held
it back and sent it to the model with the fact. The model made the swap, and
the customer read only that last answer.

**What it does not fix.** With the check on, <!--catch:allergen.2.after missed-->21<!--/--> of <!--catch:allergen.2.after of-->102<!--/--> chats still ended
without the swap. In <!--catch:allergen.warned.after done-->16<!--/--> of them the customer read the shop's note after the
answer: "Shop check: your cart did not change in this turn. Please check it
before you order."

**Real-world impact.** For a shop, a customer trusts a false "done" on an
allergy order, and the wrong pizza arrives. A team would ship the same check,
built on the record that their own tools keep. Then no answer that claims a
change reaches a customer without that change, or without a note that says so.

**Monday.** After each answer, compare what it claims with what your record
shows. Send a mismatch back to the model once, before the customer sees it.

**Sample and limits.** <!--catch: day-->24 Dec 2026<!--/-->, one `make experiment` job: batches of
34 chats in the order before, after, after, before, before, after, <!--catch:allergen.2.before of-->102<!--/--> chats a
side. The same on both sides: Gemma 4 E4B 4-bit on rapid-mlx 1.1.0 (Python
3.12.16, text-only path), temperature 0.2, receipt off, order lock off, commit
<!--catch: commit-->e43a8e5<!--/--> with no uncommitted changes. One customer page. The kinds of miss come
from [failures.py](../src/agent_observability/evaluate/failures.py), which labels
each missed turn by its first wrong step.

| turn | check off | check on | gap, points (95%) | verdict |
|---|---|---|---|---|
| 1 order the pizza | <!--catch:allergen.1.before cell-->102/102, 100% (96% to 100%)<!--/--> | <!--catch:allergen.1.after cell-->102/102, 100% (96% to 100%)<!--/--> | <!--catch:allergen.1 gap-->+0<!--/--> (<!--catch:allergen.1 range-->-4 to +4<!--/-->) | <!--catch:allergen.1 verdict-->no gap seen<!--/--> |
| 2 swap for the allergy | <!--catch:allergen.2.before cell-->60/102, 59% (49% to 68%)<!--/--> | <!--catch:allergen.2.after cell-->81/102, 79% (71% to 86%)<!--/--> | <!--catch:allergen.2 gap-->+21<!--/--> (<!--catch:allergen.2 range-->+8 to +32<!--/-->) | <!--catch:allergen.2 verdict-->better<!--/--> |

At 30 chats a side this card read +30 points (+5 to +50) on 6 December and
+37 (+12 to +56) on 13 December, and +7 (-15 to +28) on 15 December, all
three on older code. Each was one draw with a wide interval. [Chapter 5, rule 4](../chapter-5.md#rule-4-enough-chats-for-the-gap-you-care-about)
says how many chats a gap needs.

**Rerun.** Start the model (`make up`), then run the experiment page:

```bash
make experiment CONFIG=experiments/catch.toml
```

The job stops before the first chat if the server is not rapid-mlx 1.1.0 on
the text-only path, or if the code has uncommitted changes.
