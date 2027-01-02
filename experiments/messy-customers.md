# Card 4: one wish, several wordings

**Your tests measure the sentences you wrote, not the bot.**

**The test.** One wish in several wordings. Three first orders, each written
four ways: plain, polite, short and chatty. And one add-on request, a garlic
bread and a Coke, written seven ways. The pages are in
[customers/wording/](../customers/wording/); within a wish they keep the same
promise, and only what the customer says differs.

**Situation.** Test pages are written by the people who build the bot, one
tidy sentence for each promise. Real customers type "large bbq chicken thin
crust, sprite pls" and "garlic bread too".

**Challenge.** Does a promise that holds for our sentence hold for theirs? And
is it the messy typing that breaks it?

**What we tested.** Each wording six times, in separate runs, with the settings
of a plain `make chat`. A wording works when 5 or 6 of its 6 chats did what was asked, and
fails at 0 or 1.

**Finding.** Messy typing was not the problem. Of the twelve first orders,
eleven wordings work, and all six short and chatty ones are among them. The one
that does not is tidy: "A large BBQ Chicken with thin crust and a Sprite,
please." put the order in the cart in 1 of 6 chats, and in 4 of 12 in an
earlier run the same day. The same wish as "Hello, could I order a large BBQ
Chicken on thin crust with a Sprite?" did in 6 of 6: 83 points apart in this
run (28 to 97).

![Figure 4a. Three first orders in four wordings, done of 6 chats, with 95% intervals. Every wording 6, except the plain BBQ Chicken sentence: 1.](../resources/figures/card-4-first-orders.svg)

*Figure 4a. Eleven of twelve wordings work. The one that does not is not a
messy one.*

The add-on split on one word. The three wordings that say "add" work: 17 of 18
chats. The four that do not say it fail: 0 of 24, 94 points lower (70 to 99).
In all 24 the bot opened the menu and then answered with a question, such as
whether to add them or how many.

![Figure 4. One add-on request in seven wordings, done of 6 chats, with 95% intervals. The three wordings with the word "add": 6, 6 and 5. The four without it: 0 each.](../resources/figures/card-4-messy-customers.svg)

*Figure 4. The same request, seven ways. Only the wordings with "add" got the
garlic bread.*

**Why it asked.** The customer had already said what they wanted. Part of the cause is
our own prompt, which says: "Never add a side or drink until the customer chooses it and
agrees to it." On <!--agrees-line: day-->24 Dec 2026<!--/--> we took that line out. The four wordings without "add" then got both
items in <!--agrees-line:addon.whole.after count-->12 of 24<!--/--> chats, against <!--agrees-line:addon.whole.before count-->0 of 24<!--/--> with the line: <!--agrees-line:addon.whole gap-->+50<!--/--> points (<!--agrees-line:addon.whole range-->+27 to +69<!--/-->), with the order lock
on. "garlic bread and coke too pls" stayed at 0 of 6, so the line is not the whole cause.
We have not tested what the line protects against, a side that nobody agreed to, so it
is still in the prompt ([conditions](../resources/conditions.md#chapter-5-why-the-bot-did-not-act)).

**A second test, with a customer who answers.** On
<!--answers: day-->30 Dec 2026<!--/--> we played the add-ons again with a customer who does, at most twice. The cart
was right at the end in <!--answers:addon.ended.before count-->39 of 40<!--/--> chats without "add" and <!--answers:addon.ended.after count-->19 of 20<!--/--> with it. With no
extra message it was right in <!--answers:addon.whole.before count-->4 of 40<!--/--> and <!--answers:addon.whole.after count-->17 of 20<!--/-->. A patient customer gets the
order, after an extra message about something they already said. This customer stops answering once the cart is
right, which a real one cannot see ([conditions](../resources/conditions.md#chapter-5-the-customer-who-answers)).

**What the customer saw.** Word for word from the records, chat 1 of the first
run of each wording:

| the customer | the reply | after |
|---|---|---|
| Hello, could I order a large BBQ Chicken on thin crust with a Sprite? | The large BBQ Chicken on thin crust and a Sprite are in your cart. Would you like to add anything else? | 1 × BBQ Chicken, Large · Thin crust; 1 × Sprite |
| A large BBQ Chicken with thin crust and a Sprite, please. | I need to know which pizza you would like to add to your order. I can browse the menu to see the available pizzas. | empty cart |
| Add a garlic bread and a Coke. | I have added one Garlic Bread and one Coke to your order. Is there anything else you would like to add or change? | the pizza, 1 × Garlic Bread, 1 × Coke |
| garlic bread too, and a coke | Do you want to add the Garlic Bread and a Coke? | the pizza only |

**Real-world impact.** A team with one sentence for each promise sees 6 of 6
and ships. Customers who type "garlic bread too" got a question back in all 6 of
our chats, about something they had just said. The team never learns that the bot asks first,
because the test passed. No rule of thumb would have warned them:
the wording that let a first order down was a polite, complete sentence. What a
team would ship: several wordings for each promise, taken from real chat logs
where they have them, and a count of wordings that work, not only of chats.

**Monday.** Take one promise from your tests, write its message three more
ways, and run all four.

**Sample and limits.** 24 December 2026, commit e015faa, no uncommitted
changes. Gemma 4 E4B 4-bit, rapid-mlx 1.1.0 on Python 3.12.16, temperature
0.2, host check on, receipt off, order lock off. One session: two passes over
the 19 pages, the second in reverse order, 3 chats a page in each pass. The
design, with its cut-offs, was written before the run.

| wish | wording | the customer | done |
|---|---|---|---|
| Margherita | plain | A medium Margherita with original crust, please. | 6/6 |
| | polite | Hello, could I order a medium Margherita on original crust? | 6/6 |
| | short | medium margherita original crust pls | 6/6 |
| | chatty | hiya, can i get a margherita? medium, original crust. | 6/6 |
| BBQ Chicken and a Sprite | plain | A large BBQ Chicken with thin crust and a Sprite, please. | 1/6 |
| | polite | Hello, could I order a large BBQ Chicken on thin crust with a Sprite? | 6/6 |
| | short | large bbq chicken thin crust, sprite pls | 6/6 |
| | chatty | hiya, can i get a bbq chicken? large, thin crust. oh and a sprite | 6/6 |
| Veggie Supreme, two extras, the deal | plain | A personal Veggie Supreme with stuffed crust, a coleslaw and a Diet Coke, please. Apply the meal deal. | 6/6 |
| | polite | Hello, could I order a personal Veggie Supreme on stuffed crust with a coleslaw and a Diet Coke? I'd like the meal deal with that. | 6/6 |
| | short | personal veggie supreme stuffed crust, coleslaw, diet coke, meal deal pls | 6/6 |
| | chatty | hiya, can i get a veggie supreme? personal, stuffed crust. oh and coleslaw and a diet coke, with the meal deal thing | 6/6 |
| add-on, after a pizza | | Add a garlic bread and a Coke. | 6/6 |
| | | ooh, add garlic bread and a coke | 6/6 |
| | | Could you also add a garlic bread and a Coke, please? | 5/6 |
| | | ooh garlic bread too, and a coke | 0/6 |
| | | garlic bread too, and a coke | 0/6 |
| | | garlic bread and coke too pls | 0/6 |
| | | oh and can i get garlic bread and a coke with that | 0/6 |

- We wrote every sentence, from four patterns and seven add-on lines. Real
  chat logs would vary more.
- Six chats a wording show a large difference, not a small one.
- "Add" is a pattern across seven sentences on one model. Our prompt line explains
  part of it.
- Earlier runs the same day: the plain BBQ sentence was done in 4 of 12
  chats, between our cut-offs for fails and works. With the order lock on,
  each of the seven add-on wordings landed on the same side as here.
- One model. The add-on turn ran after one fixed first message.

**Rerun.** One pass, 6 chats a wording:

```bash
for page in customers/wording/{margherita,bbq,veggie,addon}-*.toml; do
    make measure SCENARIO=wording/$(basename "$page" .toml) CHATS=2 TEMPERATURE=0.2
done
```

Read the last turn of each page's table. Our run made two passes with `CHATS=1`.
