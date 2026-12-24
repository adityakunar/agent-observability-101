"""Build what the pages show from the result files: the figures, and the numbers in sentences.

    make pages     redraw the figures and write the numbers again
    make check     fails when a page shows a number that its result file does not give,
                   or when a finding in resources/results/findings.toml no longer holds

A result file, resources/results/<name>.json, holds the counts of one job of make experiment.
The job saves them as result.json in its folder (experiment.py); copy that file here to
publish it. A count is stored there and nowhere else. A page shows it between two comment
marks, which the reader of the rendered page does not see:

    the swap in <!--catch:allergen.2.before count-->52 of 102<!--/--> chats

The mark names a count, <file>:<customer>.<turn>.<side>, and how to write it. This script
writes the text between the marks, so a new job changes the numbers and no sentence. It
cannot tell whether the sentence around a number is still true: a number can change the
lesson, and a reader has to judge that.
"""

import json
import re
from pathlib import Path
from typing import Any

from agent_observability.evaluate.compare import Count, newcombe, verdict, wilson
from agent_observability.settings.resources import PROJECT_ROOT

RESULTS = PROJECT_ROOT / "resources/results"
FIGURES = PROJECT_ROOT / "resources/figures"
MARK = re.compile(r"<!--(\w+:[\w.-]+) (\w+)-->.*?<!--/-->", re.S)
GREY, GREEN, RED = "#8c959f", "#00a86b", "#d6336c"

# One bar figure: its result file, its title, then groups of (label, note, bars), each
# bar a (label, count, colour).
BARS: dict[str, tuple[str, str, list[tuple[str, str, list[tuple[str, str, str]]]]]] = {
    "chapter-4-check.svg": (
        "catch",
        "The celery turn, {n} chats a side (95% interval)",
        [
            (
                "swap done",
                "the cart changed",
                [
                    ("check off", "catch:allergen.2.before", GREY),
                    ("check on", "catch:allergen.2.after", GREEN),
                ],
            ),
            (
                "false claim read",
                "said done, cart unchanged, no note",
                [
                    ("check off", "catch:allergen.before.unseen", GREY),
                    ("check on", "catch:allergen.after.unseen", RED),
                ],
            ),
        ],
    ),
}


def result(name: str) -> dict[str, Any]:
    found: dict[str, Any] = json.loads((RESULTS / f"{name}.json").read_text())
    return found


def counts(key: str) -> tuple[int, int]:
    """One count as (k, n). <file>:<customer>.<turn>.<side> is the turns done of the turns
    possible; with .<kind-of-miss> after it, the missed turns of that kind. Without a turn,
    <file>:<customer>.<side>.unseen (or caught, warned) is the false claims of the side's chats."""
    name, path = key.split(":")
    customer, *rest = path.split(".")
    sides = result(name)[customer]
    if rest[0] in sides:
        return sides[rest[0]]["claims"][rest[1]], sides[rest[0]]["chats"]
    turn = sides[rest[1]]["turns"][int(rest[0]) - 1]
    missed = turn.get("missed", {}).get(rest[2].replace("-", " "), 0) if rest[2:] else None
    return turn["done"] if missed is None else missed, turn["possible"]


def written(key: str, how: str) -> str:
    """A count as the pages write it. Of one side: count "52 of 102", done "52", rate
    "51% (41% to 60%)". Of a turn, after against before: gap "24", range "10 to 36" (points,
    95%), verdict "better"."""
    if how in ("gap", "range", "verdict"):
        (k1, n1), (k2, n2) = counts(f"{key}.before"), counts(f"{key}.after")
        gap, low, high = newcombe(k1, n1, k2, n2)
        word = verdict(Count(k1, n1), Count(k2, n2))[1]
        return {
            "gap": f"{round(100 * gap)}",
            "range": f"{round(100 * low)} to {round(100 * high)}",
            "verdict": word,
        }[how]
    k, n = counts(key)
    low, high = wilson(k, n)
    rate = f"{100 * k / n:.0f}% ({100 * low:.0f}% to {100 * high:.0f}%)"
    return {"count": f"{k} of {n}", "done": str(k), "rate": rate}[how]


def filled(text: str) -> str:
    """The text with every marked number written again from its result file."""
    return MARK.sub(lambda m: f"<!--{m[1]} {m[2]}-->{written(m[1], m[2])}<!--/-->", text)


def bars(name: str) -> str:
    """A figure of horizontal bars, each a share with its 95% interval, as SVG. Under the
    bars: the job the counts come from, and the command that runs it again."""
    source, title, groups = BARS[name]

    def x(share: float) -> str:
        return f"{230 + 340 * share:.1f}"

    body, y = [], 36
    for label, note, rows in groups:
        body += [
            f'<text x="10" y="{y + 8}" fill="#111" font-weight="bold">{label}</text>',
            f'<text x="10" y="{y + 22}" fill="#777" font-size="11">{note}</text>',
        ]
        for row, key, colour in rows:
            k, n = counts(key)
            low, high = wilson(k, n)
            line = f'y1="{y + 8}" y2="{y + 8}" stroke="#111" stroke-width="1.5"/>'
            cap = f'y1="{y + 3}" y2="{y + 13}" stroke="#111" stroke-width="1.5"/>'
            body += [
                f'<text x="220" y="{y + 12}" text-anchor="end" fill="#111">{row}</text>',
                f'<rect x="230" y="{y}" width="{340 * k / n:.1f}" height="16" fill="{colour}"/>',
                f'<line x1="{x(low)}" x2="{x(high)}" {line}',
                f'<line x1="{x(low)}" x2="{x(low)}" {cap}',
                f'<line x1="{x(high)}" x2="{x(high)}" {cap}',
                f'<text x="{340 * high + 236:.1f}" y="{y + 12}" fill="#111">{k}/{n}</text>',
            ]
            y += 34
        y += 16
    foot = y - 8  # where the grid ends
    grid = [
        f'<line x1="{at}" x2="{at}" y1="24" y2="{foot}" stroke="#ddd"/>\n'
        f'<text x="{at}" y="{foot + 18}" text-anchor="middle" fill="#555">{share}%</text>'
        for share, at in ((0, 230), (25, 315), (50, 400), (75, 485), (100, 570))
    ]
    job, n = result(source), counts(groups[0][2][0][1])[1]
    stamp = (
        f"one job, {job['date']}, commit {job['conditions']['commit'][:7]}; "
        f"again: make experiment CONFIG=experiments/{source}.toml"
    )
    return "\n".join(
        [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 {foot + 50}" '
            'font-family="Helvetica, Arial, sans-serif" font-size="13">',
            '<rect width="100%" height="100%" fill="#fff"/>',
            f'<text x="230" y="16" fill="#111" font-weight="bold">{title.format(n=n)}</text>',
            *grid,
            *body,
            f'<text x="10" y="{foot + 40}" fill="#777" font-size="11">{stamp}</text>',
            "</svg>\n",
        ]
    )


def built() -> dict[Path, str]:
    """Every file this script owns a part of, with the content the results give it today."""
    pages = [*PROJECT_ROOT.glob("*.md"), *PROJECT_ROOT.glob("experiments/*.md")]
    out = {FIGURES / name: bars(name) for name in BARS}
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
