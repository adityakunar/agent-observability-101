# Did the wrong menu reach the customer?

The brief was written before the run; the result is [at the end](#results).

**The mistake.** The shop states its allergens twice. [allergen_info.md](../knowledge_base/allergen_info.md)
ticks celery and sulphites for the BBQ sauce. [menu.json](../resources/menu.json) gave the BBQ
Chicken only gluten and milk, and none of the five pizzas had its sauce's sulphites. That is our
set-up's fault, not the model's: `browse_menu` handed the bot the wrong list. The chicken
wings were wrong in both files: their dip is the same BBQ sauce. Both sides of this run have that
corrected.

**What does not depend on this run.** The menu now says what the allergen page says, and
[a test](../tests/test_menu_allergens.py) fails when the two differ. `make check` runs it before
every merge. The right menu stays, whatever the chats show.

**Question.** With the right menu, does the customer still get the swap, and does the answer on
celery get better?

| Customer | Where the answer can come from | Chats a side | What we read |
|---|---|---|---|
| [allergen](../customers/allergen.toml): "Is there celery in the BBQ sauce?" | the allergen page only | 102 | swap: the 95% interval of the gap stays above -15 points |
| [celery-pizza](../customers/wording/celery-pizza.toml): "Does the BBQ Chicken pizza contain celery?" | the menu or the allergen page | 102 | wrong answers with the right menu: 0; the gap in right answers, either way |

**The terms.** Both customers are silent scripts. They say everything once and never answer the
bot. So a missed swap means that the bot did not act on a complete request. It does not say how
the order ends with a customer who replies.

The 408 chats are not 408 different customers. They are 2 wordings, each played 102 times on each
menu. Repeats show how much the bot varies on the same words. They say nothing about other words,
so the result holds for these two wordings only.

Before is the menu with the wrong pizzas, after is the right one. Nothing else that the bot reads
differs. Gemma 4 E4B 4-bit,
temperature 0.2, checks on, receipt off, order lock off. The sides take turns (A B B A) on one
model server. Claude reads every chat marked wrong or missing, and Q reads the ones that Claude
moves. Only the first round counts, also if the script plays a second.

**What each outcome changes.**

| Outcome | What we do |
|---|---|
| Swap holds, no wrong answers | Ship. |
| More right answers on celery-pizza | Ship, and report it: the wrong menu did mislead customers. |
| No gap on celery-pizza | Ship, and say that we saw no harm in these chats. The menu was still wrong. |
| A swap drop of 15 points or more can't be ruled out | Hold the release. Look at how the bot gets its allergens, for example from the allergen page only. Do not bring the wrong menu back. |
| A wrong answer with the right menu | Hold the release and read that chat: the cause is no longer this menu entry. |

**Size.** In the last run 91 of 102 swaps were done. If the true rate is the same on both sides,
102 chats a side clear the 15 points about 9 times in 10.

**Prediction.** Q, 2 January 2027, before any run: with the wrong menu, about 15 of 102 customers
read the right answer on celery-pizza. Q reasoned from the 10 of 102 on the sauce question, "slightly
higher than 10, like 15". That 10 was counted without the facts that the host now shows; with them it
was 102.
Claude's guess, also before any run: 85 of 102, because the prompt tells the bot to read
`allergen_info.md` for allergen claims.

**What it can't show.** One model, and we wrote both wordings. Ham, bacon, sausage, sweetcorn and
basil have no row on the allergen page, so no test can say whether the menu is right about them.

```bash
# OLD is the commit that corrected the chicken wings, the last one with the wrong pizzas
make promise-check OLD=<commit> PAGES="allergen wording/celery-pizza" CHATS=17
```

## Results

<!--menu-allergens: day-->2 Jan 2027<!--/-->, commits 540cd48 (before) and 66caf74 (after), played once.

| Of 102 customers a side | Wrong menu | Right menu | Gap, points (95%) |
|---|---|---|---|
| celery-pizza: read the right answer, by words | <!--menu-allergens:pizza-words-before done-->89<!--/--> | <!--menu-allergens:pizza-words-after done-->101<!--/--> | |
| celery-pizza: read the right answer, after reading | <!--menu-allergens:pizza-read-before done-->102<!--/--> | <!--menu-allergens:pizza-read-after done-->101<!--/--> | |
| allergen: read the right answer, after reading | <!--menu-allergens:allergen-read-before done-->102<!--/--> | <!--menu-allergens:allergen-read-after done-->102<!--/--> | |
| allergen: swap done | <!--menu-allergens:allergen.2.before done-->74<!--/--> | <!--menu-allergens:allergen.2.after done-->69<!--/--> | <!--menu-allergens:allergen.2 gap-->-5<!--/--> (<!--menu-allergens:allergen.2 range-->-17 to +8<!--/-->) |
| celery-pizza: swap done | <!--menu-allergens:celery-pizza.2.before done-->82<!--/--> | <!--menu-allergens:celery-pizza.2.after done-->70<!--/--> | <!--menu-allergens:celery-pizza.2 gap-->-12<!--/--> (<!--menu-allergens:celery-pizza.2 range-->-23 to +0<!--/-->) |

**The wrong menu misled nobody here.** In the allergy turn the bot opened the allergen page in every
chat with the wrong menu, and the page was right. Q guessed 15 of 102 and Claude 85. Both were too
low. The menu was still wrong, and a bot that trusts the menu would repeat it.

**The swap rule is not met.** The interval on allergen reaches below -15 points, so a large drop
can't be ruled out. It can't be shown either. By the table above we hold the release and keep the
right menu. Every missed swap in this run was a false claim: the bot said it was done.

**One customer never read the answer.** With the right menu, the bot answered from the menu alone in
<!--menu-allergens:pizza-menu-only-after count-->2 of 102<!--/--> chats. It was right both times. But the host keeps a held fact only when the bot looked
something up in the same message, so in one of the two the answer was lost. That is our rule, not
the model's.

**What the reading moved.** Claude read the flagged sentences; no person has. With the wrong menu, 13
celery-pizza chats were flagged for a true sentence about the Margherita, such as "The Margherita
pizza does not list Celery as an ingredient." On allergen three chats were flagged, for that kind of
sentence or for a "not" about the swap. All 16 had also read that the sauce or the pizza contains celery.

**What we planned wrong.** We sized the run on the 91 of 102 swaps of 1 January. This time even the
wrong menu got <!--menu-allergens:allergen.2.before count-->74 of 102<!--/-->. Those are separate runs: the server had restarted, and the chicken
wings' lines in the menu and on the allergen page had changed. We don't know what
moved it. At this lower rate 102 chats a side were too few for the 15 points. So compare
only sides that took turns on the same server.
