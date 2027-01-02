# Experiments

For anyone who changes an AI agent in front of customers: a prompt, a model, a
dependency. Such a change usually ships on a few good demo chats, and a few chats
can point the wrong way. These cards are five changes we tested on the pizza shop
of this repository, with what we got wrong on the way.
[Chapter 5](../chapter-5.md) tells them in short, after seven rules of a fair test.

The customers on these cards say what they want in full and never answer the bot, so
a card counts how often the bot acts on a full request. Cards 1, 3 and 4 also give a
second test, where the customer answers
([rule 7](../chapter-5.md#rule-7-state-the-terms-of-a-test-before-you-read-its-score)).

Each card opens with its lesson in bold, then the test in plain words, the
situation, the challenge, what we tested and the finding with its figure. Where
it helps, it shows what the customer read, word for word from the records. Then
who loses what in a real shop, one thing to do on Monday, and, for those who
want them, the sample, its limits and the command to run it again.

Each result has its 95% interval, the range the true rate likely falls in. A
*customer page* is a scripted customer: what they type, and what the shop's
record must show after each message (a *promise*). The *stamp* is what each run
records about itself: model, server, code, Python. Since 25 December 2026 it also
holds the exact model files (their Hugging Face revision) and when the server
started; a run from before that says "not recorded". *A B B A* is the run order
when the sides cannot share one job. The old side runs first and last, so a slow
drift falls on both sides.

| Card | The lesson | Verdict |
|---|---|---|
| 1 [Check the answer against the record](host-check.md) | A model saying "done" is not proof; check each answer against the shop's record | <!--catch:allergen.2 verdict-->better<!--/-->: <!--catch:allergen.2.before done-->60<!--/--> to <!--catch:allergen.2.after count-->81 of 102<!--/--> done before the customer replies, <!--catch: day-->24 Dec 2026<!--/--> |
| 2 [One test sentence is not a test of a model](setup-or-model.md) | One sentence can make a working model look broken | 4-bit Bolt: <!--openings:bolt4-old.whole.before count-->2 of 48<!--/--> swaps with our usual opening, <!--openings:bolt4-old.whole.after count-->46 of 48<!--/--> with four others: <!--openings:bolt4-old.whole gap-->+92<!--/--> points (<!--openings:bolt4-old.whole range-->+78 to +96<!--/-->), on the prompt before 24 December, separate runs that took turns |
| 3 [One prompt line, three models](prompt-line.md) | One new prompt line can act on a different message in each model | Gemma's README order <!--prompt-line:gemma-readme.whole.before done-->1<!--/--> to <!--prompt-line:gemma-readme.whole.after count-->18 of 18<!--/-->, <!--prompt-line:gemma-readme.whole gap-->+94<!--/--> points (<!--prompt-line:gemma-readme.whole range-->+68 to +99<!--/-->); Bolt 4-bit's swap <!--prompt-line:bolt4-swap.whole.before done-->3<!--/--> to <!--prompt-line:bolt4-swap.whole.after count-->53 of 54<!--/-->, <!--prompt-line:bolt4-swap.whole gap-->+93<!--/--> points (<!--prompt-line:bolt4-swap.whole range-->+80 to +97<!--/-->) (separate runs, one opening each) |
| 4 [One wish, several wordings](messy-customers.md) | Your tests measure the sentences you wrote, not the bot | One add-on: 17 of 18 chats with the word "add", 0 of 24 without, though <!--answers:addon.ended.before count-->39 of 40<!--/--> end right when the customer answers; 11 of 12 first orders work (separate runs) |
| 5 [An upgrade changes more than its version](dependency.md) | An upgrade can bring changes the stamp does not see | Keep 1.1.0; the slowdown likely came with Python 3.14 |

**How to read a verdict.** "Better" or "worse" means the gap's interval does not
reach zero. "Can't tell" means it does, and compare prints about how many chats
a side would settle it. "No gap seen" means both sides scored the same
([compare.py](../src/agent_observability/evaluate/compare.py)). Only card 1 ran in one job.
Cards 2 to 5 pool separate runs in alternating order. A model, a commit, a page
or a server version cannot share one job. A side can drift between runs, so
their gaps carry that caveat.

**What runs by one command.** Cards 1 and 5. The bench has five switches: the
host's check, the receipt, the order lock, the temperature, and how often the scripted customer
answers the bot ([answers.py](../src/agent_observability/evaluate/answers.py)). An
experiment page changes one of them in one job ([catch.toml](catch.toml); [consent.toml](consent.toml)
is the order lock's page, [temperature.toml](temperature.toml) Chapter 3's). A rapid-mlx upgrade has its own command,
[release-check.sh](release-check.sh) behind `make release-check`, and so has a change
to the prompt or a tool: [promise-check.sh](promise-check.sh) behind `make promise-check`
plays four customers on the old code and on yours. A model, a prompt
line or a customer's wording is not a switch: cards 2 to 4 say how they ran by hand.

**Which text was tested.** The model reads the prompt and every tool's
description with every message, so one new sentence can undo a result that has
nothing to do with it. A commit says that code changed, not whether the model
reads anything new. So each result file also holds a fingerprint of the prompt and
of each tool's text, taken from the saved chats. Change one, and `make check` names
the findings recorded before the change and the pages that show them. `make pages`
then writes it beside the date of the count, as "(prompt changed since)". A new
or removed tool counts as a change too. To see what changed, `make compare` prints the
changed lines of the prompt and of each tool between two saved runs. A
[replay](../deep-dish/first-order/) sends old and new requests in one job, so its result
file holds the fingerprints of each request. Card 3 compares two prompts, so its
files hold one set for each.

That flags a result to measure again. It does not say that the result broke, or
which sentence would break it: that takes a run, such as `make promise-check`. It
covers the findings in [findings.toml](../resources/results/findings.toml), so not
cards 2 to 5. It does not see a change to what a tool returns, to the FAQ files or
to the messages that the host itself sends the model, such as a correction
([texts.py](../src/agent_observability/evaluate/texts.py)).

**Disk cache.** From 13 December 2026, `make model` and `make up` start rapid-mlx
with no prompt cache loaded from disk (`--disable-disk-caches`). Most recorded starts
loaded one (8 to 14 entries). The exceptions: card 1's job kept no model log, cards
2 and 3 ran after the change, and one of the two recorded logs of card
5's first 1.1.8 start shows no load. Per the code, only the first request after each
start differs, so the medians on the cards should barely move: a guess, not measured. The stamp does not record this setting.

The run records are not in the repository; every number on a card was copied
from them. The rerun commands let you make your own.
