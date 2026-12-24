"""The pages show what the result files give."""

import pytest

from agent_observability.evaluate import pages


def test_the_pages_show_what_the_results_give() -> None:
    assert pages.stale() == [], "run make pages, then read the sentences around the new numbers"


def test_a_count_is_written_as_the_pages_write_it() -> None:
    assert pages.written("catch:allergen.2.before", "count") == "52 of 102"
    assert pages.written("catch:allergen.2.before", "rate") == "51% (41% to 60%)"
    assert pages.written("catch:allergen.2.after.false-claim", "done") == "26"
    assert pages.written("catch:allergen.after.unseen", "count") == "0 of 102"
    assert [pages.written("catch:allergen.2", how) for how in ("gap", "range", "verdict")] == [
        "24",
        "10 to 36",
        "better",
    ]


def test_a_new_result_changes_the_numbers_and_no_word(monkeypatch: pytest.MonkeyPatch) -> None:
    job = pages.result("catch")
    job["allergen"]["after"]["turns"][1]["done"] = 71
    monkeypatch.setattr(pages, "result", lambda name: job)
    old = "in <!--catch:allergen.2.after count-->76 of 102<!--/-->, as before"
    assert pages.filled(old) == "in <!--catch:allergen.2.after count-->71 of 102<!--/-->, as before"
    assert ">71/102<" in pages.bars("chapter-4-check.svg")
