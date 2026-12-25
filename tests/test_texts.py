"""The versions of the texts the model reads (texts.py). No model needed:

uv run pytest tests/test_texts.py -v
"""

import json

import pytest

from agent_observability.evaluate import texts
from agent_observability.pizza.prompt import prompt


def tool(name, description):
    parameters = {"type": "object", "properties": {}}
    return {
        "type": "function",
        "function": {"name": name, "description": description, "parameters": parameters},
    }


def chat(path, prompt_text="Be kind.", description="Read the menu."):
    """A saved chat with one request, as record.py writes it."""
    request = [{"role": "system", "content": prompt_text}, {"role": "user", "content": "hi"}]
    lines = [
        {"kind": "session", "tools": [tool("menu", description)]},
        {"turn": 1, "request": request},
    ]
    path.write_text("\n".join(map(json.dumps, lines)))
    return path


def test_the_same_text_has_the_same_version_and_one_letter_gives_another(tmp_path):
    first = texts.recorded([(chat(tmp_path / "a"), False)])
    assert first == texts.recorded([(chat(tmp_path / "b"), False)])
    assert set(first) == {"prompt", "menu"}
    other = texts.recorded([(chat(tmp_path / "c", description="Read the menu!"), False)])
    assert texts.changed(first, other) == ["menu"]


def test_a_new_a_removed_and_a_moved_tool_are_changes():
    one, two = {"prompt": "p", "menu": "m"}, {"prompt": "p", "menu": "m", "cart": "c"}
    assert texts.changed(one, two) == texts.changed(two, one) == ["cart"]
    moved = {"prompt": "p", "cart": "c", "menu": "m"}
    assert texts.changed(two, moved) == ["the order of the tools"]
    assert texts.changed(two, two) == []


def test_a_run_without_the_order_lock_does_not_depend_on_the_locks_prompt():
    then = {"prompt": "p", "menu": "m"}
    assert texts.changed(then, {**then, "prompt with the order lock": "new"}) == []


def test_an_edit_to_both_prompts_is_named_once():
    then = {"prompt": "p", "prompt with the order lock": "q", "menu": "m"}
    now = {"prompt": "new", "prompt with the order lock": "new too", "menu": "m"}
    assert texts.changed(then, now) == ["prompt"]


def test_chats_with_two_texts_under_one_name_have_no_version(tmp_path):
    chats = [(chat(tmp_path / "a"), False), (chat(tmp_path / "b", "Be brief."), False)]
    with pytest.raises(ValueError, match="not the same in every chat: prompt"):
        texts.recorded(chats)


def test_a_chat_that_did_not_record_its_texts_has_no_version(tmp_path):
    (tmp_path / "old").write_text('{"kind": "session"}\n{"turn": 1}')
    assert texts.recorded([(tmp_path / "old", False)]) is None


def test_a_chat_whose_model_never_answered_does_not_hide_the_others(tmp_path):
    good = [(chat(tmp_path / "a"), False)]
    (tmp_path / "dead").write_text('{"kind": "session", "tools": []}\n{"turn": 1, "request": null}')
    assert texts.recorded([*good, (tmp_path / "dead", False)]) == texts.recorded(good)


def test_today_is_what_a_chat_of_this_code_records(tmp_path):
    today = texts.today()
    assert today["prompt"] == texts.fingerprint(prompt(False))
    assert today["prompt with the order lock"] == texts.fingerprint(prompt(True))
    assert {"browse_menu", "change_pizza", "confirm_order"} <= set(today)
