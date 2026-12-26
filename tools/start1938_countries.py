#!/usr/bin/env python3
"""1938 start: politics, laws, technology, focuses and diplomacy on 28 September 1938.

  country_bodies()   TAG -> effect lines for the country's 1938 block (tools/build_1938_bookmark.py wraps and writes them)
  startup_focuses()  TAG -> focuses that have to be marked on startup, because the startup split reloads the tree

Germany, Czechoslovakia and Poland are set up in full. Every other country only gets its government, its last election
and what would be plainly wrong in 1938. The wars in China and Spain and the world outside Europe have modules of their
own (NEW_PARTS); country_bodies() puts their lines behind the ones of this file.

Focuses are only marked as done. What their rewards would have left behind is written out here, because the rewards
also carry events, buildings and one-time bonuses. Buildings belong to start1938_states.py.

Britain, France, Italy, the USSR and the USA keep the armies and the industry of 1933. Their focuses that were history by
then are marked all the same, or they would run the events of 1933 to 1938 again; of the rewards only the flags and
spirits are written out that later focuses and decisions ask for.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from importlib import import_module
from types import ModuleType

if __package__:
    from .pdx_parser import Node, children_of, first_scalar, parse_text
else:
    from pdx_parser import Node, children_of, first_scalar, parse_text

# The last one is a unit module; its lines are the technology and the laws that its armies need.
NEW_PARTS = ("start1938_asia", "start1938_spain", "start1938_world", "start1938_oob_powers")
# What a country has once. Two parts that both write it would silently overrule each other.
ONCE = {
    "set_politics", "set_popularities", "set_stability", "set_war_support", "set_capital", "set_cosmetic_tag", "set_research_slots",
    "set_convoys", "set_manpower",
}
ONCE_PER = {"set_autonomy": "target", "set_party_name": "ideology", "set_portraits": "character"}
SETS_LEADER = {"promote_character", "add_country_leader_role", "create_country_leader"}

# Base values under the modifiers of ideas, laws, leader and unemployment.
# Targets with everything counted: GER 0.50 / 0.30, CZE 0.55 / 0.85, POL 0.55 / 0.55 (test_v650_start1938_countries.py).
# The Czech war economy costs so much war support that the highest base value still ends at 0.81.
BASE_STABILITY = {"GER": 0.51, "CZE": 0.75, "POL": 0.75, "FRA": 0.42}
BASE_WAR_SUPPORT = {"GER": 0.28, "CZE": 1.0, "POL": 0.34, "FRA": 0.92}

GER_TECHS = """
Strategic_Bomber_1933 Tactical_Bomber_1933 Tactical_Bomber_1936 Attacker_1933 Attacker_1936
Fighter_1933 Fighter_1936 Fighter_Bomber_1933 DHGE_All_Metal_Monoplane_1934 Transport_Plane_1934
DHGE_Shortwave_Radio_1934 Radio_Broadcasting Decimetric_Radar Armored_Train Railway_Gun
DHGE_Industrial_Metallurgy_1934 Factory_Controllers Mineral_Discovery Oil_Distillation Assembly_Lines
Basic_Oil_Refining Early_Synthetic_Oil_Production Early_Synthetic_Rubber_Production DHGE_Precision_Tooling_1938
Motorized_1932 Light_Tank_1934 Light_Tank_1936 Armored_Car_1936 Medium_Tank_1936
Artillery_1935 Anti_Tank_Gun_1935 Anti_Aircraft_Gun_1935
Small_Arms_1935 Infantry_Kit_1935 Heavy_Weapons_1936 MANPATS_MANPADS_1936 Airborne_Training_School Ski_Training
Blockhouses Demolition_Team Pontoon_Bridges Pioneers DHGE_Div_HQ_Foot_1934
Field_Hospital_Health_1933 Field_Hospital_Psychology_1933 Logistics_Company_1933 Maintenance_Company_1933
Military_Police_1933 Recon_1933 Signal_Company_1933 Weather_Company_Desert_1933 Weather_Company_Snow_1933
Field_Hospital_Health_1936 Field_Hospital_Psychology_1936 Logistics_Company_1936 Maintenance_Company_1936
Recon_1936 Signal_Company_1936
CV_1930 CV_1933 BB_1933 BC_1933 CA_1933 CA_1936 CL_1936 DD_1933 DD_1936 SS_1933 SS_1936 Basic_Naval_Minesweeping
DHGE_High_Altitude_Rocketry_1936 Research_Laboratories GER_SS_VT Bicycle_Infantry
""".split()

# No naval research: the country has no coast.
CZE_TECHS = """
Tactical_Bomber_1933 Fighter_1933 Fighter_Bomber_1933 DHGE_All_Metal_Monoplane_1934 Transport_Plane_1926
Accounting_Machine Teleprinter DHGE_Shortwave_Radio_1934 Radio_Broadcasting Armored_Train
Rudimentary_Oil_Refining Mechanized_Agriculture DHGE_Industrial_Metallurgy_1934 Factory_Controllers Mineral_Discovery
Oil_Distillation
Motorized_1932 Light_Tank_1934 Light_Tank_1936 Armored_Car_1936
Artillery_1935 Anti_Tank_Gun_1935 Anti_Aircraft_Gun_1935
Small_Arms_1935 Infantry_Kit_1935 Heavy_Weapons_1936 MANPATS_MANPADS_1936 DHGE_Anti_Tank_Rifles_1938
Specialized_Units Mountain_Warfare Mountain_Warfare_Equipment Mountainous_Terrain_Combat_Tactics Rock_Climbing
Ski_Training
Blockhouses Demolition_Team Pontoon_Bridges Pioneers DHGE_Div_HQ_Foot_1934
Weather_Company_1900 Weather_Company_Desert_1916 Weather_Company_Snow_1916
Field_Hospital_Health_1933 Field_Hospital_Psychology_1933 Logistics_Company_1933 Maintenance_Company_1933
Military_Police_1933 Recon_1933 Signal_Company_1933 Weather_Company_Desert_1933 Weather_Company_Snow_1933
Field_Hospital_Health_1936 Field_Hospital_Psychology_1936 Logistics_Company_1936 Maintenance_Company_1936
Recon_1936 Signal_Company_1936
""".split()

# Poland has chosen neither industry route in 1933, and Factory_Controllers needs one of them.
POL_TECHS = """
Tactical_Bomber_1933 Fighter_1933 Fighter_Bomber_1933 DHGE_All_Metal_Monoplane_1934 Transport_Plane_1926
Accounting_Machine DHGE_Shortwave_Radio_1934 Radio_Broadcasting Armored_Train
Advanced_Drilling_Method Mechanized_Agriculture Construction_Site_Management Concentrated_Industry
DHGE_Industrial_Metallurgy_1934 Factory_Controllers Mineral_Discovery Oil_Distillation
Motorized_1932 Light_Tank_1934
Split_Trail_Carriage Motor_Compatible_Carriage Optical_Sighting_Mechanism
Artillery_1935 Anti_Tank_Gun_1935 Anti_Aircraft_Gun_1935
Small_Arms_1935 Infantry_Kit_1935 Heavy_Weapons_1936 MANPATS_MANPADS_1936 DHGE_Anti_Tank_Rifles_1938
Mountain_Warfare_Equipment Mountainous_Terrain_Combat_Tactics Rock_Climbing Ski_Training
DHGE_Div_HQ_Foot_1934 Weather_Company_Desert_1916
Field_Hospital_Health_1933 Field_Hospital_Psychology_1933 Logistics_Company_1933 Maintenance_Company_1933
Military_Police_1933 Recon_1933 Signal_Company_1933 Weather_Company_Desert_1933 Weather_Company_Snow_1933
DD_1933 DD_1936 SS_1933 SS_1936
""".split()

GER_FOCUSES = """
GER_Chancellor_Hitler GER_Reichsluftfahrtministerium GER_Reichsmarine GER_Reichswehr GER_Enabling_Act
GER_Establish_The_Gestapo GER_Unternehmen_Kolibri GER_SS_VT GER_Allgemeine_SS GER_Gleichschaltung
GER_Subdue_the_Lander GER_A_One_Party_State GER_Kirchenkampf GER_Reichskonkordat GER_Officialize_the_Hitler_Youth
GER_Leave_the_League_of_Nations GER_The_Economic_Recovery_Policy GER_Issue_MEFO_Bills
GER_A_Loudspeaker_in_Every_Home GER_Reconstruct_the_Reich GER_Privatizations_and_Austerity GER_Reichsautobahn
GER_Commence_Rearmament GER_Deal_with_IG_Farben GER_Deutsche_Arbeitsfront GER_Kraft_durch_Freude
GER_Volkswohlfahrt GER_Politicize_Autarky GER_Coal_Liquefaction GER_Establish_the_Wehrmacht GER_Luftwaffe
GER_Fallschirmtruppen GER_Frontlinienflieger GER_Heer GER_Panzertruppen GER_Motorization_Campaign GER_Kriegsmarine
GER_Enact_the_Nuremberg_Laws GER_Four_Year_Plan GER_Reichswerke_Hermann_Goering GER_Walk_in_the_Backyard
GER_Heim_ins_Reich GER_Volkswagen GER_Renounce_the_Disarmament_Clauses GER_Reorganize_the_Abwehr
GER_Reorganize_the_Oberkommando GER_Seek_a_Naval_Agreement_with_Britain GER_Anti_Komintern_Pact_focus
GER_Hossbach_Memorandum GER_Trautmann_Mediation GER_Goodwill_Gesture_to_Japan
DHGE_GER_v35_ic_schacht_1 DHGE_GER_v35_ic_goebbels_1 DHGE_GER_v35_ic_goring_1 DHGE_GER_v35_ic_himmler_1
DHGE_hist_aeg_electrification DHGE_hist_goring_four_year_command DHGE_hist_reichswerke_salzgitter
DHGE_hist_organisation_todt DHGE_hist_babelsberg_studios DHGE_hist_do17_fast_bomber DHGE_hist_stosstruppen_doctrine
DHGE_hist_condor_legion DHGE_hist_neutral_trade_agreements DHGE_hist_blomberg_fritsch_crisis
DHGE_hist_neurath_to_ribbentrop DHGE_hist_oster_conspiracy_reckoning DHGE_hist_hapro_tungsten_barter
DHGE_hist_trautmann_mediation_crossroads DHGE_hist_recall_falkenhausen_tokyo
""".split()

CZE_FOCUSES = [f"DHGE_CZE_{name}" for name in """
crossroads malypetr_currency_stabilization defense_of_republic_act slovak_economic_equalization
1935_elections_sdp_shock hodza_agrarian_cabinet state_defense_law_1936 masaryk_benes_succession
tiso_autonomy_negotiation hodza_rop_fortress_line may_partial_mobilization karlsbad_eight_points path_benes
test_little_entente_and_paris 48_hour_total_mobilization sokol_civic_defense
ec_skoda zbrojovka_brno_zb26 ckd_prague_tanks
mil_staff rop_heavy_casemates skoda_47mm_at_and_howitzers avia_b534_air_force v250_sos_border_guards
dip_review little_entente_general_staff franco_soviet_mutual_pact vienna_anti_anschluss_warning
""".split()]

POL_FOCUSES = [f"DHGE_POL_{name}" for name in """
ec_plan a1_gdynia_deepwater_port a1_coal_trunk_railway a1_warsaw_cross_city_line a1_sepewe_arms_syndicate
a1_moscice_nitrogen_works a1_cop_survey_commission a1_gold_bloc_exit a2_kwiatkowski_cop_launch
a2_stalowa_wola_steelworks
mil_review a1_cipher_bureau_enigma a1_cavalry_antitank_rifles a1_pzl_p11_gullwing a1_grom_destroyer_orders
a1_7tp_vickers_armor v23_kop_border_corps a1_pripet_plan_wschod a1_national_defense_fund
crossroads path_sanation a1_bbwr_sejm_discipline a1_peasant_unrest_watch a1_bereza_kartuska_crisis sanation_april
a1_kresy_pacification_debate a1_marshal_last_will a1_triumvirate_pact a1_enter_act2_triumvirate a2_after_the_marshal
a2_castle_kwiatkowski_axis a2_sideline_slawek_colonels a2_form_ozon_camp a2_1937_peasant_strike_crackdown
dip_review a1_westerplatte_show_of_force a1_1934_german_polish_pact a1_soviet_pact_extension
a1_renounce_minorities_treaty a1_franco_polish_alliance_audit a1_romanian_bridgehead_accord a1_third_europe_sketch
a2_vilnius_ultimatum_1938
""".split()]

ENG_FOCUSES = [f"DHGE_ENG_{name}" for name in """
imperial_crossroads macdonald_to_baldwin hoare_laval_scandal 1935_general_election anglo_german_naval_pact
king_george_v_passing george_vi_accession coronation_imperial_conference public_order_act_cable_street
chamberlain_succeeds_baldwin enter_act2_appeasement act2_downing_street_mandate eden_resignation_halifax_fm
london_economic_conference special_areas_act v220_sterling_exchange_equalisation defence_requirements_white_paper
v220_electrical_grid_expansion shadow_factories_scheme midlands_aero_engines royal_ordnance_filling_works
hore_belisha_army_reforms
invergordon_naval_pay_accord home_fleet_modernization clydeside_and_tyne_shipyards three_ocean_dilemma
singapore_main_fleet_doctrine
imperial_airways_empire_routes tizard_chain_home_radar spitfire_and_hurricane_specs dowding_fighter_command
air_raid_precautions_gasmasks
ottawa_imperial_preference leith_ross_china_mission anglo_egyptian_suez_treaty montreux_straits_convention
hong_kong_and_singapore_garrisons palestine_arab_revolt government_of_india_act_1935 anglo_irish_trade_settlement
mediterranean_lifeline_malta_gibraltar v220_east_of_suez_protectorates imperial_defence_committee_audit
""".split()]

FRA_FOCUSES = [*(f"DHGE_FRA_{name}" for name in """
valse_des_ministeres stavisky_affair_scandal herriot_radical_mediation february_sixth doumergue_national_union
barthou_eastern_locarno laval_stresa_and_soviet_pact popular_front matignon_accords_v12
spain_intervention_cabinet_split salengro_and_cagoule_crackdown popular_front_radical_split
act1_to_act2_daladier_turn daladier_bull_of_vaucluse rhineland_1936_mobilization_dilemma
little_entente_diplomatic_tour
air_france_civil_aviation franc_gold_bloc_defense tardieu_constitutional_reform_debate plan_marquet_public_works
bank_of_france_reform v220_compagnie_du_rhone paid_leave_and_rail_sncf sncaso_aviation_nationalization
paris_1937_world_exposition
maginot_lorraine_alsace_upgrade alpine_line_savoie_nice somua_and_char_b1_production belgian_neutrality_gap_crisis
extend_maginot_to_north_sea dunkerque_richelieu_navy plan_v_air_recovery
v220_franc_colonial_zone blum_viollette_algeria_bill syria_lebanon_vienot_treaty
v260_pf_conges_payes v260_pf_office_du_ble
""".split()), "DHGE_V360_FRA_feb34_1", "DHGE_V360_FRA_feb34_2", "DHGE_V360_FRA_feb34_3", "DHGE_V360_FRA_ic_1"]

ITA_FOCUSES = [f"DHGE_ITA_{name}" for name in """
grand_council_crossroads balbo_golden_exile ciano_press_ministry grandi_vs_farinacci rome_protocols_1934
brenner_pass_mobilization quirinale_king_consultations walwal_oasis_incident stresa_front_conference
de_bono_or_badoglio_horn ethiopian_war_ultimatum hoare_laval_diplomacy march_of_iron_will sanctions_gold_wedding_rings
stresa_autopsy_debate palazzo_chigi_reshuffle enter_act2_mare_nostrum act2_crossroads nova_roma ctv_spanish_crusade
anti_comintern_berlin_visit brenner_concession_anschluss
iri_creation lombardy_ansaldo_steel pontine_marshes_bonifica battaglia_del_grano nanchang_aircraft_factory
rail_electrification thaon_di_revel_finance parola_autarchia fiat_caproni_exports
impero_coloniale_audit via_balbia_highway horn_infrastructure_ports dubats_colonial_corps establish_aoi_viceroyalty
supercomando_audit baistrocchi_motorization littorio_keels_taranto sparviero_air_doctrine pariani_binary_debate
guerra_rapida_binary alpini_brenner_divisions taranto_queen_of_the_sea cavagnari_battleship_fleet
citta_dell_aria_douhet guidonia_air_lab
""".split()]

SOV_FOCUSES = [f"DHGE_SOV_{name}" for name in """
moscow_reckoning famine_grain_reckoning congress_of_victors nkvd_creation_yagoda ordzhonikidze_second_fyp
smolny_december_first zinoviev_kamenev_dossier hardline_state yagoda_moscow_trial_1 stalin_1936_constitution
yezhov_ascension_mos zhdanov_leningrad_school bukharin_rykov_show_trial red_army_officer_purge
urals_heavy_backbone v220_priority_industrial_charter magnitogorsk_chelyabinsk kaganovich_rail_arteries
dnieper_stalingrad_giants v220_mts_tractor_stations stakhanovite_productivity grain_for_machine_tools
kuzbass_coal_combine third_fyp_defense_pivot
red_army_doctrine_crossroads voroshilov_old_guard kiev_maneuvers_vdv stalin_line_fortifications red_airforce_alksnis
v220_transpolar_aviation_heroism
narkomindel_crossroads franco_czech_pacts operation_x_spain cer_manchukuo_sale far_east_fortress_belt
sino_soviet_rapprochement operation_z_air_volunteers ganxin_weapons_credit lake_khasan_1786_clash
""".split()]

USA_FOCUSES = [*(f"DHGE_USA_{name}" for name in """
emergency_banking_act abandon_gold_standard_v13 nra_blue_eagle_v13 tva_hydroelectric_authority
v230_securities_exchange_act silver_purchase_act_1934 wpa_civil_works_corps aaa_farm_adjustment
wagner_labor_relations_act sino_us_silver_agreement social_security_act_1935 repeal_prohibition_revenue
fair_labor_standards_prep federal_art_writers_project rural_electrification_drive morgenthau_stabilization_fund
dust_bowl_conservation
vinson_trammell_naval_act v230_bureau_of_ships_expansion coast_guard_harbor_forts second_vinson_naval_act_1938
maritime_commission_1936 army_air_corps_baker_board b17_prototype_trials
good_neighbor_hemisphere export_import_bank tydings_mcduffie_philippines reciprocity_trade_pacts
v230_puerto_rico_relief_act pan_american_buenos_aires pacific_atoll_airfields macarthur_phi_ten_year_plan
disaster_strikes_twice fireside_chats_mandate black_monday_court_strikes v230_congress_emergency_session
kingfish_share_wealth_clubs father_coughlin_radio_league bonus_army_and_labor_strikes neutrality_act_1935_arms_ban
1936_constitutional_reckoning nye_munitions_control_board radical_newdeal second_new_deal_housing
fdr_1937_inaugural_bridge act2_second_term_storm judicial_procedures_reform_bill switch_in_time_compromise
neutrality_tier2_1937_cash_carry panay_incident_protest v230_quarantine_speech_doctrine 1937_recession_stimulus
fair_labor_standards_1938 embargo_tier1_moral_ban hatch_poll_tax_debate
""".split()), "DHGE_V360_USA_bplot_1", "DHGE_V360_USA_bplot_2"]

# History by September 1938, but their prerequisite was not: marked alone, or their old events would still run.
MARKED_WITHOUT_PREREQUISITE = {
    "DHGE_hist_neutral_trade_agreements",  # New Plan of 1934; follows the deals of the Foreign Office, a road Germany did not take
    "DHGE_FRA_plan_v_air_recovery",  # March 1938; follows the D.520, first flown on 2 October 1938
    "DHGE_SOV_v220_transpolar_aviation_heroism",  # flights of 1937; follow Smushkevich as air chief, 1939
}

# Domestic faction -> (influence, loyalty). Estimates: army first, party second, the churches weak and hostile.
GER_FACTIONS = {
    19: (32, 45),  # Wehrmacht
    29: (24, 80),  # NSDAP
    17: (14, 85),  # SS
    30: (12, 45),  # state
    31: (12, 60),  # industry
    36: (6, 25),  # churches
}


def block(key: str, *lines: str) -> list[str]:
    return [f"{key} = {{", *(f"\t{line}" for line in lines), "}"]


def politics(party: str, *, last: str | None = None, months: int | None = None, elections: bool = False) -> list[str]:
    lines = [f"ruling_party = {party}"]
    if last is not None:
        lines.append(f'last_election = "{last}"')
    if months is not None:
        lines.append(f"election_frequency = {months}")
    lines.append(f"elections_allowed = {'yes' if elections else 'no'}")
    return block("set_politics", *lines)


def popularities(**shares: int) -> list[str]:
    return block("set_popularities", *(f"{party} = {share}" for party, share in shares.items()))


def cabinet(out: str, new: str) -> list[str]:
    """Old ministers leave first: a deputy's on_remove clears the variable that the new one's on_add sets."""
    lines = block("remove_ideas", *out.split()) if out else []
    return [*lines, *(block("add_ideas", *new.split()) if new else [])]


def new_leader(character: str, ideology: str, traits: str, desc: str | None = None) -> list[str]:
    """For a character without a leader role of this ideology in the character files."""
    return block(
        "add_country_leader_role",
        f"character = {character}",
        "promote_leader = yes",
        *block(
            "country_leader",
            f"ideology = {ideology}",
            *([f"desc = {desc}"] if desc else []),
            *block("traits", *traits.split()),
        ),
    )


def promote(character: str, ideology: str) -> list[str]:
    return [f"promote_character = {{ character = {character} ideology = {ideology} }}"]


def created_leader(name: str, picture: str, ideology: str, traits: str) -> list[str]:
    """For a person who is no character of the mod; the name is a localisation key."""
    return block("create_country_leader", f"name = {name}", f"picture = {picture}", f"ideology = {ideology}",
                 *block("traits", *traits.split()))


def party_name(ideology: str, name: str, long_name: str) -> list[str]:
    return block("set_party_name", f"ideology = {ideology}", f"long_name = {long_name}", f"name = {name}")


def technologies(names: Iterable[str]) -> list[str]:
    return block("set_technology", *(f"{name} = 1" for name in names))


def done(focuses: Iterable[str]) -> list[str]:
    return [f"unlock_national_focus = {focus}" for focus in focuses]


def variables(**values: float) -> list[str]:
    return [f"set_variable = {{ {name} = {value} }}" for name, value in values.items()]


def flags(names: str) -> list[str]:
    return [f"set_country_flag = {name}" for name in names.split()]


def recruit(names: str) -> list[str]:
    return [f"recruit_character = {name}" for name in names.split()]


def retire(names: str) -> list[str]:
    return [f"retire_character = {name}" for name in names.split()]


def unemployment(share: float) -> list[str]:
    return [*variables(current_unemployment=share), "update_unemployment_modifier = yes"]


def base_opinion(tag: str) -> list[str]:
    return [f"set_stability = {BASE_STABILITY[tag]}", f"set_war_support = {BASE_WAR_SUPPORT[tag]}"]


def relation(tag: str, kind: str, active: bool = True) -> list[str]:
    return [f"diplomatic_relation = {{ country = {tag} relation = {kind} active = {'yes' if active else 'no'} }}"]


def autonomy(tag: str, state: str, freedom: float | None = None) -> list[str]:
    level = "" if freedom is None else f" freedom_level = {freedom}"
    return [f"set_autonomy = {{ target = {tag} autonomous_state = AUTONOMY_{state}{level} }}"]


def _germany() -> list[str]:
    lines = [
        "drop_cosmetic_tag = yes",
        "country_lock_all_division_template = no",
        *politics("fascist"),
        *popularities(fascist=88, authoritarian=6, democratic=2, socialist=3, communist=1),
        *party_name("fascist", "GER_fascist_party", "GER_fascist_party_long"),
        *party_name("authoritarian", "GER_authoritarian_party_Wehrmacht", "GER_authoritarian_party_Wehrmacht_long"),
        *(line for ideology in ("democratic", "socialist", "communist") for line in party_name(
            ideology, f"GER_{ideology}_party_sympathizers", f"GER_{ideology}_party_sympathizers_long")),
        *promote("GER_Adolf_Hitler", "national_socialism"),
        "remove_country_leader_trait = POSITION_Reichskanzler",
        "add_country_leader_trait = POSITION_Fuhrer",
        *cabinet(
            """GER_Kurt_von_Schleicher_Deputy GER_Konstantin_von_Neurath_FM GER_Hermann_Warmbold_AM GER_Franz_Bracht_MoS
            GER_Konrad_Patzig_HoI GER_Werner_von_Blomberg_CoStaff GER_Kurt_von_Hammerstein_Equord_CoArmy
            GER_A_State_Within_a_State GER_The_Weimar_Era GER_Destroyed_German_Spirit GER_Treaty_of_Versailles
            GER_Sino_German_Cooperation generic_unemployment_idea""",
            """GER_Rudolf_Hess_Deputy GER_Joachim_von_Ribbentrop_FM GER_Walther_Funk_AM GER_Wilhelm_Frick_MoS
            GER_Wilhelm_Canaris_HoI GER_Wilhelm_Keitel_CoStaff GER_Walther_von_Brauchitsch_CoArmy
            GER_Hermann_Goring_CoAir""",
        ),
        *block(
            "add_ideas",
            *"""totalitarian_system interventionism mixed_economy law_limited_exports law_partial_mobilisation
            two_year_service GER_The_Hitler_Generation GER_Gestapo_2 GER_Great_General_Staff_OKW GER_Racial_Theories
            GER_Welfare_For_The_German_People GER_Anglo_German_Naval_Agreement""".split(),
        ),
        *retire("""GER_Paul_von_Hindenburg GER_Kurt_von_Schleicher GER_Werner_von_Blomberg"""),
        *variables(unemployment=0),
        *unemployment(0),
        *base_opinion("GER"),
        *flags("Remilitarize_the_Rhineland GER_Fuhrerprinzip"),
        "set_global_flag = Anschluss",
        "set_global_flag = Anti_Comintern_Pact",
        "clear_array = active_factions_array",
    ]
    for faction, (influence, loyalty) in GER_FACTIONS.items():
        lines += variables(**{f"faction_influence_{faction}": influence, f"faction_loyalty_{faction}": loyalty})
        lines += [f"set_temp_variable = {{ faction_id = {faction} }}", "add_active_faction = yes"]
    return [
        *lines,
        *technologies(GER_TECHS),
        *done(GER_FOCUSES),
        *variables(
            GER_Reichswerke_local_resources_factor=0,
            GER_Reichswerke_industrial_capacity_factory=0,
            GER_Reichswerke_Upkeep_factor=0,
        ),
        "add_dynamic_modifier = { modifier = GER_Reichswerke_Hermann_Goering }",
        *relation("POL", "non_aggression_pact"),
    ]


def _czechoslovakia() -> list[str]:
    return [
        *politics("democratic", last="1935.5.19", months=60, elections=True),
        *popularities(fascist=11, authoritarian=8, democratic=62, socialist=9, communist=10),
        *new_leader("CZE_Edvard_Benes", "social_conservatism",
                    "POSITION_President SUBIDEOLOGY_Social_Conservatism L_Pig_Headed_Isolationist"),
        *retire("CZE_Tomas_Masaryk"),
        # Elias led the V Corps and Ingr the III Corps: they are generals here, their two offices stay empty.
        *recruit("DHGE_CZE_Kamil_Krofta DHGE_CZE_Alois_Elias DHGE_CZE_Ludvik_Krejci DHGE_CZE_Sergej_Ingr"),
        *cabinet(
            "CZE_Jan_Malypetr_Deputy CZE_French_Bunker_Expertise",
            "CZE_Jan_Syrovy_Deputy DHGE_CZE_Krofta_FM DHGE_CZE_Krejci_CoStaff",
        ),
        *block(
            "add_ideas",
            *"""law_war_economy law_service_by_requirement CZE_Reditelstvi_Opevnovacich_Praci DHGE_CZE_spirit_benes
            DHGE_CZE_spirit_skoda_1 DHGE_CZE_spirit_fort_1 DHGE_CZE_spirit_dip_1
            DHGE_CZE_v250_spirit_sos_border_guards""".split(),
        ),
        # With the 150000 of 1933 this stands for the called-up men that are not part of a division: an estimate.
        "add_manpower = 250000",
        "add_timed_idea = { idea = DHGE_CZE_spirit_48h_mobilization days = 365 }",
        *unemployment(0.08),
        *base_opinion("CZE"),
        *flags("DHGE_CZE_sudeten_crisis_active DHGE_CZE_path_benes_active DHGE_CZE_v250_wartime_open"),
        *variables(
            DHGE_CZE_sudeten_unrest=60, DHGE_CZE_slovak_tension=2, DHGE_CZE_allied_pledge=55,
            DHGE_cze_fort_build=0.19, DHGE_cze_fort_def=0.08, DHGE_cze_fort_digin=0.04, DHGE_cze_fort_reinf=0.03,
            DHGE_cze_fort_supply=-0.02, DHGE_cze_fort_morale=0.04,
            DHGE_cze_ind_ic=0.06, DHGE_cze_ind_eff=0.03, DHGE_cze_ind_arms=0.08, DHGE_cze_ind_res=0.02,
            DHGE_cze_ind_cg=-0.03, DHGE_cze_ind_rsc=0.06,
        ),
        "add_dynamic_modifier = { modifier = DHGE_dyn_CZE_border_fortress }",
        "add_dynamic_modifier = { modifier = DHGE_dyn_CZE_skoda_mobilization }",
        *technologies(CZE_TECHS),
        *done(CZE_FOCUSES),
    ]


def _poland() -> list[str]:
    return [
        # 38 months from the Sejm election of 1935 lead to the one of November 1938.
        *politics("authoritarian", last="1935.9.8", months=38, elections=True),
        *popularities(fascist=9, authoritarian=55, democratic=22, socialist=11, communist=3),
        *party_name("authoritarian", "POL_authoritarian_SANA_party", "POL_authoritarian_SANA_OZN_party_long"),
        *party_name("democratic", "POL_democratic_FM_party", "POL_democratic_FM_party_long"),
        # The marshal holds the state, so the seat Chief_of_Army stays empty: he cannot lead and serve at once.
        *block(
            "set_portraits",
            "character = POL_Edward_Rydz_Smigly",
            *block("civilian", 'large = "GFX_P_POL_Edward_Rydz_Smigly_0"', 'small = "GFX_idea_Edward_Smigly_Rydz"'),
        ),
        *new_leader("POL_Edward_Rydz_Smigly", "authoritarian_conservatism",
                    "POSITION_Marshal SUBIDEOLOGY_Authoritarian_Conservatism"),
        *cabinet(
            """POL_Jozef_Pilsudski_CoArmy POL_Jan_Pilsudski_AM POL_Bronislaw_Pieracki_MoS POL_Janusz_Gasiorowski_CoStaff
            POL_Jozef_Unrug_CoNavy POL_May_Coup POL_Embers_of_Industry""",
            """POL_Eugeniusz_Kwiatkowski_AM POL_Felicjan_Slawoj_Skladkowski_MoS POL_Waclaw_Stachiewicz_CoStaff
            POL_Jerzy_Swirski_CoNavy""",
        ),
        *block(
            "add_ideas",
            *"""law_early_mobilisation two_year_service
            DHGE_POL_spirit_cop_2 DHGE_POL_spirit_army_1 DHGE_POL_spirit_sanation DHGE_POL_spirit_dip_2
            DHGE_POL_v13_gdynia_corridor_trade DHGE_POL_v13_sepewe_exports DHGE_POL_v13_enigma_cipher_bureau
            DHGE_POL_v13_pzl_air_doctrine DHGE_POL_v13_kop_border_shield DHGE_POL_v13_equidistant_diplomacy
            DHGE_POL_v13_april_constitution DHGE_POL_v13_ozon_mobilization""".split(),
        ),
        *retire("POL_Jozef_Pilsudski POL_Bronislaw_Pieracki"),
        *unemployment(0.25),
        *base_opinion("POL"),
        *flags("""DHGE_POL_enigma_team_active DHGE_POL_path_sanation_active DHGE_POL_april_const_passed
        DHGE_POL_act2_entered DHGE_POL_ozon_founded"""),
        *variables(DHGE_pol_sanation_unity=71, DHGE_pol_cop_progress=75, DHGE_pol_enigma_stage=1),
        *technologies(POL_TECHS),
        # The tree is reloaded on startup and forgets its focuses; see startup_focuses().
        *relation("DNZ", "docking_rights"),
    ]


def _western_europe() -> dict[str, list[str]]:
    return {
        "ENG": [
            *politics("democratic", last="1935.11.14", months=48, elections=True),
            *new_leader("ENG_Neville_Chamberlain", "social_conservatism",
                        "POSITION_Prime_Minister SUBIDEOLOGY_Social_Conservatism L_The_Pacifier",
                        "ENG_Neville_Chamberlain_desc"),
            *cabinet(
                """ENG_George_V_Deputy ENG_John_Simon_FM ENG_Neville_Chamberlain_AM ENG_John_Gilmour_MoS
                ENG_Archibald_Montgomery_Massingberd_CoStaff ENG_Archibald_Montgomery_Massingberd_CoArmy
                ENG_John_Salmond_CoAir ENG_Ernle_Chatfield_CoNavy
                ENG_World_War_One_Reparations ENG_Anglo_Irish_Trade_War_1""",
                # Backhouse followed Chatfield on 7 September 1938; the mod has no such character, the seat stays empty.
                """ENG_George_VI_Deputy ENG_Lord_Halifax_FM ENG_John_Simon_AM ENG_Samuel_Hoare_MoS
                ENG_Lord_John_Gort_CoStaff ENG_Cyril_Newall_CoAir DHGE_ENG_chamberlain_rearm_balance""",
            ),
            *flags("DHGE_ENG_act2_active DHGE_ENG_path_historical"),
            *retire("ENG_Ramsay_MacDonald ENG_George_V"),
            "end_puppet = IRE",
        ],
        "IRE": [
            *politics("democratic", last="1938.6.17", months=48, elections=True),
            "remove_country_leader_trait = POSITION_President",
            "add_country_leader_trait = POSITION_Taoiseach",
            *cabinet("IRE_Domhnall_Ua_Buachalla_Deputy IRE_Anglo_Irish_Trade_War_1", "IRE_Douglas_Hyde_Deputy"),
        ],
        "RAJ": [
            *new_leader("RAJ_Victor_Hope", "colonial_administration",
                        "POSITION_Viceroy SUBIDEOLOGY_Colonial_Administration L_Ruthless_Powermonger"),
            *cabinet("RAJ_George_V_Deputy", "RAJ_George_VI_Deputy"),
            *retire("RAJ_Freeman_Freeman_Thomas RAJ_George_V"),
        ],
        "FRA": [
            *politics("democratic", last="1936.5.3", months=48, elections=True),
            *new_leader("FRA_Edouard_Daladier", "social_liberalism",
                        "POSITION_President_du_Conseil SUBIDEOLOGY_Social_Liberalism L_Le_Taureau_de_Vaucluse",
                        "FRA_Edouard_Daladier_desc"),
            *cabinet(
                """FRA_Joseph_Paul_Boncour_FM FRA_Georges_Bonnet_AM FRA_Camille_Chautemps_MoS FRA_Joseph_Paganon_HoI
                FRA_Victor_Denain_CoAir FRA_Multitude_of_Aircraft_Manufacturers FRA_La_Der_des_Ders""",
                # De Monzie (public works) stands in for the finance minister Marchandeau, who has no such role in the mod.
                """FRA_Georges_Bonnet_FM FRA_Anatole_de_Monzie_AM FRA_Albert_Sarraut_MoS FRA_Joseph_Vuillemin_CoAir
                two_year_service DHGE_FRA_matignon_v12_idea FRA_La_Der_des_Ders_2""",
            ),
            # With the first stage of La Der des Ders (-0.5) even a full base would show less than the 0.25 of the design.
            *base_opinion("FRA"),
            # The last flag closes the decisions of the Popular Front, which had ended in April 1938.
            *flags("""Daladier_Appointed DHGE_FRA_act2_active DHGE_FRA_path_historical DHGE_crisis_fra_1934_february_defused
            DHGE_crisis_fra_1936_rearm_defused DHGE_bf_FRA_The_End_of_the_Ruling_Party"""),
            *relation("SAR", "guarantee", active=False),
            *autonomy("VIN", "Colony", 0.35),
        ],
        "BEL": [
            # Held on 24 May 1936. The date here makes the next one due on 2 April 1939, when it was held.
            *politics("democratic", last="1936.4.2", months=36, elections=True),
            *party_name("democratic", "DHGE_s38_BEL_labour_party", "DHGE_s38_BEL_labour_party_long"),
            # The mod has no picture of Spaak; its own Spaak uses this one too.
            *created_leader("DHGE_BEL_Paul_Henri_Spaak", "GFX_P_BEL_Charles_de_Broqueville_0", "social_democracy",
                            "POSITION_Prime_Minister SUBIDEOLOGY_Social_Democracy"),
            *cabinet("BEL_Albert_I_Deputy", "BEL_Leopold_III_Deputy"),
            *retire("BEL_Albert_I"),
        ],
        "HOL": [
            *politics("democratic", last="1937.5.26", months=48, elections=True),
            *party_name("democratic", "HOL_democratic_party_ARP", "HOL_democratic_party_ARP_long"),
            *new_leader("HOL_Hendrikus_Colijn", "social_conservatism",
                        "POSITION_Prime_Minister SUBIDEOLOGY_Social_Conservatism"),
        ],
        # Dupong has governed since November 1937, but the mod has no such character: Bech stays.
        "LUX": politics("democratic", last="1937.6.6", months=36, elections=True),
        "SWI": [
            # Elected each December for the next year; due on 1 January, when the new president takes office.
            *politics("democratic", last="1938.1.1", months=12, elections=True),
            *party_name("democratic", "SWI_democratic_party", "SWI_democratic_party_long"),
            *new_leader("SWI_Johannes_Baumann", "classical_liberalism",
                        "POSITION_President SUBIDEOLOGY_Classical_Liberalism"),
        ],
        "LIE": [
            "set_cosmetic_tag = LIE_1937",
            *new_leader("LIE_Franz_Josef_II", "monarchism", "POSITION_Prince SUBIDEOLOGY_Monarchism"),
            *retire("LIE_Franz_I"),
        ],
    }


def _northern_europe() -> dict[str, list[str]]:
    return {
        "NOR": [
            *politics("democratic", last="1936.10.19", months=36, elections=True),
            *new_leader("NOR_Johan_Nygaardsvold", "social_democracy",
                        "POSITION_Prime_Minister SUBIDEOLOGY_Social_Democracy L_Ambitious_Union_Boss"),
        ],
        "SWE": politics("democratic", last="1936.9.20", months=48, elections=True),
        "ICE": [
            *politics("democratic", last="1937.6.20", months=36, elections=True),
            *new_leader("ICE_Hermann_Jonasson", "social_liberalism",
                        "POSITION_Prime_Minister SUBIDEOLOGY_Social_Liberalism"),
        ],
        "FIN": [
            *politics("democratic", last="1937.2.15", months=36, elections=True),
            *party_name("democratic", "FIN_democratic_party_ML", "FIN_democratic_party_ML_long"),
            *new_leader("FIN_Kyosti_Kallio", "social_liberalism",
                        "POSITION_President SUBIDEOLOGY_Social_Liberalism"),
            *cabinet("FIN_Toivo_Mikael_Kivimaki_Deputy", "FIN_Aimo_Cajander_Deputy"),
        ],
        "EST": [
            "remove_country_leader_trait = POSITION_State_Elder",
            "add_country_leader_trait = POSITION_President",
            *cabinet("", "EST_Kaarel_Eenpalu_Deputy"),
        ],
        "LAT": [
            *party_name("authoritarian", "LAT_authoritarian_party", "LAT_authoritarian_party_long"),
            *new_leader("LAT_Karlis_Ulmanis", "authoritarian_conservatism",
                        "POSITION_President SUBIDEOLOGY_Authoritarian_Conservatism L_PowerHungry_Demagogue"),
            *cabinet("LAT_Margers_Skujenieks_Deputy", ""),
            *retire("LAT_Alberts_Kviesis"),
        ],
        "LIT": [
            *promote("LIT_Antanas_Smetona", "authoritarian_conservatism"),
            *cabinet("LIT_Juozas_Tubelis_Deputy", "LIT_Vladas_Mironas_Deputy"),
        ],
        "DNZ": [
            *politics("fascist", last="1935.4.7", months=48, elections=True),
            *popularities(fascist=78, authoritarian=4, democratic=14, socialist=3, communist=1),
            *new_leader("DNZ_Arthur_Greiser", "national_socialism",
                        "POSITION_Senate_President SUBIDEOLOGY_National_Socialism L_PowerHungry_Demagogue"),
            *cabinet("DNZ_Helmer_Rosting_Deputy",
                     "DNZ_Carl_Jakob_Burckhardt_Deputy DNZ_Julius_Hoppenrath_AM repressive_system"),
        ],
    }


def _southern_europe_and_ussr() -> dict[str, list[str]]:
    return {
        "ITA": [
            *promote("ITA_Benito_Mussolini", "fascism"),
            *cabinet("ITA_Guido_Jung_AM", "ITA_Paolo_Thaon_di_Revel_AM DHGE_ITA_mediterranean_fuel_crisis"),
            *flags("DHGE_ITA_act2_active DHGE_ITA_novaroma_active"),
            # With the Stresa focus marked, a cohesion of 0 would run "the Stresa front has collapsed" (ITA_Stresa_Front.7),
            # and the flag of that event reopens the provocation of Ethiopia.
            *variables(ITA_Stresa_Front_Cohesion=1),
            *relation("AUS", "guarantee", active=False),
        ],
        "SOV": [
            *promote("SOV_Iosif_Stalin", "stalinism"),
            *cabinet(
                """SOV_Vyacheslav_Menzhinsky_MoS SOV_Hryhoriy_Hrynko_AM SOV_Yan_K_Berzin_HoI SOV_Alexander_Yegorov_CoStaff
                SOV_Vladimir_Orlov_CoNavy SOV_Yakov_Alksnis_CoAir""",
                """SOV_Nikolai_Yezhov_MoS SOV_Arseny_Zverev_AM SOV_Semyon_Gendin_HoI SOV_Boris_Shaposhnikov_CoStaff
                SOV_Mikhail_Frinovsky_CoNavy SOV_Aleksandr_Loktionov_CoAir
                DHGE_sov_nkvd_yezhov_terror DHGE_sov_litvinov_collective_security DHGE_sov_voroshilov_cavalry_guard""",
            ),
            # The first flag opens the Stalin branch. The last three finish the mission of the 1937 election at once.
            *flags("""DHGE_sov_path_stalin DHGE_SOV_hardline_chosen DHGE_sov_kirov_watershed_reached DHGE_sov_yezhov_in_power
            DHGE_sov_ordzhonikidze_dead DHGE_sov_red_army_purged DHGE_legacy_SOV_Total_Party_Censorship
            DHGE_legacy_SOV_Arrest_Political_Enemies DHGE_legacy_SOV_The_Moscow_Trials"""),
            *retire("SOV_Vyacheslav_Menzhinsky"),
        ],
        "HUN": [
            *promote("HUN_Miklos_Horthy", "authoritarian_conservatism"),
            *cabinet("HUN_Gyula_Gombos_Deputy", "HUN_Bela_Imredy_Deputy"),
            *retire("HUN_Gyula_Gombos"),
        ],
        "ROM": [
            *politics("authoritarian"),
            *popularities(fascist=10, authoritarian=78, democratic=12),
            *cabinet("ROM_Carol_II_Deputy", ""),
            *promote("ROM_Carol_II", "monarchism"),
        ],
        "YUG": [
            *popularities(fascist=1, authoritarian=62, democratic=37),
            *new_leader("YUG_Milan_Stojadinovic", "monarchism", "POSITION_Prime_Minister SUBIDEOLOGY_Monarchism"),
            *cabinet("YUG_Aleksandar_I_Deputy", "YUG_Pavle_Karadordevic_Deputy"),
            *retire("YUG_Aleksandar_I"),
        ],
        "BUL": cabinet("BUL_Nikola_Mushanov_Deputy", "BUL_Georgi_Kyoseivanov_Deputy"),
        "GRE": [
            "set_cosmetic_tag = GRE_Monarchy",
            *politics("authoritarian"),
            *popularities(fascist=5, authoritarian=60, democratic=25, communist=10),
            *promote("GRE_Ioannis_Metaxas", "authoritarian_conservatism"),
            *cabinet("GRE_Alexandros_Zaimis_Deputy", "GRE_Georgios_II_Deputy"),
        ],
        # Spain keeps the state of 1933; only its election must not be overdue.
        "SPA": politics("democratic", last="1936.2.16", months=36, elections=True),
        "TUR": cabinet("TUR_Ismet_Inonu_Deputy", "TUR_Celal_Bayar_Deputy"),
    }


def _overseas() -> dict[str, list[str]]:
    """Governments and last elections: with the dates of 1933 their overdue elections would all run at once."""
    return {
        "USA": [
            *politics("democratic", last="1936.11.3", months=48, elections=True),
            *new_leader("USA_Franklin_D_Roosevelt", "social_liberalism",
                        "POSITION_President SUBIDEOLOGY_Social_Liberalism", "USA_Franklin_D_Roosevelt_desc"),
            *cabinet(
                """USA_Charles_Curtis_Deputy USA_Henry_L_Stimson_FM USA_Ogden_L_Mills_AM USA_Ray_Lymon_Wilbur_MoS
                USA_Douglas_MacArthur_CoArmy USA_William_V_Pratt_CoNavy USA_Benjamin_Foulois_CoAir
                USA_the_Noble_Experiment USA_The_Lochner_Era USA_The_Great_Depression""",
                # Arnold led the Air Corps from 22 September 1938, the day after Westover's death; appointed on the 29th.
                """USA_John_Nance_Garner_Deputy USA_Cordell_Hull_FM USA_Henry_Morgenthau_AM USA_Harold_Ickes_MoS
                USA_Malin_Craig_CoArmy USA_William_D_Leahy_CoNavy USA_Henry_H_Arnold_CoAir
                DHGE_USA_v13_neutrality_tier2_cash_carry DHGE_USA_v13_social_security_compact""",
            ),
            # act2_active closes the decisions that prepare the election of 1936. The last three finish the mission of the
            # good neighbour policy at once, which would otherwise cost relations with all of Latin America.
            *flags("""DHGE_USA_act2_active DHGE_USA_newdeal_active DHGE_USA_perkins_cabinet DHGE_USA_neutrality_tier2
            DHGE_USA_silver_purchase_enacted DHGE_USA_embargo_tier1_done
            USA_Withdrawed_From_Haiti USA_Ended_the_Platt_Amendment USA_Montevideo_Convention"""),
            # Otherwise the business plot of 1933 gets its super event in the first month (DHGE_v380_superevents_on_actions).
            "set_global_flag = DHGE_se_87_fired",
            # The generals that USA_Generals_Promotions.1 to .4 retire. DHGE_zz_s38_world_on_actions.txt unlocks the ones they
            # promote who still served; Fiske, Lytle Brown and Butner were promoted and gone again.
            *retire("""USA_Edwin_B_Winans USA_Briant_H_Wells USA_Harold_Benjamin_Fiske USA_Preston_Brown USA_Dennis_E_Nolan
            USA_Frank_Parker USA_Johnson_Hagood USA_Lytle_Brown USA_Henry_W_Butner"""),
        ],
        "MEX": [
            *politics("authoritarian", last="1934.7.1", months=72, elections=True),
            *party_name("authoritarian", "DHGE_s38_MEX_prm", "DHGE_s38_MEX_prm_long"),  # renamed in March 1938
            # The character file only gives the field marshal a portrait.
            *block(
                "set_portraits",
                "character = MEX_Lazaro_Cardenas",
                *block("civilian", 'large = "GFX_P_MEX_Lazaro_Cardenas_0"'),
            ),
            *new_leader("MEX_Lazaro_Cardenas", "authoritarian_conservatism",
                        "POSITION_President SUBIDEOLOGY_Authoritarian_Conservatism L_Die_Hard_Reformer"),
            *cabinet("MEX_Plutarco_Elias_Calles_Deputy MEX_Callistas", ""),
            # Calles has been in exile since April 1936.
            *retire("MEX_Plutarco_Elias_Calles"),
        ],
        "COS": [
            *politics("democratic", last="1936.2.9", months=48, elections=True),
            *created_leader("DHGE_s38_COS_Leon_Cortes_Castro", "GFX_P_COS_Leon_Cortes_Castro_0", "social_liberalism",
                            "POSITION_President SUBIDEOLOGY_Social_Liberalism"),
        ],
        "HON": politics("authoritarian", last="1936.1.26", months=48, elections=True),
        "PAN": [
            *politics("democratic", last="1936.6.7", months=48, elections=True),
            *party_name("democratic", "PAN_democratic_party_1936", "PAN_democratic_party_1936_long"),
            *created_leader("DHGE_s38_PAN_Juan_Demostenes_Arosemena", "GFX_P_PAN_Vacant_0", "social_liberalism",
                            "POSITION_President SUBIDEOLOGY_Social_Liberalism"),
        ],
        "DOM": politics("authoritarian", last="1938.5.16", months=48, elections=True),
        "COL": [
            *politics("democratic", last="1938.5.1", months=48, elections=True),
            # Not a role on the mod's character: that would put him into the portrait tables of every start.
            *created_leader("DHGE_v280_COL_Eduardo_Santos", "GFX_P_COL_Eduardo_Santos_0", "social_liberalism",
                            "POSITION_President SUBIDEOLOGY_Social_Liberalism"),
            # Otherwise the president could be hired as his own foreign minister.
            "remove_advisor_role = { character = DHGE_v280_COL_Eduardo_Santos slot = Foreign_Minister }",
            *retire("COL_Enrique_Olaya_Herrera"),
        ],
        "URG": [
            *politics("democratic", last="1938.3.27", months=48, elections=True),
            *created_leader("DHGE_s38_URG_Alfredo_Baldomir", "GFX_P_URG_Alfredo_Baldomir_0", "social_liberalism",
                            "POSITION_President SUBIDEOLOGY_Social_Liberalism"),
        ],
        "PRU": [
            # The election of October 1936 was annulled and the term prolonged to the one of October 1939.
            *politics("authoritarian", last="1936.10.11", months=36, elections=True),
            *popularities(fascist=1, authoritarian=50, democratic=44, socialist=5),
            *promote("PRU_Oscar_R_Benavides", "military_dictatorship"),
            *retire("PRU_Luis_Miguel_Sanchez_Cerro"),
        ],
        # The governors of 1933 had left the dominions by 1937. The mod only has the new one of South Africa; the other
        # seats stay empty.
        "CAN": [
            # Held on 14 October 1935. The date here makes the next one due on 26 March 1940, when it was held.
            *politics("democratic", last="1935.3.26", months=60, elections=True),
            *party_name("democratic", "DHGE_s38_CAN_liberal_party", "DHGE_s38_CAN_liberal_party_long"),
            *recruit("DHGE_CAN_William_Lyon_Mackenzie_King"),
            *promote("DHGE_CAN_William_Lyon_Mackenzie_King", "social_liberalism"),
            *cabinet("CAN_Vere_Ponsonby_Deputy", ""),
            *retire("CAN_Vere_Ponsonby"),
        ],
        "NZL": [
            # Held on 27 November 1935. The date here makes the next one due on 15 October 1938, when it was held.
            *politics("democratic", last="1935.10.15", months=36, elections=True),
            *party_name("democratic", "NZL_democratic_party_Labour", "NZL_democratic_party_Labour_long"),
            *new_leader("NZL_Michael_Joseph_Savage", "social_democracy",
                        "POSITION_Prime_Minister SUBIDEOLOGY_Social_Democracy"),
            *cabinet("NZL_Charles_Bathurst_Deputy", ""),
            *retire("NZL_Charles_Bathurst"),
        ],
        "SAF": [
            *politics("democratic", last="1938.5.18", months=60, elections=True),
            # Startup creates Duncan, the governor-general since 1937; the flag lets the player appoint him.
            *flags("DHGE_SAF_cab_duncan_unlocked"),
            *cabinet("SAF_GHH_Villiers_Deputy", ""),
            *retire("SAF_GHH_Villiers"),
        ],
        "AST": [
            *politics("democratic", last="1937.10.23", months=36, elections=True),
            *cabinet("AST_Isaac_Isaacs_Deputy", ""),
            *retire("AST_Isaac_Isaacs"),
        ],
        "RHD": [
            *politics("democratic", last="1934.11.7", months=60, elections=True),
            *party_name("democratic", "RHD_democratic_party_URP", "RHD_democratic_party_URP_long"),
            *new_leader("RHD_Godfrey_Huggins", "social_liberalism",
                        "POSITION_Prime_Minister SUBIDEOLOGY_Social_Liberalism"),
            *cabinet("RHD_Cecil_Hunter_Rodwell_Deputy", ""),
            *retire("RHD_Cecil_Hunter_Rodwell"),
        ],
        # The next two repeat subjects that their history files write for 1933 alone.
        "JAP": [
            *flags("anti_comintern_member"),
            *autonomy("MAN", "Imperial_Protectorate"),
        ],
        "CHI": [
            *autonomy("SHX", "Clique", 0.3),
            *autonomy("XIK", "Warlord"),
            *autonomy("QIH", "Warlord", 0.3),
            *autonomy("NXA", "Warlord", 0.3),
            *autonomy("GXC", "Warlord", 0.4),
            *autonomy("YUN", "Warlord", 0.4),
        ],
    }


class PartError(ValueError):
    """A part of the 1938 start that is missing or contradicts another one."""


def load_part(name: str) -> ModuleType:
    module = f"{__package__}.{name}" if __package__ else name
    try:
        return import_module(module)
    except ModuleNotFoundError as exc:
        if exc.name != module:
            raise
        raise PartError(f"tools/{name}.py is missing; the 1938 start cannot be built without it") from exc


def _settings(node: Node) -> Iterable[tuple]:
    """What a statement settles, so that a second part settling the same can be found."""
    key = node.key
    if key in ONCE:
        yield (key,)
    elif key in ONCE_PER:
        yield key, first_scalar(children_of(node), ONCE_PER[key])
    elif key in SETS_LEADER:
        yield ("the leader",)
    elif key in ("add_ideas", "remove_ideas"):
        ideas = [n.key or n.value for n in children_of(node)] if isinstance(node.value, list) else [node.value]
        yield from ((key, idea) for idea in ideas)
    else:
        yield key, _plain(node.value)


def _plain(value: object) -> object:
    return tuple((n.key, n.op, _plain(n.value)) for n in value) if isinstance(value, list) else value


def merged(parts: Iterable[tuple[str, Mapping[str, Sequence[str]]]]) -> dict[str, list[str]]:
    """Lines of all parts for each country, in the order of the parts."""
    bodies: dict[str, list[str]] = {}
    settled: dict[tuple, str] = {}
    problems: list[str] = []
    for part, countries in parts:
        for tag, lines in countries.items():
            if isinstance(lines, str) or not all(isinstance(line, str) for line in lines):
                raise PartError(f"{part}: the lines of {tag} are not a list of strings")
            bodies.setdefault(tag, []).extend(lines)
            for setting in {s for node in parse_text("\n".join(lines)) for s in _settings(node)}:
                first = settled.setdefault((tag, *setting), part)
                if first != part:
                    what = " ".join(str(x) for x in setting if x is not None)
                    problems.append(f"{tag}: {first} and {part} both write {what}")
    if problems:
        raise PartError("\n".join(sorted(problems)))
    return bodies


def country_bodies(new_parts: Mapping[str, Mapping[str, Sequence[str]]] | None = None) -> dict[str, str]:
    """new_parts: module name -> its bodies, for tests; without it the modules of NEW_PARTS are loaded."""
    if new_parts is None:
        new_parts = {name: load_part(name).bodies() for name in NEW_PARTS}
    own = {
        "GER": _germany(),
        "CZE": _czechoslovakia(),
        "POL": _poland(),
        **_western_europe(),
        **_northern_europe(),
        **_southern_europe_and_ussr(),
        **_overseas(),
    }
    bodies = merged([("start1938_countries", own), *new_parts.items()])
    return {tag: "\n".join(lines) + "\n" for tag, lines in bodies.items()}


def startup_focuses() -> dict[str, list[str]]:
    return {
        "POL": list(POL_FOCUSES),
        "ENG": list(ENG_FOCUSES),
        "FRA": list(FRA_FOCUSES),
        "ITA": list(ITA_FOCUSES),
        "SOV": list(SOV_FOCUSES),
        "USA": list(USA_FOCUSES),
    }


if __name__ == "__main__":
    raise SystemExit("data module; run tools/build_1938_bookmark.py")
