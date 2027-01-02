# What earlier versions said

Each chapter was first published
under a Git tag, and some of its numbers have changed since. This file keeps,
per chapter, what the published text said, what replaced it, and how we found
out. The old numbers are quoted from the tagged text; the new ones come from
the chapter and [conditions.md](conditions.md).

Most changes share one cause: early runs did not record all of their
conditions, and ran each side of a comparison separately. Most were replaced
by reruns on today's code that record their conditions and, where they
compare, run both sides in one job.
[Chapter 5](../chapter-5.md) explains why that matters.

## README

- **The first order.** The [first message](../README.md#follow-a-customers-order) that the
  README asks a reader to type worked in 3 of 3 chats on 15 Nov 2026 (typed by hand at
  commit 59fba05; serving path not recorded). On 24 Dec it filled the cart in 0 of 12:
  the bot asked for a "pizza ID", or for leave to open the menu. We traced it to
  `change_pizza`, added on 23 Nov. Replaying only the first model request, the model
  used a tool in 11 of 20 tries before that tool and in 3 of 20 after: -40 points
  (-62 to -10). The replay scripts are not in this repository, so those 40 tries
  cannot be run again from it. The prompt said "Browse before recommending or adding
  items". It now says "Call browse_menu yourself" and "Never ask the customer for an
  ID", and the order went through in 12 of 12 chats: +100 points (+66 to +100).
  Those 24 chats are two separate runs a side, alternated; they did not record the
  server's Python. To run it again: `make measure SCENARIO=readme CHATS=2`.

## Chapter 1

Published 15 Nov 2026 as
[article.md at tag `chapter-1`](https://github.com/adityakunar/agent-observability-101/blob/chapter-1/article.md).

- **How often the false claim happens.** The first text gave no number:
  "Most replies said that the pizza was removed when it was not, and some
  chats made the swap." A later edit quoted 30 chats from November, counted in Chapter 2:
  14 false claims, 11 swaps, 5 offers. Those chats ran with nine tools, at a
  temperature that was not recorded. Now: one job of <!--catch:allergen.2.before of-->102<!--/--> chats on <!--catch: day-->24 Dec 2026 (3 of the model's texts changed since)<!--/-->,
  with <!--catch:allergen.2.before done-->60<!--/--> swaps and <!--catch:allergen.2.false-claim.before done-->37<!--/--> false claims
  ([Figure 1](../chapter-1.md#how-often)).
- **The Sushi Pizza test.** The first text said "The cart tools reject the
  invented item" about the first test, where only `browse_menu` runs. The
  refusal is the second test in the same file. The chapter now describes the
  two tests apart.

## Chapter 2

Published 22 Nov 2026 at tag
[`chapter-2`](https://github.com/adityakunar/agent-observability-101/blob/chapter-2/chapter-2.md).

- **The 30 chats.** The chapter counted 30 chats: 11 swaps, 14 false claims
  and 5 offers. In 15 of 30 chats the model returned an empty reply and the
  host asked it again.
  It said they ran at temperature 0.2. One day later we corrected that: the
  script wrote the code's default of 0.2 into its conditions file, but the
  chats most likely sent no temperature. Chapter 3's first run, on the same day with the
  same file, showed it, and with no value sent the server uses 1.0 for this
  model. So 1.0 is inferred, not recorded. The chats also ran with nine
  tools, before `change_pizza`, and their records are not in this repository.
  The figures now recount the <!--catch:allergen.2.before of-->102<!--/--> chats of Chapter 1, whose conditions are
  recorded.
- **The faithfulness check.** The chapter said 187 of 187 recorded requests
  matched the server's token count. The figures now use the <!--catch:allergen.2.before of-->102<!--/--> chats, on
  which this check was not run, so the chapter no longer gives a number.
- **The word list.** The list behind `words/record` first missed "I have
  cancelled the BBQ Chicken pizza" and matched `placed` inside `replaced`.
  Both were fixed after reading those 30 chats: the list gained `cancelled`
  and now matches whole words. The rewritten chapter no longer tells this.

## Chapter 3

Published 23 Nov 2026 at tag
[`chapter-3`](https://github.com/adityakunar/agent-observability-101/blob/chapter-3/chapter-3.md).

- **The opening.** It was a resize that the agent claimed while the cart
  still held the medium, from before `change_pizza` existed. Today's code made
  all <!--consent:change.2.before of-->26<!--/--> recorded resizes, so the opening now comes from Figure 1's job.
- **Temperature.** The chapter counted missed turns in separate November
  runs: 22 of 125 at 1.0, 3 of 150 at 0.2. Now: one job on <!--temperature: day-->25 Dec 2026 (3 of the model's texts changed since)<!--/--> that
  counts chats done start to finish, <!--temperature:order.whole.before count-->7 of 30<!--/--> at 1.0 against <!--temperature:order.whole.after count-->28 of 30<!--/--> at 0.2
  ([Figure 1](../chapter-3.md#temperature-was-to-blame-for-the-order-customer)).
  Same direction.
- **The rule on sides and drinks.** One November test rewrote it: 6 missed turns of 296
  before, 5 of 298 after, too small to call. That row used another delivery
  address and batches of 20. Today's prompt keeps the original rule, so the chapter no
  longer shows the row.
- **The prompt line on the resize.** 0 of 27 resizes with the line, against 0
  of 30 without it. The chapter now shows the prompt line on the swap only.

## Chapter 4

Published 1 Dec 2026 at tag
[`chapter-4`](https://github.com/adityakunar/agent-observability-101/blob/chapter-4/chapter-4.md),
as "Who reads the receipt first?".

- **The headline.** "Swaps done went from 6 of 30 to 27 of 30", with four
  separate runs of 30 chats on 30 Nov 2026. Who read the receipt first:
  nobody 6, the customer 13, the assistant 23, both 27. Now: the check off and on in
  one job of <!--catch:allergen.2.before of-->102<!--/--> chats a side, <!--catch:allergen.2.before done-->60<!--/--> against <!--catch:allergen.2.after done-->81<!--/-->
  ([Figure 1](../chapter-4.md#2-what-the-check-does)).
- **The receipt to the customer.** The jump from 6 to 13 was read as a hint.
  Two jobs of 30 chats a side on <!--receipt-alone: day-->25 Dec 2026 (3 of the model's texts changed since)<!--/--> can't tell either way, and the
  chapter says so.
- **How we found it.** Reruns on 5 and 6 Dec made the swap with no fix in 85
  of 180 chats, far above 6 of 30. Four alternating runs of the November code
  and the new code did not explain the gap, and the November run recorded
  neither its code nor its server. [Chapter 5](../chapter-5.md) tells this
  story under rule 2.

## Chapter 5

Published 13 Dec 2026 at tag
[`chapter-5`](https://github.com/adityakunar/agent-observability-101/blob/chapter-5/chapter-5.md).

- **Card 1, the host's check.** 13 against 22 of 30, +30 points (+5 to +50),
  called better. Two later jobs of the same size read +37 and +7, so the card
  now uses one job of <!--catch:allergen.2.before of-->102<!--/--> chats a side: <!--catch:allergen.2.before done-->60<!--/--> against <!--catch:allergen.2.after done-->81<!--/-->. The three readings stay
  in the chapter, in rule 4, as the lesson.
- **Card 2, setup or model.** It said "A smaller version is another model" and
  "It is the 4-bit version": on 7 Dec 2026 the 4-bit Bolt did the swap in 2 of 63
  chats and wrote its requests as text in 61. All those chats opened with one
  sentence. On 26 Dec, with the same prompt, the same 4-bit Bolt did the swap in
  <!--openings:bolt4-old.whole.after count-->46 of 48<!--/--> chats in four other wordings, so the card is now about the test.
- **Card 3, one prompt line.** It tested another line, on 8 Dec 2026: "Use every
  choice the customer already gave; ask one concise question only for a missing one."
  Bolt 8-bit's first turn went from 22 to 63 of 63, and Gemma's swap fell from 57 to 47
  of 63, "not settled". The fault it repaired is gone on today's prompt without it, so
  the card now shows the line of 24 Dec, and the claim about Gemma's loss is dropped.
  From 26 to 27 Dec 2026 it gave the 8-bit's swaps, <!--prompt-line:bolt8-swap.whole.before done-->21<!--/--> to <!--prompt-line:bolt8-swap.whole.after count-->54 of 54<!--/-->, and not that its
  final cart was right in every chat both times.
- **Card 4, messy customers.** The first-turn swing was 29 to 95 points, from
  a run of 8 Dec 2026 on a commit that is not on main. A rerun on main's code,
  15 to 16 Dec, held the direction for all three scripted customers, with a
  range of 17 to 100 points: on the approve page the first turn was done in 42
  of 42 tidy chats and 0 of 42 messy ones. Both runs gave each promise one tidy
  and one messy sentence, so a gap could be the style or that one sentence.
  On 24 Dec, with the prompt line of the [README](#readme) entry, the messy
  first turns were done in 12 of 12 chats (order) and 24 of 24 (approve): that
  gap was the "pizza ID" fault. The card now words one wish several ways, on
  the code after that fix, and the messy pages are gone.
- **The opening.** It said the receipt test was "in Chapter 4". The rewritten
  Chapter 4 no longer shows that run, so the opening now says "a first version
  of Chapter 4".
