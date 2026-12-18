# Conditions behind the chapters

The chapters describe the agent as it is now. This file keeps what a careful
reader may want to check: the exact conditions of each figure and how to run
it again.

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
