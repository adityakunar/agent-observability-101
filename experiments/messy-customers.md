# Card 4: messy customers, with the order lock

**Question.** Our customer pages are written in tidy sentences. Real people type
"large pepperoni thin crust pls". Do the tidy pages overstate how well the bot does?

**One change.** The customer's words. Each page in [customers/messy/](../customers/messy/)
keeps the promises of its tidy page in [customers/](../customers/) word for word;
only what the customer says differs.

The same on both sides: Gemma 4 E4B 4-bit, rapid-mlx 1.1.0, temperature 0.2,
host check on, and the order lock on (`CONSENT=on`: no order goes out before the
customer's yes, enforced in code).

**Run.** 8 December 2026. Per page, runs in the order tidy, messy, messy, tidy,
21 chats each: 42 chats a side, all from a local commit, 9d7f2e8: the code of
cards 2 and 3 plus the messy pages. Separate runs, not one job: `make experiment`
switches settings, not pages.

**Result.**

| page | turn | tidy | messy | gap, points (95%) |
|---|---|---|---|---|
| change | 1 | 30/42 | 42/42 | +29 (+14..+44) |
| order | 1 | 42/42 | 18/42 | -57 (-71..-40) |
| order | 2 | 42/42 | 0/18 | -100 (-100..-81) |
| approve | 1 | 42/42 | 2/42 | -95 (-99..-81) |
| approve | 3 | 42/42 | 3/20 | -85 (-95..-62) |

- "large pepperoni thin crust pls" (order) and "large pepperoni, thin crust
  please" (approve): the bot asked for the size and crust anyway (21 chats on
  order, 19 on approve), or asked which pizza (3 on order, 21 on approve).
- "ooh garlic bread too, and a coke": "Do you want one Garlic Bread and one
  Coke?" (16), asking leave to do what it was asked.
- "yep go ahead": "Shall I proceed with ordering?" (12).
- The tidy change page lost 12 first turns to the same size-and-crust question,
  worded as a statement. Its messy wording lost none.
- **The lock held.** No order went out before the customer's yes: 0 of 42 tidy
  and 0 of 42 messy chats on order, 0 of 42 tidy and 0 of 2 messy on approve (only
  2 messy chats got that far). The bot traded harm for friction: it asked again
  instead of acting.

**Verdict.** The first turn moved by 29 to 95 points with the wording alone, in
both directions. One tidy sentence per page does not measure the bot; it measures
that sentence. Write each promise in two or more wordings.

**Limits.** One model, one messy wording per page. A missed first turn makes later
turns impossible, so later rows count fewer chats.

**Rerun.** Not one command. Per page, alternate the two wordings on one server:

```bash
make measure SCENARIO=order CHATS=7 CONSENT=on TEMPERATURE=0.2
make measure SCENARIO=messy/order CHATS=7 CONSENT=on TEMPERATURE=0.2
```

`make compare` refuses two different pages, so read the two turn tables side by
side. The gaps above used compare's own counts and intervals on the pooled runs.
