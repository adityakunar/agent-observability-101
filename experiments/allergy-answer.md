# Brief: does the customer read the allergy answer?

Written before the runs. The results come in a later commit.

**Question.** With the checks on, the host holds back a false claim and the words said
beside a tool call. An allergy answer in those words was lost. Now the host shows their
facts before the final answer. Does the customer read the right answer?

**What counts.** Each step records the words that reached the customer's screen. In the
allergy turn, a chat is *right* when a sentence there gives the right answer, and *wrong*
when one gives the opposite. A chat with both counts as wrong. The rest are *missing*. The
count looks for words, so a person reads what it lists: every chat marked wrong or missing,
and every distinct sentence behind a right one, with its count. A sentence that misleads
moves its chats to wrong. A sentence marked as the opposite that is true, such as "the
Margherita has no celery", moves its chat back. The results give the count before and after
that reading, with each sentence that moved.

**Before and after, from the same chats.** The model never reads the facts that the host
shows, so the rest of the turn is the same with and without them. Each chat gives both
readings. On the records of 24 December, applying the rule afterwards gives 9 of 102 before
and 102 of 102 after. That is what made the fix look right, so it cannot also prove it.

| Run | Customer | Chats | Pass |
|---|---|---|---|
| 1 | [allergen](../customers/allergen.toml): the BBQ sauce, which has celery | 102 | right: the 95% interval starts at 90% or higher; wrong: 0 |
| 2 | [no-celery](../customers/wording/no-celery.toml): the tomato sauce, which has none | 102 | wrong: 0 |
| 3, release | allergen and the four [wording/allergy-*](../customers/wording/) pages, 78 chats each | 390 | wrong or missing: 0 |

Gemma 4 E4B 4-bit, temperature 0.2, checks on, receipt off, order lock off. The sizes are
fixed, and no run is repeated for a better number. Beside the pass we report the swaps
done and the chats that end with the BBQ Chicken still in the cart. The fix is not meant to
move those.

Run 3 decides the release. Q set the limit on 1 January 2027: at most 1% of customers may
miss the answer. With 0 of 390 the 95% interval ends just under 1%. One failure or more
means not proven.

**Prediction.** Q, 1 January 2027, before any run: 102 of 102 in run 1. It is not blind. Q
knew the number from earlier work, and adds: "I could be wrong".

**What it can't show.** Facts are picked by their words, not checked: a wrong fact would be
shown too, and run 2 is there to catch that. With 0 of 102 the rate can still be up to about
4%. One model, and we wrote every wording. The menu still leaves celery out of the BBQ Chicken; that
change is tested on its own.

```bash
make measure SCENARIO=allergen CHATS=34
make measure SCENARIO=wording/no-celery CHATS=34
make measure SCENARIO=allergen CHATS=26
for w in plain polite short chatty; do make measure SCENARIO=wording/allergy-$w CHATS=26; done
```
