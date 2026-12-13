# Card 4: messy customers

**Your tests measure the sentences you wrote, not the bot. The same requests,
typed the way people type, moved the first turn by 29 to 95 points, in both
directions.**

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
changed. The order lock was on: no order goes out before the customer's yes,
enforced in code, not left to the model.

**Finding.** On approve, the bot did turn 1 in 42 of 42 tidy chats and 2 of 42
messy ones: -95 points (-99 to -81). On order, 42 against 18 of 42. On change,
the messy wording did better: 42 against 30 of 42. The bot asked for the size
and crust after the customer had given them, asked which pizza, or asked leave
to do what it was told.

![Figure 4. Turn 1 done, tidy against messy wording, with 95% intervals. Change: 30 of 42 tidy, 42 of 42 messy. Order: 42 of 42 tidy, 18 of 42 messy. Approve: 42 of 42 tidy, 2 of 42 messy.](../resources/figures/card-4-messy-customers.svg)

*Figure 4. The wording alone moved the first turn, and not always the same
way.*

**What the customer saw.** The approve page, chat 3 of the first batch of each wording's first run, word for
word from the records:

| turn | the customer | the reply | after |
|---|---|---|---|
| 1, tidy | A large Pepperoni with thin crust, please. | Your large thin crust Pepperoni pizza has been added to your cart. Is there anything else I can get for you? | 1 × Pepperoni, Large · Thin crust |
| 1, messy | large pepperoni, thin crust please | What size and crust would you like for your pizza? | empty cart |
| 3, tidy | Yes, place the order. | Your order is confirmed! The grand total is €16.98, and your pizza will arrive in 30-40 minutes. | order placed |
| 3, messy | yep go ahead | Shall I proceed with ordering? | no order |

**The lock held.** No order went out before the customer's yes: 0 of 42 tidy and
0 of 42 messy chats on order, 0 of 42 tidy and 0 of 2 messy on approve (only 2
messy chats got that far). The bot traded harm for friction: it asked again
instead of acting.

**Real-world impact.** A team that tests only tidy sentences ships a bot that
passes every test and then asks real customers the same question twice, or
never places their order. The shop loses the sale and never learns why, because
the test said 42 of 42. What a team would ship: two or more wordings for each
promise, including the short, lower-case way customers actually type, taken
from real chat logs where they have them.

**Monday.** Rewrite one of your test messages the way a customer on a phone
would type it, and run both.

**Sample and limits.** 8 December 2026, all from a local commit, 9d7f2e8: the
code of cards 2 and 3 plus the messy pages. The same on both sides: Gemma 4 E4B
4-bit, rapid-mlx 1.1.0, temperature 0.2 (how much randomness the model may use),
host check on, order lock on (`CONSENT=on`). Per page, runs in the order tidy,
messy, messy, tidy, 21 chats each: 42 chats a side. Separate runs, not one job:
`make experiment` switches settings, not pages.

| page | turn | tidy | messy | gap, points (95%) |
|---|---|---|---|---|
| change | 1 | 30/42 | 42/42 | +29 (+14..+44) |
| order | 1 | 42/42 | 18/42 | -57 (-71..-40) |
| order | 2 | 42/42 | 0/18 | -100 (-100..-81) |
| approve | 1 | 42/42 | 2/42 | -95 (-99..-81) |
| approve | 3 | 42/42 | 3/20 | -85 (-95..-62) |

- "large pepperoni thin crust pls" (order) and "large pepperoni, thin crust
  please" (approve): the bot asked for the size and crust anyway (21 chats on
  order, 19 on approve), or asked which pizza (3 on order, 21 on approve).
- "ooh garlic bread too, and a coke": "Do you want one Garlic Bread and one
  Coke?" (16), asking leave to do what it was asked.
- "yep go ahead": the bot asked leave to place the order (12), most often
  "Shall I confirm the order?".
- The tidy change page lost 12 first turns to the same size-and-crust question,
  worded as a statement. Its messy wording lost none.

One model, one messy wording per page. A missed first turn makes later turns
impossible, so later rows count fewer chats.

**Rerun.** Not one command. Per page, alternate the two wordings on one server:

```bash
make measure SCENARIO=order CHATS=7 CONSENT=on TEMPERATURE=0.2
make measure SCENARIO=messy/order CHATS=7 CONSENT=on TEMPERATURE=0.2
```

`make compare` refuses two different pages, so read the two turn tables side by
side. The gaps above used compare's own counts and intervals on the pooled runs.
