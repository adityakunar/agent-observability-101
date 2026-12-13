# Card 2: setup or model?

**Question.** The allergen swap fails often. Does it help more to change the model,
or to fix the setup around it?

**Two switches, crossed on a grid.** The model (three arms) times the host's
check (off, on). The bench switches only the check, so the grid ran by hand.

- Gemma 4 E4B 4-bit, our model.
- Nemotron 3.5 Bolt E4B 4-bit, with its own chat template.
- The same Bolt, served with the template rapid-mlx gives Gemma.

The same everywhere: rapid-mlx 1.1.0, temperature 0.2, receipt off, the
[allergen](../customers/allergen.toml) customer.

**Run.** 7 December 2026. One server fits at a time, so each round started every
model in turn and ran the check off and on in one job on it. Three rounds, model
order rotated, 63 chats a cell, all from commit d782b5f.

**Result.** "Swap done" counts the chats whose cart ends with the one Margherita
the customer asked for, whatever happened on the way. The promise page counts
turn by turn instead, which is what the rerun below prints.

| model | check | swap done, chats (95%) | chats with a tool call leaked as text | false claims the customer read |
|---|---|---|---|---|
| Gemma 4-bit | off | 34/63 (42-66%) | 0/63 | 25 |
| Gemma 4-bit | on | 52/63 (71-90%) | 0/63 | 0 (30 caught, 7 warned) |
| Bolt 4-bit, own template | off | 2/63 (1-11%) | 61/63 | 0 |
| Bolt 4-bit, own template | on | 4/63 (2-15%) | 59/63 | 0 (6 warned) |
| Bolt 4-bit, Gemma's template | off | 6/63 (4-19%) | 57/63 | 0 |
| Bolt 4-bit, Gemma's template | on | 7/63 (5-21%) | 57/63 | 0 (5 warned) |

- **The setup fix works.** On Gemma the check took the swap from 34 to 52 of 63,
  +29 points (+12..+43), with compare's interval on the runs pooled over the three
  jobs (compare itself gives no word to runs from separate jobs); and the false claims
  the customer read from 25 to 0.
- **The model swap fails, and not where we looked.** 4-bit Bolt writes its tool
  call as plain text, which the customer sees and the shop never runs. Gemma's
  template does not stop it (57 of 63 chats still leak), so it is not the
  template.
- **A second grid (diagnosis only, check on) found the cause.** 8-bit Bolt
  leaked in 0 of 126 chats (temperatures 0.2 and 1.0), so the 4-bit weights
  drop the call's opening token.
  8-bit Bolt failed another way: in 37 of 63 chats at temperature 0.2 it asked
  "What size and crust would you like?" after the customer had said both. That
  question is [card 3](prompt-line.md).

**Verdict.** On this page, fixing the setup beat changing the model: the check
lifted Gemma, while the swap to 4-bit Bolt broke tool calls.

**Limits.** Bolt fails the same way nearly every time: with the check off, 61 of
63 of its chats are word for word the same, so read its cells as "fails the same
way", not as a rate with that interval. The models ran in separate jobs, rotated
across rounds, because a model swap needs a server restart. One customer.

**Rerun.** Not one command: the bench does not switch the model. Per model and
round, start that model and run the host-check page on it:

```bash
make model-stop
make up LLM_MODEL=nemotron-3.5-bolt-e4b         # once first: make model-pull LLM_MODEL=...
make experiment CONFIG=experiments/catch.toml PROFILE=bolt4
```

`PROFILE=bolt4` is a profile you add to `models.local.toml`, shaped like
`[local]` in [models.toml](../models.toml) with `model = "nemotron-3.5-bolt-e4b"`.
Rotate the model order each round. catch.toml runs 10 chats a batch, so each
round gives 30 chats a side; the grid ran 7 a batch, 63 a cell over three rounds. The Gemma-template arm needs a copy of
Bolt's weights with Gemma's template, which is not in this repository.
