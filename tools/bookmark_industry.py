"""Shared helpers of the dated bookmark generators: 1938 blocks, block order, and the industrial route."""
from __future__ import annotations

import json
import re
from pathlib import Path

if __package__:
    from .pdx_parser import Node, children_of, get_nodes, parse_text, walk_nodes
else:
    from pdx_parser import Node, children_of, get_nodes, parse_text, walk_nodes

MARK38_START = "# [DHGE_1938_BOOKMARK_START]"
MARK38_END = "# [DHGE_1938_BOOKMARK_END]"

StartDate = tuple[int, int, int]
_DATE_RE = re.compile(r"\d+\.\d+\.\d+")
_TRAILING_BLANK_LINES_RE = re.compile(r"(?:\n[ \t]*)+\Z")


def strip_1938_block(text: str) -> str:
    """Drop the 1938 block: its effects are guarded by the start date, so no later start sees them."""
    return re.sub(
        r"\r?\n?[ \t]*" + re.escape(MARK38_START) + r".*?" + re.escape(MARK38_END) + r"[ \t]*\r?\n?",
        "\n",
        text,
        flags=re.S,
    )


def load_1938_state_rels(manifest: Path) -> set[str]:
    """Lower-case state paths of bookmark_1938_states.json; empty while there is no 1938 start."""
    if not manifest.is_file():
        return set()
    return {rel.lower() for rel in json.loads(manifest.read_text(encoding="utf-8"))["states"]}


def place_dated_block(text: str, block: str, start_mark: str, end_mark: str, later_mark: str) -> str | None:
    """Replace a marked block where it stands, or put a new one ahead of the later bookmark's block.

    Returns None when the text has neither, so the caller appends the block. Replacing in place keeps the
    surrounding bytes, which makes a rerun a fixed point.
    """
    later_re = re.compile(rf"^[ \t]*{re.escape(later_mark)}", re.M)
    old = re.search(rf"^[ \t]*{re.escape(start_mark)}.*?{re.escape(end_mark)}[ \t]*$", text, re.M | re.S)
    later = later_re.search(text)
    if old and (later is None or old.start() < later.start()):
        return text[:old.start()] + block + text[old.end():]
    if later is None:
        return None
    if old:
        text = _TRAILING_BLANK_LINES_RE.sub("", text[:old.start()]) + text[old.end():]
    return _TRAILING_BLANK_LINES_RE.sub("", text[:later.start()]) + f"\n\n{block}\n\n" + text[later.start():]


def _start_date_holds(node: Node, start: StartDate) -> bool | None:
    """Truth of a trigger at the given start; None when it depends on more than the start date."""
    if isinstance(node.value, list):
        parts = [_start_date_holds(child, start) for child in node.value]
        if node.key in ("limit", "AND"):
            return False if False in parts else None if None in parts else True
        if node.key in ("OR", "NOT"):
            hit = True if True in parts else None if None in parts else False
            return hit if node.key == "OR" or hit is None else not hit
        return None
    if node.key == "always":
        return node.value == "yes"
    if node.key == "has_start_date" and _DATE_RE.match(node.value or ""):
        limit = tuple(map(int, node.value.split(".")[:3]))
        return {"<": start < limit, ">": start > limit, "<=": start <= limit, ">=": start >= limit}.get(node.op)
    return None


def technology_packs(nodes: list[Node], start: StartDate) -> list[Node]:
    """The set_technology blocks of a country history that run at the given start date.

    Later starts also run the earlier dated blocks, and has_start_date inside them reads the bookmark date.
    """
    packs: list[Node] = []
    for node in nodes:
        key = node.key or ""
        if key == "set_technology":
            packs.append(node)
        elif _DATE_RE.fullmatch(key):
            if tuple(map(int, key.split("."))) <= start:
                packs += technology_packs(children_of(node), start)
        elif key in ("if", "else_if", "else") and get_nodes(walk_nodes([node]), "set_technology"):
            limits = get_nodes(children_of(node), "limit")
            runs = _start_date_holds(limits[0], start) if key == "if" and len(limits) == 1 else None
            if runs is None:
                raise ValueError(f"line {node.line}: technology inside '{key}' needs one limit that uses only the start date")
            if runs:
                packs += technology_packs(children_of(node), start)
    return packs


def preserve_industry_route(history: str, body: str, start: StartDate) -> str:
    """Mass production is a default, never an override of Skilled Workforce."""
    if "Skilled_Workforce" not in history or "Mass_Production" not in body:
        return body
    packs = technology_packs(parse_text(history), start)
    if any(t.value == "1" for pack in packs for t in get_nodes(children_of(pack), "Skilled_Workforce")):
        return re.sub(r"(?m)^[ \t]*Mass_Production\s*=\s*1[ \t]*\n", "", body)
    return body
