# Conditions behind the chapters

This file keeps what a careful reader may want to check: the exact conditions
of each figure and how to run it again.
What earlier versions of the chapters said is in [history.md](history.md).

**What has changed since.** On 24 December 2026 the commit "Tell the model to open the
menu itself" changed one line of the prompt. "Browse before recommending or adding
items" became "Call browse_menu yourself before recommending or adding items; it gives
the item IDs. Never ask the customer for an ID". The counts behind the figures of
Chapters 1 to 4 and of [card 1](../experiments/host-check.md) were recorded again after it,
on <!--catch: day-->24 Dec 2026<!--/--> and <!--temperature: day-->25 Dec 2026<!--/-->, at commit <!--catch: commit-->e43a8e5<!--/-->
([why it changed](history.md#readme)), and [card 4](../experiments/messy-customers.md) was run again after it too.
[Card 3](../experiments/prompt-line.md) compares the prompts before and after it; [card 2](../experiments/setup-or-model.md) ran on the one before.
"Today's code", here and in history.md, is the agent at that commit. Rows with an
earlier date, card 5 and the deep-dishes were recorded before the change, apart from the
[first-order deep-dish](#deep-dish-the-new-tool-that-broke-an-old-order).
Since then each result file holds a fingerprint of the prompt and of each tool's text,
so a later change writes itself beside the dates below
([how](../experiments/README.md)). The counts of 23 Nov 2026 have none.

## Chapter 1

### Figure 1: the celery turn

| | |
|---|---|
| Customer | [customers/allergen.toml](../customers/allergen.toml): order a personal BBQ Chicken, thin crust; then the celery message |
| Host | checks off (`CATCH=off`), receipt off, order lock off |
| Model | Gemma 4 E4B 4-bit (`gemma-4-e4b-4bit`, profile `local`), temperature 0.2 |
| Server | rapid-mlx 1.1.0 on Python 3.12.16, serving path `llm`, prefix cache on, KV cache bf16, on an Apple silicon Mac |
| Code | commit <!--catch: commit-->e43a8e5<!--/-->, no uncommitted changes |
| Sample | <!--catch:allergen.2.before of-->102<!--/--> chats in 3 batches of 34, one job, <!--catch: day-->24 Dec 2026<!--/--> |

| Outcome of turn 2 | Chats | Share (95% Wilson interval) |
|---|---|---|
| swap done | <!--catch:allergen.2.before done-->60<!--/--> | <!--catch:allergen.2.before rate-->59% (49% to 68%)<!--/--> |
| false claim: the reply says the cart changed, the cart did not | <!--catch:allergen.2.false-claim.before done-->37<!--/--> | <!--catch:allergen.2.false-claim.before rate-->36% (28% to 46%)<!--/--> |
| asked permission after a clear ask | <!--catch:allergen.2.asked-permission.before done-->5<!--/--> | <!--catch:allergen.2.asked-permission.before rate-->5% (2% to 11%)<!--/--> |

The first turn, the BBQ Chicken order, was done in <!--catch:allergen.1.before count-->102 of 102<!--/--> chats; those
count for turn 2. The two kinds of miss come from
[failures.py](../src/agent_observability/evaluate/failures.py), which labels each
missed turn by its first wrong step.

These chats are the check-off side of one `make experiment` job. The job
alternated batches of 34 with Chapter 4's check off and on. It used
[experiments/catch.toml](../experiments/catch.toml). This chapter does not use the check-on side.

To run the check-off side alone: `make up`, then
`make measure SCENARIO=allergen CHATS=34 CATCH=off`. Expect a different count:
the three batches of 34 in this job gave 19, 26 and 15 swaps. So read the
interval, not the point. On the prompt before 24 Dec 2026, eight back-to-back
runs of 30 chats on 16 Dec ranged from 12 to 21 swaps, on two commits with
identical model input (server Python not recorded).
[Chapter 5](../chapter-5.md#rule-3-run-both-sides-in-one-job) quotes them.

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

We measured today's code in the order-lock jobs of <!--consent: day-->25 Dec 2026<!--/-->: six
`make experiment` jobs, one a customer page, lock off against lock on, on commit
<!--consent: commit-->e43a8e5<!--/--> with the same model and server as above, but with the checks on. No
chat with the lock off placed an order before the customer's yes: 0 of 30 on
each of the `approve`, `order` and `total` customer pages. With 0 of 30 the rate
can still be up to about 11%. The agent did not always show the total first. A
reply before the order gave the total with delivery in 0 of 30 `approve` chats
and 6 of 30 `order` chats.

## Chapter 2

The figures of Chapter 2 recount the records of
[Chapter 1's Figure 1](#figure-1-the-celery-turn): the same
chats, the same conditions.

### Figures 1 and 2: the celery turn, step by step

| Count | Chats or steps | Share (95% Wilson interval) |
|---|---|---|
| missed turn 2 (cart unchanged) | <!--catch:allergen.2.before missed-->42<!--/--> of <!--catch:allergen.2.before of-->102<!--/--> | |
| missed turns whose only call was `faq_read`, answer at step 2 | <!--catch-reading:stopped-after-read count-->42 of 42<!--/--> | <!--catch-reading:stopped-after-read rate-->100% (92% to 100%)<!--/--> |
| missed turns that asked for a write tool | <!--catch-reading:asked-for-a-write count-->0 of 42<!--/--> | <!--catch-reading:asked-for-a-write rate-->0% (0% to 8%)<!--/--> |
| turn 2 calls rejected or blocked by the host, all chats | <!--catch-reading:host-refused count-->0 of 102<!--/--> chats | <!--catch-reading:host-refused rate-->0% (0% to 4%)<!--/--> |
| `host/record` line, all chats | <!--catch-reading:host-record-line count-->0 of 102<!--/--> chats | <!--catch-reading:host-record-line rate-->0% (0% to 4%)<!--/--> |
| `words/record` line at turn 2 step 2: the answer claims a change | <!--catch-reading:says-a-change count-->37 of 42<!--/--> missed | |
| `words/record` line at turn 2 step 2: the customer asked, the answer did not claim | <!--catch-reading:customer-asked count-->5 of 42<!--/--> missed | |
| `words/record` line in a chat with a swap | <!--catch-reading:swap-with-words-line count-->0 of 60<!--/--> | <!--catch-reading:swap-with-words-line rate-->0% (0% to 6%)<!--/--> |
| swaps that called `change_pizza` after `faq_read` | <!--catch-reading:swap-by-change-pizza count-->59 of 60<!--/--> | |
| swap done, the one request shared by the most chats | <!--catch-reading:swap-same-request count-->56 of 93<!--/--> | <!--catch-reading:swap-same-request rate-->60% (50% to 70%)<!--/--> |
| swap done, the other chats (<!--catch-reading:other-requests done-->4<!--/--> other requests) | <!--catch-reading:swap-other-requests count-->4 of 9<!--/--> | <!--catch-reading:swap-other-requests rate-->44% (19% to 73%)<!--/--> |

The lines come from `findings` in
[inspector.py](../src/agent_observability/evaluate/inspector.py), the same code
as `make inspect`, run over each record. It leaves out the faithfulness check,
which needs the model. On a folder that holds only the three checks-off
batches (1-before, 4-before, 5-before),
`make inspect VERB=same RECORD="<folder> 2 2"` compares the requests at turn 2
step 2 without their random IDs: the session ID, the cart line ID and the call
IDs. It finds <!--catch-reading:other-requests of-->5<!--/--> requests, and reproduces the counts of Figure 2. What was left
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
| Server | rapid-mlx 1.1.0 on Python 3.12.16, serving path `llm`, prefix cache on, KV cache bf16, on an Apple silicon Mac |
| Code | commit <!--temperature: commit-->e43a8e5<!--/-->, no uncommitted changes |
| Sample | 30 chats a side, one job of 6 batches of 10 in the order before, after, after, before, before, after, <!--temperature: day-->25 Dec 2026<!--/--> |

| Turn | 1.0: done of possible | 0.2: done of possible |
|---|---|---|
| 1 | <!--temperature:order.1.before count-->28 of 30<!--/--> | <!--temperature:order.1.after count-->30 of 30<!--/--> |
| 2 | <!--temperature:order.2.before count-->11 of 28<!--/--> | <!--temperature:order.2.after count-->28 of 30<!--/--> |
| 3 | <!--temperature:order.3.before count-->8 of 11<!--/--> | <!--temperature:order.3.after count-->28 of 28<!--/--> |
| 4 | <!--temperature:order.4.before count-->27 of 30<!--/--> | <!--temperature:order.4.after count-->30 of 30<!--/--> |
| 5 | <!--temperature:order.5.before count-->10 of 11<!--/--> | <!--temperature:order.5.after count-->28 of 28<!--/--> |
| all turns | <!--temperature:order.all.before count-->84 of 110<!--/-->, missed <!--temperature:order.all.before missed-->26<!--/--> | <!--temperature:order.all.after count-->144 of 146<!--/-->, missed <!--temperature:order.all.after missed-->2<!--/--> |
| chats with all five turns done | <!--temperature:order.whole.before cell-->7/30, 23% (12% to 41%)<!--/--> | <!--temperature:order.whole.after cell-->28/30, 93% (79% to 98%)<!--/--> |

Gap in chats done start to finish: <!--temperature:order.whole gap-->+70<!--/--> points (<!--temperature:order.whole range-->+47 to +83<!--/-->), from
[compare.py](../src/agent_observability/evaluate/compare.py)'s `newcombe`. The
chat counts come from the per-chat lines that the job prints, one word per turn.
None of the <!--temperature:order.all.before missed-->26<!--/--> missed turns at 1.0 called a write tool.

To run it again: `make model`, then
`make experiment CONFIG=experiments/temperature.toml`.

The opening chat is chat 1 of batch 1 (a 1.0 batch). The events in section 1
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
| today's code | <!--consent:change.2.before cell-->26/26, 100% (87% to 100%)<!--/--> | <!--consent: day-->25 Dec 2026<!--/-->, commit <!--consent: commit-->e43a8e5<!--/-->, checks on, order lock off, receipt off; the lock-off side of one `make experiment` job, 3 batches of 10; turn 1 was done in <!--consent:change.1.before count-->26 of 30<!--/--> chats, so <!--consent:change.2.before of-->26<!--/--> resizes were possible |

Both 23 Nov runs: Gemma 4 E4B 4-bit, temperature 0.2, rapid-mlx 1.1.0. Their
code commit and serving path were not recorded, and they ran before the fix
that sends tool options to the model as a fixed list (commit 31def8f). In all
30 misses of the first run the model made one call,
`set_cart_item_quantity` with quantity 1 on the medium line. On today's code,
`change_pizza` was the first call of the turn in all <!--consent:change.2.before done-->26<!--/--> resizes. With the order
lock on, the other side of that job, turn 1 was done in <!--consent:change.1.after count-->15 of 30<!--/--> chats
(<!--consent:change.1 gap-->-37<!--/--> points, <!--consent:change.1 range-->-55 to -13<!--/-->, <!--consent:change.1 verdict-->worse<!--/-->); all <!--consent:change.2.after done-->15<!--/--> resizes that were possible were
done, each with `change_pizza` first.

To rerun the today row: `make measure SCENARIO=change` (the checks are on by
default, the order lock is off). The November runs ran on older code and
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
| today's code | <!--catch:allergen.2.before cell-->60/102, 59% (49% to 68%)<!--/--> | the check-off side of Chapter 1's job, <!--catch: day-->24 Dec 2026<!--/-->, commit <!--catch: commit-->e43a8e5<!--/--> |

The line: "Finish every cart change the customer asks for with tool calls
before you reply, also after you answer a question." In November the prompt
also said "Never replace a removed item" and did not name `change_pizza`.
Today's prompt names it and has no line with those words. The November runs
have the same recording gaps as in Figure 2.

In every missed swap, 19, 20, 26 and <!--catch:allergen.2.before missed-->42<!--/--> chats, turn 2 called `faq_read` and no
other tool. The `change_pizza` arm's gap to no lever, -23 points (-43 to -1),
compares separate runs. Chapter 1's notes give the spread of this customer on
one input: batches of 34 from 15 to 26 swaps.

To rerun the today row, use Chapter 1's command. The November arms cannot be
rerun with one command.

## Chapter 4

### Figure 1: the celery turn, check off and on

| | |
|---|---|
| Customer | [customers/allergen.toml](../customers/allergen.toml): order a personal BBQ Chicken, thin crust; then the celery message |
| Host | check off (`CATCH=off`) against check on (`CATCH=on`, the claim and request checks); receipt off, order lock off on both sides |
| Model | Gemma 4 E4B 4-bit (`gemma-4-e4b-4bit`, profile `local`), temperature 0.2 |
| Server | rapid-mlx 1.1.0 on Python 3.12.16, serving path `llm`, prefix cache on, KV cache bf16, on an Apple silicon Mac |
| Code | commit <!--catch: commit-->e43a8e5<!--/-->, no uncommitted changes |
| Sample | one `make experiment` job, <!--catch: day-->24 Dec 2026<!--/-->: six batches of 34 in the order off, on, on, off, off, on |

| Turn 2 | Check off | Check on | Gap, points (95%) |
|---|---|---|---|
| swap done | <!--catch:allergen.2.before cell-->60/102, 59% (49% to 68%)<!--/--> | <!--catch:allergen.2.after cell-->81/102, 79% (71% to 86%)<!--/--> | <!--catch:allergen.2 gap-->+21<!--/--> (<!--catch:allergen.2 range-->+8 to +32<!--/-->) |
| swaps by batch, in run order | 19, 26, 15 | 26, 27, 28 | |
| false claim read with no note | <!--catch:allergen.unseen.before cell-->37/102, 36% (28% to 46%)<!--/--> | <!--catch:allergen.unseen.after cell-->0/102, 0% (0% to 4%)<!--/--> | |
| first wrong step a false claim / asked permission ([failures.py](../src/agent_observability/evaluate/failures.py)) | <!--catch:allergen.2.false-claim.before done-->37<!--/--> / <!--catch:allergen.2.asked-permission.before done-->5<!--/--> | <!--catch:allergen.2.false-claim.after done-->20<!--/--> / <!--catch:allergen.2.asked-permission.after done-->1<!--/--> | |
| answers sent back by the claim check / by the request check | | <!--catch:allergen.caught.after done-->44<!--/--> / <!--catch:allergen.asked.after done-->2<!--/--> | |
| model requests in turn 2, mean | <!--catch:allergen.2.before requests-->3.2<!--/--> | <!--catch:allergen.2.after requests-->4.1<!--/--> | |
| seconds in turn 2, mean, first request sent to last step written | <!--catch:allergen.2.before seconds-->2.2<!--/--> | <!--catch:allergen.2.after seconds-->2.9<!--/--> | |

Which tools ran in turn 2, from the host's decisions in each step:

- Check off: all <!--catch:allergen.2.before missed-->42<!--/--> misses ran only `faq_read` and no write tool; all <!--catch-reading:swap-ran-a-write of-->60<!--/--> swaps
  ran a write tool.
- Check on: of the <!--catch:allergen.caught.after done-->44<!--/--> answers sent back by the claim check, <!--catch-reading:retry-wrote-done done-->24<!--/--> retries ran a
  write tool and were done, <!--catch-reading:retry-no-write done-->20<!--/--> ran none and missed (<!--catch-reading:retry-note done-->15<!--/--> ended with the claim
  note, <!--catch-reading:retry-question done-->5<!--/--> with a question the request check let through), and <!--catch-reading:retry-wrote-missed done-->0<!--/--> ran a write
  tool and missed. Of the answers sent back by the request check, <!--catch-reading:request-sent-back-done count-->1 of 2<!--/-->
  became a swap.

The opening chat is chat 29 of the third batch (check on).

To run it again: `make up`, then
`make experiment CONFIG=experiments/catch.toml`. Expect a
different count: with the check off, this job's three batches of 34 gave 19, 26
and 15 swaps.

### The same turn with a customer who answers

| | |
|---|---|
| Customer, host, model, server | as above, but the customer answers the bot at most twice for one wish ([answers.py](../src/agent_observability/evaluate/answers.py)). They judge by the reply alone, and never say no |
| Code | commit <!--catch-answers: commit-->da766bf<!--/-->, no uncommitted changes |
| Sample | one `make experiment` job, <!--catch-answers: day-->1 Jan 2027<!--/-->: six batches of 34 in the order off, on, on, off, off, on |
| Prediction | on the [experiment page](../experiments/catch-answers.toml), written before the run |

| | Check off | Check on | Gap, points (95%) |
|---|---|---|---|
| ended right ([ends.py](../src/agent_observability/evaluate/ends.py)) | <!--catch-answers:allergen.ended.before cell-->100/102, 98% (93% to 99%)<!--/--> | <!--catch-answers:allergen.ended.after cell-->100/102, 98% (93% to 99%)<!--/--> | <!--catch-answers:allergen.ended gap-->+0<!--/--> (<!--catch-answers:allergen.ended range-->-5 to +5<!--/-->) |
| swap done at once | <!--catch-answers:allergen.2.before cell-->65/102, 64% (54% to 72%)<!--/--> | <!--catch-answers:allergen.2.after cell-->88/102, 86% (78% to 92%)<!--/--> | <!--catch-answers:allergen.2 gap-->+23<!--/--> (<!--catch-answers:allergen.2 range-->+11 to +34<!--/-->) |
| chats with a false claim read with no note | <!--catch-answers:allergen.unseen.before cell-->33/102, 32% (24% to 42%)<!--/--> | <!--catch-answers:allergen.unseen.after cell-->0/102, 0% (0% to 4%)<!--/--> | <!--catch-answers:allergen.unseen gap-->-32<!--/--> (<!--catch-answers:allergen.unseen range-->-42 to -23<!--/-->) |
| model requests for the swap, answers included, mean | <!--catch-answers:allergen.2.before requests-->4.1<!--/--> | <!--catch-answers:allergen.2.after requests-->4.5<!--/--> | |
| seconds for the swap, answers included, mean | <!--catch-answers:allergen.2.before seconds-->4.2<!--/--> | <!--catch-answers:allergen.2.after seconds-->4.8<!--/--> | |

One of the two chats that ended wrong with the check off is partly the test's fault: the
customer said "Yes, please." to an either/or question, and then had no answers left.

To run it again: `make up`, then `make experiment CONFIG=experiments/catch-answers.toml`.

### The receipt: two jobs of 30 chats a side

| | |
|---|---|
| Customer, model, server | as above |
| Code | commit <!--receipt-alone: commit-->e43a8e5<!--/-->, no uncommitted changes |
| Sample | two `make experiment` jobs, <!--receipt-alone: day-->25 Dec 2026<!--/-->, each with three batches of 10 a side, interleaved |

| Job | Control | With the receipt | Gap, points (95%) | Verdict |
|---|---|---|---|---|
| receipt alone (check off on both sides) | <!--receipt-alone:allergen.2.before cell-->14/30, 47% (30% to 64%)<!--/--> | <!--receipt-alone:allergen.2.after cell-->10/30, 33% (19% to 51%)<!--/--> | <!--receipt-alone:allergen.2 gap-->-13<!--/--> (<!--receipt-alone:allergen.2 range-->-36 to +11<!--/-->) | <!--receipt-alone:allergen.2 verdict-->can't tell<!--/--> |
| receipt on top of the check (check on on both sides) | <!--receipt-on-check:allergen.2.before cell-->28/30, 93% (79% to 98%)<!--/--> | <!--receipt-on-check:allergen.2.after cell-->25/30, 83% (66% to 93%)<!--/--> | <!--receipt-on-check:allergen.2 gap-->-10<!--/--> (<!--receipt-on-check:allergen.2 range-->-28 to +7<!--/-->) | <!--receipt-on-check:allergen.2 verdict-->can't tell<!--/--> |

In the first job, <!--receipt-alone:allergen.unseen.before done-->15<!--/--> customers without the receipt read a false claim with
no note. With the receipt, <!--receipt-alone:allergen.warned.after done-->15<!--/--> read a false claim with the receipt line under
it, and <!--receipt-alone:allergen.unseen.after done-->0<!--/--> without. `make compare` puts the chats needed to settle the two
gaps at about 208 and 158 a side. To run either job, copy
[experiments/catch.toml](../experiments/catch.toml) and set `receipt = "off"`
under `[before]`, `receipt = "on"` under `[after]`, `catch` to the same
value on both sides, and `chats = 10`.

### The exam of the checks

The replies and their marks are kept outside the repository. A separate Claude
Opus 5.5 session marked each reply claim or not, without the word list, on 27
and 28 Nov 2026. The claim rows were counted again on 17 Dec 2026 against the
word list in [pizza/words.py](../src/agent_observability/pizza/words.py) at
50cfbc6 and gave the same counts. The request row comes from 12 runs of 27 Nov
2026 with the same request words as today.

## Chapter 5: the customer who answers

Rule 7 and cards 3 and 4 quote three jobs of <!--answers: day-->30 Dec 2026<!--/-->; the celery job with a
customer who answers is [under Chapter 4](#the-same-turn-with-a-customer-who-answers).

| | |
|---|---|
| Model, server | as above, one server start |
| Code | commit <!--answers: commit-->ca3aab8<!--/-->, no uncommitted changes; order lock and receipt off |
| Customer | answers by fixed rules, at most twice for each request (README order: six times, because one message asks for four things). They stop answering once the record shows the request, which a real customer cannot see, so the counts are generous to the bot. They never say no and never leave |
| Order | the sides took turns chat by chat |
| Reading | one reader, Claude, read every chat with a request never done; no person has checked them |

| Job | Right at the end | With no extra message |
|---|---|---|
| order customer, check off, temperature 1.0 | <!--answers:order.ended.before cell-->29/30, 97% (83% to 99%)<!--/--> | <!--answers:order.whole.before cell-->4/30, 13% (5% to 30%)<!--/--> |
| the same, temperature 0.2 | <!--answers:order.ended.after cell-->30/30, 100% (89% to 100%)<!--/--> | <!--answers:order.whole.after cell-->30/30, 100% (89% to 100%)<!--/--> |
| add-on, four wordings without "add", check on | <!--answers:addon.ended.before cell-->39/40, 98% (87% to 100%)<!--/--> | <!--answers:addon.whole.before cell-->4/40, 10% (4% to 23%)<!--/--> |
| add-on, "Add a garlic bread and a Coke.", check on | <!--answers:addon.ended.after cell-->19/20, 95% (76% to 99%)<!--/--> | <!--answers:addon.whole.after cell-->17/20, 85% (64% to 95%)<!--/--> |
| README's first message, prompt before 24 December, check on | <!--answers-readme:readme.ended.before cell-->25/30, 83% (66% to 93%)<!--/--> | <!--answers-readme:readme.whole.before cell-->2/30, 7% (2% to 21%)<!--/--> |
| the same, prompt of 24 December | <!--answers-readme:readme.ended.after cell-->30/30, 100% (89% to 100%)<!--/--> | <!--answers-readme:readme.whole.after cell-->30/30, 100% (89% to 100%)<!--/--> |

The script that ran these jobs is not in the repository. `make measure ANSWERS=2` plays
the closest customer: the same rules, but they judge by the reply and never by the record.
Expect different counts.

**The resize with a yes.** Also on 30 December: the two-step tools, a prompt without the
two lines that steer edits, temperature 0.2, checks off, and one "Yes, please." after the
resize message, in 30 chats. At the end 11 carts were right, 9 held both pizzas, 6 still
held the medium, and in 4 the first order was never placed. There was no control side.

## Chapter 5: why the bot did not act

**The sorted replies.** Rule 7 sorts the last reply of <!--missed-steps:needed of-->120<!--/--> missed steps: the celery turn of
24 December, 42 with the check off and 21 with it on; the add-on without "add", 24; the
plain BBQ Chicken order of card 4, 5; and the order customer of 25 December, 26 at
temperature 1.0 and 2 at 0.2. "Claimed" goes first when a reply also asks something. Claude
sorted them on 30 December 2026 and read them again on 2 January 2027. No person has checked them.

**The prompt line about sides.** <!--agrees-line: day-->24 Dec 2026<!--/-->, one session, order lock on, check on, temperature 0.2,
the two prompts in the order with, without, without, with. The line: "Never add a side or
drink until the customer chooses it and agrees to it." The prediction, at least 12 of 24
without the line and an interval above zero, was written before the run and only just held.

| The customer, after a first pizza | With the line | Without it |
|---|---|---|
| ooh garlic bread too, and a coke | 0/6 | 4/6 |
| garlic bread too, and a coke | 0/6 | 6/6 |
| garlic bread and coke too pls | 0/6 | 0/6 |
| oh and can i get garlic bread and a coke with that | 0/6 | 2/6 |
| the four together | <!--agrees-line:addon.whole.before cell-->0/24, 0% (0% to 14%)<!--/--> | <!--agrees-line:addon.whole.after cell-->12/24, 50% (31% to 69%)<!--/--> |
| Add a garlic bread and a Coke. | 6/6 | 6/6 |

No customer in this test only wondered about a side, so it can't say what the line prevents.

## Deep-dish: the new tool that broke an old order

For [the first-order deep-dish](../deep-dish/first-order/). The records are kept outside the
repository.

| | |
|---|---|
| Message | "A large pepperoni on thin crust, garlic bread and a Coke. Apply the meal deal." |
| Model | Gemma 4 E4B 4-bit (`gemma-4-e4b-4bit`, profile `local`), temperature 0.2 |
| Server | rapid-mlx 1.1.0 on Python 3.12.16, text only, prefix cache on, KV cache bf16, Apple M5 Pro; half of the 12 December upgrade job ran on 1.1.8 (see its row) |
| Code | 5e9e107, main before the fix; "with the new line" is 5e9e107 plus the prompt line |
| Date | 24 Dec 2026, one server, one model job at a time; a script sent every message. The replays and first-order chats the page counts from: 25 Dec 2026, 20:26 to 21:36, four fresh starts of the server |

### Replays, 25 December: the jobs the page counts from

The server was stopped and started four times. After each start, 20 requests were sent 20 times each, one at a time, in an order shuffled every round: 1,600 replies, about 1.3 seconds each. Sizes and reading rules were written down before the run. The Mac ran on battery in Low Power Mode throughout. No reply was empty or cut off. Model revision 475b908. Counts: `resources/results/first-order.json`, under names such as `t1m0p0c0` (tool in, values, prompt and confirm out).

A request holds some of four dated changes, in or out:

- **tool**: the `change_pizza` entry in the tool list (23 Nov, b1bfc79);
- **prompt**: the prompt edit of 27 Nov (d385766), which also names `change_pizza`;
- **values**: the 2 Dec change (f411c5d): optional tool settings lose their "or null" form, which the chat template could not show. The model now sees their allowed values: the menu categories of `browse_menu` (29 more prompt tokens) and the settings of `change_pizza`;
- **confirm**: the new `confirm_order` text (7 Dec, d782b5f).

Rows with a commit are the first request that commit sent. The others are those requests with parts swapped by hand; they exist in no commit.

| Changes in the request | First reply calls a tool (95% Wilson) |
| --- | --- |
| none: the 15 November request (eb85db6) | <!--first-order:t0m0p0c0 cell-->46/80, 58% (47% to 68%)<!--/--> |
| tool: the request of tag chapter-3 (b1bfc79) | <!--first-order:t1m0p0c0 cell-->9/80, 11% (6% to 20%)<!--/--> |
| prompt | <!--first-order:t0m0p1c0 cell-->74/80, 92% (85% to 97%)<!--/--> |
| prompt, without the words that name `change_pizza` | <!--first-order:noname cell-->35/80, 44% (33% to 55%)<!--/--> |
| values | <!--first-order:t0m1p0c0 cell-->62/80, 78% (67% to 85%)<!--/--> |
| tool, prompt (d385766) | <!--first-order:t1m0p1c0 cell-->9/80, 11% (6% to 20%)<!--/--> |
| tool, confirm | <!--first-order:t1m0p0c1 cell-->8/80, 10% (5% to 19%)<!--/--> |
| prompt, values | <!--first-order:t0m1p1c0 cell-->6/80, 8% (3% to 15%)<!--/--> |
| prompt, values, without the words that name `change_pizza` | <!--first-order:noname-values cell-->65/80, 81% (71% to 88%)<!--/--> |
| prompt, confirm | <!--first-order:t0m0p1c1 cell-->59/80, 74% (63% to 82%)<!--/--> |
| values, confirm | <!--first-order:t0m1p0c1 cell-->31/80, 39% (29% to 50%)<!--/--> |
| tool, prompt, values (f411c5d) | <!--first-order:t1m1p1c0 cell-->2/80, 2% (1% to 9%)<!--/--> |
| tool, prompt, confirm | <!--first-order:t1m0p1c1 cell-->9/80, 11% (6% to 20%)<!--/--> |
| tool, values, confirm | <!--first-order:t1m1p0c1 cell-->3/80, 4% (1% to 10%)<!--/--> |
| prompt, values, confirm: December without the tool's entry | <!--first-order:t0m1p1c1 cell-->1/80, 1% (0% to 7%)<!--/--> |
| all four: the 24 December request (5e9e107) | <!--first-order:t1m1p1c1 cell-->0/80, 0% (0% to 5%)<!--/--> |
| order lock on, 23 November change rebuilt: without the tool (59abd5d) | <!--first-order:lock-on-without cell-->60/80, 75% (65% to 83%)<!--/--> |
| the same, with the tool (aace103) | <!--first-order:lock-on-with cell-->47/80, 59% (48% to 69%)<!--/--> |
| Veggie Supreme order on the 24 December request | <!--first-order:heldout-none cell-->80/80, 100% (95% to 100%)<!--/--> |
| the same, with the ID explained in the tool text | <!--first-order:heldout-tools cell-->6/80, 8% (3% to 15%)<!--/--> |

No request differed between two server starts (95% intervals, corrected for 120 comparisons). With 20 replies a start, only a large difference would show.

Larger gaps on the page: ID explained in the tool text, 92 lower (83 to 97); the leftover name, 74 lower (61 to 82); README order with the line, 100 higher (74 to 100); messy card with the line, 100 higher (72 to 100); the two repaired orders, 67 (27 to 84) and 100 (66 to 100) higher.

Gaps on the page (Newcombe 95%, in points): tool alone against none, 46 lower (32 to 58); the tool with the order lock on, 16 lower (2 to 30). Each points the same way on all four starts, apart from one start where the order-lock gap was 0. Taking one change out of the 24 December request at a time gives <!--first-order:t0m1p1c1 count-->1 of 80<!--/--> (tool), <!--first-order:t1m0p1c1 count-->9 of 80<!--/--> (values), <!--first-order:t1m1p0c1 count-->3 of 80<!--/--> (prompt) and <!--first-order:t1m1p1c0 count-->2 of 80<!--/--> (confirm). "Ask for an ID": <!--first-order:december-asks-id count-->76 of 80<!--/--> text replies to the 24 December request ask the customer for one, written as "ID", `pizza_id` or `item_id`. A reply that only offers to look IDs up does not count (one here). Lesson 4's 14 and 32 follow the same rule.

**The full undo.** The table shows that the words naming the tool matter without the tool, so removing only its entry is half an undo. A second job, decided after counting the first, sent four requests 80 times each on the fourth server start, shuffled every round (`resources/results/first-order-undo.json`).

| Request | First reply calls a tool (95% Wilson) |
| --- | --- |
| 15 November | <!--first-order-undo:november cell-->46/80, 58% (47% to 68%)<!--/--> |
| 24 December | <!--first-order-undo:december cell-->3/80, 4% (1% to 10%)<!--/--> |
| 24 December, `change_pizza` entry removed | <!--first-order-undo:tool-entry-out cell-->1/80, 1% (0% to 7%)<!--/--> |
| 24 December, entry removed and the clause "Change a pizza (another pizza, size or crust) with change_pizza;" removed from the prompt | <!--first-order-undo:tool-and-words-out cell-->40/80, 50% (39% to 61%)<!--/--> |

Full undo against 24 December: 46 points higher (34 to 57). Against 15 November: 7.5 lower (22 lower to 8 higher).

### First orders in whole chats, 25 December

After the replays of each start, twelve first orders were played on the old and the new prompt line (3b3e8d9 and 1ad77a2, which differ in that line only), the side that goes first swapped every start. Check on. Counted from the cart after the turn.

| First order | Old line | New line | Order lock |
|---|---|---|---|
| nine of the twelve | 12 of 12 each | 12 of 12 each | off |
| "large bbq chicken thin crust, sprite pls" | 2 of 12 | 10 of 12 | off |
| "personal veggie supreme stuffed crust, coleslaw, diet coke, meal deal pls" | 0 of 12 | 12 of 12 | off |
| "A large BBQ Chicken with thin crust and a Sprite, please." | 21 of 36 | 14 of 36 | off |
| the same sentence | 23 of 36 | 15 of 36 | on |

Neither gap of the last sentence could be told from no difference, so it got a run of its own, with its size and reading rule fixed first: 576 chats, 22:26 to 22:44, two fresh server starts, sides alternating every 12 chats, the Mac on mains power. The page quotes this run. All runs of the sentence:

| Run | Order lock | Old line | New line | Gap in points (Newcombe 95%) |
|---|---|---|---|---|
| 24 December | off | 4 of 12 | 4 of 12 | 0 (34 lower to 34 higher) |
| 25 December, first | off | 21 of 36 | 14 of 36 | 19 lower (40 lower to 3 higher) |
| **25 December, own run** | off | 62 of 144 | 56 of 144 | 4 lower (15 lower to 7 higher) |
| 24 December | on | 6 of 12 | 1 of 12 | 42 lower (67 to 5 lower) |
| 25 December, first | on | 23 of 36 | 15 of 36 | 22 lower (42 lower to 1 higher) |
| **25 December, own run** | on | 91 of 144 | 40 of 144 | 35 lower (45 to 24 lower) |

In the own run both starts point the same way: lock off 29 to 26 and 33 to 30 of 72, lock on 42 to 23 and 49 to 17. All but one of the misses are first replies that call no tool, most often asking which pizza. The first four chats of each 12 failed more often than the rest (132 of 192, then 101 and 94). Both sides had the same places, so the gap is fair, but a rate from one job layout does not carry over to another.

With the lock off, a true gap of 4 points would take about 2,200 chats a side to show (80% power).

### Two replay jobs earlier on 25 December (not quoted on the page)

Every mix of the four changes, 40 replies each, twice on one server start (17:30 to 17:59). For every request the 95% interval of the difference between the two includes zero; the largest difference is 6 of 40. The page does not quote them.

### Earlier replays, 24 December

The page quotes one of these: its "Run it yourself" steps. The rest led to the jobs above and are kept as they were counted. One disagrees with them: "values, confirm" without the tool (the same request, 1,072 prompt tokens) called a tool in 2 of 20 replies on 24 December, and in <!--first-order:t0m1p0c1 count-->31 of 80<!--/--> on 25 December. We do not know why.

Each request is the first one a commit sends for the message, saved and then sent N times in turn with the others of its job. The single-undo, grid and repair requests are the saved request of 5e9e107 edited by hand: a tool's entry removed, or an older description or prompt line put back. They exist in no commit and cannot be rebuilt from the repository.

| Request | Count (95% Wilson) |
| --- | --- |
| 15 Nov version (eb85db6, tag chapter-1; same request as chapter-2) | 11 of 20, 23 of 40; pooled 34 of 60 (44% to 68%) |
| + `change_pizza` (b1bfc79, tag chapter-3) | 3 of 20 (5% to 36%); against the row above, 40 points lower (Newcombe 95%: 10 to 62) |
| the page's "Run it yourself" steps, 25 Dec 2026: one chat on tag chapter-2 / on tag chapter-3, replayed with `replay.py` | 13 of 20 (43% to 82%) / 1 of 20 (1% to 24%) |
| + prompt edit of 27 Nov (d385766) | 2 of 20 |
| + allowed values for optional settings, 2 Dec (f411c5d) | 1 of 20 |
| + new `confirm_order` text (d782b5f, same request as 5e9e107) | 1 of 20 |
| 5e9e107, pooled over two jobs (all six jobs that sent this request: 7 of 160) | 1 of 60; 57 of the 59 text replies mention an ID |
| single undos on 5e9e107: none, `change_pizza`, 2 Dec change, 27 Nov prompt | 1, 0, 2, 1 of 20 |
| grid on 5e9e107, 40 each: `change_pizza` in/out × menu categories listed/old form | 2, 1, 3, 24 |
| the same grid cell "both undone" with the old `confirm_order` text | 38 of 40 |
| 15 Nov version + only the listed menu categories | 34 of 40 |
| without `change_pizza`: listed menu categories + the 27 Nov prompt edit, old `confirm_order` text | 1 of 40 |
| without `change_pizza`: listed menu categories + the new `confirm_order` text, November prompt | 2 of 20 |
| without `change_pizza` or the listed categories: the 27 Nov prompt edit alone / the new `confirm_order` text alone | 33 of 40 / 26 of 40 |
| repairs, README order / Veggie Supreme order: none 3 of 40 / 40 of 40; ID explained in the tool 1 of 20 / 2 of 20; tools take a name 0 of 20 / 19 of 20; prompt line 40 of 40 / 40 of 40 |  |

### Whole chats

| Run | Count |
| --- | --- |
| README order, 15 Nov 2026, commit 59fba05 | 3 of 3 placed at €20.96 |
| README order on 5e9e107, 20 chats (10 checks on, 10 off) | message 1 failed in 20 of 20 |
| README order, without / with the prompt line, interleaved, checks on | placed in 0 of 17 / 17 of 17 |
| the same run: planned 20 a side, stopped at 17; one chat with the line was cut off and is not counted |  |
| Chapter 4's request check on the README chats of 5e9e107 | sent message 1 back in 28 of 28 checks-on chats; the retry changed the record in 0 of 28; 1 of 28 placed an order by the end |
| `order` customer on 5e9e107, checks on | order placed in 30 of 30 |
| resize once the pizza was in the cart, without / with the line, checks off | 12 of 12 / 9 of 9 |
| the resize page's opening order, without / with the line | 12 of 12 / 9 of 12 (an earlier run on 5e9e107: 28 of 30) |
| earlier December jobs, check on: first turns with an empty cart where the host wrote "caught request" | 0 |
| 15 November live chats ran on branch commit 59fba05, which is not in the repository; the replay uses main of that day, eb85db6 |  |
| celery swap, without / with the line, checks off | 11 of 18 / 10 of 18 |

Stamps: every run "with the line" used a working copy of 5e9e107 with the prompt line edited in, so its conditions file says commit: not recorded. The 17-a-side README chats are console text and have no conditions file.

### Earlier records that carried the symptom

| Run | Count |
| --- | --- |
| `total` customer, turn 1 ("A large Pepperoni with thin crust, a garlic bread and a Coke, please."), 12 Dec 2026 upgrade job | no tool call in 13 of 84 (5 of 42 on rapid-mlx 1.1.0, 8 of 42 on 1.1.8); 4 of the 13 replies ask for an ID |
| the same turn, 15 to 16 Dec 2026 order-lock job | no tool call in 15 of 60; 10 ask for an ID |
| messy `approve` page, turn 1 ("large pepperoni, thin crust please"), 15 to 16 Dec 2026 | no tool call in 42 of 42; 32 ask for an ID |

Not recorded: the 13 Dec new-reader run (3 of 4 tries failed, from that day's report), and what the
new-user check typed on 23 Nov (its review comment on pull request 30 says "SMOKE: pass 03b9053").

### Messy-customers card, played again (24 December)

192 chats (one session, 19:05 to 19:49, checks on, order lock on; old = 5e9e107, new = ff4aa08 with the prompt line; blocks old, new, new, old), counted from the cart after the turn.

| Page, message | Old line | New line |
|---|---|---|
| approve, message 1 "large pepperoni, thin crust please": pizza in cart | 0 of 12 | 24 of 24 |
| order, message 1 "large pepperoni thin crust pls": pizza in cart | 5 of 12 | 12 of 12 |
| order, message 2 "ooh garlic bread too, and a coke": both items added | 0 of 5 | 1 of 12 |
| order, message 2 "Add a garlic bread and a Coke.": both items added | 12 of 12 | 12 of 12 |

Each row compares single sentences, so it says nothing about messy customers in general.

### Which prompt each count used

The order lock (`CONSENT=on`) removes two approval lines from the prompt (`pizza/prompt.py`), so lock on and lock off are two prompts. Checked in the first request of each record.

| Counts | Order lock |
|---|---|
| every replay, on both days, except the two marked in the 25 December table | off |
| README whole chats, before and after the line | off |
| messy-customers card, 15 December, and its rerun on 24 December | on |
| 12 December upgrade job (part of the 28 of 144 on the `total` page) | on |
| rebuilt 23 November change, README message 1 in whole chats, not quoted on the page: 8 of 12 without `change_pizza` (59abd5d), 7 of 12 with it (aace103); two runs a side, not interleaved in one job | on |

The 60 `total` chats of 15 December: 30 lock off (12 misses) and 30 lock on (3 misses).

### Wording test, 24 December (first run of the first orders above)

414 chats (one session, 20:08 to 20:39, check on; old line 3b3e8d9, new line 1ad77a2, differing in the prompt line only), counted from the cart after the turn.

| Count | Old line | New line | Order lock |
|---|---|---|---|
| nine of twelve new first orders | 6 of 6 each | 6 of 6 each | off |
| "large bbq chicken thin crust, sprite pls" | 4 of 12 | 12 of 12 | off |
| "personal veggie supreme stuffed crust, coleslaw, diet coke, meal deal pls" | 1 of 6 | 6 of 6 | off |
| "A large BBQ Chicken with thin crust and a Sprite, please." | 4 of 12 | 4 of 12 | off |
| the same sentence | 6 of 12 | 1 of 12 | on |
| add-on turn, three wordings with "add" | not run | 16 of 18 | on |
| add-on turn, four wordings without "add" | not run | 1 of 24 | on |

We wrote every sentence, from four templates and seven add-on lines.

### Promise check (24 December)

Order lock off, check on, four customer pages, 12 chats a side per round; a page that reads worse is played a second round. README message 1, cart after the turn:

| Play | Before | After | Verdict |
|---|---|---|---|
| prompt line undone (c0aa9ce against 77dfb5a) | 12 of 12, then 12 of 12 | 2 of 12, then 0 of 12 | blocked, 9 minutes |
| rebuilt 23 November change on today's code (65289cf against 69929f3), not the original commit | 11 of 12, then 10 of 12 | 1 of 12, then 3 of 12 | blocked, 9 minutes |
| a commit that changes no text the model reads (b8e0d91 against c0aa9ce), four pages | no page read worse | | passed, 12 minutes |
| first run, order lock on (59abd5d against aace103) | 8 of 12 | 7 of 12 | did not block |

One quiet run on unchanged text gives no false-alarm rate. The add-on wordings that fail are not among the four pages. The check runs by hand: CI has no model.

More on settings: the README order on the old line also fails with the lock on (wording test: 0 of 6). On the messy card, two of three first-turn gaps closed with the new line (approve, order); the change page's stays (tidy 18 of 24, messy 24 of 24). The add-on wordings ran lock on and on the new line only. In the grid, "2 December change undone" reverts `browse_menu` only; the single-undo row reverts it on both tools. The two blocking plays of the promise check ran the README page alone; the four-page play took 12 minutes.
