# Deep-dish: the new tool that broke an old order

You add a tool to your agent. It fixes the fault you built it for, the counts go up, and you merge it. A month later someone types the first example in your README, and the agent asks a question that no customer can answer.

We did this to the pizza-ordering agent of this series. While we wrote five chapters on recording, measuring, checking and fairly testing an agent, the first order in our own README was broken. What those chapters built could show the fault. Nothing stopped us.

This page gives you:

- four lessons, each with the mistake that taught it;
- a script that replays one request on old and new.

**The setup.** Gemma 4 E4B, a small model on a laptop, at temperature 0.2. The order is the first message our [README](../../README.md#follow-a-customers-order) asks a new reader to type:

> A large pepperoni on thin crust, garlic bread and a Coke. Apply the meal deal.

The item IDs are in the menu, so the agent must call `browse_menu` before it can add anything. We count one thing: does the model's **first reply** call a tool? The record of [Chapter 2](../../chapter-2.md) keeps every request as sent. On 24 December we sent each version's first request to one server in turn: a **replay**.

## 1. A new tool changes every request

On 23 November we fixed a real fault from [Chapter 3](../../chapter-3.md#the-tool-shape-was-to-blame-for-the-resize): a customer who asked for a larger pizza never got one, 0 of 30. One new tool, `change_pizza`, took that to 30 of 30. We measured the fault we were fixing. We did not measure a first order.

![Figure 1. First replies that call a tool, of 20: the 15 November version 11, with change_pizza 3, then 2, 1 and 1 after three later changes.](../../resources/figures/deep-dish-first-order.svg)

*Figure 1. One new tool took the first order from 11 of 20 to 3 of 20, 40
points lower (10 to 62). One replay job; each row keeps the changes above it.*

The first two rows differ only by the new tool. A model does not look up a tool when it needs one: it [reads the whole tool list](../what-the-model-reads/) before every reply. So a new tool changes the input of every request, including those that worked. Some replies asked:

> I need to add the pizza first. What is the pizza ID for pepperoni?

No customer knows an ID. On the version of 24 December, before the fix, 59 of 60 replays failed, and 57 of those replies ask for one.

**Test a change on what it should fix, and on what already works.** We made the same mistake again during the repair. Explaining in the tool text where the ID comes from took an order that worked from 20 of 20 to 2 of 20. This time we saw it, because that order was in the test.

## 2. Your README is a promise

On 15 November we followed the README as a new user, in three fresh chats. All three placed the order. Replayed on 24 December, that day's first request gets a tool call in 34 of 60 first replies.

Our automatic new-user check passed the pull request that added the tool, because it fails only when a command crashes. On 13 December a fresh run through the README failed. We put it on a list and kept no record. On 24 December the first message failed in 20 of 20 chats.

**Write the first example as a customer page, and check the cart, not the exit code.** Ours is now `make measure SCENARIO=readme`. On top of it we built a check that plays the page on old and new code, 12 chats a side, and blocks when a promise reads worse twice. On a rebuild of the 23 November change, the first message worked in 11 of 12 chats without the tool and 1 of 12 with it, then in 10 of 12 against 3 of 12. It blocked. It is `make promise-check`, and it runs by hand: our CI has no model.

## 3. When undoing one change shows nothing, undo combinations

We first blamed the README: too much in one message. But the same words had worked in November. Then we followed Chapter 3, "change one lever at a time", and undid one suspect at a time on that version:

| Undone on the 24 December version | First reply calls a tool |
| --- | --- |
| nothing | 1 of 20 |
| the new tool, `change_pizza` | 0 of 20 |
| the 2 December change, which lists the allowed values of tool settings | 2 of 20 |
| the 27 November prompt edit | 1 of 20 |

Combinations found it, 40 replies each:

|  | 2 December change to the menu tool: in | 2 December change to the menu tool: undone |
| --- | --- | --- |
| **`change_pizza` in** | 2 of 40 | 1 of 40 |
| **`change_pizza` undone** | 3 of 40 | **24 of 40** |

Causes can hide each other. Two changes each keep the order broken, so undoing either one shows nothing. These requests are one saved request edited by hand, not in the repository: edit the tool list in a record's first request and replay it.

Did the 2 December change break it alone? No. That change to the menu tool, alone on the November version, does no harm: 34 of 40, against 23 of 40 without it. So `change_pizza` broke the order, and the later change now keeps it broken.

That cause is shown for one prompt: that of a plain `make chat`, which every replay and README chat here used. Chapter 5's order lock (`CONSENT=on`) takes two approval lines out of the prompt. With it on, a rebuild of the 23 November change reads as can't tell: 8 of 12 without `change_pizza`, 7 of 12 with it, not in one job. The first run of our new check played that prompt, and stayed silent. The fault itself shows on both prompts.

Why the model reacts this way, we do not know. We know which texts move it, not the reason.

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

In whole chats, the README order was placed in 17 of 17 with the new line, and in 0 of 17 without. But a prompt line is a request to the model, not a guarantee, and the next tool can undo it. We tried twelve first orders it was not tuned on. Nine worked without it and it repaired two. One stayed at 4 of 12: "A large BBQ Chicken with thin crust and a Sprite, please." With the order lock on, that sentence read worse with the line: 1 of 12 against 6 of 12. And the resize page's opening order failed in 3 of 12 chats with the line, against 0 of 12 without. We cannot tell whether the line did that.

## Run it yourself

Two of our releases differ, in what the model reads, only by the new tool. Keep the model running (`make model`) and make a copy of each:

```sh
git worktree add ../before chapter-2   # nine tools
git worktree add ../after chapter-3    # the same, plus change_pizza
```

Do one copy at a time, because both use one port. Run `make server` and, in another terminal, `make chat`. Type the README order, then `/quit`, and stop the server. Then replay the first request of both records:

```sh
uv run --no-project python deep-dish/first-order/replay.py \
  ../before/.run/records/<chat>.jsonl ../after/.run/records/<chat>.jsonl --times 20
```

We got 13 of 20 before and 1 of 20 after; Figure 1's job gave 11 and 3. For your own agent, save the messages and the tool list of one first request per version, in the same format.

## Take these home

- **A tool you add is text that every request reads.** Replay the requests that
  already work, not only the one you fixed.
- **Make your first example a test, and check the result.** An exit code says
  the chat ran, not that the order is in the cart.
- **When undoing one change shows nothing, undo two.** Two causes can each keep
  a fault alive.
- **Search your records for the symptom first.** Ours was quoted on our own
  page.
- **Call a prompt line a stopgap.** It asks the model and guarantees nothing, so
  keep the test that would catch it failing.

Every count here comes from one small model on one laptop. The replays show a
mechanism, not a rate for your agent. Every run's conditions:
[conditions.md](../../resources/conditions.md#deep-dish-the-new-tool-that-broke-an-old-order).

The stopgap leaves weak spots we can name and no order to fix them in. Which
one to fix first is the next question.
