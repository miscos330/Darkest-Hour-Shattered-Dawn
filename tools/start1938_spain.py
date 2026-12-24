"""1938 start: the Spanish Republic on 28 September 1938.

bodies() gives the lines that follow the older SPA lines of start1938_countries.py in its 1938 block. The other half of
the start, the Nationalists and the war, cannot stand in a history file: DHGE_s38_spain_start_effect
(mod/common/scripted_effects/DHGE_s38_spain_effects.txt) creates them on the first day. What the new country should
inherit from the Republic, the technologies, has to be here, because the effect runs after the history files.
"""
from __future__ import annotations

if __package__:
    from .start1938_countries import cabinet, block, flags, new_leader, party_name, popularities, retire, technologies
else:
    from start1938_countries import cabinet, block, flags, new_leader, party_name, popularities, retire, technologies

# Targets with everything counted: stability 0.30, war support 0.55 (test_v660_start1938_spain.py). Design values.
BASE_STABILITY = 0.40
BASE_WAR_SUPPORT = 0.52

# With the 124 of 1933 this makes 146; the target of the design (调研_forces.md, section 8) is about 145.
TECHS = """
Fighter_1933 Fighter_Bomber_1933 Attacker_1933 Tactical_Bomber_1933 DHGE_All_Metal_Monoplane_1934
Small_Arms_1935 Infantry_Kit_1935 Heavy_Weapons_1936 Motorized_1932
Artillery_1935 Anti_Aircraft_Gun_1935 Anti_Tank_Gun_1935
Recon_1933 Signal_Company_1933 Logistics_Company_1933 Maintenance_Company_1933 Military_Police_1933
Field_Hospital_Health_1933 Field_Hospital_Psychology_1933
Demolition_Team Pontoon_Bridges Teleprinter
""".split()

# Dead or out of office by September 1938. Sanjurjo died on 20 July 1936, Primo de Rivera on 20 November 1936,
# de la Cierva on 9 December 1936, Torres Quevedo on 18 December 1936, Mola on 3 June 1937, Nin in June 1937 and
# Cabanellas on 14 May 1938. Alcala-Zamora was removed as president in April 1936 and stayed abroad.
GONE = """SPA_Jose_Sanjurjo SPA_Emilio_Mola SPA_Miguel_Cabanellas SPA_Jose_Antonio_Primo_de_Rivera DHGE_SPA_Andres_Nin
DHGE_sci_SPA_Juan_de_la_Cierva DHGE_sci_SPA_Leonardo_Torres_Quevedo SPA_Niceto_Alcala_Zamora"""


def bodies() -> dict[str, list[str]]:
    return {"SPA": [
        # Negrin and Alvarez del Vayo are socialists under a democratic government; without the flag they lose their seats.
        *flags("""Allows_Socialists_Ministers DHGE_SPA_act2_rep_active DHGE_SPA_companys_cabinet
               DHGE_coalition_partner_soc DHGE_coalition_partner_com"""),
        # Shares of the parties behind the government of 1938: a design estimate, there was no election after 1936.
        *popularities(fascist=3, authoritarian=5, democratic=40, socialist=30, communist=22),
        *party_name("democratic", "SPA_democratic_party_IR", "SPA_democratic_party_IR_long"),
        *new_leader("SPA_Manuel_Azana", "social_democracy", "POSITION_President SUBIDEOLOGY_Social_Democracy",
                    "DHGE_s38_SPA_Azana_desc"),
        # The navy has no chief: Buiza commanded the fleet until 1937 and again from January 1939.
        *cabinet(
            "SPA_Manuel_Azana_Deputy",
            """SPA_Juan_Negrin_Deputy DHGE_v250_SPA_Julio_Alvarez_del_Vayo_FM
            DHGE_v250_SPA_Ignacio_Hidalgo_de_Cisneros_CoAir""",
        ),
        *retire(GONE),
        *block(
            "add_ideas",
            *"""law_war_economy law_service_by_requirement DHGE_SPA_agrarian_reform_institute
            DHGE_SPA_assault_guards_reform DHGE_SPA_popular_front_coalition DHGE_SPA_ejercito_popular_regular
            DHGE_SPA_moscow_gold_idea DHGE_SPA_negrin_thirteen_points_idea""".split(),
        ),
        f"set_stability = {BASE_STABILITY}",
        f"set_war_support = {BASE_WAR_SUPPORT}",
        *technologies(TECHS),
    ]}
