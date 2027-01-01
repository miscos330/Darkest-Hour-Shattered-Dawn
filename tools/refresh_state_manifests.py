"""Refresh base_sha256 in the 1946 and 1950 state manifests for the 39 states opened to movement in v7.1.0 (shared by all starts).

    python -X utf8 tools/refresh_state_manifests.py <repo root>

Nothing under mod/ is written. Any other mismatch stops the run before a file is touched.
"""
import json
import re
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()
sys.dont_write_bytecode = True
sys.path.insert(0, str(root / "tools"))
import build_1946_bookmark as g46
import build_1950_bookmark as g50

OPENED_1950 = {262, 516, 562, 575, 576, 637, 1058, 1267, 1359, 1578, 1584, 1585, 1588, 1631, 1632, 1659, 1660, 1706, 1707,
               1716, 1717, 1718, 1754, 1756, 1757, 1781, 1782, 1783, 1787, 1789, 1790, 1792, 1793, 1794, 1797, 1800, 1801,
               1802, 1803}
out = []
for path, digest, want in ((g46.MANIFEST_PATH, g46.pre1946_sha256, {1267, 1588}),
                           (g50.MANIFEST_1950_PATH, g50.pre1950_sha256, OPENED_1950)):
    raw = path.read_bytes().decode("utf-8")
    new, changed = raw, set()
    for rel, row in json.loads(raw)["states"].items():
        text = (root / "mod" / rel).read_text(encoding="utf-8-sig")
        h = digest(text)
        if h == row["base_sha256"]:
            continue
        if "# P14_MAP_UNLOCKED" not in text or re.search(r"(?m)^\s*impassable\s*=\s*yes", text):
            sys.exit(f"REFUSED: {rel} changed for another reason")
        if new.count(row["base_sha256"]) != 1:
            sys.exit(f"REFUSED: hash of {rel} is not unique")
        new = new.replace(row["base_sha256"], h)
        changed.add(row["id"])
    if changed not in (want, set()):
        sys.exit(f"REFUSED: {path.name}: expected {sorted(want)}, found {sorted(changed)}")
    out.append((path, new, len(changed)))
for path, new, n in out:
    path.write_bytes(new.encode("utf-8"))
    print(f"{path.name}: {n} hashes refreshed")
