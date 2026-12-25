"""Build what the pages show from the result files: the figures, and the numbers in the text.

    make pages     redraw the figures and write the numbers again
    make check     fails when a page shows a number that its result file does not give,
                   or when a finding in resources/results/findings.toml no longer holds

A result file, resources/results/<name>.json, holds the counts of one job of make experiment.
The job saves them as result.json in its folder (experiment.py); copy that file here to
publish it. A count is stored there and nowhere else. A page shows it between two comment
marks, which the reader of the rendered page does not see:

    the swap in <!--catch:allergen.2.before count-->52 of 102<!--/--> chats

The mark names a count and how to write it. This script writes the text between the marks,
so a new job changes the numbers and no sentence. It cannot tell whether the sentence around
a number is still true: a number can change the lesson, and a reader has to judge that.

A count, <file>:<path>, is k of n. The side comes last: before, after, or any name the file uses.

    allergen.2.before               turn 2 done, of the turns where it was possible
    allergen.2.false-claim.before   missed turns of that kind (failures.py), of the same
    order.whole.after               chats with every turn done, of the side's chats
    allergen.unseen.before          false claims read with no note; also warned, caught (sent
                                    back), and asked (open requests sent back), of the chats
    order.all.before                turns done of turns possible, all turns pooled
    order.reached.before            turns possible, of all turns (the rest: an earlier turn failed)
    stopped-after-read              a count read from the records by hand: "counts" in the file
"""

import json
import re
import tomllib
from datetime import date
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from agent_observability.evaluate.compare import Count, newcombe, verdict, wilson
from agent_observability.settings.resources import PROJECT_ROOT

RESULTS = PROJECT_ROOT / "resources/results"
FIGURES = PROJECT_ROOT / "resources/figures"
MARK = re.compile(r"<!--(\w[\w-]*:[\w.-]*) (\w+)-->.*?<!--/-->", re.S)
COLOURS = {"grey": "#8c959f", "green": "#00a86b", "red": "#d6336c"}
OF_CHATS = {"unseen": "claims", "warned": "claims", "caught": "claims", "asked": "asks"}


def figures() -> dict[str, Any]:
    """The figures to draw (resources/results/figures.toml): for each its title ({n}: the
    first bar's "of"), the command that runs it again, and its bars, each a label, a note,
    a count and a colour."""
    return tomllib.loads((RESULTS / "figures.toml").read_text())


def result(name: str) -> dict[str, Any]:
    found: dict[str, Any] = json.loads((RESULTS / f"{name}.json").read_text())
    return found


def counts(key: str) -> tuple[int, int]:
    """One count as (k, n); the module's docstring lists the paths."""
    name, path = key.split(":")
    if "." not in path:
        k, n = result(name)["counts"][path]
        return k, n
    customer, *what, side = path.split(".")
    found = result(name)[customer][side]
    if what[0] == "whole":
        return found["whole"], found["chats"]
    if what[0] in OF_CHATS:
        kind = "caught" if what[0] == "asked" else what[0]
        return found[OF_CHATS[what[0]]][kind], found["chats"]
    if what[0] in ("all", "reached"):  # every turn of the side's chats, pooled
        done, possible = (sum(turn[k] for turn in found["turns"]) for k in ("done", "possible"))
        every = found["chats"] * len(found["turns"])
        return (done, possible) if what[0] == "all" else (possible, every)
    turn = found["turns"][int(what[0]) - 1]
    if what[1:]:
        return turn.get("missed", {}).get(what[1].replace("-", " "), 0), turn["possible"]
    return turn["done"], turn["possible"]


def written(key: str, how: str) -> str:
    """A count as the pages write it. Of one count: count "52 of 102", done "52", of "102",
    missed "50", rate "51% (41% to 60%)", share "51%", cell "52/102, 51% (41% to 60%)".
    Of a count without its side, after against before: gap "+24", range "+10 to +36" (points,
    95%), verdict "better". Of a turn's cost per chat: requests "3.0", seconds "2.0".
    Of a file: day "16 Dec 2026", commit "50cfbc6"."""
    name, path = key.split(":")
    if how in ("day", "commit"):
        found = result(name)
        day = date.fromisoformat(found["date"])
        return f"{day.day} {day:%b %Y}" if how == "day" else str(found["conditions"]["commit"])[:7]
    if how in ("gap", "range", "verdict"):
        (k1, n1), (k2, n2) = counts(f"{key}.before"), counts(f"{key}.after")
        gap, low, high = newcombe(k1, n1, k2, n2)
        return {
            "gap": f"{round(100 * gap):+d}",
            "range": f"{round(100 * low):+d} to {round(100 * high):+d}",
            "verdict": verdict(Count(k1, n1), Count(k2, n2))[1].split(":")[0],
        }[how]
    if how in ("requests", "seconds"):
        customer, turn, side = path.split(".")
        found = result(name)[customer][side]
        return f"{found['turns'][int(turn) - 1][how] / found['chats']:.1f}"
    k, n = counts(key)
    low, high = wilson(k, n)
    rate = f"{100 * k / n:.0f}% ({100 * low:.0f}% to {100 * high:.0f}%)"
    return {
        "count": f"{k} of {n}",
        "done": str(k),
        "of": str(n),
        "missed": str(n - k),
        "rate": rate,
        "share": f"{100 * k / n:.0f}%",
        "cell": f"{k}/{n}, {rate}",
    }[how]


def filled(text: str) -> str:
    """The text with every marked number written again from its result file."""
    return MARK.sub(lambda m: f"<!--{m[1]} {m[2]}-->{written(m[1], m[2])}<!--/-->", text)


def stamp(name: str) -> str:
    """Where a file's counts come from: its own words for a dated file, else day and commit."""
    found = result(name)
    return str(
        found.get("stamp")
        or f"{written(f'{name}:', 'day')}, commit {written(f'{name}:', 'commit')}"
    )


def bars(name: str) -> str:
    """A figure of horizontal bars, each a share with its 95% interval, as SVG. Under the
    bars: where the counts come from, and the command that runs them again."""
    figure = figures()[name]
    title, rows = figure["title"], figure["bars"]
    again = escape(figure["again"])  # a command may hold <file>, which is not SVG

    def x(share: float) -> float:
        return 230 + 340 * share

    bottom = 30 + 34 * len(rows)
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 {bottom + 60}" '
        'font-family="Helvetica, Arial, sans-serif" font-size="13">',
        '<rect width="100%" height="100%" fill="#fff"/>',
        f'<text x="230" y="16" fill="#111" font-weight="bold">{escape(title.format(n=counts(rows[0][2])[1]))}</text>',
    ]
    for share in (0, 0.25, 0.5, 0.75, 1):
        out += [
            f'<line x1="{x(share):.0f}" x2="{x(share):.0f}" y1="24" y2="{bottom}" stroke="#ddd"/>',
            f'<text x="{x(share):.0f}" y="{bottom + 18}" text-anchor="middle" fill="#555">{share:.0%}</text>',
        ]
    for i, (label, note, key, colour) in enumerate(rows):
        y = 30 + 34 * i
        k, n = counts(key)
        low, high = wilson(k, n)
        ends = "".join(
            f'<line x1="{x(e):.1f}" x2="{x(e):.1f}" y1="{y + 9}" y2="{y + 19}" stroke="#111" stroke-width="1.5"/>'
            for e in (low, high)
        )
        out += [
            f'<text x="220" y="{y + 18}" text-anchor="end" fill="#111">{escape(label)}</text>',
            f'<text x="220" y="{y + 31}" text-anchor="end" fill="#777" font-size="11">{escape(note)}</text>',
            f'<rect x="230" y="{y + 6}" width="{max(340 * k / n, 1):.1f}" height="16" fill="{COLOURS[colour]}"/>',
            f'<line x1="{x(low):.1f}" x2="{x(high):.1f}" y1="{y + 14}" y2="{y + 14}" stroke="#111" stroke-width="1.5"/>{ends}',
            f'<text x="{x(high) + 6:.1f}" y="{y + 18}" fill="#111">{k}/{n}</text>',
        ]
    sources = "; ".join(dict.fromkeys(stamp(key.split(":")[0]) for *_, key, _ in rows))
    out += [
        f'<text x="10" y="{bottom + 38}" fill="#777" font-size="11">{escape(sources)}</text>',
        f'<text x="10" y="{bottom + 52}" fill="#777" font-size="11">again: {again}</text>',
        "</svg>\n",
    ]
    return "\n".join(out)


def built() -> dict[Path, str]:
    """Every file this script owns a part of, with the content the results give it today."""
    found = ("*.md", "*/*.md", "deep-dish/*/*.md")
    pages = [page for pattern in found for page in PROJECT_ROOT.glob(pattern)]
    out = {FIGURES / f"{name}.svg": bars(name) for name in figures()}
    return out | {p: filled(t) for p in pages if "<!--/-->" in (t := p.read_text())}


def stale() -> list[str]:
    """The files that no longer show what the results give."""
    return [
        str(path.relative_to(PROJECT_ROOT))
        for path, content in built().items()
        if not path.exists() or path.read_text() != content
    ]


def main() -> None:
    for path, content in built().items():
        path.write_text(content)
    print(f"built {len(built())} files from {RESULTS.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
