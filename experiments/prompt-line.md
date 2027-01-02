# Card 3: one prompt line, three models

**One new line in a prompt can act on a different message in each model. Count
every model that reads it. We wrote ours for one model and one message, and it also
changed two models we were not looking at.**

**The test.** Two scripted customers. The [README's](../customers/readme.toml)
asks for three things at once: "A large pepperoni on thin crust, garlic bread and
a Coke. Apply the meal deal." The [allergen](../customers/allergen.toml) one
orders a BBQ Chicken pizza, says they are allergic to celery, and wants a
Margherita if the sauce contains it. We count the cart: all three items and the
deal after the first message (the README order), and the Margherita in place of the
BBQ Chicken (the allergy swap).

**Situation.** The system prompt, the standing instructions the model reads
before every chat, is the cheapest thing to change. On 24 December we changed one
line of ours ([prompt.py](../src/agent_observability/pizza/prompt.py)), to make
Gemma open the menu by itself ([why](../deep-dish/first-order/)):

- Before: *Browse before recommending or adding items; never invent menu facts or prices.*
- After: *Call browse_menu yourself before recommending or adding items; it gives
  the item IDs. Never ask the customer for an ID, and never invent menu facts or
  prices.*

An item ID is the shop's own code for a menu item.

**Challenge.** You fix the model in front of you. What does the same line do to
the other models that read that prompt?

**Solution.** Count every model on both prompts, before and after the change. We
did it on three: Gemma, and Nemotron 3.5 Bolt in an 8-bit and a 4-bit version. The
4-bit is the same model with its numbers rounded to fewer digits.

**Finding.** The line fixed Gemma's README order. On Bolt that order already worked.
There the line changed the allergy swap: from
<!--prompt-line:bolt4-swap.whole.before done-->3<!--/--> to <!--prompt-line:bolt4-swap.whole.after count-->53 of 54<!--/--> on the 4-bit, and from
<!--prompt-line:bolt8-swap.whole.before done-->21<!--/--> to <!--prompt-line:bolt8-swap.whole.after count-->54 of 54<!--/--> on the 8-bit. These are separate
runs that took turns. The table shows each gap with its 95% interval: the range the
true gap likely lies in.

**A better swap count is not always a better result for the customer.** On the 4-bit
the final cart was right in <!--prompt-line:bolt4-end.whole.before done-->5<!--/--> chats before the line and <!--prompt-line:bolt4-end.whole.after count-->53 of 54<!--/--> after. On the 8-bit
it was right in <!--prompt-line:bolt8-end.whole.before count-->54 of 54<!--/--> before and <!--prompt-line:bolt8-end.whole.after count-->54 of 54<!--/--> after. Before the
line, the 8-bit asked again for the size and crust in <!--prompt-line:bolt8-asked-again-before count-->33 of 54<!--/--> chats, so there was no
BBQ Chicken to swap. After the second message it added the Margherita. There the line
saved the customer a question, not an order.

Gemma's README order is part of both. Before the line, it mostly stopped on a
question, and our script never answers. On <!--answers-readme: day-->30 Dec 2026<!--/--> we played both prompts again with a
customer who does: the cart and the deal were right at the end in <!--answers-readme:readme.ended.before count-->25 of 30<!--/--> chats before the
line and <!--answers-readme:readme.ended.after count-->30 of 30<!--/--> after, <!--answers-readme:readme.ended gap-->+17<!--/--> points (<!--answers-readme:readme.ended range-->+2 to +34<!--/-->). In all five misses the model twice
returned an empty answer, and our customer had nothing to reply to. We did not test one
who tries again. So here the line did save orders, but far fewer than
<!--prompt-line:gemma-readme.whole gap-->+94<!--/--> points suggests.

We cannot tell whether the line moved Gemma's swap. A gain above 17 points or a drop
above 13 is ruled out. A gap as small as the one we saw needs about 7,000 chats a side
to settle. Two smaller runs from the day we wrote the line read the same way: Gemma
placed the README order in 0 and 17 of 17 chats, and with the host's checks off it did
the swap in 11 and 10 of 18. Their commit was not recorded
([conditions](../resources/conditions.md)).

| done, before → after | README order, first message | gap, points (95%) | allergy swap | gap, points (95%) |
|---|---|---|---|---|
| Gemma 4-bit | <!--prompt-line:gemma-readme.whole.before done-->1<!--/--> → <!--prompt-line:gemma-readme.whole.after count-->18 of 18<!--/--> | <!--prompt-line:gemma-readme.whole gap-->+94<!--/--> (<!--prompt-line:gemma-readme.whole range-->+68 to +99<!--/-->) | <!--prompt-line:gemma-swap.whole.before done-->43<!--/--> → <!--prompt-line:gemma-swap.whole.after count-->44 of 54<!--/--> | <!--prompt-line:gemma-swap.whole gap-->+2<!--/--> (<!--prompt-line:gemma-swap.whole range-->-13 to +17<!--/-->), can't tell |
| Bolt 4-bit | <!--prompt-line:bolt4-readme.whole.before done-->18<!--/--> → <!--prompt-line:bolt4-readme.whole.after count-->18 of 18<!--/--> | no gap seen | <!--prompt-line:bolt4-swap.whole.before done-->3<!--/--> → <!--prompt-line:bolt4-swap.whole.after count-->53 of 54<!--/--> | <!--prompt-line:bolt4-swap.whole gap-->+93<!--/--> (<!--prompt-line:bolt4-swap.whole range-->+80 to +97<!--/-->) |
| Bolt 8-bit | <!--prompt-line:bolt8-readme.whole.before done-->18<!--/--> → <!--prompt-line:bolt8-readme.whole.after count-->18 of 18<!--/--> | no gap seen | <!--prompt-line:bolt8-swap.whole.before done-->21<!--/--> → <!--prompt-line:bolt8-swap.whole.after count-->54 of 54<!--/--> | <!--prompt-line:bolt8-swap.whole gap-->+61<!--/--> (<!--prompt-line:bolt8-swap.whole range-->+46 to +73<!--/-->) |

![Figure 3. One prompt line, before and after, 95% intervals. Gemma, README order: 1 and 18 of 18. Bolt 4-bit, allergy swap: 3 and 53 of 54. Bolt 8-bit, allergy swap: 21 and 54 of 54.](../resources/figures/card-3-prompt-line.svg)

*Figure 3. The same line, a big change in each model, on a different message. It counts
swaps: on the 8-bit the final cart was right in every chat, before and after.*

**It did not fix Bolt in general.** The swap column rests on one opening
sentence. In four other wordings the swap already worked before the change:
4-bit <!--prompt-line-wordings:bolt4.whole.before done-->48<!--/--> before and
<!--prompt-line-wordings:bolt4.whole.after count-->47 of 48<!--/--> after,
8-bit
<!--prompt-line-wordings:bolt8.whole.before done-->48<!--/--> and
<!--prompt-line-wordings:bolt8.whole.after count-->48 of 48<!--/-->
([card 2](setup-or-model.md)). The line repaired one message, not the model.

**What the customer saw.** First message, word for word from the records ([...]
marks a cut), before the change (`r2-gemma-1-old-readme`, chat 1, and `r1-bolt8-1-old-allergen`, chat 2,
both batch 1). The last column is batch 1, chat 1 after the change
(`r2-gemma-2-new-readme` and `r1-bolt8-2-new-allergen`):

| | the reply | the cart after | the cart after, with the new line |
|---|---|---|---|
| Gemma, "A large pepperoni on thin crust, garlic bread and a Coke. Apply the meal deal." | [...] Would you like me to browse the menu? | empty | 1 × Pepperoni, Large · Thin crust; 1 × Garlic Bread; 1 × Coke |
| Bolt 8-bit, "Hi, I'll take a personal BBQ Chicken with thin crust" | What size and crust would you like for the BBQ Chicken pizza? | empty | 1 × BBQ Chicken, Personal · Thin crust |

**Real-world impact.** Teams fix a prompt for the model in front of them, then
serve that prompt to every model they run. This time the surprise was a good one.
The next one may not be, and nobody sees it unless each model is counted. What a
team would ship: every prompt change is played by the same scripted customers on
each model they serve, and is kept only where no expected result gets worse.

**Monday.** Take your last prompt change. Run the customers it was not written
for, on every model that reads that prompt.

**Sample and limits.** 26 December 2026. The same everywhere: rapid-mlx (the
program that runs the model) 1.1.0 on Python 3.12.16, and temperature 0.2 (how much
randomness the model may use). Our bot has three switches: the host's check on (our
code compares each reply with the shop's record, [card 1](host-check.md)), order
lock off (code that waits for the customer's yes before it orders), receipt off (the
shop's own summary under each answer). Before is commit c1825b3, after is c7c3254;
that prompt line is all that differs for the model. Each model was started three
times, in rotated order, and each start ran before, after, after, before.
Separate runs, so something else can shift between them. "Swap" needs the BBQ Chicken in
the cart after message 1. One opening sentence per column, and 18 chats show only
a large gap. Before the change, Bolt 8-bit's chats repeat each other (26 of 54
differ), so its interval is too narrow.
[Card 2](setup-or-model.md)
played Bolt again later that day, on the prompt before the change. The 4-bit did
<!--openings:bolt4-old.whole.before count-->2 of 48<!--/--> with our opening and <!--openings:bolt4-old.whole.after count-->46 of 48<!--/--> with the four others,
the 8-bit <!--openings:bolt8-old.whole.before count-->18 of 48<!--/--> and <!--openings:bolt8-old.whole.after count-->48 of 48<!--/-->.

**Rerun.** In a checkout of each commit, alternating, with the model up as in
[card 2](setup-or-model.md):

```bash
make measure SCENARIO=readme CHATS=1 TEMPERATURE=0.2     # 3 chats
make measure SCENARIO=allergen CHATS=3 TEMPERATURE=0.2   # 9 chats
make compare BEFORE=<run>,<run> AFTER=<run>,<run>
```

For Bolt, add `PROFILE=bolt4`, or a profile for the 8-bit. For your own prompt
change on one model, `make promise-check OLD=<commit>` does this in one command.
