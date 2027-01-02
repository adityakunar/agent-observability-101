# Did the wrong menu reach the customer?

A brief, written before the run. No chat has been played yet.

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
