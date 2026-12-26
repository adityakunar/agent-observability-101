# Deep-dish: the new tool that broke an old order

You add a tool to your agent. It fixes the fault you built it for, the counts go up, and you merge it. A month later someone types the first example in your README, and the agent asks a question no customer can answer.

We did this to the pizza-ordering agent of this series. While we wrote five chapters on measuring and testing an agent, the first order in our own README was broken. What those chapters built could show the fault. Nothing stopped us.

**The core of it: a new tool changes every request, also the ones that never use it. Test what already worked, and when you undo a tool, undo every word about it.**

This page gives you:

- four lessons, each with the mistake that taught it;
- a script that replays one request on old and new.

**The setup.** Gemma 4 E4B, a small model on a laptop, at temperature 0.2. The order is the first message our [README](../../README.md#follow-a-customers-order) asks a new reader to type:

> A large pepperoni on thin crust, garlic bread and a Coke. Apply the meal deal.

The item IDs are in the menu, so the agent must call `browse_menu` before it can add anything. We count one thing: does the model's **first reply** call a tool? The record of [Chapter 2](../../chapter-2.md) keeps every request as sent. In December we sent each version's first request to the model 80 times, over four fresh starts of its server: a **replay**.

## 1. A new tool changes every request

On 23 November we fixed a real fault from [Chapter 3](../../chapter-3.md#the-tool-shape-was-to-blame-for-the-resize): a customer who asked for a larger pizza never got one, 0 of 30. One new tool, `change_pizza`, took that to 30 of 30. We measured that fault, not a first order.

![Figure 1. First replies that call a tool, of 80: the 15 November version 46, with change_pizza 9, then 9, 2 and 0 after three later changes.](../../resources/figures/deep-dish-first-order.svg)

*Figure 1. One new tool took the first order from <!--first-order:t0m0p0c0 count-->46 of 80<!--/--> to
<!--first-order:t1m0p0c0 count-->9 of 80<!--/-->, 46 points lower (32 to 58). One replay job; each row keeps the
changes above it.*

The first two rows differ only by the new tool. A model does not look tools up: it [reads the whole tool list](../what-the-model-reads/) before every reply. So a new tool changes the input of every request, including those that worked. Some replies asked:

> I need to add the pizza first. What is the pizza ID for pepperoni?

No customer knows an ID. On the version of 24 December, before the fix, <!--first-order:t1m1p1c1 missed-->80<!--/--> of <!--first-order:t1m1p1c1 of-->80<!--/--> replays failed, and <!--first-order:december-asks-id done-->76<!--/--> of those replies ask for one.

**Test a change on what it should fix, and on what already works.** We made the same mistake during the repair. Explaining in the tool text where the ID comes from took an order that worked from <!--first-order:heldout-none count-->80 of 80<!--/--> to <!--first-order:heldout-tools count-->6 of 80<!--/-->. This time we tested that order.

## 2. Your README is a promise

On 15 November we followed the README as a new user, in three fresh chats. All three placed the order. Replayed in December, that request gets a tool call in <!--first-order:t0m0p0c0 count-->46 of 80<!--/--> first replies.

Our automatic new-user check passed the pull request that added the tool, because it fails only when a command crashes. On 13 December a fresh run through the README failed. We put it on a list and kept no record. On 24 December the first message failed in 20 of 20 chats.

**Write the first example as a customer page, and check the cart, not the exit code.** Ours is `make measure SCENARIO=readme`. On top, a check plays the page on old and new code, 12 chats a side, and blocks when a promise reads worse twice. On a rebuild of the 23 November change, the first message worked in 11 of 12 chats without the tool and 1 of 12 with it, then in 10 of 12 against 3 of 12. With the order lock off, it blocked. `make promise-check` runs by hand: our CI has no model.

## 3. When you undo a change, undo all of it

Following Chapter 3, "change one lever at a time", we took the four changes since November out one by one. None repaired the order: <!--first-order:t0m1p1c1 done-->1<!--/--> to <!--first-order:t1m0p1c1 count-->9 of 80<!--/-->. So the new tool looked innocent.

It was not. The request held it twice: its entry in the tool list, and a prompt line that names it, added four days later. We had removed only the entry.

| Request | First reply calls a tool |
| --- | --- |
| 15 November, before the tool | <!--first-order-undo:november count-->46 of 80<!--/--> |
| 24 December, as it was | <!--first-order-undo:december count-->3 of 80<!--/--> |
| 24 December, without the tool's entry | <!--first-order-undo:tool-entry-out count-->1 of 80<!--/--> |
| 24 December, without the entry and without the words that name it | <!--first-order-undo:tool-and-words-out count-->40 of 80<!--/--> |

This is a second job, on one server start, sent after we counted the first. The full undo repairs the order: 46 points above December (34 to 57), 7.5 below November (22 lower to 8 higher).

Leftover words can lie quiet. On the November request, that prompt line alone did no harm: <!--first-order:t0m0p1c0 count-->74 of 80<!--/-->. Then a change of 2 December showed the model the allowed values of tool settings, which [the chat template had dropped](../what-the-model-reads/#the-setting-the-template-dropped). With both in, the order fell to <!--first-order:t0m1p1c0 count-->6 of 80<!--/-->. With the tool's name taken out of the line, it was <!--first-order:noname-values count-->65 of 80<!--/-->.

**After an undo, search the whole request for the tool's name. It must be gone.**

With Chapter 5's order lock on (`CONSENT=on`), which shortens the prompt, adding the tool took the order from <!--first-order:lock-on-without count-->60 of 80<!--/--> to <!--first-order:lock-on-with count-->47 of 80<!--/-->: 16 points lower (2 to 30). This shows what breaks the order, not why.

## 4. Search your records for the symptom before you call it new

| Built in | What it showed | Why it did not stop us |
| --- | --- | --- |
| Chapter 3: the measure | A scripted customer asks for the same three items in one message. That one missed the first turn in 28 of 144 chats, in two December jobs, and 14 of those replies asked for an ID. | The two jobs tested other changes, and we read only their gaps. |
| Chapter 4: the check | On 24 December, with the check on, the host sent the first reply back in 28 of 28 chats. The retry failed all 28 times. | That was after we went looking. In the December jobs before, that check never fired on such a first turn. |
| Chapter 5: the fair test | Its card on messy customers quoted the bot: "I need a pizza ID to add it to your cart." That message failed in 42 of 42 chats, and 32 of the replies asked for an ID. | We blamed the customer's wording. |

On 24 December we played that card again, with the order lock on as before. Without the fix, that message filled the cart in 0 of 12 chats. With it, 24 of 24. For that message, the gap we had published as a finding about wording was this fault.

## The fix is a stopgap

It replaces one line of the prompt:

```text
before  Browse before recommending or adding items; never invent menu facts or prices.

after   Call browse_menu yourself before recommending or adding items; it gives the item IDs.
        Never ask the customer for an ID, and never invent menu facts or prices.
```

In whole chats, the README order was placed in 17 of 17 with the new line, and in 0 of 17 without. But a prompt line is a request, not a guarantee. We tried twelve other first orders. Nine worked in 12 of 12 chats either way. It repaired two: 2 to 10 of 12, and 0 to 12. And it hurt one: "A large BBQ Chicken with thin crust and a Sprite, please." With the order lock on, that worked in 91 of 144 chats without the line and 40 with it, 35 points lower (24 to 45). With the lock off we can't tell: 62 and 56 of 144 (15 lower to 7 higher). A gap that small needs some 2,000 chats a side to settle.

## Run it yourself

Two of our releases differ, in what the model reads, only by the new tool. Keep the model running (`make model`) and make a copy of each:

```sh
git worktree add ../before chapter-2   # nine tools
git worktree add ../after chapter-3    # the same, plus change_pizza
```

One copy at a time: both use one port. Run `make server` and, in another terminal, `make chat`. Type the README order, then `/quit`, and stop the server. Then replay the first request of both records:

```sh
uv run --no-project python deep-dish/first-order/replay.py \
  ../before/.run/records/<chat>.jsonl ../after/.run/records/<chat>.jsonl --times 20
```

We got 13 of 20 before and 1 of 20 after. For your own agent, save the messages and the tool list of one first request per version, in the same format.

## Take these home

- **A tool you add is text that every request reads.** Replay the requests that
  already work, not only the one you fixed.
- **Make your first example a test, and check the result.** An exit code says
  the chat ran, not that the order is in the cart.
- **When you undo a tool, undo every word about it.** Search the request for its
  name before you call it innocent.
- **Search your records for the symptom first.** Ours was quoted on our own
  page.
- **Call a prompt line a stopgap.** It asks the model and guarantees nothing, so
  keep the test that would catch it failing.

Every count comes from one small model on one laptop: a mechanism, not a rate
for your agent. Conditions:
[conditions.md](../../resources/conditions.md#deep-dish-the-new-tool-that-broke-an-old-order).

The stopgap leaves weak spots we can name and no order to fix them in. Which
one to fix first is the next question.
