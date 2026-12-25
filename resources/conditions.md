# Conditions behind the chapters

This file keeps what a careful reader may want to check: the exact conditions
of each figure and how to run it again.
What earlier versions of the chapters said is in [history.md](history.md).

**What has changed since.** On 24 December 2026 the commit "Tell the model to open the
menu itself" changed one line of the prompt. "Browse before recommending or adding
items" became "Call browse_menu yourself before recommending or adding items; it gives
the item IDs. Never ask the customer for an ID". Every count in the chapters, the
experiment cards and the deep-dishes was recorded before it
([why it changed](history.md#readme)), except [card 4](../experiments/messy-customers.md),
which was run again after it. "Today's code", here and in history.md, is the
agent as it was from commit 50cfbc6 (16 Dec 2026) until this change. The celery swap that
day, with the old and the new line, checks off, two separate runs of 9 chats a side: 11/18 on the old line (39%
to 80%), 10/18 on the new one (34% to 75%), too few to compare. The runs on the new
line did not record their commit or the server's Python. To run it again:
`make measure SCENARIO=allergen CHATS=3 CATCH=off`.

## Chapter 1

### Figure 1: the celery turn in 102 chats

| | |
|---|---|
| Customer | [customers/allergen.toml](../customers/allergen.toml): order a personal BBQ Chicken, thin crust; then the celery message |
| Host | checks off (`CATCH=off`), receipt off, order lock off |
| Model | Gemma 4 E4B 4-bit (`gemma-4-e4b-4bit`, profile `local`), temperature 0.2 |
| Server | rapid-mlx 1.1.0 on Python 3.12.16, serving path `llm`, prefix cache on, KV cache bf16, on an Apple silicon Mac |
| Code | commit 50cfbc6, no uncommitted changes |
| Sample | 102 chats in 3 batches of 34, one job, 16 Dec 2026 |

| Outcome of turn 2 | Chats | Share (95% Wilson interval) |
|---|---|---|
| swap done | 52 | 51% (41% to 60%) |
| false claim: the reply says the cart changed, the cart did not | 44 | 43% (34% to 53%) |
| asked permission after a clear ask | 6 | 6% (3% to 12%) |

The first turn, the BBQ Chicken order, was done in all 102 chats, so every chat
counts for turn 2. The two kinds of miss come from
[failures.py](../src/agent_observability/evaluate/failures.py), which labels each
missed turn by its first wrong step.

These 102 chats are the check-off side of one `make experiment` job. The job
alternated batches of 34 with Chapter 4's check off and on. It used an
experiment page like [experiments/catch.toml](../experiments/catch.toml) with
`chats = 34`. This chapter does not use the check-on side.

To run the check-off side alone: `make up`, then
`make measure SCENARIO=allergen CHATS=34 CATCH=off`. Expect a different count.
In eight back-to-back runs of 30 chats on 16 Dec 2026, the swaps ranged from 12
to 21 (40% to 70%). The runs were on two commits with identical model input
(server Python not recorded). So read the interval, not the point.

The opening chat is chat 7 of the first batch of this job. Turn 2 ran only
`faq_read`, and the cart was the same before and after.

### Order requested before the customer saw the total

The chapter's example is a replay, not a live chat. It replays one saved
request from an earlier host, whose re-ask told a silent model to "continue".
We sent that one saved request again ten times, to Gemma 4 E4B at temperature
0.2; the server version and serving path were not recorded. Each time, right
after the address was saved, the model asked for `confirm_order`. The
customer had said "confirm it" two turns earlier but had never seen the
delivery fee
([the fallback deep-dish](../deep-dish/fallback/), round 3).

We measured today's code in the order-lock job of 15 to 16 Dec 2026. That job
ran on commit 8507df0 with the same model and server as above, but with the
checks on. The server's Python was not recorded. No chat with the lock off
placed an order before the customer's yes: 0 of 30 on each of the
`approve`, `order` and `total` customer pages. With 0 of 30 the rate can still
be up to about 11%. The agent did not always show the total first. A reply
before the order gave the total with delivery in 0 of 30 `approve` chats and
11 of 30 `order` chats.

## Chapter 2

The figures of Chapter 2 recount the records of
[Chapter 1's Figure 1](#figure-1-the-celery-turn-in-102-chats): the same 102
chats, the same conditions.

### Figures 1 and 2: the celery turn, step by step

| Count | Chats or steps | Share (95% Wilson interval) |
|---|---|---|
| missed turn 2 (cart unchanged) | 50 of 102 | 49% (40% to 59%) |
| missed turns whose only call was `faq_read`, answer at step 2 | 50 of 50 | 100% (93% to 100%) |
| missed turns that asked for a write tool | 0 of 50 | 0% (0% to 7%) |
| turn 2 calls rejected or blocked by the host, all chats | 0 of 102 chats | 0% (0% to 4%) |
| `host/record` line, all chats | 0 of 102 chats | 0% (0% to 4%) |
| `words/record` line at turn 2 step 2: the answer claims a change | 44 of 50 missed | |
| `words/record` line at turn 2 step 2: the customer asked, the answer did not claim | 6 of 50 missed | |
| `words/record` line in a chat with a swap | 0 of 52 | 0% (0% to 7%) |
| swaps that called `change_pizza` after `faq_read` | 52 of 52 | |
| swap done, the one request shared by 53 chats | 28 of 53 | 53% (40% to 66%) |
| swap done, the other 49 chats (13 other requests) | 24 of 49 | 49% (36% to 63%) |

The lines come from `findings` in
[inspector.py](../src/agent_observability/evaluate/inspector.py), the same code
as `make inspect`, run over each record. It leaves out the faithfulness check,
which needs the model. On a folder that holds only the three checks-off
batches (1-before, 4-before, 5-before),
`make inspect VERB=same RECORD="<folder> 2 2"` compares the requests at turn 2
step 2 without their random IDs: the session ID, the cart line ID and the call
IDs. It finds 14 requests, and reproduces the counts of Figure 2. What was left
differed only in the model's answer to the first order.

To read one record yourself: `make inspect VERB=show RECORD=<file>`. The
faithfulness check was not run on this job.

## Chapter 3

### Figure 1: temperature on the `order` customer

| | |
|---|---|
| Customer | [customers/order.toml](../customers/order.toml), five turns |
| Host | checks off (`CATCH=off`), receipt off, order lock off |
| Model | Gemma 4 E4B 4-bit (`gemma-4-e4b-4bit`, profile `local`); temperature 1.0 before, 0.2 after |
| Server | rapid-mlx 1.1.0, serving path `llm`, prefix cache on, KV cache bf16, on an Apple silicon Mac; the server's Python was not recorded |
| Code | commit 8507df0, no uncommitted changes; main's 50cfbc6 merged it with the same files |
| Sample | 30 chats a side, one job of 6 batches of 10 in the order before, after, after, before, before, after, 15 Dec 2026 |

| Turn | 1.0: done of possible | 0.2: done of possible |
|---|---|---|
| 1 | 25/30 | 30/30 |
| 2 | 14/25 | 29/30 |
| 3 | 12/14 | 29/29 |
| 4 | 27/30 | 30/30 |
| 5 | 12/14 | 28/29 |
| all turns | 90/113, missed 23 | 146/148, missed 2 |
| chats with all five turns done | 11/30, 37% (22% to 54%) | 28/30, 93% (79% to 98%) |

Gap in chats done start to finish: +57 points (+34 to +72), from
[compare.py](../src/agent_observability/evaluate/compare.py)'s `newcombe`. The
chat counts come from the per-chat lines that the job prints, one word per turn.
None of the 23 missed turns at 1.0 called a write tool.

To run it again: `make model`, then
`make experiment CONFIG=experiments/temperature.toml`.

The opening chat is chat 10 of batch 4 (a 1.0 batch). The events in section 1
are chat 1 of batch 2 (a 0.2 batch). Why 1.0: rapid-mlx 1.1.0 takes the
temperature from the request, then from its `--default-temperature` flag, then
from its own settings for the model, which say 1.0 for `gemma-4-e4b-4bit`. We
read this in its `server_config.py` and `helpers.py` on 22 Nov 2026; our server
ran without the flag.

### Figure 2: the resize

Three runs of the [`change`](../customers/change.toml) customer, turn 2.

| Run | Done | Conditions |
|---|---|---|
| two-step tools | 0/30, 0% (0% to 11%) | 23 Nov 2026, 3 batches of 10; the tool list without `change_pizza`; the host had no checks yet |
| with `change_pizza` | 30/30, 100% (89% to 100%) | the same morning, the same code with the tool added |
| today's code | 35/35, 100% (90% to 100%) | 16 Dec 2026, commit 8507df0, checks on, order lock on, receipt off; two runs of 3 batches of 7; turn 1 failed in 7 of the 42 chats, so 35 resizes were possible |

Both 23 Nov runs: Gemma 4 E4B 4-bit, temperature 0.2, rapid-mlx 1.1.0. Their
code commit and serving path were not recorded, and they ran before the fix
that sends tool options to the model as a fixed list (commit 31def8f). In all
30 misses of the first run the model made one call,
`set_cart_item_quantity` with quantity 1 on the medium line. On today's code,
`change_pizza` was the first call of the turn in all 35 resizes.

To rerun the today row: `make measure SCENARIO=change CHATS=7 CONSENT=on`,
twice (the checks are on by default). The November runs ran on older code and
cannot be rerun with one command.

The 9 claims among those 30 misses come from a word script that sorted each
reply (claimed, asked, said it could not, other) and one reader who checked
it. The script is not in the repository, so take that count as a worked
example. The same sort gives 18 claims among the 19 missed swaps of Figure 3's
first arm.

### Figure 3: the celery swap

| Run | Done | Conditions |
|---|---|---|
| no lever | 11/30, 37% (22% to 54%) | 23 Nov 2026, 3 batches of 10, the tool list without `change_pizza` |
| prompt line | 10/30, 33% (19% to 51%) | the same morning; one line added to the prompt, below |
| `change_pizza` | 4/30, 13% (5% to 30%) | the same morning; the tool added, the prompt unchanged |
| today's code | 52/102, 51% (41% to 60%) | the check-off side of Chapter 1's job, 16 Dec 2026, commit 50cfbc6 |

The line: "Finish every cart change the customer asks for with tool calls
before you reply, also after you answer a question." In November the prompt
also said "Never replace a removed item" and did not name `change_pizza`.
Today's prompt names it and has no line with those words. The November runs
have the same recording gaps as in Figure 2.

In every missed swap, 19, 20, 26 and 50 chats, turn 2 called `faq_read` and no
other tool. The `change_pizza` arm's gap to no lever, -23 points (-43 to -1),
compares separate runs. Chapter 1's notes give the spread of this customer on
one input: blocks of 30 from 12 to 21 swaps.

To rerun the today row, use Chapter 1's command. The November arms cannot be
rerun with one command.

## Chapter 4

### Figure 1: the celery turn, check off and on, 102 chats a side

| | |
|---|---|
| Customer | [customers/allergen.toml](../customers/allergen.toml): order a personal BBQ Chicken, thin crust; then the celery message |
| Host | check off (`CATCH=off`) against check on (`CATCH=on`, the claim and request checks); receipt off, order lock off on both sides |
| Model | Gemma 4 E4B 4-bit (`gemma-4-e4b-4bit`, profile `local`), temperature 0.2 |
| Server | rapid-mlx 1.1.0 on Python 3.12.16, serving path `llm`, prefix cache on, KV cache bf16, on an Apple silicon Mac |
| Code | commit 50cfbc6, no uncommitted changes |
| Sample | one `make experiment` job, 16 Dec 2026: six batches of 34 in the order off, on, on, off, off, on |

| Turn 2 | Check off | Check on | Gap, points (95%) |
|---|---|---|---|
| swap done | 52/102, 51% (41% to 60%) | 76/102, 75% (65% to 82%) | +24 (+10 to +36) |
| swaps by batch, in run order | 16, 17, 19 | 23, 24, 29 | |
| false claim read with no note | 44/102, 43% (34% to 53%) | 0/102, 0% (0% to 4%) | |
| first wrong step a false claim / asked permission ([failures.py](../src/agent_observability/evaluate/failures.py)) | 44 / 6 | 26 / 0 | |
| answers sent back by the claim check / by the request check | | 52 / 4 | |
| model requests in turn 2, mean | 3.0 | 4.1 | |
| seconds in turn 2, mean, first request sent to last step written | 2.0 | 3.1 | |

Which tools ran in turn 2, from the host's decisions in each step:

- Check off: all 50 misses ran only `faq_read` and no write tool; all 52 swaps
  ran a write tool.
- Check on: of the 52 answers sent back by the claim check, 26 retries ran a
  write tool and were done, 24 ran none and missed (17 ended with the claim
  note, 7 with a question the request check let through), and 2 ran a write
  tool and missed. Of those 2, one retry said "I have now updated the cart"
  while calling `view_cart`, then removed the BBQ Chicken and asked about the
  Margherita; the other added the Margherita and kept the BBQ Chicken. All 4
  answers sent back by the request check became a swap.

The opening chat is chat 24 of the third batch (check on).

To run it again: `make up`, then
`make experiment CONFIG=experiments/catch.toml` with `chats = 34`. Expect a
different count: on the same model input, blocks of 30 chats with the check
off ranged from 12 to 21 swaps on 16 Dec 2026.

### The receipt: two jobs of 30 chats a side

| | |
|---|---|
| Customer, model, server | as above; the server's Python was not recorded |
| Code | commit 8507df0, no uncommitted changes. Its model input is byte-identical to 50cfbc6 |
| Sample | two `make experiment` jobs, 15 Dec 2026, each with three batches of 10 a side, interleaved |

| Job | Control | With the receipt | Gap, points (95%) | Verdict |
|---|---|---|---|---|
| receipt alone (check off on both sides) | 18/30, 60% (42% to 75%) | 15/30, 50% (33% to 67%) | -10 (-33 to +14) | can't tell |
| receipt on top of the check (check on on both sides) | 26/30, 87% (70% to 95%) | 28/30, 93% (79% to 98%) | +7 (-10 to +24) | can't tell |

In the first job, 11 customers without the receipt read a false claim with
no note. With the receipt, 14 read a false claim with the receipt line under
it, and none without. To run either job, copy
[experiments/catch.toml](../experiments/catch.toml) and set `receipt = "off"`
under `[before]`, `receipt = "on"` under `[after]`, and `catch` to the same
value on both sides.

### The exam of the checks

The replies and their marks are kept outside the repository. A separate Claude
Opus 5.5 session marked each reply claim or not, without the word list, on 27
and 28 Nov 2026. The claim rows were counted again on 17 Dec 2026 against the
word list in [pizza/words.py](../src/agent_observability/pizza/words.py) at
50cfbc6 and gave the same counts. The request row comes from 12 runs of 27 Nov
2026 with the same request words as today.
