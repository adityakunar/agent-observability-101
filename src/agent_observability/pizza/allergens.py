"""The shop's one list of allergens: the tables of knowledge_base/allergen_info.md.

The customer's assistant reads the page as it is. The menu takes each item's allergens from
the same rows (menu_data.py), so the two cannot disagree. A mark or a name that this file
does not know stops the shop: a guess about an allergen is worse than no menu.
"""

from dataclasses import dataclass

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
                raise ValueError(f"allergen_info.md: cannot read the row {line!r}")
            marks = dict(zip(codes, cells, strict=True))
            rows[name] = Row(
                frozenset(NAMES[code] for code, mark in marks.items() if mark == "✓"),
                "?" not in cells,
            )
    return rows


ROWS = read_page(project_path("knowledge_base/allergen_info.md").read_text())


def allergens_of(ingredients: list[str]) -> list[str]:
    if missing := [part for part in ingredients if part not in ROWS]:
        raise ValueError(f"allergen_info.md has no row for {', '.join(missing)}")
    found = {name for part in ingredients for name in ROWS[part].contains}
    return [name for name in NAMES.values() if name in found]


def not_known(ingredients: list[str]) -> list[str]:
    return [part for part in ingredients if not ROWS[part].known]
