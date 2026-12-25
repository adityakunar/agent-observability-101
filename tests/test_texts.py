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


def test_a_diff_shows_the_changed_lines_of_the_prompt_and_of_each_tool():
    def shop(prompt_text, **settings):
        menu = tool("menu", "Read the menu.\nCall it first.")
        menu["function"]["parameters"]["properties"] = settings
        return {"prompt": prompt_text, **texts.of_tools([menu])}

    then = shop("Be kind.\nBe brief.", size={"type": "string"}, old={"type": "null"})
    now = shop("Be kind.\nBe exact.", size={"type": "string", "enum": ["S"]})
    assert texts.diff(then, now | texts.of_tools([tool("cart", "Show it.")])) == [
        "prompt",
        "  - Be brief.",
        "  + Be exact.",
        "menu",
        '  - size: {"type": "string"}',
        '  + size: {"type": "string", "enum": ["S"]}',
        '  - old: {"type": "null"}',
        "cart (new)",
        "  + description: Show it.",
        '  + type: "object"',
        '  + name: "cart"',
    ]
    assert texts.diff(then, {"prompt": then["prompt"]})[0] == "menu (removed)"
    assert texts.diff(then, then) == []


def test_a_diff_of_the_order_lock_shows_the_lines_that_the_lock_takes_out():
    off, on = {"prompt": prompt(False)}, {"prompt with the order lock": prompt(True)}
    out = "\n".join(texts.diff(off, on))
    assert out.startswith("prompt\n") and "  - Receiving an address is not approval." in out
    assert "  + Receiving an address is not approval." in "\n".join(texts.diff(on, off))


def test_a_diff_of_moved_tools_shows_both_orders():
    a, b = texts.of_tools([tool("a", "A.")]), texts.of_tools([tool("b", "B.")])
    assert texts.diff(a | b, b | a) == ["the order of the tools", "  - a, b", "  + b, a"]
