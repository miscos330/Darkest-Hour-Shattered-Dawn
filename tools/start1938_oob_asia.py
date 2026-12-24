"""Armies, air forces, navy and factories of East Asia on 28 September 1938.

build_1938_bookmark.py writes the texts of unit_files() to mod/history/units/. Japan has two files, because its 1933
history loads the fleet with set_naval_oob: only a second set_naval_oob replaces it. A fleet inside DHGE_1938_JAP would
stand beside the one of 1933.

Sources and what is history:
- Japanese divisions, and which army they belonged to: scout_china_forces.md, section 2. The 18th and 104th are missing on
  purpose; the landing at Canton brings them (ruling 9). The province within the area of an army is a design value.
- Chinese corps: Wikipedia, "Battle of Wuhan order of battle" (July 1938). The corps existed; the province is fitted to its
  war zone. Provincial security brigades (Baoan) were real, their number and their places are design values.
- Line-of-communication guards (Heitan Shubitai) stand for the reserve battalions behind the Japanese front. Design value.
- Experience, equipment, stockpiles, aircraft per airfield and production are design values.
- Ships: the 1933 file, brought up to date with the class pages of Wikipedia (see _japanese_fleets).

The armies of the warlords that vanish in 1938 are part of the Chinese corps below: 12, 55 Shandong; 4, 62 to 66 Guangdong;
20, 21, 41, 44, 45, 47, 50, 67, 72, 78 Sichuan; 28, 70, 73 Hunan; 38, 96 Shaanxi; 49, 51, 53, 57 Manchuria.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date

if __package__:
    from . import start1938_oob as base
    from .pdx_parser import children_of, first_scalar, get_nodes, strip_quotes
    from .start1938_oob import Fleet, Force, Line, Ship, TaskForce, Template, Unit, built, columns, read_template, support
else:
    import start1938_oob as base
    from pdx_parser import children_of, first_scalar, get_nodes, strip_quotes
    from start1938_oob import Fleet, Force, Line, Ship, TaskForce, Template, Unit, built, columns, read_template, support

# --------------------------------------------------------------------------------------------- tuning
# (equipment, experience) a unit starts with. Wuhan should fall between October and December 1938 and China should last
# until 1941. Too late: raise JAPAN["eleventh_army"] and ["second_army"] or empty HUBEI_RESERVE.
# Too early: raise CHINA["B"] and ["C"].
JAPAN = {
    "eleventh_army": (0.95, 0.40),
    "second_army": (0.95, 0.40),
    "fresh": (0.85, 0.25),       # 27th
    "reservists": (0.70, 0.25),  # 101st, raised from older men
    "encircled": (0.50, 0.20),   # 106th, surrounded at Wanjialing
    "north_veteran": (0.80, 0.35),
    "north": (0.75, 0.25),
    "occupation": (0.80, 0.20),  # raised in 1938 to hold ground
    "brigade": (0.80, 0.25),
    "kwantung": (0.85, 0.30),
    "raised": (0.80, 0.10),      # 23rd
    "tanks": (0.70, 0.25),
    "home": (0.95, 0.30),
    "landing": (0.90, 0.30),
    "guards": (0.80, 0.10),
}
CHINA = {
    "A": (0.60, 0.35),  # German-trained divisions
    "B": (0.60, 0.30),  # good central and Cantonese corps
    "C": (0.50, 0.20),  # other corps
    "D": (0.45, 0.10),  # weak corps and provincial brigades
}
ALLIED = {"PRC": (0.45, 0.30), "N4A": (0.45, 0.30), "SHX": (0.45, 0.20), "GXC": (0.45, 0.25), "YUN": (0.45, 0.20),
          "XIK": (0.45, 0.15), "QIH": (0.45, 0.20), "NXA": (0.45, 0.20), "XIJ": (0.45, 0.15)}
PUPPET = (0.60, 0.10)
HEITAN_BATTALIONS = 3
# Corps held back at Wuhan itself; the first thing to take away when the city holds too long.
HUBEI_RESERVE: tuple[int, ...] = ()
# Share of what the divisions lack that lies in the depots. The limit is one half (see start1938_oob.py).
DEPOT_LIMIT = 0.5

STEMS = ("JAP", "MAN", "NCG", "NRG", "MEN", "SCG", "NSG", "CHI", "PRC", "N4A", "SHX", "GXC", "YUN", "QIH", "NXA", "XIK", "XIJ")
JAPANESE_SIDE = ("JAP", "MAN", "MEN", "SCG", "NSG", "NCG", "NRG")
CHINESE_SIDE = ("CHI", "PRC", "N4A", "SHX", "GXC", "YUN")
NAVY_STEM = "DHGE_1938_JAP_navy"

# ------------------------------------------------------------------------------------------- factories
# Civilian, military, dockyard. Totals from ruling 22; the states are chosen so that China keeps most of its arms industry
# in Sichuan, Hunan and Guizhou after losing Wuhan and Canton. Hefei gets none: it is behind the Japanese front.
FACTORIES: dict[str, dict[int, tuple[int, int, int]]] = {
    "JAP": {
        282: (8, 5, 4), 528: (4, 4, 3), 529: (4, 5, 2), 530: (5, 5, 0), 531: (6, 6, 2), 532: (4, 6, 1), 533: (5, 5, 1),
        534: (3, 5, 0), 535: (4, 5, 1), 536: (3, 2, 1), 524: (4, 2, 0), 525: (3, 4, 1), 527: (4, 2, 0), 986: (3, 2, 1),
        985: (3, 2, 0), 982: (1, 2, 0), 983: (2, 2, 0), 987: (2, 2, 0), 745: (2, 4, 0),
    },
    "CHI": {
        620: (4, 5, 0), 592: (4, 2, 0), 605: (2, 6, 0), 602: (2, 3, 0), 750: (2, 2, 0), 863: (2, 2, 0), 874: (0, 1, 0),
        603: (1, 3, 0), 744: (1, 2, 0), 607: (2, 0, 0), 600: (1, 0, 0), 593: (1, 0, 0), 283: (1, 0, 0), 1002: (1, 0, 0),
        862: (2, 1, 0), 606: (0, 0, 0),
    },
    "MAN": {1387: (4, 3, 0), 716: (4, 2, 0), 328: (1, 0, 0), 715: (1, 0, 0), 717: (1, 0, 0)},
    "NCG": {608: (4, 0, 0), 1559: (2, 0, 0), 609: (1, 1, 0), 597: (1, 0, 0), 743: (1, 0, 0)},
    "NRG": {868: (4, 0, 1), 613: (1, 0, 0), 1620: (1, 0, 0)},
}
FACTORY_TOTALS = {"JAP": (70, 70, 17), "CHI": (26, 27, 0), "MAN": (11, 5, 0), "NCG": (9, 1, 0), "NRG": (6, 0, 1)}


@dataclass(frozen=True)
class NamedUnits:
    """Divisions of one template and one quality: name -> province."""
    template: str
    quality: tuple[float, float]
    places: tuple[tuple[str, int], ...]
    note: str = ""


def _named(*groups: NamedUnits) -> tuple[Unit, ...]:
    return tuple(Unit(g.template, province, g.quality[1], g.quality[0], name=name, note=g.note)
                 for g in groups for name, province in g.places)


def _block_of(width: int, height: int, kind: str) -> tuple[base.Slot, ...]:
    return columns(*((kind,) * height for _ in range(width)))


# ----------------------------------------------------------------------------------------------- Japan
INFANTRY, STANDARD, BRIGADE, CAVALRY, TANKS = (
    "Hohei Shidan", "Hohei Shidan (Hyojun)", "Dokuritsu Konsei Ryodan", "Kihei Shidan",
    "Dokuritsu Konsei Ryodan (Kiko Butai)",
)
LANDING, GARRISON, HEITAN = "Tokubetsu Rikusentai", "Dokuritsu Shubitai", "Heitan Shubitai"

# template, number in its name list or name, province, class of JAPAN
JAPANESE_ARMY: tuple[tuple[str, tuple[tuple[str, int | str, int, str], ...]], ...] = (
    ("11th Army, both banks of the Yangtze", (
        (INFANTRY, 6, 7637, "eleventh_army"), (BRIGADE, "Hatada Shitai", 7637, "eleventh_army"),
        (INFANTRY, 9, 1628, "eleventh_army"), (STANDARD, 27, 1628, "fresh"),
        (INFANTRY, 101, 1628, "reservists"), (INFANTRY, 106, 1628, "encircled"),
    )),
    ("2nd Army, Dabie Mountains and the upper Huai", (
        (INFANTRY, 3, 10434, "second_army"), (INFANTRY, 10, 10434, "second_army"),
        (INFANTRY, 13, 10017, "second_army"), (INFANTRY, 16, 10064, "second_army"),
    )),
    ("Central China Expeditionary Army, lower Yangtze", (
        (INFANTRY, 116, 7035, "occupation"), (STANDARD, 15, 1099, "occupation"),
        (STANDARD, 17, 10076, "occupation"), (STANDARD, 22, 7191, "occupation"),
    )),
    ("North China Area Army", (
        (INFANTRY, 14, 7656, "north_veteran"), (STANDARD, 21, 12055, "occupation"),
        (CAVALRY, 1, 10098, "brigade"), (CAVALRY, 4, 9995, "brigade"),
        (INFANTRY, 20, 1575, "north_veteran"), (INFANTRY, 108, 4634, "north"), (INFANTRY, 109, 4174, "north"),
        (INFANTRY, 110, 7109, "north"), (INFANTRY, 114, 1069, "north"), (INFANTRY, 5, 10000, "eleventh_army"),
        (STANDARD, 26, 14794, "brigade"),
        (BRIGADE, 2, 1590, "brigade"), (BRIGADE, 3, 4469, "brigade"), (BRIGADE, 4, 4093, "brigade"),
        (BRIGADE, 5, 1184, "brigade"),
    )),
    ("Kwantung Army", (
        (INFANTRY, 1, 1645, "kwantung"), (INFANTRY, 2, 3791, "kwantung"), (INFANTRY, 4, 10433, "kwantung"),
        (INFANTRY, 7, 7832, "kwantung"), (INFANTRY, 8, 6811, "kwantung"), (INFANTRY, 12, 6811, "kwantung"),
        (INFANTRY, 11, 11893, "kwantung"), (STANDARD, 23, 4852, "raised"), (CAVALRY, 3, 7832, "brigade"),
        (TANKS, "Dai 1 Sensha Dan", 4572, "tanks"),
        (GARRISON, "Dai 1 Dokuritsu Shubitai", 11771, "guards"), (GARRISON, "Dai 2 Dokuritsu Shubitai", 11864, "guards"),
        (GARRISON, "Dai 3 Dokuritsu Shubitai", 11886, "guards"), (GARRISON, "Dai 4 Dokuritsu Shubitai", 9927, "guards"),
        (GARRISON, "Dai 5 Dokuritsu Shubitai", 7812, "guards"),
    )),
    ("Korea, Japan and Formosa", (
        (INFANTRY, 19, 6822, "north_veteran"), (INFANTRY, 998, 1182, "home"),
        (GARRISON, "Taiwan Shubitai", 7186, "guards"),
    )),
    ("Navy", (
        (LANDING, "Shanhai Kaigun Tokubetsu Rikusentai", 7014, "landing"),
        (LANDING, 1, 10000, "landing"), (LANDING, 2, 7071, "landing"),
    )),
)
# Provinces where no division stands. The narrow points of the corridor have two posts: losing one province there cuts off
# everything beyond it. A province without a town on the map carries the name of the
# county town nearest to its centre, in the spelling of 1938 where it differs.
HEITAN_POSTS: tuple[tuple[str, tuple[tuple[str, int], ...]], ...] = (
    ("Guards of the line of communication, Shanxi and northern Henan", (
        ("Shuoxian", 10507), ("Pingxingguan", 10480), ("Fuping", 4208), ("Pingshan", 10053), ("Xinkou", 12078),
        ("Yuci", 12344), ("Jingxing", 12062), ("Houma", 1034), ("Cixian", 4058), ("Anyang", 7074),
        ("Xinxiang", 1139), ("Jiaozuo", 4606),
    )),
    ("Guards of the line of communication, Tianjin-Pukou railway and Shandong", (
        ("Zaozhuang", 9956), ("Linyi", 4181), ("Tancheng", 9971), ("Rizhao", 4157), ("Suixi", 11973), ("Fuliji", 11973), ("Suxian", 1161),
        ("Lingbi", 1121), ("Bengbu", 11916), ("Huainan", 12036),
    )),
    ("Guards of the line of communication, lower Yangtze", (
        ("Hefei", 7222), ("Lu'an", 10064), ("Lujiang", 12061), ("Tongcheng", 12061), ("Chaoxian", 11994), ("Anqing", 1083),
        ("Qianshan", 1083),
        ("Tianchang", 4148), ("Yangzhou", 4001), ("Nantong", 4091), ("Haimen", 11928), ("Xuancheng", 4105),
        ("Huzhou", 7120), ("Nanjing", 11913),
    )),
)


def _japanese_templates() -> tuple[Template, ...]:
    # The Hyojun template carries the list of the later Guard divisions; both kinds are numbered in one series here.
    return (
        read_template("JAP_1933", INFANTRY),
        replace(read_template("JAP_Imperial_Guard", STANDARD), group="JAP_INF_01"),
        read_template("JAP_1933", CAVALRY),
        read_template("JAP_1933", BRIGADE),
        read_template("JAP_1IMB", TANKS),
        read_template("JAP_SNLF", LANDING),
        read_template("JAP_1933", GARRISON),
        Template(HEITAN, None, _block_of(1, HEITAN_BATTALIONS, "garrison"), (), priority=0),
    )


def _japanese_units() -> tuple[Unit, ...]:
    out = [
        Unit(template, province, JAPAN[quality][1], JAPAN[quality][0],
             number=who if isinstance(who, int) else None, name=who if isinstance(who, str) else None, note=note)
        for note, rows in JAPANESE_ARMY for template, who, province, quality in rows]
    out += _named(*(NamedUnits(HEITAN, JAPAN["guards"], tuple((f"{town} {HEITAN}", p) for town, p in posts), note)
                    for note, posts in HEITAN_POSTS))
    return tuple(out)


def japan() -> Force:
    return Force(
        "JAP", _japanese_templates(), _japanese_units(), (),
        wings=(
            (613, "Fighter_equipment_1936", 180), (613, "Tactical_Bomber_equipment_1936", 120),
            (613, "Attacker_equipment_1936", 80), (613, "Naval_Bomber_equipment_1936", 100),
            (608, "Fighter_equipment_1936", 60), (608, "Tactical_Bomber_equipment_1936", 60),
            (1034, "Fighter_equipment_1936", 40), (1034, "Attacker_equipment_1936", 40),
            (716, "Fighter_equipment_1936", 120), (716, "Tactical_Bomber_equipment_1936", 90),
            (716, "Attacker_equipment_1936", 60),
            (524, "Fighter_equipment_1936", 60), (524, "Naval_Bomber_equipment_1936", 100),
            (282, "Fighter_equipment_1936", 100), (282, "Tactical_Bomber_equipment_1936", 90),
        ),
        stockpile={
            # The country file gives 4,500 older rifles and 2,000 trucks at every start; these are what is left below the limit.
            "Small_Arms_equipment_1935": 500, "Support_equipment_1": 300, "Artillery_equipment_1935": 100,
            "Medium_Tank_equipment_1936": 40, "Light_Tank_equipment_1936": 80, "CV_Fighter_equipment_1936": 45, "CV_Attacker_equipment_1933": 45,
        },
        lines=(
            Line("Small_Arms_equipment_1935", 17), Line("Support_equipment_1", 6), Line("Artillery_equipment_1935", 10),
            Line("Anti_Tank_Gun_equipment_1935", 2), Line("Anti_Aircraft_Gun_equipment_1935", 3),
            Line("Motorized_equipment_1932", 5), Line("Train_equipment_1", 2), Line("Light_Tank_equipment_1936", 2),
            Line("Medium_Tank_equipment_1936", 2), Line("Fighter_equipment_1936", 7),
            Line("Tactical_Bomber_equipment_1936", 5), Line("Attacker_equipment_1936", 3),
            Line("Naval_Bomber_equipment_1936", 3), Line("CV_Fighter_equipment_1936", 2),
            Line("CV_Attacker_equipment_1933", 1),
        ),
        efficiency=60,
    )


# ------------------------------------------------------------------------------------ Japanese navy
# Sunk, stricken, or given away before the start. Kashi went to Manchukuo in May 1937.
SHIPS_GONE = frozenset({
    "Miyuki", "Isokaze", "Amatsukaze", "Hamakaze", "Tokitsukaze", "Urakaze", "Kawakaze", "Tanikaze", "Kashi", "Nisshin",
    "Ro-16", "Ro-18", "Ro-19", "Ro-27", "Ro-29",
})
SHIPS_RENAMED = {"I-21": "I-121", "I-22": "I-122", "I-23": "I-123", "I-24": "I-124"}  # 1 June 1938


def _ships(definition: str, equipment: str, *names: str) -> tuple[Ship, ...]:
    return tuple(Ship(name, definition, equipment) for name in names)


# (fleet, task force) -> ships commissioned since 1933. A task force that the old file does not have is added.
SHIPS_NEW: dict[tuple[str, str], tuple[Ship, ...]] = {
    ("Dai 1 Kantai", "Dai 1 Suirai Sentai"): _ships(
        "destroyer", "DD_equipment_1933", "Hatsuharu", "Nenohi", "Hatsushimo", "Wakaba", "Ariake", "Yugure"),
    ("Dai 2 Kantai", "Dai 2 Suirai Sentai"): _ships("destroyer", "DD_equipment_1933", "Hibiki"),
    ("Dai 2 Kantai", "Dai 2 Sensui Sentai"): _ships(
        "submarine", "SS_equipment_1933", *(f"I-{n}" for n in range(68, 75))),
    ("Dai 2 Kantai", "Dai 2 Koukuu Sentai"): _ships("carrier", "CV_equipment_1933", "Soryu"),
    ("Dai 2 Kantai", "Dai 7 Sentai"): _ships("heavy_cruiser", "CA_equipment_1933", "Mogami", "Mikuma", "Suzuya", "Kumano"),
    ("Dai 2 Kantai", "Dai 4 Suirai Sentai"): _ships(
        "destroyer", "DD_equipment_1936", "Shiratsuyu", "Shigure", "Murasame", "Yudachi", "Harusame", "Samidare",
        "Umikaze", "Yamakaze", "Kawakaze", "Suzukaze", "Asashio", "Oshio", "Michishio", "Arashio", "Yamagumo",
        "Natsugumo", "Asagumo", "Minegumo"),
    # Commissioned in 1922; the 1933 file forgot her.
    ("Dai 3 Kantai", "Dai 3 Sentai"): _ships("light_cruiser", "CL_equipment_1912", "Kinu"),
    ("Kure Chinjufu", "Dai 2 Kaigunku"): _ships("submarine", "SS_equipment_1933", "I-6", "I-7", "Ro-33", "Ro-34"),
}
FLAGSHIP_CHINA = "Izumo"  # flagship of the 3rd Fleet off Shanghai; a training ship in the 1933 file
# Carrier -> fighters, attack aircraft. Ten aircraft for each point of carrier_size, less than the ships really carried.
CARRIER_WINGS = {"Akagi": (12, 8), "Kaga": (12, 8), "Soryu": (18, 12), "Ryujo": (12, 8), "Hosho": (10, 0)}


def _old_fleets(stem: str) -> list[Fleet]:
    ships = base.read_ships(stem)
    out = []
    for units in get_nodes(base._nodes(stem), "units"):
        for fleet in (children_of(n) for n in get_nodes(children_of(units), "fleet")):
            forces = tuple(
                TaskForce(strip_quotes(first_scalar(force, "name")), int(first_scalar(force, "location")), tuple(
                    ships[strip_quotes(first_scalar(children_of(n), "name"))] for n in get_nodes(force, "ship")))
                for force in (children_of(n) for n in get_nodes(fleet, "task_force")))
            out.append(Fleet(strip_quotes(first_scalar(fleet, "name")), int(first_scalar(fleet, "naval_base")), forces))
    return out


def _japanese_fleets() -> tuple[Fleet, ...]:
    """Sources for the changes: the Wikipedia pages of the classes Asashio, Hatsuharu, Mogami, Momo and Kaidai, of the
    Kaichu, Junsen and L types, and of I-121 and Urakaze. Kawakaze and Tanikaze are listed as stricken from memory."""
    old = _old_fleets("JAP_1933_navy")
    known = {s.name: s for f in old for t in f.task_forces for s in t.ships}
    lacking = (SHIPS_GONE | set(SHIPS_RENAMED) | {FLAGSHIP_CHINA}) - set(known)
    if lacking:
        raise ValueError(f"JAP_1933_navy.txt no longer has {sorted(lacking)}")
    pending = dict(SHIPS_NEW)
    fleets = []
    for fleet in old:
        forces = []
        for i, force in enumerate(fleet.task_forces):
            ships = tuple(replace(s, name=SHIPS_RENAMED.get(s.name, s.name)) for s in force.ships
                          if s.name not in SHIPS_GONE and s.name != FLAGSHIP_CHINA)
            if fleet.name == "Dai 3 Kantai" and i == 0:
                ships = (known[FLAGSHIP_CHINA], *ships)
            forces.append(replace(force, ships=ships + pending.pop((fleet.name, force.name), ())))
        for key in [k for k in pending if k[0] == fleet.name]:
            forces.append(TaskForce(key[1], fleet.base, pending.pop(key)))
        fleets.append(replace(fleet, task_forces=tuple(forces)))
    if pending:
        raise ValueError(f"JAP_1933_navy.txt no longer has the fleets for {sorted(pending)}")
    return tuple(fleets)


def japanese_navy() -> Force:
    return Force(
        "JAP", (), (), _japanese_fleets(),
        wings=tuple(
            (f'"{ship}"', equipment, amount)
            for ship, amounts in CARRIER_WINGS.items()
            for equipment, amount in zip(("CV_Fighter_equipment_1936", "CV_Attacker_equipment_1933"), amounts) if amount),
        stockpile={},
        lines=(
            Line("SHBB_equipment_1936", 3, built(date(1937, 11, 4), date(1941, 12, 16)), 1),  # Yamato
            Line("SHBB_equipment_1936", 1, built(date(1938, 3, 29), date(1942, 8, 5)), 1),  # Musashi
            Line("CV_equipment_1933", 2, built(date(1936, 7, 8), date(1939, 7, 5)), 1),  # Hiryu
            Line("CV_equipment_1936", 2, built(date(1937, 12, 12), date(1941, 8, 8)), 1),  # Shokaku
            Line("CV_equipment_1936", 2, built(date(1938, 5, 25), date(1941, 9, 25)), 1),  # Zuikaku
            Line("CA_equipment_1936", 1, built(date(1934, 12, 1), date(1938, 11, 20)), 1),  # Tone
            Line("CA_equipment_1936", 1, built(date(1935, 10, 1), date(1939, 5, 20)), 1),  # Chikuma
            Line("DD_equipment_1936", 1, built(date(1936, 12, 1), date(1939, 6, 24)), 2),  # Kasumi, Arare
            Line("DD_equipment_1936", 2, built(date(1937, 8, 30), date(1939, 12, 20)), 3),  # Shiranui, Kuroshio, Kagero
            Line("SS_equipment_1933", 1, 0.93, 2),  # I-75 and I-8, commissioned in December 1938
            Line("SS_equipment_1936", 1, built(date(1937, 9, 15), date(1940, 3, 20)), 4),  # I-16, I-18, I-20, I-22
        ),
        efficiency=0,
    )


# ------------------------------------------------------------------------------- Japan's subjects
PACIFICATION, MONGOL_GUARD = "Huabei Suijing Jun", "Mengjiang Shoubei Tuan"


def _brigade_of_six(name: str, group: str | None = None) -> Template:
    return Template(name, group, _block_of(2, 3, "infantry"), ())


def manchukuo() -> Force:
    mixed, horse, foot = "Huncheng Lu", "Qíbīng lu", "Bùbīng lu"
    note = "Manchukuo Imperial Army"
    return Force(
        "MAN", tuple(read_template("MAN_1933", n) for n in (mixed, horse, foot)),
        _named(
            NamedUnits(mixed, PUPPET, tuple((f"Di {i} hunhe lu", p) for i, p in enumerate(
                (11771, 11771, 11771, 11864, 11864, 10433, 9927, 9927), 1)), note),
            NamedUnits(horse, PUPPET, tuple((f"Di {i} qibing lu", p) for i, p in enumerate(
                (11864, 10433, 10433, 4852, 4852), 1)), note),
            NamedUnits(foot, PUPPET, tuple((f"Di {i} bubing lu", p) for i, p in enumerate(
                (11771, 11864, 3791), 1)), note),
        ),
        (), (), {"Small_Arms_equipment_1916": 1500},
        (Line("Small_Arms_equipment_1916", 5),), 60)


def _collaborators(tag: str, template: Template, units: tuple[Unit, ...], rifles: int, lines: tuple[Line, ...] = ()) -> Force:
    return Force(tag, (template,), units, (), (), {"Small_Arms_equipment_1916": rifles}, lines, 60)


def collaborators() -> tuple[Force, ...]:
    # The two regimes had few troops of their own in 1938; the monthly script adds the rest.
    def numbered(template: str, places: dict[int, int]) -> tuple[Unit, ...]:
        return tuple(Unit(template, p, PUPPET[1], PUPPET[0], n, note="Pacification troops") for n, p in places.items())

    mongols = "Mongolian and Chinese troops of Mengjiang"
    horse, foot = "Valyensi kheltes", "Nisgegch brigad"
    river = "Weixin Suijing Jun"
    return (
        _collaborators("NCG", _brigade_of_six(PACIFICATION, "NCG_V240_INF_01"),
                       numbered(PACIFICATION, {5: 9843, 6: 10068, 3: 1069}), 340, (Line("Small_Arms_equipment_1916", 1),)),
        _collaborators("NRG", _brigade_of_six(river, "NRG_V240_INF_01"), numbered(river, {2: 11982, 3: 12052}), 220),
        Force("MEN", (read_template("MEN_1936", horse), read_template("MEN_1936", foot)), _named(
            NamedUnits(horse, PUPPET, ((f"{horse} 1", 4525), (f"{horse} 2", 12331), (f"{horse} 3", 7631)), mongols),
            NamedUnits(foot, PUPPET, ((f"{foot} 1", 4525), (f"{foot} 2", 7631)), mongols),
        ), (), (), {"Small_Arms_equipment_1916": 350}, (), 60),
        _collaborators("SCG", _brigade_of_six(MONGOL_GUARD),
                       _named(NamedUnits(MONGOL_GUARD, PUPPET, (("Chanan Shoubei Tuan", 1590),), mongols)), 100),
        _collaborators("NSG", _brigade_of_six(MONGOL_GUARD),
                       _named(NamedUnits(MONGOL_GUARD, PUPPET, (("Jinbei Shoubei Tuan", 12432),), mongols)), 100),
    )


# ----------------------------------------------------------------------------------------------- China
CLASS_TEMPLATE = {"A": "Èrshí nián jūnshī", "B": "Dì bāshíbā shī", "C": "Shíjiu nián shī", "D": "Guominjun shī"}
BEHIND, BEHIND_REGULAR = "敌后抗日游击纵队", "国军敌后抗日游击军"


def _baoan(province: str, *numbers: int) -> tuple[str, ...]:
    return tuple(f"{province} Baoan {n} Lu" for n in numbers)


# Province -> numbers in the name list CHI_INF_01 for A to C (4xx is the German-trained division xx), corps numbers or
# names for D.
CHINESE_ARMY: tuple[tuple[str, tuple[tuple[int, tuple[int, ...], tuple[int, ...], tuple[int, ...], tuple[int | str, ...]], ...]], ...] = (
    ("9th War Zone, south bank and Jiangxi", (
        (16685, (414,), (52, 13), (98, 92, 12, 6), (78,)),
        (9959, (), (26,), (68, 67, 44, 55), _baoan("Hubei", 1, 2)),
        (4619, (), (94, 75), HUBEI_RESERVE, ("Wuhan Jingbei", *_baoan("Hubei", 3))),
        (10114, (), (4, 74), (8, 18, 29, 70), (72, *_baoan("Jiangxi", 1))),
        (7653, (), (66,), (64, 25, 32), _baoan("Jiangxi", 2)),
        (3992, (), (), (73, 49), ("Nanchang Jingbei", *_baoan("Jiangxi", 3))),
        (1153, (), (), (99,), _baoan("Jiangxi", 4)),
        (4038, (), (), (), _baoan("Jiangxi", 5)),
    )),
    ("5th War Zone, north bank, Dabie Mountains and the Huai", (
        (16690, (), (2,), (87, 86, 16), _baoan("Hubei", 4, 5, 6)),
        (4203, (436, 488), (), (30, 42, 77), (51,)),
        (4158, (), (), (59,), _baoan("Hubei", 7, 8)),
        (10446, (), (1, 85), (41, 45), _baoan("Henan", 3, 4)),
        (1146, (), (), (20,), (10, *_baoan("Anhui", 5))),
        (12426, (), (), (), _baoan("Henan", 1)),
        (7126, (), (), (), _baoan("Henan", 2)),
        (9937, (), (), (), _baoan("Anhui", 1)),
        (4079, (), (), (), _baoan("Anhui", 2)),
        (10040, (), (), (), _baoan("Anhui", 3)),
        (10079, (), (), (), _baoan("Anhui", 4)),
    )),
    ("1st War Zone and Guanzhong", (
        (9958, (), (90,), (39, 40), _baoan("Henan", 5)),
        (10364, (), (), (76,), _baoan("Henan", 6)),
        (4066, (), (), (27,), ()),
        (1004, (), (), (), _baoan("Henan", 7)),
        (11931, (), (), (), _baoan("Henan", 8)),
        (6932, (), (), (46,), _baoan("Henan", 9)),
        (5007, (), (), (36,), _baoan("Shaanxi", 1)),
        (7208, (), (), (80,), _baoan("Shaanxi", 2)),
        (1976, (), (), (), ("Xi'an Jingbei", *_baoan("Shaanxi", 3))),
    )),
    ("Central troops in southern Shanxi (2nd War Zone)", (
        (7571, (), (), (38, 96), ()),
        (1180, (), (), (14, 93), ()),
        (10421, (), (), (47,), ()),
    )),
    ("24th Group Army, northern Jiangsu", (
        (1029, (), (), (57,), _baoan("Jiangsu", 1)),
        (7200, (), (), (), _baoan("Jiangsu", 2)),
        (1076, (), (), (), _baoan("Jiangsu", 3)),
        (7181, (), (), (), _baoan("Jiangsu", 4)),
        (9953, (), (), (), _baoan("Jiangsu", 5)),
        (4123, (), (), (), _baoan("Jiangsu", 6)),
        (1089, (), (), (89,), _baoan("Jiangsu", 7)),
    )),
    ("3rd War Zone, Zhejiang and southern Anhui", (
        (10014, (), (), (28,), _baoan("Zhejiang", 1)),
        (10101, (), (), (91,), _baoan("Zhejiang", 2)),
        (11991, (), (), (), _baoan("Zhejiang", 3, 4)),
        (9974, (), (), (), ("Ningbo Jingbei",)),
        (1055, (), (), (), _baoan("Zhejiang", 5)),
        (12059, (), (), (), _baoan("Zhejiang", 6)),
        (1125, (), (), (), _baoan("Anhui", 6)),
        (1171, (), (), (21,), _baoan("Anhui", 7)),
        (11937, (), (), (50,), ()),
        (10044, (), (), (), _baoan("Anhui", 8)),
        (4173, (), (), (), _baoan("Anhui", 9)),
    )),
    # Thin on purpose: Canton fell nine days after the landing.
    ("4th War Zone, Guangdong and Fujian", (
        # The best troops of Guangdong had gone to Wuhan; the landing (DHGE_jap_land.4) comes ashore in 1047.
        (1047, (), (), (), ("Guangzhou Jingbei",)),
        (10062, (), (), (62,), (63, 65)),
        (9938, (), (), (), _baoan("Guangdong", 1)),
        (4165, (), (), (), _baoan("Guangdong", 2)),
        (1070, (), (), (), _baoan("Guangdong", 3)),
        (11986, (), (), (), _baoan("Fujian", 1)),
        (10010, (), (), (), _baoan("Fujian", 2)),
        (12084, (), (), (), _baoan("Fujian", 3)),
        (7131, (), (), (), _baoan("Fujian", 4)),
    )),
    ("Rear", (
        (7097, (), (), (), _baoan("Hunan", 1, 2)),
        (6999, (), (), (), ("Chongqing Jingbei", *_baoan("Sichuan", 1))),
        (4925, (), (), (), _baoan("Sichuan", 2)),
    )),
)


def corps(number: int) -> str:
    return f"{number} Juntuán"


def _chinese_units() -> tuple[Unit, ...]:
    out: list[Unit] = []
    for note, rows in CHINESE_ARMY:
        for province, *classes in rows:
            for kind, members in zip("ABCD", classes):
                equipment, experience = CHINA[kind]
                for who in members:
                    # The militia template has no name list, so its units carry the written name.
                    name = None if kind != "D" else corps(who) if isinstance(who, int) else who
                    out.append(Unit(CLASS_TEMPLATE[kind], province, experience, equipment,
                                    who if kind != "D" else None, name, note=note))
    # The columns and values of DHGE_v480_cres.2 and DHGE_v510_cres.4, which 1938 marks as fired. The template names have
    # to stay as the events ask for them. The division names are romanised, since the engine does not translate them, and
    # leave out the war zones Shandong-Jiangsu and Hebei-Chahar, which date from January 1939.
    behind = "Behind the Japanese lines"
    out += [Unit(t, p, xp, eq, name=n, note=behind) for t, n, p, xp, eq in (
        (BEHIND, "Jiangnan Zhongyi Jiuguojun Zongdui", 1171, 0.28, 0.82),
        (BEHIND, "Subei Dihou Youji Zongdui", 4005, 0.28, 0.82),
        (BEHIND, "Hebei Dihou Youji Zongdui", 1519, 0.28, 0.80),
        (BEHIND_REGULAR, "Hebei Minjun Zongdui", 10421, 0.30, 0.85),
        (BEHIND_REGULAR, "Zhongtiaoshan Dihou Youji Zongdui", 7571, 0.34, 0.88),
        (BEHIND_REGULAR, "Taihang Nanlu Guojun Youjijun", 1180, 0.30, 0.85),
    )]
    return tuple(out)


def _guerrilla(name: str) -> Template:
    return Template(name, None, columns(("infantry",) * 2, ("infantry",) * 2, ("militia",) * 2), ())


def china() -> Force:
    line = replace(read_template("CHI_1933", CLASS_TEMPLATE["B"]), group="CHI_INF_01")
    return Force(
        "CHI",
        (
            # The old file calls these divisions a garrison, which puts the best troops last in line for rifles.
            replace(read_template("CHI_ershinianjunshi", CLASS_TEMPLATE["A"]), group="CHI_INF_01", priority=None),
            line,
            read_template("CHI_1933", CLASS_TEMPLATE["C"]),
            read_template("CHI_1933", CLASS_TEMPLATE["D"]),
            _guerrilla(BEHIND),
            Template(BEHIND_REGULAR, None, columns(("infantry",) * 3, ("light_infantry",) * 3), ()),
        ),
        _chinese_units(), (),
        wings=(
            (750, "Fighter_equipment_1933", 45), (605, "Fighter_equipment_1933", 20),
            (605, "Tactical_Bomber_equipment_1933", 20), (592, "Fighter_equipment_1933", 15),
        ),
        stockpile={
            # The country file gives 20,000 older rifles at every start.
            "Small_Arms_equipment_1935": 3000, "Support_equipment_1": 400,
            "Artillery_equipment_1916": 100, "Motorized_equipment_1916": 100,
        },
        lines=(
            Line("Small_Arms_equipment_1935", 13), Line("Support_equipment_1", 5), Line("Artillery_equipment_1935", 5),
            Line("Anti_Tank_Gun_equipment_1935", 1), Line("Motorized_equipment_1916", 1), Line("Train_equipment_1", 1),
            Line("Fighter_equipment_1933", 1),
        ),
        efficiency=60,
    )


# ---------------------------------------------------------------------------- China's allies and subjects
def communists() -> tuple[Force, ...]:
    army, horse, behind = "Peasant Armies", "Cavalry Division", "八路军敌后抗日纵队"
    eighth = "Eighth Route Army"
    prc = Force(
        "PRC", (read_template("PRC_1933", army), read_template("PRC_1933", horse), _guerrilla(behind)),
        _named(
            NamedUnits(army, ALLIED["PRC"], (
                ("120 Shi 359 Lu", 1027), ("Jin-Cha-Ji Junqu 1 Fenqu", 1027), ("Jin-Cha-Ji Junqu 2 Fenqu", 1438),
                ("Jin-Cha-Ji Junqu 4 Fenqu", 1203), ("120 Shi 358 Lu", 4074), ("129 Shi 386 Lu", 4538),
                ("129 Shi 385 Lu", 1519), ("115 Shi 344 Lu", 10421), ("115 Shi 343 Lu", 5125),
                ("Liushou Bingtuan", 12356),
            ), eighth),
            NamedUnits(horse, ALLIED["PRC"], (("Liushou Bingtuan Qibing", 12356),), eighth),
        ) + tuple(Unit(behind, p, xp, eq, name=n, note="Behind the Japanese lines") for n, p, xp, eq in (
            # The same columns as DHGE_v480_cres.1, which 1938 marks as fired; only the names are romanised.
            ("Jin-Cha-Ji Dihou Kangri Zongdui", 1438, 0.35, 0.85), ("Jin-Ji-Yu Dihou Zongdui", 1203, 0.32, 0.85),
            ("Shandong Dihou Kangri Zongdui", 5125, 0.30, 0.82))),
        (), (), {"Small_Arms_equipment_1916": 1500}, (Line("Small_Arms_equipment_1916", 1),), 60)
    detachment = "新四军纵队"
    n4a = Force(
        "N4A", (replace(_brigade_of_six(detachment), locked=True),),
        tuple(Unit(detachment, 1125, ALLIED["N4A"][1], ALLIED["N4A"][0], name=f"Xinsijun {n} Zhidui",
                   note="New Fourth Army") for n in range(1, 5)),
        (), (), {"Small_Arms_equipment_1916": 600}, (), 60)
    return prc, n4a


def _warlord(tag: str, templates: tuple[Template, ...], units: tuple[Unit, ...], rifles: int, factories: int,
             guns: int = 0) -> Force:
    stock = {"Small_Arms_equipment_1916": rifles} | ({"Artillery_equipment_1916": guns} if guns else {})
    lines = (Line("Small_Arms_equipment_1916", factories),) if factories else ()
    return Force(tag, templates, units, (), (), stock, lines, 60)


def _shanxi_infantry(name: str) -> Template:
    """The old template puts its guns into a column of infantry; a column holds one group of battalions."""
    old = read_template("SHX_1936", name)
    return replace(old, regiments=tuple(replace(s, x=3, y=0) if s.kind.startswith("artillery") else s for s in old.regiments))


def warlords() -> tuple[Force, ...]:
    foot, light, horse = "Bubing Shi", "Tehwu Lu", "Jibing Shi"
    shanxi, guangxi, yunnan = "Shanxi-Suiyuan army", "Guangxi army", "Yunnan army"
    army = "Juntuán"
    ma_foot, ma_horse = read_template("QIH_1933", army), read_template("QIH_1933", "Qibing Jun")
    old_xinjiang = _named_divisions("XIJ_1933")
    return (
        _warlord("SHX", (_shanxi_infantry(foot), read_template("SHX_1936", light), read_template("SHX_1936", horse)), _named(
            NamedUnits(foot, ALLIED["SHX"], ((corps(35), 2087), (corps(19), 10367), (corps(33), 12300), (corps(34), 1531),
                                             (corps(61), 1531)), shanxi),
            NamedUnits(light, ALLIED["SHX"], (("Hequ Tehwu Lu", 10451), ("Hequ Hou Tehwu Lu", 4074),
                                              ("Lüliang Tehwu Lu", 10367), ("Jingle Tehwu Lu", 12300)), shanxi),
            NamedUnits(horse, ALLIED["SHX"], (("Di 1 Jibing Shi", 12609), ("Di 2 Jibing Shi", 2087)), shanxi),
        ), 1600, 0, 10),
        # Divisions of the 7th, 31st, 48th and 84th Corps; the others of these corps are part of the six at the front.
        _warlord("GXC", (read_template("GXC_1936", army),), _named(
            NamedUnits(army, ALLIED["GXC"], (("174 Shi", 16690), ("188 Shi", 16690), ("171 Shi", 1146), ("131 Shi", 1146),
                                             ("135 Shi", 4203), ("138 Shi", 4203), ("Nanning Jingbei", 7137),
                                             ("Guangxi Baoan 1 Lu", 7137), ("Guilin Jingbei", 10404)), guangxi),
        ), 1800, 2),
        # 182nd to 184th: the 60th Corps.
        _warlord("YUN", (read_template("YUN_1936", army),), _named(
            NamedUnits(army, ALLIED["YUN"], (("182 Shi", 16685), ("183 Shi", 16685), ("184 Shi", 16685),
                                             ("Kunming Jingbei", 7446), ("Hou Kunming Baoan Ke", 7446),
                                             ("Yunnan Baoan Ke", 10346), ("Zhaotong Baoan Ke", 5072),
                                             ("Wenshan Baoan Ke", 1196)), yunnan),
        ), 600, 1),
        _warlord("QIH", (ma_foot, ma_horse), _named(
            NamedUnits(army, ALLIED["QIH"], ((corps(82), 12732), ("Xining Jingbei", 12732), ("Dulan Jingbei", 12846),
                                             ("Golmud Jingbei", 8037)), "Ma Bufang"),
            NamedUnits("Qibing Jun", ALLIED["QIH"], (("5 Qibing Jun", 5057), ("Jiuquan Qibing", 2028)), "Ma Buqing"),
        ), 700, 1),
        _warlord("NXA", (ma_foot, ma_horse), _named(
            NamedUnits(army, ALLIED["NXA"], (("Yinchuan Jingbei", 14831), ("Shizuishan Jingbei", 10724),
                                             (corps(81), 8127)), "Ma Hongkui and Ma Hongbin"),
            NamedUnits("Qibing Jun", ALLIED["NXA"], (("Ningxia Qibing", 14831),), "Ma Hongkui"),
        ), 450, 0),
        _warlord("XIK", (ma_foot,), _named(
            NamedUnits(army, ALLIED["XIK"], ((corps(24), 10841), ("Ya'an Jingbei", 10841), ("Kangding Jingbei", 4999)),
                       "Liu Wenhui"),
        ), 300, 0),
        # Sheng Shicai's army is the one of 1933, better armed since the Soviet deliveries.
        _warlord("XIJ", tuple(read_template("XIJ_1933", n) for n in dict.fromkeys(t for t, _, _ in old_xinjiang)), tuple(
            Unit(t, p, ALLIED["XIJ"][1], ALLIED["XIJ"][0], name=n, note="Sheng Shicai") for t, n, p in old_xinjiang
        ), 1200, 0),
    )


def _named_divisions(stem: str) -> list[tuple[str, str, int]]:
    return [
        (strip_quotes(first_scalar(f, "division_template")), strip_quotes(first_scalar(f, "name")),
         int(first_scalar(f, "location")))
        for units in get_nodes(base._nodes(stem), "units")
        for f in (children_of(n) for n in get_nodes(children_of(units), "division"))]


# --------------------------------------------------------------------------------------------- interface
def forces() -> dict[str, Force]:
    """Every country with its army; the Japanese fleet is japanese_navy()."""
    found = {f.tag: f for f in (japan(), manchukuo(), *collaborators(), china(), *communists(), *warlords())}
    return {tag: found[tag] for tag in STEMS}


BATTALION_TECH = {**base.BATTALION_TECH, "marine": "Naval_Landing_Forces"}
WEAPON_TECH = {
    **base.WEAPON_TECH, "medium_armor": "Medium_Tank_1926", "medium_armor_company": "Medium_Tank_1926",
    "armored_car_recon": "Armored_Car_1926", "anti_air_battery": "Anti_Aircraft_Gun_1914", "artillery_battalion": "Artillery_1910",
    "artillery_battalion_light": "Artillery_1910", "artillery_battery": "Artillery_1910",
    "motorized_artillery_battalion": "Artillery_1910",
}
TRUCKS = {"field_hospital", "signal_company", "logistics_company"}


def required_techs() -> dict[str, set[str]]:
    """Every technology the files rely on, including the ones a country already has in 1933."""
    out: dict[str, set[str]] = {}
    for force in (*forces().values(), japanese_navy()):
        kinds = {s.kind for t in force.templates for s in t.regiments + t.support}
        techs = {base.equipment_tech(e) for e in base._equipment_used(force)}
        techs |= {table[k] for table in (BATTALION_TECH, WEAPON_TECH) for k in kinds if k in table}
        if kinds & TRUCKS:
            techs |= {"Support_Company", "Motorized_1916"}
        out.setdefault(force.tag, set()).update(techs)
    # The production of trains has no technology of its own name.
    for techs in out.values():
        if "Train_1" in techs:
            techs.remove("Train_1")
            techs.add("Train_1910")
    return out


def _render(force: Force, title: str) -> str:
    """The file text without the blocks that hold nothing; an empty air_wings block would still be read."""
    lines = [f"# Generated by tools/build_1938_bookmark.py from tools/start1938_oob_asia.py: {title} on 28 September 1938."]
    for template in force.templates:
        lines += base._render_template(template)
    body: list[str] = []
    note = ""
    for unit in force.units:
        if unit.note != note:
            note = unit.note
            body.append(f"# {note}")
        body += base._render_unit(unit, force.tag)
    for fleet in force.fleets:
        body += base._render_fleet(fleet, force.tag)
    lines += base._block("units", body)
    if force.wings:
        lines += base._render_wings(force)
    if force.stockpile or force.lines:
        lines += base._render_effects(force)
    return "\n".join(lines) + "\n"


def unit_files() -> dict[str, str]:
    """File stem -> full text of mod/history/units/<stem>.txt."""
    files = {f"DHGE_1938_{tag}": _render(force, tag) for tag, force in forces().items()}
    files[NAVY_STEM] = _render(japanese_navy(), "the Japanese fleet")
    return files
