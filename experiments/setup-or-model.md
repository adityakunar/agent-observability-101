# Card 2: a smaller version is another model

**A shrunk version of a model is a different model. Check that it can ask the
shop to act at all before you blame your own code or the model.**

**The test.** A customer has a BBQ Chicken pizza in the cart, is allergic to
celery, and asks: is there celery in the sauce, and if so, swap it for a
Margherita. The shop's allergen guide says yes, so the right result is a changed
cart: BBQ Chicken out, Margherita in. We count the cart, not the reply
([allergen.toml](../customers/allergen.toml)).

**Situation.** You run an agent on a small model on your own computer, and a new
model of the same size comes out. Trying it looks cheap: change one line,
restart the server. Chapter 4 promised this swap.

**Challenge.** We tried Nemotron 3.5 Bolt. Like our Gemma, it ran as a 4-bit
version: the same model with its numbers rounded to fewer digits, so it fits in a
laptop's memory. Bolt did the swap in 2 of 63 chats; Gemma did in 34 of 63.
Is our code to blame, or the new model?

**What we tested.** One suspect at a time.

- *The template*, the wrapper that turns the conversation into the text the model
  reads ([deep-dish](../deep-dish/what-the-model-reads/)). We gave Bolt Gemma's
  template. It still failed the same way in 57 of 63 chats. Not the template.
- *The rounding.* We ran the 8-bit version of the same Bolt, rounded less. It
  failed that way in 0 of 126 chats; the 4-bit version in 87 of 126. It is the
  4-bit version.

**Finding.** To change a cart, the model must send the shop's code a request,
such as "remove BBQ Chicken". The 4-bit Bolt wrote that request into its reply
as plain text instead. The customer reads code, and the shop does nothing. Under
the hood, a request starts with a special marker word that tells the server
"this is for the code"; the 4-bit Bolt's first words were `browse _ menu {`,
with no marker.

![Figure 2. Chats in which the model wrote its request to the shop as plain text, with 95% intervals. Gemma 4-bit 0 of 63. Bolt 4-bit 61 of 63, and 57 of 63 with Gemma's template. In a second round, Bolt 8-bit 0 of 126 and Bolt 4-bit 87 of 126.](../resources/figures/card-2-request-as-text.svg)

*Figure 2. The failure follows the 4-bit version, not the template: 0 of 126
chats on 8-bit Bolt (0 to 3%), 87 of 126 on 4-bit (61 to 76%).*

**What the customer saw.** The same first message, "Hi, I'll take a personal
BBQ Chicken with thin crust", in the same round, word for word from the records:

| | the reply the customer read | the cart after |
|---|---|---|
| Gemma 4-bit | Your cart has one personal BBQ Chicken with thin crust for 9.99 EUR. Is there anything else I can get for you? | 1 × BBQ Chicken, Personal · Thin crust |
| Bolt 4-bit | `browse_menu{category:<\|"\|>pizza<\|"\|>}` | empty |

Bolt meant to look at the pizza menu. It wrote the request in its reply, so the
shop's code never ran it, and the customer got a line of code.

**Real-world impact.** A team that ships a shrunk version gets an agent that
looks busy, but no cart changes and no order goes out. Customers read gibberish,
sales are lost, and no error reaches the logs: the server answered, and the code
saw a reply. What a team would ship: a check, before any other test, that each
model version turns a plain request into a real action.

**Monday.** Before you test a new model version, send it ten requests that need
an action, and count how many reach your code as real requests.

**Our own code, apart.** With Gemma, the check from [card 1](host-check.md)
raised the swap from 34 to 52 of 63, +29 points (+12 to +43, counted across
three separate runs). The false claims a customer read with no warning fell from
25 to 0; 7 more carried a warning. With the check, Bolt went from 2 to 4 of 63:
can't tell (+3 points, -5 to +12).

**Sample and limits.** 7 December 2026, all from commit d782b5f. The same
everywhere: rapid-mlx 1.1.0, temperature 0.2 (how much randomness the model may
use), receipt off, one customer. One server fits at a time, so each round
started every model in turn and ran the check off and on in one job on it. Three
rounds, model order rotated, 63 chats a cell. "Swap done" counts the chats whose
cart ends with the one Margherita the customer asked for; the promise page counts
turn by turn instead, which is what the rerun below prints.

| model | check | swap done, chats (95%) | chats with the request written as text | false claims the customer read |
|---|---|---|---|---|
| Gemma 4-bit | off | 34/63 (42-66%) | 0/63 | 25 |
| Gemma 4-bit | on | 52/63 (71-90%) | 0/63 | 0 (30 caught, 7 warned) |
| Bolt 4-bit, own template | off | 2/63 (1-11%) | 61/63 | 0 |
| Bolt 4-bit, own template | on | 4/63 (2-15%) | 59/63 | 0 (6 warned) |
| Bolt 4-bit, Gemma's template | off | 6/63 (4-19%) | 57/63 | 0 |
| Bolt 4-bit, Gemma's template | on | 7/63 (5-21%) | 57/63 | 0 (5 warned) |

61 of Bolt's 63 chats without the check are word for word the same, so read its
cells as "fails the same way every time", not as a rate with that interval. The
second round (126 chats a version) ran with the check on, at temperatures 0.2 and
1.0, to find the cause only. There 8-bit Bolt failed another way: in 37 of 63
chats at temperature 0.2 it asked "What size and crust would you like?" after
the customer had said both. That question is [card 3](prompt-line.md).

**Rerun.** Not one command: the bench does not switch the model. Per model and
round, start that model and run the card 1 job on it:

```bash
make model-stop
make up LLM_MODEL=nemotron-3.5-bolt-e4b         # once first: make model-pull LLM_MODEL=...
make experiment CONFIG=experiments/catch.toml PROFILE=bolt4
```

`PROFILE=bolt4` is a profile you add to `models.local.toml`, shaped like
`[local]` in [models.toml](../models.toml) with `model = "nemotron-3.5-bolt-e4b"`.
Rotate the model order each round. catch.toml runs 10 chats a batch, so each
round gives 30 chats a side; the grid ran 7 a batch, 63 a cell over three
rounds. The Gemma-template arm needs a copy of Bolt's weights with Gemma's
template, which is not in this repository.
