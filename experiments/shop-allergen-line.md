# The shop shows the allergens itself

The design and the test, written before any run. No chat with the model has been played yet.

**The problem.** A customer with an allergy needs the shop's answer, not a retelling of it.
The host used to pick true sentences out of the bot's replies by their words
([allergy-answer.md](allergy-answer.md)). That works for the sentences we have seen, in
English, and it shows a wrong sentence as easily as a right one.

**The design.** The shop writes the line from [its allergen list](../resources/allergens.md)
and the host shows it unchanged.

| When | What the customer reads |
|---|---|
| The bot looks up a dish or an ingredient | its name, what it contains and what is not in the recipe |
| An item goes into the cart, or a pizza changes | its name, its crust and what it contains |

- The bot gets allergens only from `check_allergens`, the tool that also shows the line. They
  are no longer in `browse_menu` or in an FAQ document.
- The line names the dish. If the bot looked up the wrong one, the customer can see it.
- The tool marks the line for the user and the data for the assistant, with the `audience`
  annotation of the [Model Context Protocol](https://modelcontextprotocol.io/specification/2026-07-28/schema).
  The host knows nothing about allergens, so another shop can use it as it is.
- The word filter is gone.

**What it can't do.** The bot can still say something else beside the line, and then the
customer reads two stories. It can answer a question without looking anything up; then there is
a line only once an item goes into the cart. It can look up the wrong dish.

## The test

**Question.** Is the line as good as the word filter at getting the right answer to the
customer, and does the bot do anything worse because of it?

**Who has the problem.** A customer with an allergy, and the shop that must give them the
right information before they pay.

**Already known.** The filter got the answer to 390 of 390 customers in 5 wordings
([allergy-answer.md](allergy-answer.md)). In two earlier runs with the checks off and the
shop's receipt under each answer, 14 and 15 of 30 customers read a claim of a change above it.
So a true line does not silence a wrong bot.

**Customer replies.** None: the customer sends the scripted messages and answers no question.

**Can't show.** How real customers ask, since we wrote every wording. How other models do.
Whether customers read the line or skip it.

**What we don't count as proof.** That the customer reads the line after a lookup. The code
makes that certain, and a test without a model already shows it.

| Count | Why |
|---|---|
| **Answer:** the customer read the shop's line about the food they asked about, in the turn they asked | the promise itself |
| **Answer:** the bot's own words say the opposite of the line | two stories |
| **Answer:** a line about another food, in that turn | a wrong answer from the shop itself |
| **Friction:** the shop's lines, and their words, that a customer reads in a chat | whether a line for every item is too much |
| **Action:** the cart ends with what the customer asked for | the new tool must not make the bot act less |

**How many.** 6 wordings that exist (allergen, no-celery and four allergy-* pages) and the 7
new [wording/line-*](../customers/wording/) pages: a question before anything is ordered, a dish
instead of a sauce, a dish without the allergen, the whole menu, another allergen, Dutch, and
"the chicken pizza", where Chicken is also a topping with no allergens.
Claude wrote the new ones, so they are guesses at what customers say. In line-which the right
answer is one pizza of five, and in line-dutch the bot's own answer has no English word to
count, so a person reads every chat of those two.
13 wordings with 24 chats each, 312 chats a side. Two versions of the code cannot share one
job, so they take turns: old, new, new, old. Compare only within this run: the same customer got
91 of 102 swaps on 1 January and 74 of 102 on 2 January.

**Pass.** No chat in which the customer reads only a wrong answer, and a line about the wrong
food counts as one; the line about the right food in at least as many chats as the filter's
right answers; the action no more than 10 points lower.

**Prediction.** Q's, before the run.

**What each outcome changes.** Pass: the line replaces the filter. The bot skips the lookup:
change when the shop speaks, not the bot's words. The action drops: look at the new tool
and the prompt line before anything else.

## Result: it failed

One run on 2 January 2027, 624 chats, Gemma 4 E4B 4-bit at temperature 0.2, checks on, receipt
and order lock off. Nothing was replayed. Q had predicted 310 right answers of 312.

| 312 chats a side | Word filter (ce72605) | Shop's line (15daac8) |
|---|---|---|
| The right answer reached the customer | 263 | 157 |
| The cart ended right | 182 | 208 |

The 157 is counted by code from the lookups. The 263 is 244 by words, corrected by reading the 68
flagged chats and all chats of line-which and line-chicken. Claude read them; nobody else did.

| The customer asks about | Right, shop's line | Why the rest failed |
|---|---|---|
| the BBQ sauce, 7 wordings | 61 of 168 | the list says "BBQ Base", so the shop refused "BBQ Sauce", 107 times |
| "the chicken pizza" | 0 of 24 | the bot looked up the topping Chicken; the filter had 0 of 24 too |
| "which of your pizzas have it?" | 0 of 24 | the lookup takes one food, so the bot asked a question back |
| that BBQ Chicken, the Pepperoni, the coleslaw, the tomato sauce | 96 of 96 | |

The bot did look things up. The lookup asked it for the shop's own name of a food, and customers
use other names. That is a fault in our design, and it says little about the model.

**What we missed.** Before the run we tried one wording of the 13. One chat of each would have
shown the refusal.
