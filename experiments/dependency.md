# Card 5: I upgraded a dependency

**Question.** rapid-mlx 1.1.8 came out on 11 December 2026. Is it safe to ship in
place of 1.1.0, the version the Makefile holds?

**One change, intended.** The rapid-mlx version. The stamp named it as the only
condition that differed. It was not the only one: see "What doubting found".

The same on both sides: code 8e795c0, Gemma 4 E4B 4-bit, temperature 0.2, host
check on, order lock on, receipt off.

**Run.** 12 to 13 December 2026, blocks in the order A B B A (A the pin, B the new
version), each block its own server. The allergen page got 84 chats a side, the
other four pages 42 a side. Separate runs, not one job: a version swap needs a
server restart.

**Result: behaviour.** No promise got worse or broke on any of the five pages.
The allergen swap was 67/84 on 1.1.0 and 70/84 on 1.1.8, +4 points (-8..+15),
can't tell; every miss on both sides was a false claim. No order went out before
the customer's yes on either side. At 42 to 84 chats a side, that rules out large
drops only: the worst drop each page's interval still allows runs from 4 points
(allergen, turn 1) to 23 points (total, turn 1).

**Result: speed.** 1.1.8 was slower. The median model call took 0.586 s on 1.1.0
and 0.732 s on 1.1.8 (about 2,480 calls a side). The customer's wait per turn,
1.1.8 minus 1.1.0, with 95% intervals. On change, order and approve, the median
wait of both 1.1.8 blocks was above that of both 1.1.0 blocks.

| page | median turn | slowest turn in ten |
|---|---|---|
| change | +0.6 s (+0.5..+0.7) | +1.4 s (+1.3..+1.5) |
| order | +0.7 s (+0.4..+1.1) | +1.0 s (+0.8..+1.2) |
| approve | +0.5 s (+0.5..+0.6) | +0.9 s (+0.8..+1.0) |
| total | +0.3 s (-2.0..+1.9) | -0.0 s (-0.6..+0.7) |
| allergen, turn 2 only | +0.5 s (-0.2..+1.1) | -0.4 s (-1.7..+0.5) |

**What doubting found.** uv installed 1.1.8 on Python 3.14, because nobody told
it which Python, while 1.1.0 runs on 3.12. Two changes, and the stamp recorded
only one. A probe on 13 December put a third copy, 1.1.8 on Python 3.12, beside
the other two. Each copy served in turn, blocks A B C C B A; after one warm-up,
each block sent a tiny request ("Hi", a one-token answer) 20 times:

| copy | a tiny request, median of 20, by block |
|---|---|
| 1.1.0 on Python 3.12 | 95 and 103 ms |
| 1.1.8 on Python 3.14 | 146 and 152 ms |
| 1.1.8 on Python 3.12 | 104 and 93 ms |

The slowdown came with Python 3.14, not with rapid-mlx. A profiler (py-spy) on
both 1.1.8 copies pointed at one line, and a run that switched only that line off
and on (rapid-mlx's `--no-gc-control`, blocks on, off, Python 3.12, Python 3.12,
off, on) confirmed it: rapid-mlx runs a full garbage collection after every
streamed request; 1.1.0 has the same code, per its source. With the switch
off, the tiny request on Python 3.14.4 fell from about 150 ms to 26 ms: the
collection cost about 120 ms a request there.

**Verdict.** Keep 1.1.0. The behaviour pass was measured on 1.1.8 with Python
3.14, not on 1.1.8 alone, and on Python 3.12 the new version brings nothing this
shop needs. The bench now catches this one: the install pins Python 3.12, the
stamp records the server's Python when `make model` or `make up` starts it, and
compare gives no verdict when it differs, or when separate jobs did not record it.
Inside one job both sides share one server, so there an unrecorded Python does
not block the verdict. It still does not stamp the server's other packages: the
bump also brought mlx 0.32.4 to 0.32.5, and a stamp would not see that.

Our pinned setup likely pays the collection too, but that is an estimate: no run
switched it off on Python 3.12. The tiny request took 88 and 94 ms on 1.1.8 with
Python 3.12 and the collection on, against 26 ms on 3.14 with it off, so the
collection may cost 3.12 about 62 to 68 ms a request. If so, `--no-gc-control`
could save a few tenths of a second a turn; that needs its own release check
(waits, slowest turns and memory over a full run), not done yet.

**Limits.** One model, one machine, tidy pages only. In real chats a call was about
146 ms slower on 1.1.8, in the probe about 50 ms; that gap is not explained. 20 turns went
unlabelled, because the labels only read sentences ending in "?": 15 were "I need
to know which size and crust you would like" after the customer had said both.

The probe and profiler scripts are not in this repository; the release check below
is.

**Rerun.** One command, which a team can run before every bump. It stops any
model already serving on port 9000 first. It installs the
new version beside the pin on the pinned Python, runs every page in blocks A B B A,
and exits 0 only when every page passes compare. That exit judges the promises
only: it prints each block's waits for you to read, as this card read them.

```bash
make release-check NEW=1.1.8
```

A rerun is not this card's column: it puts 1.1.8 on Python 3.12, so it tests the
new version alone, and it runs 42 chats a side on every page, allergen included.
