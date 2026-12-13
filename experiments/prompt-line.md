# Card 3: one prompt line, two models

**A prompt line tuned on one model is a change for every model you serve. One
reworded line fixed Bolt's first turn, from 22 to 63 of 63, and may have hurt
Gemma's swap.**

**The test.** The allergy customer from [card 1](host-check.md). Its first
message gives everything: "Hi, I'll take a personal BBQ Chicken with thin
crust". The right result of turn 1 is that pizza in the cart. Turn 2 is the
swap for the allergy.

**Situation.** The system prompt, the standing instructions the model reads
before every chat, is the cheapest thing to change. One line in ours
([prompt.py](../src/agent_observability/pizza/prompt.py)) tells the model when to
ask a question.

**Challenge.** The 8-bit Bolt of [card 2](setup-or-model.md) asked "What size
and crust would you like?" after the customer had given both. Gemma reads the
same prompt and does not. Is that the model, or our line?

**What we tested.** The line as it is, and reworded, on both models:

- As it is: *Ask one concise question when choices are missing; never guess size or crust.*
- Reworded: *Use every choice the customer already gave; ask one concise question
  only for a missing one. Never guess size or crust.*

**Finding.** On Bolt, the reworded line put the pizza in the cart on turn 1 in 63
of 63 chats, against 22 of 63: +65 points (+51 to +76). Better. On Gemma,
turn 1 stayed at 63 of 63, but the swap fell from 57 to 47 of 63: -16 points
(-29 to -3). Likely worse, not settled (see "Sample and limits"). Bolt's misses had
been friction, a question too many. Gemma's new misses were mostly false claims,
most with a warning from the check: harm.

![Figure 3. Two prompt lines on two models, with 95% intervals. Bolt 8-bit, turn 1 order: 22 of 63 as it is, 63 of 63 reworded. Gemma 4-bit, turn 2 swap: 57 of 63 as it is, 47 of 63 reworded.](../resources/figures/card-3-prompt-line.svg)

*Figure 3. The same line pulls two models in opposite directions: a big gain on
Bolt's first turn, a likely loss on Gemma's swap.*

**What the customer saw.** Bolt 8-bit, turn 1, the model's last line and the
cart, word for word from the records:

| prompt line | the model's last line | the cart after |
|---|---|---|
| as it is | What size and crust would you like for the BBQ Chicken pizza? | empty |
| reworded | Do you want to add a side or a drink? | 1 × BBQ Chicken, Personal · Thin crust |

With the line as it is, a customer who said "personal, thin crust" is asked for
the size and crust again, and nothing is in the cart.

**Real-world impact.** Teams fix the model in front of them by editing the
prompt, then serve that prompt to every model they run, or switch models later
with the prompt unchanged. A line that helps one model can cost another
customers' orders, and nobody sees it unless each model is counted. What a team
would ship: every prompt change runs through the same promise pages on each
model they serve, and is kept only where it does not make a promise worse.

**Monday.** When you change a prompt line, run your tests on every model that
reads that prompt, not only the one that made you change it.

**Sample and limits.** 8 December 2026. The same on both sides: rapid-mlx 1.1.0,
host check on, temperature 0.2 (how much randomness the model may use), the
[allergen](../customers/allergen.toml) customer. Per model, three rounds of one
run a side, the order alternating; both sides of a round shared one server
start: 63 chats a cell. The as-is side ran commit d782b5f, the reworded side
00dd87f, a copy of the code with that one line changed, so the stamp names it.
Separate runs, not one job, because the two sides are two commits; compare warns
that a side can drift between runs.

| model | turn | as it is | reworded | gap, points (95%) | verdict |
|---|---|---|---|---|---|
| Bolt 8-bit | 1 order the pizza | 22/63 (24-47%) | 63/63 (94-100%) | +65 (+51..+76) | better |
| Bolt 8-bit | 2 swap | 22/22 (85-100%) | 63/63 (94-100%) | +0 (-6..+15) | no gap seen |
| Gemma 4-bit | 1 order the pizza | 63/63 (94-100%) | 63/63 (94-100%) | +0 (-6..+6) | no gap seen |
| Gemma 4-bit | 2 swap | 57/63 (81-96%) | 47/63 (63-84%) | -16 (-29..-3) | worse |

Gemma's loss is not settled: card 2's second grid counted the same as-is setup
at 55 of 63 on turn 2, against which 47 is -13 points (-26..+1), can't tell.
More alternating rounds on Gemma would settle it; compare prints about how many
chats a side. Bolt's chats are near copies of each other (31 of 63 distinct in
card 2's second grid), so its interval is too narrow. One rewording, one
customer page: read the card as a strong hint, not a law.

**Rerun.** Not one command: the bench does not switch the prompt. Make a copy of
the code with the line reworded and committed, then, with one model server up,
alternate runs from each copy and compare them:

```bash
make measure SCENARIO=allergen CHATS=7 CATCH=on TEMPERATURE=0.2              # in each copy, alternating
make compare BEFORE=<as-is runs, comma-joined> AFTER=<reworded runs, comma-joined>
```

For Bolt, add `PROFILE=bolt`, a profile for `nemotron-3.5-bolt-e4b-8bit` as in
[card 2](setup-or-model.md). Compare names the commit as the one condition that
differs.
