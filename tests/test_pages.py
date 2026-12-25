"""The pages show what the result files give, and the findings still hold."""

import copy
from typing import Any
from xml.etree import ElementTree

import pytest

from agent_observability.evaluate import pages, texts


def test_the_pages_show_what_the_results_give() -> None:
    assert pages.stale() == [], "run make pages, then read the sentences around what it changed"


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
    "texts": {"prompt": "p", "menu": "m"},
}


@pytest.fixture
def job(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """One result file with known counts, whatever name a page asks for."""
    found = copy.deepcopy(JOB)
    monkeypatch.setattr(pages, "result", lambda name: found)
    monkeypatch.setattr(texts, "today", lambda: {"prompt": "p", "menu": "m"})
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
    for finding in pages.findings():
        found = pages.written(finding["rests_on"], finding.get("how", "verdict"))
        assert found == finding["verdict"], (
            f"{finding['says']!r} no longer holds: the result says {found!r}. Read again: {pages.showing(finding)}"
        )


def test_a_changed_text_shows_beside_the_day_and_moves_no_count(
    job: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    def now(**versions: str) -> str:
        monkeypatch.setattr(texts, "today", lambda: {"prompt": "p", "menu": "m"} | versions)
        return pages.written("catch:", "day")

    assert now() == "16 Dec 2026" and "all measured" in pages.on_older_texts()
    assert now(menu="new") == "16 Dec 2026 (menu changed since)"
    assert "16 Dec 2026 (menu changed since), commit" in pages.bars("chapter-4-check")
    assert pages.written("catch:allergen.2.before", "count") == "52 of 102"
    older = pages.on_older_texts()
    assert "catch.json, changed since: menu\n" in older
    assert (
        "- Checking the reply against the record gets more allergen swaps done. (chapter-1" in older
    )
    assert now(prompt="new", menu="new", cart="c") == (
        "16 Dec 2026 (3 of the model's texts changed since)"
    )


def test_a_result_without_texts_says_so_and_is_never_taken_for_todays(job: dict[str, Any]) -> None:
    job["texts"] = None
    assert pages.written("catch:", "day") == "16 Dec 2026 (the model's texts not recorded)"
    assert "catch.json, changed since: texts not recorded" in pages.on_older_texts()


def test_a_replay_of_old_requests_is_not_flagged_for_being_old(job: dict[str, Any]) -> None:
    job["texts"] = {"november": {"prompt": "old"}, "december": {"prompt": "p"}}
    assert pages.written("catch:", "day") == "16 Dec 2026"


def test_every_page_that_shows_a_finding_shows_a_changed_text(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(texts, "today", lambda: {"prompt": "new"})
    for finding in pages.findings():
        for name in pages.showing(finding).split(", "):
            text = pages.filled((pages.PROJECT_ROOT / name).read_text())
            assert "changed since)<!--/-->" in text, f"{name} shows a finding and no day: add one"


def test_every_result_file_says_which_texts_its_model_read() -> None:
    for path in pages.RESULTS.glob("*.json"):
        assert "texts" in pages.result(path.stem), f"{path.name}: copy the job's result.json whole"
