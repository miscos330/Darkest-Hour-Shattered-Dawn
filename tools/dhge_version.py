"""Single source of the Shattered Dawn release version for every tool in tools/.

Release-facing files that carry the version themselves (descriptor, menu banner, TAG
registry, photo-credits ledger) are described in VERSION_SITES; tools/bump_version.py
rewrites them all at once and tools/test_v630_infra_tools.py asserts they agree with
VERSION.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

VERSION = "6.3.0"

ROOT = Path(__file__).resolve().parent.parent
_SEMVER_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


def parse_version(version: str) -> tuple[int, int, int]:
    """'6.2.1' -> (6, 2, 1); anything that is not plain MAJOR.MINOR.PATCH raises ValueError."""
    m = _SEMVER_RE.fullmatch(version)
    if not m:
        raise ValueError(f"not a MAJOR.MINOR.PATCH version: {version!r}")
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


def version_tag(version: str = VERSION) -> str:
    """Public marker used in docs, the menu banner and tag_registry.json: 'v6.2.1'."""
    return f"v{version}"


def version_compact(version: str = VERSION) -> str:
    """Digits only, as used in receipt file names: '621'."""
    return re.sub(r"[^0-9A-Za-z]", "", version)


@dataclass(frozen=True)
class VersionSite:
    """One place that spells out the release version.

    ``pattern`` is a bytes regex with exactly one capture group around the bare version
    (``6.2.1``, without the leading ``v``); it must match exactly once in the file.
    """

    rel: str
    pattern: bytes
    label: str


_V = rb"(\d+\.\d+\.\d+)"

VERSION_SITES: tuple[VersionSite, ...] = (
    VersionSite("tools/dhge_version.py", rb'(?m)^VERSION = "' + _V + rb'"\r?$', "tools VERSION constant"),
    VersionSite("mod/descriptor.mod", rb'(?m)^version="' + _V + rb'"\r?$', "descriptor version="),
    VersionSite("tools/tag_registry.json", rb'"mod_version": "v' + _V + rb'"', "tag_registry mod_version"),
    VersionSite(
        "mod/localisation/english/DHGE_redux_ui_l_english.yml",
        rb'(?m)^\s*DHGE_MENU_VERSION:\d*\s*"[^"\r\n]*v' + _V + rb'"',
        "EN menu banner",
    ),
    VersionSite(
        "mod/localisation/simp_chinese/DHGE_redux_ui_l_simp_chinese.yml",
        rb'(?m)^\s*DHGE_MENU_VERSION:\d*\s*"[^"\r\n]*v' + _V + rb'"',
        "CN menu banner",
    ),
    VersionSite(
        "docs/HISTORICAL_PHOTO_CREDITS.txt",
        rb"(?m)^## Current Release Status \(`v" + _V + rb"`\)\r?$",
        "photo credits current status",
    ),
)


def menu_version_ymls(root: Path = ROOT) -> list[Path]:
    """Every DHGE_redux_ui_l_*.yml under mod/localisation (one per language)."""
    return sorted((root / "mod" / "localisation").glob("*/DHGE_redux_ui_l_*.yml"))


def read_version_sites(root: Path = ROOT) -> dict[str, list[str]]:
    """Map each site's rel path to the versions found there (empty list = site missing or unmatched)."""
    found: dict[str, list[str]] = {}
    for site in VERSION_SITES:
        fp = root / site.rel
        if not fp.is_file():
            found[site.rel] = []
            continue
        found[site.rel] = [m.group(1).decode("ascii") for m in re.finditer(site.pattern, fp.read_bytes())]
    return found


def version_site_mismatches(root: Path = ROOT, expected: str = VERSION) -> list[str]:
    """Human-readable list of sites that do not carry exactly one ``expected`` version."""
    problems: list[str] = []
    for rel, versions in read_version_sites(root).items():
        if versions != [expected]:
            problems.append(f"{rel}: expected exactly one {expected!r}, found {versions!r}")
    return problems
