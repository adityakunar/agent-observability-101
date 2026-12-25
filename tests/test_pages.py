"""The pages show what the result files give, and the findings still hold."""

import copy
import tomllib
from typing import Any
from xml.etree import ElementTree

import pytest

from agent_observability.evaluate import pages


def test_the_pages_show_what_the_results_give() -> None:
    assert pages.stale() == [], "run make pages, then read the sentences around the new numbers"


def side(done: int, kinds: dict[str, int], unseen: int) -> dict[str, Any]:
    turn = {"done": done, "possible": 102, "missed": kinds, "requests": 307, "seconds": 202.5}
    first = {"done": 102, "possible": 102, "requests": 204, "seconds": 102.0}
    claims = {"caught": 0, "warned": 0, "unseen": unseen}
    return {"chats": 102, "whole": done, "turns": [first, turn], "claims": claims}


JOB = {
    "date": "2026-12-16",
    "conditions": {"commit": "50cfbc69edbd"},
    "allergen": {
        "before": side(52, {"false claim": 44, "asked permission": 6}, 44),
        "after": side(76, {"false claim": 26}, 0),
    },
    "counts": {"stopped-after-read": [50, 50]},
}


@pytest.fixture
def job(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """One result file with known counts, whatever name a page asks for."""
    found = copy.deepcopy(JOB)
    monkeypatch.setattr(pages, "result", lambda name: found)
    return found


def test_a_count_is_written_as_the_pages_write_it(job: dict[str, Any]) -> None:
    turn = "catch:allergen.2"
    assert pages.written(f"{turn}.before", "count") == "52 of 102"
    assert pages.written(f"{turn}.before", "rate") == "51% (41% to 60%)"
    assert pages.written(f"{turn}.before", "cell") == "52/102, 51% (41% to 60%)"
    assert pages.written(f"{turn}.before", "missed") == "50"
    assert pages.written(f"{turn}.false-claim.after", "done") == "26"
    assert pages.written("catch:allergen.unseen.after", "count") == "0 of 102"
    assert pages.written("catch:allergen.whole.after", "share") == "75%"
    assert pages.written("catch:allergen.all.before", "count") == "154 of 204"
    assert pages.written("catch:stopped-after-read", "of") == "50"
    assert pages.written(f"{turn}.before", "requests") == "3.0"
    assert pages.written(f"{turn}.before", "seconds") == "2.0"
    assert [pages.written(turn, how) for how in ("gap", "range", "verdict")] == [
        "+24",
        "+10 to +36",
        "better",
    ]
    assert [pages.written("catch:", how) for how in ("day", "commit")] == ["16 Dec 2026", "50cfbc6"]


def test_a_new_result_changes_the_numbers_and_no_word(job: dict[str, Any]) -> None:
    job["allergen"]["after"]["turns"][1]["done"] = 71
    old = "in <!--catch:allergen.2.after count-->76 of 102<!--/-->, as before"
    assert pages.filled(old) == "in <!--catch:allergen.2.after count-->71 of 102<!--/-->, as before"
    assert (
        pages.filled("on <!--catch: day-->?<!--/-->") == "on <!--catch: day-->16 Dec 2026<!--/-->"
    )
    figure = pages.bars("chapter-4-check")
    assert ">71/102<" in figure and "16 Dec 2026, commit 50cfbc6" in figure


def test_every_figure_is_a_file_a_browser_can_draw() -> None:
    for name in pages.figures():  # a rerun command such as RECORD=<file> must not break it
        ElementTree.fromstring(pages.bars(name))


def test_every_finding_still_holds() -> None:
    findings = tomllib.loads((pages.RESULTS / "findings.toml").read_text())["finding"]
    for finding in findings:
        marked = [p.name for p in pages.built() if f"<!--{finding['rests_on']}" in p.read_text()]
        found = pages.written(finding["rests_on"], finding.get("how", "verdict"))
        assert found == finding["verdict"], (
            f"{finding['says']!r} no longer holds: the result says {found!r}. Read again: {marked}"
        )
