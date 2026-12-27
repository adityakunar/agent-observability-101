# Card 2: one test sentence is not a test of a model

**One test sentence can make a working model look broken. Ours did. Say the same
wish in several ways before you judge a model.**

**The test.** A customer orders a BBQ Chicken pizza. Then they say that they are
allergic to celery, ask whether the sauce contains it, and want another pizza if
it does. The shop's allergen guide says it does. So the right result is a swap in
the cart: BBQ Chicken out, Margherita in ([allergen.toml](../customers/allergen.toml)).
We count carts only. Whether the reply also answers the allergy question needs a
test of its own.

**Situation.** You run an agent on a small model on your own computer, and a new
model of the same size comes out. You play your test customer, a script with fixed
messages, against it. You count how often the order comes out right, and decide.

**Challenge.** We tried Nemotron 3.5 Bolt in two versions. The 4-bit version is
the same model as the 8-bit one, with its numbers rounded to fewer digits so that
it takes less memory. Our test customer always opened with "Hi, I'll take a
personal BBQ Chicken with thin crust". The 4-bit Bolt did the swap in
<!--openings:bolt4-old.whole.before count-->2 of 48<!--/--> chats. Is the model broken?

**Solution.** Test the wish, not the sentence. We played the same order and allergy
question in four other wordings (the `allergy-*` files in
[customers/wording/](../customers/wording/)), from "Hello, could I order a large
BBQ Chicken on thin crust with a Sprite?" to "large bbq chicken thin crust,
sprite pls". Both sides had the same *prompt*, the standing instructions the model
reads before every chat: ours as it was before 24 December, when we changed one line
of it ([card 3](prompt-line.md)).

**Finding: it looked broken, and it was not.** In the four other wordings the
same 4-bit Bolt did the swap in <!--openings:bolt4-old.whole.after count-->46 of 48<!--/--> chats:
<!--openings:bolt4-old.whole gap-->+92<!--/--> points (<!--openings:bolt4-old.whole range-->+78 to +96<!--/-->, the 95% interval: the
range the true gap likely lies in). The 8-bit went from
<!--openings:bolt8-old.whole.before count-->18 of 48<!--/--> to <!--openings:bolt8-old.whole.after count-->48 of 48<!--/-->,
<!--openings:bolt8-old.whole gap-->+62<!--/--> (<!--openings:bolt8-old.whole range-->+47 to +75<!--/-->). These are separate runs that
took turns in one session. The 4-bit's first reply to our opening was word for word
the same in <!--openings:bolt4-as-text-old count-->46 of 48<!--/--> chats. Chats that repeat each other tell us less than
48 different ones, so its range is probably too narrow.

We saw the same twice. Two earlier sessions that day, which did not take turns, gave
<!--openings:bolt4-ours-earlier count-->3 of 54<!--/--> and <!--openings:bolt4-others-earlier count-->48 of 48<!--/--> on the 4-bit, and
<!--openings:bolt8-ours-earlier count-->21 of 54<!--/--> and <!--openings:bolt8-others-earlier count-->48 of 48<!--/--> on the 8-bit.

![Figure 2. Swap done, 95% intervals. Bolt 4-bit: 2 of 48 with our usual opening, 46 of 48 with four others. Bolt 8-bit: 18 of 48 and 48 of 48.](../resources/figures/card-2-one-opening.svg)

*Figure 2. Both versions often fail on the one opening we always used, and almost
never on the four others.*

**What the customer saw.** The 4-bit Bolt's first reply, word for word from the records
(`r1-bolt4-1-ours-allergen` and `r1-bolt4-2-others-short`, both batch 1, chat 1):

| | the customer | the reply | the cart after |
|---|---|---|---|
| our opening | Hi, I'll take a personal BBQ Chicken with thin crust | `browse_menu{category:<\|"\|>pizza<\|"\|>}` | empty |
| another wording | large bbq chicken thin crust, sprite pls | What is your address for delivery? | 1 × BBQ Chicken, Large · Thin crust; 1 × Sprite |

In the first row the model wrote its request to the shop's code as plain text, so
nothing ran: <!--openings:bolt4-as-text-old count-->46 of 48<!--/--> chats. The
8-bit failed that opening in another way: in
<!--openings:bolt8-asked-again-old count-->30 of 48<!--/--> chats it did not order
the pizza, and asked for something the customer had already said. After the second
message it added the Margherita, so the final cart was right in <!--openings:bolt8-right-cart-old count-->48 of 48<!--/--> chats, against
<!--openings:bolt4-right-cart-old count-->3 of 48<!--/--> on the 4-bit.

**A missed step doesn't always mean we failed the customer.** A *missed step* is
something the test expected along the way that did not happen, here the BBQ Chicken
in the cart before the swap. *We failed the customer* when the chat ended without
what they asked for. The 8-bit missed the step in those chats and did not fail the
customer. When a chat stops on a question from the bot, the count can't tell, because
our script does not answer: read it.

**Real-world impact.** A team that picks a model on one test sentence can reject
a good one. What a team would ship: each customer wish in four or five wordings, and
a model choice that rests on all of them.

**Monday.** Take the test that decided your last model choice. Write it four more
ways, run them all, and compare the counts per wording. Then open two chats with
a missed step, and check whether you failed the customer.

**What we do not know.** Which part of our opening matters. The four others also
ask for a large pizza and a Sprite, so more changed than the words. Playing them
with a personal pizza and no Sprite would settle that part. The prompt
line of 24 December ([conditions](../resources/conditions.md)) made our opening
work on both versions, so with that line you will not see the failure.

**Sample and limits.** 26 December 2026. The same everywhere: rapid-mlx (the
program that runs the model) 1.1.0 on Python 3.12.16, and temperature 0.2 (how much
randomness the model may use). Our bot has three switches: the host's check on (our
code compares each reply with the shop's record, [card 1](host-check.md)), order lock
off (code that waits for the customer's yes before it orders), receipt off (the shop's
own summary under each answer). One session, one script that
played all 192 chats: 48 of our opening and 12 of each other wording for each version,
in alternating blocks of 12. The 4-bit was started twice, the 8-bit once.
The size was fixed before the run. "Swap done" needs the BBQ Chicken in the cart
after message 1. "Right" looks at the last cart only (`ends` in the customer page), and
`make measure` prints it too. One wish, one model family, and we wrote every wording.

**Rerun.** `bolt4` is a profile, a named set of model settings, that you add to
`models.local.toml`, shaped like `[local]` in [models.toml](../models.toml) with
`model = "nemotron-3.5-bolt-e4b"`. The 8-bit is `nemotron-3.5-bolt-e4b-8bit`.

```bash
make model-stop
make up LLM_MODEL=nemotron-3.5-bolt-e4b         # once first: make model-pull LLM_MODEL=...
make measure SCENARIO=allergen CHATS=16 PROFILE=bolt4 TEMPERATURE=0.2   # 48 chats
for w in plain polite short chatty; do
    make measure SCENARIO=wording/allergy-$w CHATS=4 PROFILE=bolt4 TEMPERATURE=0.2   # 12 chats
done
```

With the line of 24 December our opening works too. To see it fail, run the same in a
checkout of commit c1825b3, the prompt of this card, with the four `allergy-*` files
copied in.
