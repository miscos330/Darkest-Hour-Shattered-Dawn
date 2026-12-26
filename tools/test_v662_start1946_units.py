"""1946 start: countries that lost provinces by 1946 must not keep their 1933 units there."""
from pathlib import Path
import re
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_1946_bookmark as gen46
from bookmark_industry import _start_date_holds
from pdx_parser import children_of, get_nodes, parse_text, walk_nodes

STARTS = {1933: (1933, 1, 1), 1938: (1938, 9, 28), 1946: (1946, 1, 1), 1950: (1950, 1, 1)}
FILES = {"ITA": "ITA - Italy.txt", "ROM": "ROM - Romania.txt", "CZE": "CZE - Czechia.txt", "FRA": "FRA - France.txt"}
EXPECTED = {
    "ITA": {1933: "ITA_1933", 1938: "DHGE_1938_ITA", 1946: "DHGE_1946_ITA", 1950: "DHGE_1950_ITA"},
    "ROM": {1933: "ROM_1933", 1938: "ROM_1933", 1946: "DHGE_1946_ROM", 1950: "ROM_1933"},
    "CZE": {1933: "CZE_1933", 1938: "DHGE_1938_CZE", 1946: "DHGE_1946_CZE", 1950: "CZE_1933"},
    "FRA": {1933: "FRA_1933", 1938: "DHGE_1938_FRA", 1946: "DHGE_1946_FRA", 1950: "DHGE_1950_FRA"},
}
COUNTS = {"ITA": (39, 123), "ROM": (30, 4), "CZE": (17, 0), "FRA": (99, 56)}
# France is a guest of the Saigon government, and the overlord of Morocco and Tunisia.
HOSTS = {"FRA": {"VNS", "MOR", "TUN"}}


def read(path):
    return path.read_text(encoding="utf-8-sig")


def date(node):
    return tuple(map(int, node.key.split(".")[:3])) if re.fullmatch(r"\d+(\.\d+){2,3}", node.key or "") else None


def order_of_battle(nodes, start):
    """The last oob or set_oob that runs at this start."""
    found = None
    for node in nodes:
        if node.key in ("oob", "set_oob"):
            found = node.value.strip('"')
        elif date(node) and date(node) <= start:
            found = order_of_battle(children_of(node), start) or found
        elif node.key == "if":
            limits = get_nodes(children_of(node), "limit")
            if limits and _start_date_holds(limits[0], start):
                found = order_of_battle(children_of(node), start) or found
    return found


def world_1946():
    """province -> owner, and the provinces with a naval base."""
    files = {p.name: p for folder in (gen46.BASE_STATES_DIR, gen46.MOD_STATES_DIR) for p in folder.glob("*.txt")}
    owners, ports = {}, set()
    for path in files.values():
        state = get_nodes(parse_text(read(path)), "state")[0]
        history = children_of(get_nodes(children_of(state), "history")[0])
        dated = sorted((n for n in history if date(n) and date(n) <= STARTS[1946]), key=date)
        owner = None
        for nodes in ([n for n in history if not date(n)], *(children_of(n) for n in dated)):
            for node in get_nodes(nodes, "owner"):
                owner = node.value
            for buildings in get_nodes(nodes, "buildings"):
                ports |= {int(n.key) for n in children_of(buildings) if n.key.isdigit() and get_nodes(children_of(n), "naval_base")}
        provinces = get_nodes(children_of(state), "provinces")[0]
        for number in re.findall(r"\d+", " ".join(str(n.value or n.key) for n in children_of(provinces))):
            owners[int(number)] = owner
    return owners, ports


class Start1946Units(unittest.TestCase):
    def test_only_the_1946_start_gets_the_new_file(self):
        for tag in gen46.MOVED_UNITS_1946:
            nodes = parse_text(read(gen46.MOD_COUNTRIES_DIR / FILES[tag]))
            with self.subTest(tag):
                self.assertEqual({y: order_of_battle(nodes, s) for y, s in STARTS.items()}, EXPECTED[tag])

    def test_france_holds_the_rights_in_saigon(self):
        """give_military_access names the guest; in diplomatic_relation the scope country is the guest (seen in the game)."""
        block = next(n for n in parse_text(read(gen46.MOD_COUNTRIES_DIR / FILES["FRA"])) if n.key == "1946.1.1")
        guest = next(children_of(n) for n in get_nodes(children_of(block), "if") if any(c.value.strip('"') == "DHGE_1946_FRA" for c in get_nodes(children_of(n), "set_oob")))
        self.assertEqual([c.value for h in get_nodes(guest, "VNS") for c in children_of(h)], ["FRA"])
        self.assertEqual([[(c.key, c.value) for c in children_of(r)] for r in get_nodes(guest, "diplomatic_relation")],
                         [[("country", "VNS"), ("relation", "docking_rights"), ("active", "yes")]])

    def test_nothing_but_places_and_one_name_changed(self):
        def lines(name):
            return [re.sub(r"\s*#.*", "", line).rstrip() for line in read(gen46.MOD_UNITS_DIR / name).splitlines()]
        for tag, moves in gen46.MOVED_UNITS_1946.items():
            old, new = lines(f"{tag}_1933.txt"), lines(f"DHGE_1946_{tag}.txt")[2:]
            while old and not old[-1]:
                old.pop()
            with self.subTest(tag):
                self.assertEqual(len(old), len(new))
                changed = [(a.split(), b.split()) for a, b in zip(old, new) if a != b]
                names = gen46.RENAMED_UNITS_1946.get(tag, {})
                for a, b in changed:
                    if a[0] in ("location", "naval_base"):
                        self.assertEqual(moves[int(a[2])][0], int(b[2]))
                    else:
                        self.assertIn(" ".join(a[2:]).strip('"'), names)
                text = "\n".join(new)
                self.assertEqual((len(re.findall(r"\bdivision\s*=\s*\{", text)), len(re.findall(r"\bship\s*=\s*\{", text))), COUNTS[tag])

    @unittest.skipUnless(gen46.BASE_STATES_DIR.is_dir(), "release_standalone is not built")
    def test_units_stand_at_home_and_fleets_in_ports(self):
        owners, ports = world_1946()
        for tag in gen46.MOVED_UNITS_1946:
            allowed = {tag} | HOSTS.get(tag, set())
            nodes = list(walk_nodes(parse_text(read(gen46.MOD_UNITS_DIR / f"DHGE_1946_{tag}.txt"))))
            with self.subTest(tag):
                places = {int(n.value) for n in nodes if n.key in ("location", "naval_base")}
                self.assertEqual({p: owners.get(p) for p in places if owners.get(p) not in allowed}, {})
                if tag != "FRA":  # some French bases of 1933 are waterway ports without a naval base
                    self.assertEqual({int(n.value) for n in nodes if n.key == "naval_base"} - ports, set())


if __name__ == "__main__":
    unittest.main()
