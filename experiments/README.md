# Experiments

For anyone who changes an AI agent in front of customers: a prompt, a model, a
dependency. Such a change usually ships on a few good demo chats, and a few chats
can point the wrong way. These cards are five changes we tested on the pizza shop
of this repository, with what we got wrong on the way.
[Chapter 5](../chapter-5.md) tells them in short, after six rules of a fair test.

Each card is written the way it ran: the question, the one change, the result, a
verdict, and the command to run it again. Each result has its 95% interval, the
range the true rate likely falls in. A *customer page* is a scripted customer:
what they type, and what the shop's record must show after each message (a
*promise*). The *stamp* is what each run records about itself: model, server,
code, Python. *A B B A* is the run order when the sides cannot share one
job. The old side runs first and last, so a slow drift falls on both sides.

| Card | Question | Verdict |
|---|---|---|
| 1 [The host check](host-check.md) | Does the host's check get the allergen swap done? | Better: 13 to 22 of 30 |
| 2 [Setup or model?](setup-or-model.md) | Change the model, or fix the setup around it? | The setup fix won; the model swap broke tool calls |
| 3 [Prompt line or model?](prompt-line.md) | Is a question the bot asks twice the model, or our prompt line? | One rewording fixed one model's first turn; the other likely got worse, not settled (separate runs) |
| 4 [Messy customers](messy-customers.md) | Do tidy customer pages overstate the bot? | Wording alone moved the first turn by 29 to 95 points (separate runs) |
| 5 [I upgraded a dependency](dependency.md) | Is rapid-mlx 1.1.8 safe to ship? | Keep 1.1.0; the stamp missed a second change, Python |

**How to read a verdict.** "Better" or "worse" means the gap's interval does not
reach zero. "Can't tell" means it does, and compare prints about how many chats
a side would settle it. "No gap seen" means both sides scored the same
([compare.py](../src/agent_observability/compare.py)). Only card 1 ran in one job.
Cards 2 to 5 pool separate runs in alternating order. A model, a commit, a page
or a server version cannot share one job. A side can drift between runs, so
their gaps carry that caveat.

**What runs by one command.** Cards 1 and 5. The bench has four switches: the
host's check, the receipt, the order lock and the temperature. An experiment page
changes one of them in one job ([catch.toml](catch.toml); [consent.toml](consent.toml)
is the order lock's page). A rapid-mlx upgrade has its own command,
[release-check.sh](release-check.sh) behind `make release-check`. A model, a prompt
line or a customer's wording is not a switch: cards 2 to 4 say how they ran by hand.

**Disk cache.** From 13 December 2026, `make model` and `make up` start rapid-mlx
with no prompt cache loaded from disk (`--disable-disk-caches`). Most recorded starts
loaded one (8 to 14 entries). The exceptions: card 1's job kept no model log, card
2's two Bolt starts found no cache to load, and one of the two recorded logs of card
5's first 1.1.8 start shows no load. Per the code, only the first request after each
start differs, so the medians on the cards should barely move: a guess, not measured. The stamp does not record this setting.

The run records are not in the repository; every number on a card was copied
from them. The rerun commands let you make your own.
