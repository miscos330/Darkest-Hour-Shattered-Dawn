#!/usr/bin/env python3
"""1938 start: governments of the countries and colonies outside Europe, China and Spain on 28 September 1938.

  bodies()        TAG -> effect lines for the 1938 block, in the format of start1938_countries.py. Countries that have a block
                  there only get lines that it does not write yet.
  SUBJECTS_1938   overlord -> subjects that the 1933 history does not know
  TEXTS           localisation key -> (Chinese, English) for the names that no text file had before

What follows a change of autonomy is not here: set_autonomy gives a subject the ruling party of its overlord, so those
governments, and the governors of the colonies that only exist after startup, are set by DHGE_s38_world_colony_start_effect
(common/scripted_effects/DHGE_s38_world_colony_effects.txt).

Popularities are design values. The offices follow the ready-made events of the mod where it has them; the 1938 start skips
those events, because their dates lie before it.
"""
from __future__ import annotations

if __package__:
    from .start1938_countries import (
        cabinet, created_leader, flags, new_leader, party_name, politics, popularities, recruit, retire, technologies,
    )
else:
    from start1938_countries import (
        cabinet, created_leader, flags, new_leader, party_name, politics, popularities, recruit, retire, technologies,
    )

SUBJECTS_1938 = {"ITA": ("AOI",), "ENG": ("BRM",), "FRA": ("HAT",)}

# Party and leader names; existing keys are used wherever the mod has the person.
TEXTS = {
    "DHGE_s38_CUB_Federico_Laredo_Bru": ("费德里科·拉雷多·布鲁", "Federico Laredo Brú"),
    "DHGE_s38_ECU_Manuel_Maria_Borrero": ("曼努埃尔·马里亚·博雷罗", "Manuel María Borrero"),
    "DHGE_s38_NIC_Anastasio_Somoza_Garcia": ("安纳斯塔西奥·索摩查·加西亚", "Anastasio Somoza García"),
    "DHGE_s38_PAR_Felix_Paiva": ("费利克斯·派瓦", "Félix Paiva"),
    "DHGE_s38_NFL_Humphrey_Walwyn": ("汉弗莱·沃尔温", "Humphrey Walwyn"),
    "DHGE_s38_NOR_labour_party": ("工党", "Labour Party"),
    "DHGE_s38_NOR_labour_party_long": ("挪威工党(Det norske Arbeiderparti)", "Norwegian Labour Party"),
    "DHGE_s38_LEB_high_commission": ("法国高级专员公署", "French High Commission"),
    "DHGE_s38_LEB_high_commission_long": ("法国驻叙利亚和黎巴嫩高级专员公署", "French High Commission in Syria and Lebanon"),
    "DHGE_s38_KOR_government_general": ("朝鲜总督府", "Government-General"),
    "DHGE_s38_KOR_government_general_long": ("日本帝国朝鲜总督府", "Government-General of Chōsen"),
}

# The land technology of Italy in 1933 that the history of Italian East Africa lacks. Its order of battle is read before the
# startup effect lets it inherit the rest.
AOI_TECHS = """
Support_Company Engineers Attack_Coordination Flamethrowers Improvised_Combat_Tactics Trench_Warfare_Tech Pillboxes
Recon_1900 Recon_1908 Recon_1916 Recon_1924 Military_Police_1900 Military_Police_1908 Military_Police_1916
Military_Police_1924 Signal_Company_1914 Signal_Company_1924 Field_Hospital_1900 Field_Hospital_Psychology_1908
Field_Hospital_Psychology_1916 Field_Hospital_Psychology_1924 Field_Hospital_Health_1908 Field_Hospital_Health_1916
Field_Hospital_Health_1924 Logistics_Company_1900 Logistics_Company_1908 Logistics_Company_1916 Logistics_Company_1924
Maintenance_Company_1900 Maintenance_Company_1908 Maintenance_Company_1916 Maintenance_Company_1924
Artillery_1910 Artillery_Range_Finding_And_Surveying_Tools Infantry_Support_Gun_1914 Anti_Aircraft_Gun_1914 Artillery_1916
Motorized_1916 Armored_Car_1911 Armored_Car_1916 Armored_Car_1926
""".split()


def _americas() -> dict[str, list[str]]:
    return {
        "ARG": [
            *politics("authoritarian", last="1937.9.5", months=72),
            *recruit("DHGE_ARG_Roberto_Maria_Ortiz DHGE_ARG_Ramon_Castillo"),
            # The Concordancia, brought in by a rigged election; the character's own role would make it a democracy.
            *new_leader("DHGE_ARG_Roberto_Maria_Ortiz", "authoritarian_conservatism",
                        "POSITION_President SUBIDEOLOGY_Authoritarian_Conservatism L_Die_Hard_Reformer",
                        "DHGE_ARG_Roberto_Maria_Ortiz_desc"),
            *cabinet("ARG_Julio_Argentino_Pascual_Roca_Deputy", "DHGE_ARG_Castillo_Deputy"),
            *retire("ARG_Agustin_Pedro_Justo"),
        ],
        "BOL": [
            # Socialist as in BOL_Politics.1 and .2: BOL_Politics.3 removes the socialist leader when Busch dies in 1939.
            *politics("socialist", last="1938.5.28", months=72),
            *popularities(socialist=60, authoritarian=20, democratic=15, communist=5),
            *party_name("socialist", "BOL_socialist_party", "BOL_socialist_party_long"),
            *new_leader("BOL_German_Busch", "socialism", "POSITION_President SUBIDEOLOGY_Socialism"),
            *cabinet("BOL_Jose_Luis_Tejada_Sorzano_Deputy", "BOL_Low_Popular_Support"),
            *retire("BOL_Daniel_Salamanca BOL_David_Toro"),
        ],
        "CUB": [
            *created_leader("DHGE_s38_CUB_Federico_Laredo_Bru", "GFX_P_CUB_Federico_Laredo_Bru_0", "social_conservatism",
                            "POSITION_President SUBIDEOLOGY_Social_Conservatism"),
            *retire("CUB_Gerardo_Machado"),
        ],
        "ECU": [
            # Interim president from August to December 1938, named by the constituent assembly.
            *politics("democratic"),
            *created_leader("DHGE_s38_ECU_Manuel_Maria_Borrero", "GFX_P_ECU_Vacant_0", "social_liberalism",
                            "POSITION_Acting_President SUBIDEOLOGY_Social_Liberalism"),
            *retire("ECU_Juan_de_Dios_Martinez"),
        ],
        "NIC": [
            *politics("authoritarian", last="1936.12.8", months=48),
            *popularities(authoritarian=70, democratic=30),
            *created_leader("DHGE_s38_NIC_Anastasio_Somoza_Garcia", "GFX_P_NIC_Anastasio_Somoza_Garcia_0",
                            "military_dictatorship", "POSITION_President SUBIDEOLOGY_Military_Dictatorship"),
            *retire("NIC_Juan_Bautista_Sacasa"),
        ],
        "PAR": [
            # Still "democratic": PAR_Leader_Change.3 brings Estigarribia in August 1939 only then.
            *politics("democratic"),
            *created_leader("DHGE_s38_PAR_Felix_Paiva", "GFX_P_PAR_Felix_Paiva_0", "social_liberalism",
                            "POSITION_President SUBIDEOLOGY_Social_Liberalism"),
            *retire("PAR_Eusebio_Ayala"),
        ],
        "VEN": [
            *created_leader("DHGE_v280_VEN_Eleazar_Lopez_Contreras", "GFX_P_VEN_Elezar_Lopez_Contreras_0",
                            "authoritarian_conservatism", "POSITION_President SUBIDEOLOGY_Authoritarian_Conservatism"),
            # Otherwise the president could be hired as his own chief of the army.
            "remove_advisor_role = { character = DHGE_v280_VEN_Eleazar_Lopez_Contreras slot = Chief_of_Army }",
            *retire("VEN_Juan_Vicente_Gomez"),
        ],
        # The Commission of Government has ruled since 1934: no prime minister and no assembly.
        "NFL": [
            *cabinet("NFL_David_Murray_Anderson_Deputy", ""),
            *retire("NFL_Frederick_C_Alderdice NFL_David_Murray_Anderson"),
        ],
    }


def _middle_east() -> dict[str, list[str]]:
    return {
        "AFG": [
            *new_leader("AFG_Mohammad_Zahir_Shah", "monarchism",
                        "POSITION_Shah SUBIDEOLOGY_Monarchism L_Autocratic_Charmer", "AFG_Mohammad_Zahir_Shah_desc"),
            *retire("AFG_Mohammad_Nadir_Khan"),
        ],
        "EGY": [
            *new_leader("EGY_Farouk_I", "monarchism", "POSITION_King SUBIDEOLOGY_Monarchism"),
            *retire("EGY_Fuad_I"),
        ],
        # Naji Shawkat was out of office, but IRQ_Politics.1 waits for his seat to bring Nuri al-Said in December 1938.
        "IRQ": [
            *new_leader("IRQ_Ghazi_I", "monarchism", "POSITION_King SUBIDEOLOGY_Monarchism"),
            *retire("IRQ_Faisal_I IRQ_Bakr_Sidqi IRQ_Jafar_al_Askari"),
        ],
        "PER": [
            "set_cosmetic_tag = PER_IRAN",
            # Prime minister until 1933; the mod has none of his successors.
            *cabinet("PER_Mehdi_Qoli_Hedayat_Deputy", ""),
            *retire("PER_Abdolhossein_Teymourtash"),
        ],
    }


def _asia() -> dict[str, list[str]]:
    return {
        "DEI": [
            *new_leader("DEI_AT_van_Starkenborgh_Stachouwer", "colonial_administration",
                        "POSITION_Governor_General SUBIDEOLOGY_Colonial_Administration"),
            *retire("DEI_Bonifacius_Cornelis_de_Jonge"),
        ],
        "MAL": [
            *created_leader("DHGE_BWA_Shenton_Thomas", "GFX_P_DHGE_BWA_Shenton_Thomas_0", "colonial_administration",
                            "POSITION_Governor SUBIDEOLOGY_Colonial_Administration"),
            *retire("MAL_Andrew_Caldecott"),
        ],
        "PHI": [
            *cabinet("PHI_Manuel_L_Quezon_Deputy", "PHI_Sergio_Osmena_Deputy"),
            "remove_advisor_role = { character = PHI_Manuel_L_Quezon slot = Deputy_Leader }",
            *retire("PHI_Theodore_Roosevelt_Jr PHI_Frank_Murphy"),
        ],
        "SIA": [
            *new_leader("SIA_Phraya_Phahonphonphayuhasena", "social_conservatism",
                        "POSITION_Prime_Minister SUBIDEOLOGY_Social_Conservatism L_Old_General"),
            *cabinet("SIA_Prajadhipok_Deputy", "SIA_Ananda_Mahidol_Deputy"),
            *retire("SIA_Phraya_Manopakorn_Nititada SIA_Prajadhipok"),
        ],
        # The fourteenth Dalai Lama was not enthroned before 1940: the regent rules alone.
        "TIB": [
            *cabinet("TIB_Thubten_Gyatso_Deputy", ""),
            *retire("TIB_Thubten_Gyatso"),
        ],
        "MON": [
            *cabinet("MON_Peljidiin_Genden_Deputy", ""),
            *retire("MON_Peljidiin_Genden DHGE_v280_MON_Gelegdorjiin_Demid"),
        ],
        "TAN": [
            "set_cosmetic_tag = TAN_1935",
            *cabinet("TAN_Adyg_Tyulyush_Chulydum_Deputy", "TAN_Polat_Oyun_Deputy"),
        ],
        "VIN": retire("VIN_Pierre_Pasquier"),
    }


def _europe_and_italian_africa() -> dict[str, list[str]]:
    return {
        # Prime minister until 1935; the mod has no Kota.
        "ALB": cabinet("ALB_Pandeli_Evangjeli_Deputy", ""),
        "AOI": [
            # Both viceroys had gone home by the end of 1937; Italy has its own characters of them.
            *retire("AOI_Pietro_Badoglio AOI_Rodolfo_Graziani"),
            *technologies(AOI_TECHS),
        ],
    }


def _additions() -> dict[str, list[str]]:
    """Lines for countries that start1938_countries.py already sets up."""
    return {
        # The reward of the treaty focus, which the start marks as done.
        "ENG": cabinet("", "DHGE_ENG_suez_treaty_garrison"),
        # Governor of Libya since 1934, as in ITA_Colonial.1; his post asks for the flag.
        "ITA": [*flags("ITA_Italo_Balbo_Appointed_Governor"), *cabinet("", "ITA_Italo_Balbo_M")],
        "FRA": party_name("democratic", "FRA_democratic_party_PR", "FRA_democratic_party_PR_long"),
        "NOR": party_name("democratic", "DHGE_s38_NOR_labour_party", "DHGE_s38_NOR_labour_party_long"),
        "SAF": [
            *party_name("democratic", "SAF_democratic_party_United", "SAF_democratic_party_United_long"),
            *party_name("authoritarian", "SAF_authoritarian_party_Purified", "SAF_authoritarian_party_Purified_long"),
        ],
        "USA": [
            *party_name("democratic", "USA_democratic_party_DP", "USA_democratic_party_DP_long"),
            # The marines left in August 1934.
            "end_puppet = HAI",
            "give_guarantee = HAI",
            # USA_Philippines.5 asks for it on the way to independence in 1946.
            *flags("USA_Tydings_McDuffie_Passed"),
        ],
    }


def bodies() -> dict[str, list[str]]:
    return {**_americas(), **_middle_east(), **_asia(), **_europe_and_italian_africa(), **_additions()}


if __name__ == "__main__":
    raise SystemExit("data module; run tools/build_1938_bookmark.py")
