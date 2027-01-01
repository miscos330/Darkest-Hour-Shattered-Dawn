"""Political events must describe the branch actually executed on selection."""
import re
import unittest
from pathlib import Path

MOD = Path(__file__).resolve().parents[1] / "mod"


class PoliticalCopy(unittest.TestCase):
    def test_event_copy(self):
        events = (MOD / "events/_Political_events.txt").read_text(encoding="utf-8")
        rows = {
            7: ("ideology = socialist", "社会主义", "socialist"),
            8: ("socialist_partisans_recruiting", "游击队", "partisan"),
            9: ("ruling_party = socialist", "社会主义", "socialist"),
            10: ("fascist_assault_divisions", "冲锋队", "assault divisions"),
            11: ("has_government = communist", "邻国", "neighbor"),
            12: ("ruling_party = fascist", "法西斯", "fascist"),
            13: ("fascist_assault_divisions", "冲锋队", "assault divisions"),
            14: ("has_government = communist", "邻国", "neighbor"),
            15: ("ruling_party = fascist", "法西斯", "fascist"),
            16: ("authoritarian_assault_divisions", "武装", "armed"),
            17: ("ideology = authoritarian", "邻国", "neighbor"),
            18: ("ruling_party = authoritarian", "威权派", "authoritarian"),
            19: ("set_country_flag = democratic_opposition_formed", "民主反对派", "democratic opposition"),
            20: ("democratic_opposition_voicing_protests", "抗议", "protest"),
            21: ("elections_allowed = yes", "恢复选举", "restore elections"),
        }
        titles = {
            7: ("社会主义者扩大支持", "Socialists Gain Ground"),
            8: ("社会主义游击队募员", "Socialist Partisans Recruit"),
            9: ("社会主义者接掌政府", "Socialists Take Power"),
            10: ("法西斯冲锋队组建", "Fascist Assault Divisions Form"),
            11: ("法西斯借邻国造势", "Fascists Exploit Fear of a Communist Neighbor"),
            12: ("法西斯夺权", "Fascists Seize Power"),
            13: ("法西斯冲锋队上街", "Fascist Assault Divisions Take to the Streets"),
            14: ("反共集会扩大", "Anti-Communist Rallies Spread"),
            15: ("法西斯内阁上台", "A Fascist Cabinet Takes Office"),
            16: ("威权派组建武装", "Authoritarians Form Armed Units"),
            17: ("威权派借反共募众", "Authoritarians Rally Against Communism"),
            18: ("威权派接掌政府", "Authoritarians Take Power"),
            19: ("民主反对派成立", "Democratic Opposition Forms"),
            20: ("民主反对派走上街头", "Democratic Opposition Protests"),
            21: ("民主政府恢复选举", "Democrats Restore Elections"),
        }
        for language, index in (("simp_chinese", 1), ("english", 2)):
            path = MOD / "localisation" / language / f"DHGE_v662_names_l_{language}.yml"
            data = path.read_text(encoding="utf-8-sig")
            for i, row in rows.items():
                with self.subTest(event=i, language=language):
                    body = events.split(f"id = Political.{i}\n", 1)[1].split("\n}", 1)[0]
                    self.assertIn(row[0], body)
                    texts = []
                    for k in ("tdAB" if i == 20 else "tdA"):
                        key = f"Political.{i}.{k}"
                        self.assertIn(key, body)
                        matches = re.findall(rf'^ {re.escape(key)}: "(.+)"$', data, re.M)
                        self.assertEqual(len(matches), 1, key)
                        texts.append(matches[0].lower())
                    self.assertEqual(texts[0], titles[i][index - 1].lower())
                    self.assertIn(row[index], " ".join(texts))
                    if i in (9, 12, 15, 18, 21):
                        self.assertIn("选举" if index == 1 else "elect", " ".join(texts))
                    if i == 20:
                        _, a, b = body.split("option = {")
                        self.assertEqual(a.strip(), "name = Political.20.A\n\t}")
                        self.assertIn("add_political_power = -20", b)
                        self.assertIn("add_ideas = democratic_opposition_voicing_protests", b)
                        self.assertIn("暂不" if index == 1 else "unanswered", texts[2])
                        self.assertIn("接见" if index == 1 else "hear", texts[-1])
