"""The shop's one list of allergens, the tables of resources/allergens.md, and the line that
the customer reads from it.

A menu item takes its allergens from the rows of its ingredients, so nothing is stated
twice. A mark or a name that this file does not know stops the shop: a guess about an
allergen is worse than no menu.

The shop writes the line, and the host shows it as it is. The model does not retell it.
"""

import json
from dataclasses import dataclass
from typing import Any

from fastmcp.tools import ToolResult
from mcp.types import Annotations, TextContent

from agent_observability.settings.resources import project_path

# The page's codes, in the order that the menu lists them.
NAMES = {
    "GL": "gluten",
    "MI": "milk",
    "EG": "egg",
    "CE": "celery",
    "SU": "sulphites",
    "CR": "crustaceans",
    "FI": "fish",
    "LU": "lupin",
    "MO": "molluscs",
    "MU": "mustard",
    "NU": "tree nuts",
    "PE": "peanuts",
    "SE": "sesame",
    "SO": "soya",
}


@dataclass(frozen=True)
class Row:
    contains: frozenset[str]
    known: bool  # False: the page marks the row with ?, so nobody may call it free of anything


def read_page(text: str) -> dict[str, Row]:
    """Each row of the page's tables, by name."""
    rows: dict[str, Row] = {}
    codes: list[str] = []
    for line in text.splitlines():
        if not line.startswith("|"):
            codes = []  # the table ended
            continue
        name, *cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if not codes:
            codes = cells
        elif not name.startswith("-"):
            if name in rows or not set(cells) <= {"✓", "?", ""} or not set(codes) <= set(NAMES):
                raise ValueError(f"allergens.md: cannot read the row {line!r}")
            marks = dict(zip(codes, cells, strict=True))
            rows[name] = Row(
                frozenset(NAMES[code] for code, mark in marks.items() if mark == "✓"),
                "?" not in cells,
            )
    return rows


ROWS = read_page(project_path("resources/allergens.md").read_text())


def allergens_of(ingredients: list[str]) -> list[str]:
    if missing := [part for part in ingredients if part not in ROWS]:
        raise ValueError(f"allergens.md has no row for {', '.join(missing)}")
    found = {name for part in ingredients for name in ROWS[part].contains}
    return [name for name in NAMES.values() if name in found]


def not_known(ingredients: list[str]) -> list[str]:
    return [part for part in ingredients if not ROWS[part].known]


def line(name: str, ingredients: list[str]) -> str:
    """What the customer reads about one dish or ingredient."""
    contains = ", ".join(allergens_of(ingredients))
    unknown = ", ".join(not_known(ingredients))
    text = f"Shop allergen list: {name} contains {contains or 'none of our 14 listed allergens'}."
    return text + (f" We do not know the allergens of: {unknown}." if unknown else "")


def answer(allergen: str, foods: dict[str, list[str]]) -> dict[str, Any]:
    """Which foods are made with one allergen, and through which ingredient. A food with an
    ingredient that the shop does not know is in neither list, unless another ingredient has
    the allergen: staff do not guess, and nor does the shop."""
    found = {
        food: [part for part in parts if allergen in ROWS[part].contains]
        for food, parts in foods.items()
    }
    unsure = [food for food, parts in foods.items() if not found[food] and not_known(parts)]
    return {
        "in": {food: parts for food, parts in found.items() if parts},
        "not_in": [food for food, parts in found.items() if not parts and food not in unsure],
        "not_known_for": unsure,
    }


def answer_lines(answers: dict[str, dict[str, Any]]) -> str:
    """What a customer who asked about these allergens reads."""
    lines = []
    for allergen, found in answers.items():
        foods, unsure = ", ".join(found["in"]), ", ".join(found["not_known_for"])
        if unsure:
            rest = f"We do not know it for: {unsure}."
        else:
            rest = "Nothing else on our menu is made with it."
        if foods:
            lines.append(f"Made with {allergen}: {foods}. {rest}")
        elif unsure:
            lines.append(f"{allergen}: {rest}")
    if absent := [name for name, a in answers.items() if not a["in"] and not a["not_known_for"]]:
        lines.append(f"Nothing on our menu is made with: {', '.join(absent)}.")
    return (
        "Shop allergen list:\n"
        + "\n".join(lines)
        + "\nTraces are possible: we make everything in one kitchen."
    )


def with_line(data: dict[str, Any], shown: str) -> ToolResult:
    """A tool's result in two parts, marked as MCP does it: the data for the assistant, and
    a line for the user, which the host shows (host.py)."""
    assistant, user = Annotations(audience=["assistant"]), Annotations(audience=["user"])
    return ToolResult(
        content=[
            TextContent(type="text", text=json.dumps(data), annotations=assistant),
            TextContent(type="text", text=shown, annotations=user),
        ],
        structured_content=data,
    )
