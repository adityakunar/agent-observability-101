# Card 1: the host check

**Question.** Does the host's check get the allergen swap done?

**One change.** The host's check, off then on (`CATCH`, [catch.toml](catch.toml)).
The same on both sides: Gemma 4 E4B 4-bit on rapid-mlx 1.1.0, temperature 0.2,
receipt off, the [allergen](../customers/allergen.toml) customer.

**Run.** 6 December 2026, one `make experiment` job: both sides in one job,
batches in the order before, after, after, before, before, after, 10 chats a
batch, 30 chats a side. The code was commit 2305a65, from before the order lock
changed the description of `confirm_order`, the tool that places the order.

**Result.**

| turn | check off | check on | gap, points (95%) | verdict |
|---|---|---|---|---|
| 1 order the pizza | 30/30 (89-100%) | 30/30 (89-100%) | +0 (-11..+11) | no gap seen |
| 2 swap for the allergy | 13/30 (27-61%) | 22/30 (56-86%) | +30 (+5..+50) | better |

**Verdict.** Better. The check helps, but the interval runs from +5 to +50
points: 30 chats a side show that it helps, not by how much.

**Rerun.** Start the model (`make up`), then:

```bash
make experiment CONFIG=experiments/catch.toml
```

The job stops before the first chat if the server is not rapid-mlx 1.1.0 on
the text-only path, or if the code has uncommitted changes.
