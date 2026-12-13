# Card 3: prompt line or model?

**Question.** 8-bit Bolt asks for the size and crust after the customer gave
both ([card 2](setup-or-model.md)). Gemma reads the same prompt and does not. Is
that the model, or our prompt line?

**One change.** One line of the system prompt
([prompt.py](../src/agent_observability/pizza/prompt.py)), as it is or reworded,
tried on two models:

- As it is: *Ask one concise question when choices are missing; never guess size or crust.*
- Reworded: *Use every choice the customer already gave; ask one concise question
  only for a missing one. Never guess size or crust.*

The same on both sides: rapid-mlx 1.1.0, host check on, temperature 0.2, the
[allergen](../customers/allergen.toml) customer. The reworded side ran from a copy
of the code with that one line changed and committed, so its stamp names it.

**Run.** 8 December 2026. Per model, three rounds of one run a side, the order
alternating; both sides of a round shared one server start: 63 chats a cell.
The as-is side ran commit d782b5f, the reworded side 00dd87f. Separate runs, not
one job, because the two sides are two commits; compare warns that a side can
drift between runs.

**Result.**

| model | turn | as it is | reworded | gap, points (95%) | verdict |
|---|---|---|---|---|---|
| Bolt 8-bit | 1 order the pizza | 22/63 (24-47%) | 63/63 (94-100%) | +65 (+51..+76) | better |
| Bolt 8-bit | 2 swap | 22/22 (85-100%) | 63/63 (94-100%) | +0 (-6..+15) | no gap seen |
| Gemma 4-bit | 1 order the pizza | 63/63 (94-100%) | 63/63 (94-100%) | +0 (-6..+6) | no gap seen |
| Gemma 4-bit | 2 swap | 57/63 (81-96%) | 47/63 (63-84%) | -16 (-29..-3) | worse |

**Verdict.** The reworded line fixed Bolt's first turn. On Gemma it likely made the
swap worse, but that is not settled: the two sides ran in separate runs from two
commits, and card 2's second grid counted the same as-is setup at 55 of 63 on
turn 2, against which 47 is -13 points (-26..+1), can't tell. More alternating rounds on Gemma would settle it; compare prints
about how many chats a side. Read the card as a strong hint, not a law: one
rewording, one customer page, and Bolt's chats are near copies of each other (31
of 63 distinct in card 2's second grid), so its interval is too narrow. The hint:
a prompt line tuned on one model is a setup change for every model you serve.
Run it on each before you keep it.

**Rerun.** Not one command: the bench does not switch the prompt. Make a copy of
the code with the line reworded and committed, then, with one model server up,
alternate runs from each copy and compare them:

```bash
make measure SCENARIO=allergen CHATS=7 CATCH=on TEMPERATURE=0.2              # in each copy, alternating
make compare BEFORE=<as-is runs, comma-joined> AFTER=<reworded runs, comma-joined>
```

For Bolt, add `PROFILE=bolt`, a profile for `nemotron-3.5-bolt-e4b-8bit` as in
[card 2](setup-or-model.md). Compare names the commit as the one condition that differs.
