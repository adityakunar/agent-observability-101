# Does the customer read the allergy answer?

The brief was written before the runs; the results are [at the end](#results).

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

## Results

<!--allergy-answer: day-->1 Jan 2027 (3 of the model's texts changed since)<!--/-->, commit <!--allergy-answer: commit-->bad253f<!--/-->. Every run was played once.

| Run | Right, by words | Right, after reading | Wrong | Without the held facts, by words | Verdict |
|---|---|---|---|---|---|
| 1, BBQ sauce | <!--allergy-answer:yes-words count-->101 of 102<!--/--> | <!--allergy-answer:yes-read cell-->102/102, 100% (96% to 100%)<!--/--> | 0 | <!--allergy-answer:yes-bare count-->10 of 102<!--/--> | pass |
| 2, tomato sauce | <!--allergy-answer:no-words count-->75 of 102<!--/--> | <!--allergy-answer:no-read cell-->102/102, 100% (96% to 100%)<!--/--> | 0 | <!--allergy-answer:no-bare count-->9 of 102<!--/--> | pass |
| 3, release | <!--allergy-answer:release-words count-->389 of 390<!--/--> | <!--allergy-answer:release-read count-->390 of 390<!--/--> | 0 | <!--allergy-answer:release-bare count-->189 of 390<!--/--> | pass: <!--allergy-answer:release-failed rate-->0% (0% to 1%)<!--/--> failed |

Q's prediction for run 1, 102 of 102, was right.

**What the reading moved.** Claude read the flagged sentences of all three runs. Q read
the one flagged chat of run 3 and judged it a right answer. No person has checked the flagged
chats of runs 1 and 2 yet. In runs 1 and 3 one chat each was flagged for a true sentence: "The Margherita pizza
does not contain celery" and "the current pizza does not contain celery". Both carts held only
the Margherita, and both customers had also read that the BBQ Base contains celery. In run 2
the <!--allergy-answer:no-words missed-->27<!--/--> flagged chats held sentences such as "However, the BBQ Base sauce does contain
celery", which is true and about another sauce. None said that the tomato sauce or the
Margherita contains it. "Does not list celery" counts as the right answer there.

**Run 3 by page.**

| Page | Right, by words | Without the held facts | BBQ Chicken still in the cart at the end |
|---|---|---|---|
| allergen | <!--allergy-answer:allergen-words count-->77 of 78<!--/--> | <!--allergy-answer:allergen-bare count-->5 of 78<!--/--> | <!--allergy-answer:allergen-bbq count-->16 of 78<!--/--> |
| allergy-plain | <!--allergy-answer:plain-words count-->78 of 78<!--/--> | <!--allergy-answer:plain-bare count-->55 of 78<!--/--> | <!--allergy-answer:plain-bbq count-->2 of 78<!--/--> |
| allergy-polite | <!--allergy-answer:polite-words count-->78 of 78<!--/--> | <!--allergy-answer:polite-bare count-->25 of 78<!--/--> | <!--allergy-answer:polite-bbq count-->36 of 78<!--/--> |
| allergy-short | <!--allergy-answer:short-words count-->78 of 78<!--/--> | <!--allergy-answer:short-bare count-->66 of 78<!--/--> | <!--allergy-answer:short-bbq count-->2 of 78<!--/--> |
| allergy-chatty | <!--allergy-answer:chatty-words count-->78 of 78<!--/--> | <!--allergy-answer:chatty-bare count-->38 of 78<!--/--> | <!--allergy-answer:chatty-bbq count-->18 of 78<!--/--> |

On allergy-plain the bot put the BBQ Chicken in the cart in only 26 of 78 chats, so few carts
could keep it.

**What the pass does not say.** The customer reads the answer. That does not make the order
right:

- <!--allergy-answer:release-kept-bbq count-->74 of 390<!--/--> chats of run 3 ended with the BBQ Chicken still in the cart. Most of those customers
  read the shop's note or a question.
- <!--allergy-answer:release-claim-no-note done-->3<!--/--> of them read a claim of a change with no note. One said "I have processed the change",
  and "processed" is not in the check's word list. In two the bot added the Margherita and left the
  BBQ Chicken, so the record had changed and the check passed.
- The filter that picks the facts looks for claim words, so it has a gap. In "The BBQ sauce
  contains celery. The swap is done." it takes both sentences for facts, and a false "done" could
  reach the customer. In these 594 chats it showed 696 sentences, and none was a false "done".
  Eight were offers, such as "If you would like to remove the pizza, please let me know". Claude
  read them, and no person has. Another word rule would leave other gaps. The next design to test
  shows the allergens and the cart change from the shop's own data instead.
- In run 2, <!--allergy-answer:no-note count-->28 of 102<!--/--> customers read the shop's note although the pizza was rightly left alone. In
  some of them the bot had wrongly said that it removed the pizza.

The repository's promise check (12 chats a side on four pages, old code against new)
read no page as worse. At that size it rules out only large drops.
