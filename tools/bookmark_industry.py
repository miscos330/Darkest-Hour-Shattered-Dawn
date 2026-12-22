"""Keep the existing industrial route when adding a dated catch-up pack."""
from __future__ import annotations

import re

if __package__:
    from .pdx_parser import children_of, get_nodes, parse_text
else:
    from pdx_parser import children_of, get_nodes, parse_text


def preserve_industry_route(history: str, body: str, year: int) -> str:
    """Mass production is a default, never an override of Skilled Workforce."""
    if "Skilled_Workforce" not in history or "Mass_Production" not in body:
        return body
    nodes = parse_text(history)
    packs = get_nodes(nodes, "set_technology")
    for node in nodes:
        if re.fullmatch(r"\d+\.\d+\.\d+", node.key or "") and tuple(map(int, node.key.split("."))) <= (year, 1, 1):
            packs.extend(get_nodes(children_of(node), "set_technology"))
    if any(t.value == "1" for pack in packs for t in get_nodes(children_of(pack), "Skilled_Workforce")):
        return re.sub(r"(?m)^[ \t]*Mass_Production\s*=\s*1[ \t]*\n", "", body)
    return body
