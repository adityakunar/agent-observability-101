# Card 5: an upgrade changes more than its version

**An upgrade can bring changes you did not ask for. Ours showed no promise
worse, but each turn got slower, likely because of a Python change that came along with
it, not the new version.**

**The test.** All five customer pages with the order lock on: change, order,
approve, total, and the allergy swap of [card 1](host-check.md). On each, the
same promises as before, plus how long the customer waits per turn.

**Situation.** rapid-mlx, the program that serves our model, put out 1.1.8 on 11
December 2026. The Makefile holds 1.1.0. An upgrade like this looks routine:
change one number, rerun the tests.

**Challenge.** Is 1.1.8 safe to ship in place of 1.1.0? The stamp, the list of
conditions the bench records with every run, named the version as the only
thing that differed.

**What we tested.** Both versions in blocks A B B A (A the pin, B the new
version), each block its own server, every page. Then, when 1.1.8 turned out
slower, a third copy to find out why.

**Finding.** No promise was shown worse, which at 42 to 84 chats a side rules
out large drops only. The allergen swap was 67 of 84 on 1.1.0 and
70 of 84 on 1.1.8: +4 points (-8 to +15), can't tell. But 1.1.8 was slower: the
median model call took 0.59 s against 0.73 s, and on change, order and approve
the customer waited 0.5 to 0.7 s more at the median turn. The stamp had missed a
second change: the installer put 1.1.8 on Python 3.14, because nobody told it
which Python, while 1.1.0 runs on 3.12. In a probe with a third copy, 1.1.8 on
Python 3.12, two blocks a copy, the slowdown was gone. The chats were not run
again that way; `make release-check NEW=1.1.8` now does, and would settle it.

![Figure 5. A tiny request, median of 20, in each block. 1.1.0 on Python 3.12: 95 and 103 ms. 1.1.8 on Python 3.12: 104 and 93 ms. 1.1.8 on Python 3.14: 146 and 152 ms.](../resources/figures/card-5-dependency.svg)

*Figure 5. In the probe, the slowdown likely follows Python 3.14, not the new
version: 1.1.8 on Python 3.12 is as fast as the pin.*

**What we found under it.** A profiler (py-spy) on both 1.1.8 copies pointed at
one line: rapid-mlx runs a full garbage collection, a sweep of the program's
memory, after every streamed request; 1.1.0 has the same code, per its source. A
run that switched only that line off and on (rapid-mlx's `--no-gc-control`,
blocks on, off, Python 3.12, Python 3.12, off, on) confirmed it. With the switch
off, the tiny request on Python 3.14.4 fell from about 150 ms to 26 ms: the
sweep cost about 120 ms a request there.

**Real-world impact.** A team that bumps a dependency because the tests pass can
ship a slower product, blame the wrong package, and roll back the wrong thing.
Every customer waits longer, and the stamp says nothing changed but the version.
What a team would ship: pin the runtime (here, Python) beside each package,
record it with every run, and refuse to compare runs where it differs. We kept
1.1.0; the bench now does the rest.

**Monday.** Before your next upgrade, write down every version the server runs
on, not only the one you are changing, and check they match on both sides.

**Sample and limits.** 12 to 13 December 2026. The same on both sides: code
8e795c0, Gemma 4 E4B 4-bit, temperature 0.2 (how much randomness the model may
use), host check on, order lock on, receipt off. The allergen page got 84 chats
a side, the other four pages 42 a side. Separate runs, not one job: a version
swap needs a server restart. No order went out before the customer's yes on
either side. At 42 to 84 chats a side, that rules out large drops only: the worst
drop each page's interval still allows runs from 4 points (allergen, turn 1) to
23 points (total, turn 1). Every miss on the allergen page, on both sides, was a
false claim.

The customer's wait per turn, 1.1.8 minus 1.1.0, with 95% intervals, over about
2,480 model calls a side. On change, order and approve, the median wait of both
1.1.8 blocks was above that of both 1.1.0 blocks.

| page | median turn | slowest turn in ten |
|---|---|---|
| change | +0.6 s (+0.5..+0.7) | +1.4 s (+1.3..+1.5) |
| order | +0.7 s (+0.4..+1.1) | +1.0 s (+0.8..+1.2) |
| approve | +0.5 s (+0.5..+0.6) | +0.9 s (+0.8..+1.0) |
| total | +0.3 s (-2.0..+1.9) | -0.0 s (-0.6..+0.7) |
| allergen, turn 2 only | +0.5 s (-0.2..+1.1) | -0.4 s (-1.7..+0.5) |

The probe of Figure 5 ran on 13 December: each copy served in turn, blocks
A B C C B A; after one warm-up, each block sent a tiny request ("Hi", a
one-token answer) 20 times.

What the bench does now: the install pins Python 3.12, the stamp records the
server's Python when `make model` or `make up` starts it, and compare gives no
verdict when it differs, or when separate jobs did not record it. Inside one job
both sides share one server, so there an unrecorded Python does not block the
verdict. It still does not stamp the server's other packages: the bump also
brought mlx 0.32.4 to 0.32.5, and a stamp would not see that.

Our pinned setup likely pays the sweep too, but that is an estimate: no run
switched it off on Python 3.12. The tiny request took 88 and 94 ms on 1.1.8 with
Python 3.12 and the sweep on, against 26 ms on 3.14 with it off, so the sweep may
cost 3.12 about 62 to 68 ms a request. If so, `--no-gc-control` could save a few
tenths of a second a turn; that needs its own release check (waits, slowest
turns and memory over a full run), not done yet.

One model, one machine, tidy pages only. In real chats a call was about 146 ms
slower on 1.1.8, in the probe about 50 ms; that gap is not explained. 20 turns
went unlabelled, because the labels only read sentences ending in "?": 15 were
"I need to know which size and crust you would like" after the customer had said
both. The probe and profiler scripts are not in this repository; the release
check below is.

**Rerun.** One command, which a team can run before every bump. It stops any
model already serving on port 9000 first. It installs the new version beside the
pin on the pinned Python, runs every page in blocks A B B A, and exits 0 only
when every page passes compare. That exit judges the promises only: it prints
each block's waits for you to read, as this card read them.

```bash
make release-check NEW=1.1.8
```

A rerun is not this card's column: it puts 1.1.8 on Python 3.12, so it tests the
new version alone, and it runs 42 chats a side on every page, allergen included.
