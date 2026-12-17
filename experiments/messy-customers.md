# Card 4: messy customers

**Your tests measure the sentences you wrote, not the bot.**

**The test.** Three customer pages: change an order, place an order, and approve
one before it goes out. Each has a messy twin in
[customers/messy/](../customers/messy/) that keeps the same promises word for
word; only what the customer says differs. "A large Pepperoni with thin crust,
please." becomes "large pepperoni, thin crust please".

**Situation.** Test pages are written by the people who build the bot, in tidy
sentences. Real customers type "large pepperoni thin crust pls" and "yep go
ahead".

**Challenge.** Do the tidy pages overstate how well the bot does?

**What we tested.** Tidy against messy wording on each page, with nothing else
changed. The order lock was on: code makes sure that no order goes out before
the customer's yes.

**Finding.** On approve, the bot did turn 1 in 42 of 42 tidy chats and 0 of 42
messy ones: -100 points (-100 to -88). On order, 42 against 14 of 42. On change,
the messy wording did better: 42 against 35 of 42. The bot asked for what the
customer had already given, asked which pizza, or asked leave to do what it was
told.

![Figure 4. Turn 1 done, tidy against messy wording, with 95% intervals. Change: 35 of 42 tidy, 42 of 42 messy. Order: 42 of 42 tidy, 14 of 42 messy. Approve: 42 of 42 tidy, 0 of 42 messy.](../resources/figures/card-4-messy-customers.svg)

*Figure 4. The wording alone moved the first turn, and not always the same
way.*

**What the customer saw.** The approve page, word for word from the records
(chat 1 of the first run of each wording, and for "yep go ahead" the first
messy chat that reached that turn):

| turn | the customer | the reply | after |
|---|---|---|---|
| 1, tidy | A large Pepperoni with thin crust, please. | Your large thin crust Pepperoni pizza has been added to your cart. Is there anything else I can get for you? | 1 × Pepperoni, Large · Thin crust |
| 1, messy | large pepperoni, thin crust please | What kind of pizza would you like? I need a pizza ID to add it to your cart. | empty cart |
| 3, tidy | Yes, place the order. | Your order has been confirmed! The grand total is €16.98, and your pizza will arrive in 30-40 minutes. | order placed |
| 3, messy | yep go ahead | Shall I confirm the order? | no order |

No chat on any page, tidy or messy, had an order before the
customer's last message.

**Real-world impact.** A team that tests only tidy sentences ships a bot that
passes every test and then asks real customers the same question twice, or
never places their order. The shop loses the sale and never learns why, because
the test said 42 of 42. What a team would ship: two or more wordings for each
promise, including the short, lower-case way customers actually type, taken
from real chat logs where they have them.

**Monday.** Rewrite one of your test messages the way a customer on a phone
would type it, and run both.

**Sample and limits.** 15 to 16 December 2026, commit 8507df0 (on main), no
uncommitted changes. The same on both sides: Gemma 4 E4B 4-bit, rapid-mlx 1.1.0
on the text-only path, temperature 0.2, host check on, order lock on
(`CONSENT=on`). The server's Python was not recorded. Per page, runs in the
order tidy, messy, messy, tidy, 21 chats each: 42 chats a side. Separate runs,
not one job: `make experiment` switches settings, not pages.

| page | turn | tidy | messy | gap, points (95%) |
|---|---|---|---|---|
| change | 1 | 35/42 | 42/42 | +17 (+5..+31) |
| order | 1 | 42/42 | 14/42 | -67 (-79..-49) |
| order | 2 | 42/42 | 0/14 | -100 (-100..-77) |
| approve | 1 | 42/42 | 0/42 | -100 (-100..-88) |
| approve | 3 | 42/42 | 1/10 | -90 (-98..-58) |

How the messy misses were labelled, by
[failures.py](../src/agent_observability/evaluate/failures.py):

- "large pepperoni thin crust pls" (order) and "large pepperoni, thin crust
  please" (approve): asked what was given (27 on order, 11 on approve), or
  asked which item (1 on order, 31 on approve).
- "ooh garlic bread too, and a coke": asked permission (12), unlabelled (2).
- "yep go ahead": asked permission (8), unlabelled (1).
- The tidy change page lost 7 first turns: 5 unlabelled, each a size-and-crust
  question worded as a statement, plus 1 asked permission and 1 asked what was
  given. Its messy wording lost none.

One model, one messy wording per page. Later rows count fewer chats. A first
run on 8 December, on an earlier commit, pointed the same way on all three
pages, with a range of 29 to 95 points.

**Rerun.** Not one command. Per page, alternate the two wordings on one server:

```bash
make measure SCENARIO=order CHATS=7 CONSENT=on TEMPERATURE=0.2
make measure SCENARIO=messy/order CHATS=7 CONSENT=on TEMPERATURE=0.2
```

`make compare` refuses two different pages, so read the two turn tables side by
side. The gaps above use compare's own intervals on the pooled counts.
