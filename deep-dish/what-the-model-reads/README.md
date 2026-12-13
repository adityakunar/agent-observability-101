# Deep-dish: what the model actually reads

You write your agent's tools as Python functions and its instructions as a
string. The model reads neither. It reads one long text that the model
server writes from your request, with a recipe called the chat template.
Most people never look at that text. We hadn't either.

We looked while answering a question about speed: which part of the prompt
can the server reuse from the last request? We found the answer, and
something else: settings the template had quietly dropped from
our tools, some of them since [Chapter 1](../../chapter-1.md).

This page is for anyone who runs an agent on a local or self-hosted model,
or pays for input tokens. You get:

- how to see the real text, coloured by where each part comes from;
- where the tokens go: a third is tool descriptions, 1% is the customer;
- what the prefix cache keeps, and four layouts measured;
- the setting the template dropped, and the fix.

**The setup.** Gemma 4 E4B on rapid-mlx 1.1.0 on its multimodal path (not
recorded; the same install still picks it: `make model TEXT_ONLY=`). The requests are the 1,639 that Chapter 4's
scripted customers sent, rendered with the template rapid-mlx serves
(`gemma4_compact.jinja`) and counted with the model's tokenizer. Our
counts run 3 to 7 tokens below the server's.

**Words you will meet.**

- **Host**: your code between the customer and the model (Chapter 1).
- **Chat template**: the recipe that turns the request into text, with
  markers such as `<|turn>user` for whose turn it is.
- **Prefill**: the model's reading of the prompt, before it writes a word.
- **Prefix cache**: the server keeps its work on the last prompt. When the
  next prompt starts the same way, it skips that part.

## From JSON to text

The host sends JSON: a list of messages and a list of tools. Here is one
tool and one customer message, trimmed:

```json
{"messages": [{"role": "user", "content": "A large Pepperoni with thin crust, please."}],
 "tools": [{"function": {"name": "change_pizza",
   "parameters": {"properties": {
     "line_id": {"type": "string"},
     "size": {"anyOf": [{"enum": ["personal", "medium", "large"], "type": "string"},
                        {"type": "null"}], "default": null}},
     "required": ["line_id"]}}}]}
```

And here is what the model reads, trimmed the same way:

```text
<bos><|turn>system
<|tool>declaration:change_pizza{description:<|"|>Change a pizza in the cart…<|"|>,parameters:{properties:{line_id:{type:<|"|>STRING<|"|>},size:{type:[]}},required:[<|"|>line_id<|"|>],type:<|"|>OBJECT<|"|>}}<tool|><turn|>
<|turn>user
A large Pepperoni with thin crust, please.<turn|>
<|turn>model
```

Three things happen on the way. The tools go into the first turn, right after
the system prompt and before any chat. Settings are sorted, `default` is
dropped, and quotes become `<|"|>`. And `size` loses its sizes.

## Where the tokens go

Over all 1,639 requests:

| Source | Share of tokens |
|---|---|
| tool schemas | 34.1% |
| menu results (`browse_menu`) | 22.3% |
| cart results (any tool that returns the cart) | 16.6% |
| system prompt | 14.3% |
| FAQ results | 5.4% |
| the model's own calls and words | 4.4% |
| customer messages | 1.0% |
| everything else | 1.9% |

The tool list is sent on every request, so a third of everything the
model reads is the same text, again and again. And the cart is long
because each cart tool returns the whole cart, with a 32-character
`session_id` and a `line_id` for every line. Their hex digits alone are 27%
of the cart results' tokens. The model needs a `line_id` to change a line;
it never needs the session ID, which the host owns.

## What the cache keeps

The server can reuse a prompt only up to the first token that differs. So
the rule is: what never changes goes first, what changes goes last, and
nothing already sent changes.

Our host follows it. The system prompt and tool list are fixed for the
whole chat, and each request only adds to the end. We compared each request
with the one before it, 1,459 pairs in all:

| What the new request did | Pairs | Cache lost, of the last request |
|---|---|---|
| only added to the end | 1,266 | none |
| left out a message the host sent only once (the [empty re-ask](../fallback/), the note a [Chapter 4](../../chapter-4.md) check sends back), or sent the model's words back in a different form | 192 | 0.1% to 5.3% |
| the wrap-up: a line added to the system prompt, tools removed | 1 | 89% |

The wrap-up, when a turn uses all its steps, changes the system prompt
and so misses almost the whole cache. It is rare: one request in 1,639.

What would a different layout cost? We sent the requests of 5
recorded chats again, 78 in all, in four layouts, with `max_tokens=1` so the
time is mostly reading the prompt. Each layout ran 3 times:

| Layout | Served from cache | Time for 78 requests (median of 3) |
|---|---|---|
| ours: fixed top, the chat only grows | 82% | 28.9 s (28.6 to 29.1) |
| `confirm_order` offered only after an address is saved | 74% | 36.2 s (35.9 to 36.3) |
| the cart written at the end of the system prompt | 52% | 57.3 s (56.3 to 59.1) |
| the time written at the end of the system prompt | 0% | 105.5 s (104.1 to 105.5) |

A clock in the system prompt means every
request is read from scratch: 3.7 times slower here. The cart on top misses
whenever the cart changes. Hiding a tool until it is allowed misses each
time the list changes, because the list sits at the top. That is the
[broken cache](../fallback/#round-4-the-broken-cache) of the fallback
deep-dish: gate a tool in code, not by taking it out of the request.

A live chat should reuse more than 82%. A replay asks for one token, so the
model's reply is never in the cache and is read fresh each time.

<details>
<summary>The maths: why 3.7 times, and not more</summary>

A clock on top changes every request, so the server reads every prompt in
full: 218,475 tokens read again (not cached), 5.6 times our layout's 38,878.

Time grew only 3.7 times. A line through the four medians suggests that
part of each request costs the same in every layout:

```text
time ≈ 12.6 s + tokens read again ÷ 2,350 per second
```

The 12.6 s is the line's estimate at zero tokens read again. Per run:
12.2 to 13.1 s, 2,340 to 2,400 per second. Fitted to three layouts, it
predicts the fourth within 0.4 s. The 12.6 s is 0.16 s a request, as much
as reading about 380 fresh tokens. So once the start of the prompt stays
fixed, one request fewer likely saves more than a few hundred tokens fewer.

Attention, where each token looks back at earlier ones, grows with the
square of the length, but [by design](../gemma-4-e4b/#memory-one-flag-then-a-small-cache)
only 7 of E4B's 42 layers do it over the whole prompt. This fit cannot show
what they add.

</details>

## The setting the template dropped

`change_pizza` takes an optional size, written in Python as
`size: Size | None = None`. FastMCP, the library that serves our tools,
writes that in JSON Schema, the standard way to describe tool settings, as
`anyOf`: one of three sizes, or nothing. Gemma's text format can write "a
text, one of these three". It has no way to write "or nothing", so the
template writes no type at all. Google's own template writes
`size:{type:<|"|><|"|>}`; the one rapid-mlx serves writes `size:{type:[]}`. Either
way the sizes never reach the model. The same happened to `crust`,
`pizza_id` and `browse_menu`'s `category`. Nothing raises an error.

It did not break Chapter 3's resize: all 99 `change_pizza` calls in
Chapter 4's records used real values. The sizes reached the model by other
routes: the customer's own words, the menu, the cart, and
`customize_and_add`, where size is required and its list survives. Nor does it explain Chapter 4's
misses: the 2 rejected calls lacked `line_id`, which is required and
renders intact.

The fix sits where the host already shapes each schema: turn "X or nothing"
into plain X, still optional. Rendered:

```text
size:{enum:[<|"|>personal<|"|>,<|"|>medium<|"|>,<|"|>large<|"|>],type:<|"|>STRING<|"|>}
```

Then we ran the change and allergen customers again, 3 batches of
10 each, receipt and checks on, and compared them with Chapter 4's runs:

| | Before | After |
|---|---|---|
| allergen swap done | 27 of 30 (10, 9, 8) | 26 of 30 (9, 9, 8) |
| resize done | 30 of 30 | 28 of 28 possible |
| first order done (change customer) | 30 of 30 | 28 of 30 |

The allergen customer's first order stayed 30 of 30. Twice the change
customer's bot asked for a size and crust the customer had already given.
2 against 0 of 30 is too few to tell from chance. The fix makes the schema
say what we wrote. With the receipt and checks on, it did not help at these
tasks, but those runs sit near 30 of 30, so a small gain could not show. With
the checks off, old code against new gave 25 against 35 of 60 in four
separate runs, too few to call (the old code writes no stamp), and the two differ by more than this fix
([Chapter 5, rule 2](../../chapter-5.md#rule-2-change-one-thing-and-stamp-the-rest)).

## Take these home

- **Read the rendered text once.** Your schemas, prompt and tool results
  are not what the model reads. The template decides.
- **A schema can lose meaning without an error.** Check every allowed value
  you wrote is still in the text.
- **Fixed first, changing last, nothing sent changes.** A clock or a cart
  in the system prompt throws the cache away; so does a tool list that
  changes mid-chat.
- **Count your tokens by source.** Here the customer was 1% of the reading,
  and the tool list a third.

## Run it yourself

See any recorded request coloured by source, with tokens per source:

```sh
uv run --no-project --with jinja2 --with tokenizers python deep-dish/what-the-model-reads/reads.py \
    show .run/records/<chat>.jsonl --step 0
```

It finds the template and tokenizer where rapid-mlx and the model
are installed; otherwise pass `--template` and `--tokenizer`. The
same count over many records, with what each request kept of the last one,
gives the first two tables (`count` in place of `show`, any number of
records). Replay recorded chats in the four layouts (needs
`make model TEXT_ONLY=`; about 12 minutes). It prints the model served first and the
fit last:

```sh
uv run --no-project python deep-dish/what-the-model-reads/reads.py \
    cache .run/measure/<run>/batch1/chat0[1-5].jsonl
```

The before and after runs are `make measure SCENARIO=change RECEIPT=on`
and `make measure SCENARIO=allergen RECEIPT=on`, once on the `chapter-4`
tag and once with the fix, both with `make model TEXT_ONLY=`.
