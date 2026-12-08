# Changelog / 更新日志

## [v4.4.0] - 2026-12-08 (Grand Overhaul — Combat/Casualty Recalibration, Support Companies & AI Template Priorities, Battalion Manpower, `v431_live` Fixes & Art-Batch C-3)

### Combat, Support Companies, Battalion Manpower & AI Overhaul (`27` Tier-1 Overrides)
- **Combat & Casualty Calibration (`DHGE_combat_defines.lua`, `DHGE_ai_defines.lua`, `LAND_Infantry_eq.txt`)**: Set `LAND_COMBAT_STR_DAMAGE_MODIFIER = 0.032`, `LAND_COMBAT_ORG_DAMAGE_MODIFIER = 0.064`, `LAND_AIR_COMBAT_STR_DAMAGE_MODIFIER = 0.018`, `EQUIPMENT_COMBAT_LOSS_FACTOR = 0.58`, `ENCIRCLED_DISBAND_MANPOWER_FACTOR = 0.15`, `GARRISON_MANPOWER_LOST_BY_ATTACK = 0.010`; raised `Small_Arms_equipment_1900..1952` `defense` to `10.5..37.0` (`def/sa >= 2.1`); tightened AI combat cancel (`24h`), `PLAN_VALUE_TO_EXECUTE = -0.05`, and `STR_UNIT_NORMAL = 0.68`.
- **Support Companies Overhaul**: Fixed `engineer` (`casualty_trickleback = 0.0` instead of `-0.01`, `manpower = 260`); boosted `field_hospital` (`casualty_trickleback = 0.34`, `experience_loss_factor = -0.18`, `manpower = 280`, `Motorized_equipment = 15`), `logistics_company` (`supply = -0.14`, `fuel = -0.08`, `manpower = 250`), `signal_company` (`initiative = 0.15`, `manpower = 200`), and `maintenance_company` (`manpower = 200`).
- **Battalion Manpower Recalibration (`104` Subunits across `26` Unit Files)**: Scaled manpower down (`infantry = 750`, `garrison/militia/bicycle = 550`, `motorized = 850`, `mechanized = 900`, `armor = 480..520`) while keeping every subunit's `max_strength` HP 100% unchanged.
- **AI Template & Production Priority (`14` `ai_templates/*.txt`, `LAND_Support_Companies.txt`, `DHGE_v440_support_ai.txt`)**: Updated `174/185` `support` blocks so AI reliably fields `engineer` (`179/185`), `logistics_company` (`176/185`), `field_hospital` (`171/185`), `signal_company` (`171/185`), and `maintenance_company` (`87/185`) (`<= 8` slots, `0` duplicate `DIV_HQ`), boosted Hospital/Maintenance/HQ research weights, and enforced AI factory floors on `support_equipment` & `Motorized_equipment`.

### `v431_live` Full P0–P3 Fixes (`1933-01 -> 1942-01-12`, `0 CTD`, `0` Script Errors) & `Art-Batch C-3` (`19/19` Portraits + Patch 99)
- **P0-1 China & Warlord Endurance (without weakening JAP offense) + `WJW`**: Boosted `DHGE_CHI_mountain_interior_defense` (including `NEA`/`XIJ`) and `DHGE_v440_chi_protracted_defense` (`sp > 0.25`, `605`/`863`), boosted `DHGE_PRC_guerrilla_resistance`, added 180-day `CHI` reserve mobilization (`DHGE_CHI_RESERVES_MOBILIZED`) + warlord rifle drops; gated historical `DHGE_v401_rel_JAP_wjw` & `DHGE_china_collab.19` via `DHGE_v440_wjw_political_ready` (no `date <` in `DHGE_v401_axis_puppets_decisions.txt`).
- **P0-2 France Phoney War & `Fall Gelb` Gate**: Added `DHGE_v440_GER_Phoney_War_Maginot_Hold` (holds Westwall until Low Countries war / May 1940), gated `DHGE_v303_GER_Fall_Gelb_Spearhead` on Benelux war in historical mode, and tuned `DHGE_v303_ger_fall_gelb_sichelschnitt` (`brk 0.36`, `spd 0.25`) so France no longer collapses through Maginot in Oct 1939.
- **P0-3 Eastern Front Southern Wing (`1941–1942`)**: Gated `DHGE_v302_GER_Case_Blue_South_Spearhead` to `date > 1942.5.1` in historical mode, added `DHGE_v440_GER_1941_Southern_Winter_Restraint` + `DHGE_v440_sov_don_volga_bulwark` to stop pre-1942 Caucasus/Stalingrad breakthroughs.
- **Wartime Neutral-Border AI Focus**: Added `AT_WAR_THREAT_FACTOR`, `ASSIGN_TANKS_TO_WAR_FRONT/NON_WAR_FRONT`, and `DHGE_v440_neutral_border_focus.txt` (`SWI, SWE, POR, IRE, TUR, AFG, TIB, NEP, BHU` `-200`) so wartime AI stops stacking divisions on strict neutral borders.
- **P1–P3 Fixes (`ETH`, `HoG`, `GRE`, `BUL`, `Zarumilla`, `SE #16/#21/#26`, `USA-MRI`, `BUL-THR`)**: Added universal liberated Axis-puppet scrubber (`DHGE_LIBERATED_TAG_CLEANED`, restoring `ETH` `authoritarian` + `ETH_Haile_Selassie`) and stopped 1-day `ETH`/`LBA` release-annex loops; fixed `DHGE_hog_and_warend.gui` (`y = 402`, `height = 20`, split `[This.leader_title_two]` / `[This.leader_name_two]`); added `DHGE_v440_gre_pindus_winter_defense` + `IGR` guard; blocked `BUL` `SOV` call-allies & added instant `on_war_relation_added` peace; added dedicated `on_monthly_PRU` 45-day `DHGE_ZARUMILLA_PEACE`; blocked peacetime `USA-MRI` & historical `BUL-THR`; accelerated `SE #26` to `on_war_relation_added` and fixed `SE #16`/`#21` triggers.
- **Art-Batch C-3 (`19/19` Portraits)**: Verified SHA-256 & integrated all `19` Public Domain portraits across `ITA`/`JAP`/`CHI`/`IND`/`BRM`/`PHI`, fixed `8` wrong/generic faces (`10` character blocks), added `10` reserve characters + EN/CN BOM localisation (`8` recruited in `ITA`/`JAP`/`CHI` history), logged provenance in `docs/HISTORICAL_PHOTO_CREDITS.txt`, and added **Patch 99** (`ITA_Dino_Grandi` & `JAP_Ugaki_Kazushige`).

## [v4.3.1] - 2026-12-08 (Hotfix Pack — `v430_live` P1–P3 Fixes, GER–East Indies Guard, 25 Art-Batch C Portraits, 5 Colonial Flags & Perf Addon Builder)

### Live-Test Hotfixes (`v430_live` 1933-01 → 1942-05-11, 0 CTD)
- **Prevent Germany from Occupying the Dutch East Indies (4 Layers)**: Removed `has_war = yes` from `DHGE_HOL_v260_continue_war_in_batavia` so Holland does not pre-annex `DEI` in September 1939; locked historical AI `HOL` to `DHGE_v260_wnord.8.b` (keeping `DEI` autonomous); added `HOL` European `on_capitulation` restoration + monthly GER/Axis East Indies controller scrubber in `DHGE_v302_autowar_sov_on_actions.txt`; blocked historical & JAP-alive AI from `DHGE_v401_rel_GER_ostindien`; and added `DHGE_v431_GER_no_east_indies` (`invade = -500`, `conquer = -200`).
- **Western Front & Balkan Axis Pacing (P1-2)**: Extended `DHGE_v303_ger_fall_gelb_sichelschnitt` (to `1940.10.1`, `+5%` breakthrough & speed) and `DHGE_v303_fra_sedan_command_shock` (to `1940.9.1`, both auto-cleared on French capitulation), and added a `date > 1941.3.1` active-Axis fallback on Balkan Axis entry.
- **Italy Armistice & JAP–GER False-Positive Fratricide Guard (P1-3)**: Upgraded **Patch 82** (`[v4.3.1 Patch 82b/c]`) to require France's fall (or `date > 1942.6.1`) and serious collapse (`sp > 0.45`, both Rome+Sicily lost, or `date > 1943.5.1`) plus a recovery check inside `ITA_Fall_of_Fascism.3`; required `ITA = { is_in_faction_with = GER NOT = { has_war_with = GER ... } }` in `DHGE_v301_asia_on_actions.txt` so post-armistice Allied Italy no longer triggers `DHGE_JAP_GER_FRATRICIDE_FIXED` loops.
- **Eastern Front Moscow Bulwark Gate (P1-4)**: Gated `DHGE_v430_sov_moscow_bulwark` to `date > 1941.10.15` AND (`surrender_progress > 0.25` OR Minsk `206` / Smolensk `242` lost), eliminating Day-1 Barbarossa stagnation.
- **P2/P3 Resolutions**: Required `GER` at war with `YUG` / holding `107`/`45` on `HUN` `VOJ`/`SER` yield checks (`P2-3`); removed `VIN = { is_subject_of = JAP }` bypasses on premature Minghao cosmetic tag (`P2-4`); added `NYO` wartime island garrisons (`647/684/646`) and `JAP` AI protect/support for `BRC` & `NYO` (`P2-5/7`); reinforced 45-day Zarumilla white peace with `on_war_relation_added` fallback & symmetric peace (`P2-6`); added `LBA`/`ERI`/`SOM` autonomy-lock & `add_autonomy_score = -300` clamping (`P2-8`); added historical Allies pre-war neutral deferral (`DEN`/`NOR`/`HOL`/`BEL`/`LUX`/`GRE`) with automatic war-entry unlock (`P2-9`); wrapped HoG badge onto wide `DHGE_hog_badge_text` (`maxWidth = 320`); folded `DHGE_jap_focus.txt` Model-B roots cleanly (`37` opening nodes, 0 overlap); fixed `RND` log `cap=7` & added quarterly `DHGE_TELEMETRY_VICHY_ARMY`.

### Visual Overhaul & Optional Performance Addon Tooling
- **Art-Batch C-1 + C-2 (`25/25` Portraits + 5 Colonial Flags)**: Integrated all `25` verified `156×210` historical portraits (`mod/interface/DHGE_v440_batch_c_portraits.gfx`, fixing `6` wrong/generic faces, adding `16` reserve characters, plus **Patches 97–98** for `Hjalmar_Schacht` & `Ernest_Bevin`) and `5` upgraded colonial opening flag sets (`DHGE_EGY_ENG`, `DHGE_PHI_USA`, `DHGE_QAT_ENG`, `DHGE_GRL_DEN`, `TWG_GOVGEN`).
- **Optional Standalone Performance Addon Stager (`tools/build_optional_perf_addon.py`)**: Stages a clean non-intrusive optional addon helper in `D:\Work\_build\dhge_optional_perf_addon\` preserving third-party `version.dll` setups and verifying exact SHA-256 digests.

## [v4.3.0] - 2026-12-08 (Pre-Release Candidate — Art-Batch D-1 + `v420_live` P1–P3 Fixes, JAP Era Focus Tree Folding, Vichy North Africa & Patches 95–96)

### Art-Batch D-1 Integration
- **196 Cabinet Advisor Portraits & 45 SGUI Frame Strips**: Integrated `196` bevel-framed `53×65` cabinet portraits (`mod/gfx/interface/ideas/Cabinet/<TAG>/`) and `45` obsidian/brass SGUI strips across `6` kits (`mod/gfx/interface/DHGE_redux/DHGE_d_*.png`, `6×6` `borderSize` preserved on `<= 28 px` strips). Registered `196` cabinet sprites in `DHGE_v430_batch_d_cabinet.gfx` (unresolved `LOK_Konstantin_Voskoboinik`, missing `Sharaf_bin_Rajeh.png`, and `8` mismatched borrowed-face cards excluded) and `45` SGUI sprites in `DHGE_v430_batch_d_sgui.gfx`. Repointed `130` character entries across mod character files (`111` mod + `19` Batch A/B) and `107` base Darkest Hour character entries via **Patch 95** (`tools/base_patches/v430_batch_d_base_cards.json`), plus **Patch 93b** (`KOR_Song_Jin_woo`).

### P1–P3 Fixes (`v420_live` 1933-01 → 1943-07-15, 0 CTD)
- **Japan Focus Tree Dynamic Era/Condition Folding (P1-1)**: Gated `DHGE_JAP_exit_london_naval_treaty_1936`, `DHGE_JAP_manchurian_five_year_blueprint`, 2.26 4-faction branches, Act 2/3/4, late tech leaves, and `v290` sub-trees with dual era/prerequisite `allow_branch` checks plus gap-free `offset = { x = -10 }` / `offset = { x = -5 }` shifts (`date < ...` vs `NOT = { date < ... }`) across all 14 Phase-1 political nodes and `8` monthly `DHGE_v430_jap_era_*` layout-dirty triggers (`1933-01-01` visible count `47`, `x = 0..28`, verified 0 collisions across 10 AST states in the offline simulator). Note: about 170 visible in the v430_live run — `allow_branch` on focuses with prerequisites did not take effect; replaced by Model-B folding in `v4.3.1`.
- **JAP–SOV Early War Guard & August Storm Gate (P1-2)**: Locked `DHGE_SOV_operation_august_storm` to active JAP/MAN war or `date > 1945.5.1` + German defeat/collapse, and closed the `DHGE_v301_asia_on_actions.txt` bypass where early `august_storm` bypassed early-war cleanup.
- **Balkan Axis Join Window & Restraint (P1-3)**: Narrowed historical join caps (`BUL < 1941.2.28`, `HUN < 1940.11.15`) to stop join/kick loops and added `DHGE_v430_BUL_Balkan_Only_Restraint`.
- **Eastern Front 1942 Moscow Hold & Case Blue Rebalance (P1-4 / P2-9 / P3-9)**: Added `DHGE_v430_sov_moscow_bulwark` + 180-day `DHGE_SOV_RESERVES_MOBILIZED` (`+250k` mp, `Small_Arms_equipment_1939` / `Artillery_equipment_1935` / `Support_equipment_1`, 6 `Strelkovaya Diviziya Reserve` divs), damped Case Blue GER/ROM/HUN/ITA north/central Russia drives, added `sov_mp_k`/`ger_mp_k` telemetry, and delayed GER `law_total_mobilisation` to `date > 1942.11.1`.
- **Vichy North Africa, Case Anton & Operation Torch (P2-5 / P2-6 / P2-7)**: Added one-shot **Armée d'Afrique** deployment (`ALG`/`MOR`/`TUN`/`AOF`) + Weygand focus garrison + `DHGE_v430_vichy_armistice_army_cap`; added **Patch 96** (`GER_Fall_Anton` `end_wars = yes`, leave faction, white peace, `Garde Mobile` garrison); strengthened Allied Operation Torch with `DHGE_v430_torch_supply_surge` + USA/ENG landing divisions.
- **P2/P3 Collaborators, Puppets & Script Fixes**: Guarded `SSJW.8/.9` & NW rallies from Japanese subjects (`P2-1`), gated `WJW` AI on holding Nanjing (`613`) + taking Wuhan (`620`)/CHI fall (`P2-2`), restricted `HKG` to `326` (`P2-3`), prioritized GER over `HUN/ROM/BUL` on `GAL/VOJ/SER/CRM` (`P2-4`), boosted `PHC`/`BRC` garrisons and fixed `VIN`/`GZ_PMC`/`BRC` `else` nesting (`P2-8`), tightened `DHGE_v20_targeted_decisions.txt` triggers (`P2-10`), added 45-day bilateral Zarumilla isolation + white peace (`P2-11`), removed duplicate `Henri_Ponsot` ideology (`P3-1`), guarded `DEI_AT_van_Starkenborgh_Stachouwer` (`P3-2`), added `242` prereq on `RMO` (`P3-3`), limited Hundred Regiments to once (`P3-4`), and enforced unconditional `MEN` division cap (`P3-6`).

## [v4.2.0] - 2026-12-08 (Live-Test Baseline — `v410_live` P1-P3 Fixes, Art-Batch A/B, Unified Cosmetic Flags & JAP Dynamic Branch Pilot)

### P1 Live-Test Blocker Fixes (`v410_live` 1933→1943-09-11)
- **Japanese Regional Warlord Puppets (P1-1)**: Upgraded all `7` China warlord release decisions (`GND/GXC/SCP/YUN/GSU/XIJ/TIB`) in `DHGE_v401_axis_puppets_decisions.txt` with `has_capitulated` triggers, `end_wars = yes` + automatic `add_to_war` vs. `CHI`, and removed the `WJW` blocker on South China.
- **Global Cosmetic Flag Unification & Colonial Opening Tags (P1-2)**: Added `tools/generate_puppet_flags.py` to guarantee verified 3-size TGA flags across all `835` active `cosmetic_tag` identifiers (`3,286` flag files in `mod/gfx/flags/`, alongside 5 base rename-only tags inheriting parent TAG flags). Wired `10` ideology-invariant 1933 opening colonial cosmetic tags (`ALG_HCFA`, `DHGE_SYR_FRA`, `DHGE_TUN_FRA`, `DHGE_MOR_FRA`, `DHGE_EGY_ENG`, `TWG_GOVGEN`, `DHGE_PHI_USA`, `DHGE_ZNB_ENG`, `DHGE_QAT_ENG`, `DHGE_GRL_DEN`) with `on_subject_free` cleanup, plus permanent `[cosmetic-flag-guard]` in `tools/check_mod.py`.
- **Armistice Orphan Faction & Axis/JAP–SOV War Guards (P1-3 / P1-4)**: Forced `leave_faction = yes` + white peace + `end_wars = yes` on `DHGE_tun.bridgehead`; added `DHGE_v420_arm.1/.2` cleanup events and upgraded Patch 82; fixed the broken `JAP–ITA` armistice guard; added universal `DHGE_AXIS_FRATRICIDE_FIXED` and `DHGE_JAP_SOV_EARLY_WAR_FIXED` / `DHGE_JAP_SOV_WAR_DIAG`.
- **Historical AI Tiering & 1933 Homeland Safeguards (P1-5)**: Added the `"historical"` `ai_mode` tier in `tools/puppet_registry.json`, promoting `315` bespoke decisions active under default `AUTO_RELEASE` (`281` macro + `34` historical colonies/protectorates). Marked 1933 starting state owners (`DHGE_start_owner_@`) and starting subjects (`DHGE_v420_starting_subject`) so handover decisions never touch opening homelands, converted `DHGE_AXIS_PUPPET_DIAG` to safe numeric logging (removing `176+` invalid `Overlord` text lookups), and guarded `lba_ovl` telemetry.

### P2/P3 Theater AI, Flavor & Base Patches 92–94
- Added condition-driven Balkan Axis Tripartite faction entry (`HUN/ROM/SLO/BUL/CRO`) + homeland defense strategy, Denmark Operation Safari AI fallback + pre-1945 war guard, tightened German `law_total_mobilisation` + 1943 Eastern Front hold strategy, damped GER Leningrad priority while boosting SOV Leningrad & Kuban defense, split Italian mainland vs. AOI East Africa AI, guarded `GSU` Suiyuan focus against `JAP`/`MEN`, added `DHGE_v401_rel_GER_rfr` historical `MBF` guard & `RND` multi-anchor fallback (`7/35/36`), and added `on_annex` telemetry.
- **Patches 92–94 (`tools/base_patches/puppet_unification.py`)**: Guarded `14` `AI Medium Tank Division` spawns in `events/_AI_Balancing.txt` with Light Tank / Infantry fallbacks, wired `KOR_Song_Jin_woo` portrait, and recruited `8` new `LEB/DJI/ALB/BLR` characters cleanly in `history/countries/*.txt`.

### Art-Batch A/B & Japan Dynamic Focus Branch Collapsing Pilot (P2-1)
- Integrated **`20`** Public Domain historical portraits (`6` Batch A + `14` Batch B; unverified `LOK` deferred), **`26`** flag sets + `v4.1.0` aliases (fixing `PHC.tga` and `small/BRM_ENG.tga`), `8` new characters (`DHGE_v420_batch_b_characters.txt`), and provenance records (`docs/HISTORICAL_PHOTO_CREDITS.txt`).
- Enabled native HOI4 `1.20` `allow_branch` + `obsolete_focus_branches_visibility = HIDE` + `mark_focus_tree_layout_dirty = yes` dynamic branch collapsing on `DHGE_jap_focus.txt` (`23` branches) and `DHGE_v370_axis_asia_focus.txt` (`6` shared roots).

## [v4.1.0] - 2026-12-08 (Pre-Release Candidate — Global Puppet Unification, Zero-Conflict Cleanup & 3-Tier Security Force Handover)

### Global Puppet Single Source of Truth (`tools/puppet_registry.json` + `tools/generate_global_puppets.py`)
- **Zero New TAGs — Full `436 / 436` Static TAG Coverage** (`486` total static tags incl. `50` reserved `D01..D50`; `119` live in 1933 + `317` dormant):
  - Preserved all **`120`** `v4.0.1` conqueror-distinct Axis puppet decisions, fixed impassable capital `322` (Changtang) → `1339` (Lhasa) in `DHGE_v401_rel_JAP_tibet`, fixed dormant `INS` guard in `DHGE_v401_rel_GER_ostindien`, fixed inaccurate Chinese Brazil label (`德属南美-巴西总督区`), and wired all `47` `GER` decisions to the 4-route dynamic autonomy helper (`DHGE_v410_apply_ger_route_autonomy_effect`).
  - Added **`+143`** curated German granular & colonial decisions (`DHGE_v410_ger_expanded_puppets.txt`, dedicated `DHGE_v410_ger_expanded_cat` unlocked for all 4 German political routes): `35` European ethnic/regional splits, `25` curated East Front tier-2 ethnic/legion territories (`CRM` Gotengau Crimea `137`, `KMK` Kalmykia `237`, `EST/LAT/LIT/BLR/UKR`, `GEO/ARM/AZR/CHE/DAG/ING`, `KRL/NOV/KOM/BSH`, `KAZ/UZB/TMS/KYR/TAJ`, `FES/YAK/BRY`), `14` real 1914 *Schutzgebiete* colonies (`NAM/TZN/RWA/BRD/CMR/TOG`, `SHD` Kiautschou `743`, `PNG` Bismarck `737`, `SAM/SOL/NAU/FSM/MHL`, `MRI` Marianas `646`), `17` OKM/KPA overseas bases (`MAD/SEN/CVE/STP/...`), `17` MENA oil corridors, `12` Asia-Pacific (`AHD` Berlin Free India `431`), and `23` historically named Americas regimes (`RGS` South Brazil, `VEN` *Klein-Venedig / Welserland*, `PAR` *Nueva Germania*, etc.).
  - Added **`+285`** bespoke major-power decisions (`DHGE_v410_majors_puppets.txt`) across `JAP`, `ITA`, `SPA`, `SOV` (dynamic Red People's Republic / SSR vs. White Imperial Governorate skinning & autonomy), `USA`, `ENG`, `FRA` (Rhine League + French Union), `CHI`, and `PRC`, plus 1-click `DHGE_v410_handover_global_puppets`.
  - Added **`+180`** bespoke regional-power decisions (`DHGE_v410_regionals_puppets.txt`) across `27` regional powers (`HUN/ROM/BUL/FIN` + `POL/TUR/PER/GRE/POR/HOL/BEL/SWE/NOR/DEN/BRA/ARG/MEX/ETH/SAF/RAJ/AST/CAN/SIA/EGY/SAU/YUG/CZE`).
  - Added **`436`** universal fallback release decisions (`DHGE_v410_universal_puppets.txt`) gated at category level by `is_ai = no` (**zero AI CPU overhead**), auto-excluding every `(overlord, target)` pair covered by the **`728`** bespoke decisions so no country ever sees duplicate buttons. Includes 0-PP region filters and a collapsible toggle for the 12 inner-Siberian breakaway warlords (`SVD/TYU/OMK/NVS/TMK/KRS/IRK/AMR/MGD/URM/VGC/VYK`).
  - Generated **`6,373`** matched EN/CN UTF-8 BOM localisation keys (`DHGE_v410_global_puppets_l_{english,simp_chinese}.yml`).
- **Lobby Rule Expansion (`DHGE_rule_axis_puppet_ai`)**: Added **`GRANULAR_BALKANIZE`** option for AI granular/colonial splitting; default **`AUTO_RELEASE`** stays macro-balanced to prevent late-game tag lag and preserve Eastern Front cohesion.

### 3-Tier Security Force, Weapons & Manpower Handover
- Rewrote `mod/common/scripted_effects/DHGE_v401_axis_puppets_effects.txt` with verified Darkest Hour `1.20` equipment archetypes (`Small_Arms_equipment_1935`, `Small_Arms_equipment_1916`, `Support_equipment_1`, `Artillery_equipment_1935`, `Motorized_equipment_1932`, `Train_equipment_1`, `convoy_1`) and two base-infantry security templates (`Sicherungs-Division` 6×`infantry`, `Landesschutz-Garnison` 4×`infantry`):
  - **Macro Tier**: 5 units (`3× Sicherungs-Division + 2× Landesschutz-Garnison`), `+60,000` manpower, `5,700` rifles (`3,200` 1935 + `2,500` 1916), `350` support, `180` artillery, `160` trucks, `15` trains, `20` coastal convoys (surplus-gated small overlord deduction).
  - **Regional Tier**: 3 units (`2× Sicherungs-Division + 1× Landesschutz-Garnison`), `+32,000` manpower, `3,000` rifles, `180` support, `90` artillery, `80` trucks, `8` trains, `12` coastal convoys.
  - **Minor / Base Tier**: 2 `Landesschutz-Garnison` brigades, `+14,000` manpower, `1,300` rifles, `80` support, `36` artillery, `30` trucks, `10` coastal convoys.
- Wired `DHGE_post_release_puppet_effect` (`DHGE_annexation_effects.txt`) so all `128` post-peace annexation events also grant `DHGE_managed_puppet` and tiered security forces (one-time guarded via `DHGE_v410_init_garrison_spawned`).

### Base Darkest Hour & Legacy Conflict Elimination (Patches 87–91)
- **Patches 87–91 (`tools/base_patches/puppet_unification.py`)**: Disabled colliding vanilla base puppet release decisions (`7` Japan SEA/India/Hawaii, `12` duplicate German `GER_Form_RK_*` / `Generalgouvernement` while preserving `GER_Expand_Moskowien_to_Urals`, `GER_Form_Lokot_Autonomy`, `3` Italy colonial crowns, `USA_Insular_Government_of_Guyana`), tagged Allied decolonisation with `DHGE_colony_freed_by_allies`, synced `UN_Merge_the_Occupation_Zones` with `DHGE_german_trizone_merged`, and guarded dynamic-tag creation events (`ITA_Invasion_of_Greece.4`, `Third_Versailles.2`, `SOV_Liberation_of_Europe.2`).
- **Removed Last `create_dynamic_country` in `mod/`**: Converted `DHGE_v221_greece_europe_events.txt` (`DHGE_hellenic_state`) to static `RBL` (`GER`) / `IGR` (other overlords).
- **Disabled `78` Duplicate Legacy `mod/` Release Decisions**: Gated redundant release buttons in `DHGE_{mil_vassal,sa_commissariat,red,wei,fin,v300_annex_partition,global_puppet_handover}_decisions.txt` (`allowed = { always = no }`) while keeping every administrative, handover, and trizone-merge decision active.
- **Permanent Regression Gate (`[puppet-conflict-guard]`)**: Added to `tools/check_mod.py` plus `test_v410_global_puppet_unification_and_security_forces` in `tools/test_tools.py`.

## [v4.0.3] - 2026-12-08 (Pre-Release Candidate — `v4.0.2` Live-Test Fixes, 120 Multi-Anchor Axis Puppets & Release Docs)

### P1 Fixes (from `v4.0.2` 1933→1942-10 0-CTD Live Run)
- **Axis Puppet & China/SEA Release Overhaul (`112 → 120` decisions)**:
  - Upgraded 8 core Japanese release decisions (`WJW`, `NCG`, `JMA`, `JBO`, `INS`, `JNG`, `AHD`, `HKG`) to **multi-anchor dynamic-capital** triggers (`WJW` accepts `613` held by `JAP` or any subject and absorbs `NAC/NRG/SDG/NSG/SCG`; `NCG` coexists with `WJW`; fixed bogus live-tag lock on dormant `INS` since `DEI` is the 1933 Dutch colonial tag; `JMA` covers Malaya + Singapore `336` + Sumatra; `JBO` covers British & Dutch Borneo; `AHD` releases upon entering Bengal/Assam/Bihar or Delhi).
  - Added **+8 new conqueror-distinct Axis puppet decisions**: Italian Kingdom of Croatia (`DHGE_v401_rel_ITA_cro`, `DHGE_ITA_CRO`) and 7 Japanese regional China collaborationist regimes (`GND` South China, `GXC` Guangxi, `SCP` Sichuan-Chongqing, `YUN` Yunnan-Guizhou, `GSU` Northwest, `XIJ` Xinjiang, `TIB` Tibet).
  - Added post-peace/occupation **inland China partition sweep**, **60-day AI auto-release fallback** (`JAP` China/SEA/India + `GER` `GGP/RNR/RND/RBF/CRO` so AI never stalls on low PP), legacy collab/RK `DHGE_v401_axis_puppet` flag retrofit, and quarterly `DHGE_AXIS_PUPPET_DIAG` telemetry (`DHGE_v403_axis_puppets_on_actions.txt`).
- **Anti-Collaborationist `CHI` Safeguard**: Added `on_peaceconference_ended` and monthly guards preventing Nationalist China (`CHI`) from ever becoming a Japanese puppet or joining Japan's faction against the Allies; re-routes any puppeted territory into `WJW` and peaces `CHI` with the Allies (`DHGE_CHI_ANTICOLLAB_FIXED`).
- **Italian Libya (`LBA`) & Colonial Detachment Guard + Telemetry**: Added `DHGE_SUBJECT_FREE` / `DHGE_SUBJECT_AUTONOMY` logging, enabled `DHGE_TELEMETRY_MED` from `1933.01.01` with `lba_ovl=`, and added a monthly safeguard restoring accidentally detached `LBA`/`ERI`/`SOM` to `DHGE_AUTONOMY_Italian_Governatorato` while `ITA` remains alive and undefeated (never overriding Allied liberation).
- **Italian East Africa (`AOI`) Restraint & Commonwealth Counteroffensive**: Expanded `DHGE_v401_ITA_East_Africa_Collapse_Restraint` to include **`AOI`** (and `ITA/SOM/ERI/ETH`) whenever Axis lacks Cairo (`446`) — zero calendar clamps — added `DHGE_v403_ENG_East_Africa_Counteroffensive`, and restored `BEA`/`TZN` cores on `AOI` capitulation.

### P2 & P3 Fixes (incl. Patches 85–86)
- **Denmark (`DEN`) True German Subject**: Rewrote `GER_Fall_Weserubung.2` in `tools/base_patches/germany_europe.py` so Denmark becomes an actual German vassal (`AUTONOMY_Mitstreiter`, `DHGE_GER_DEN_PROT` "Model Protectorate of Denmark") in both historical and alt-history modes while preserving `DHGE_den_protectorate` and Operation Safari cleanup.
- **German `law_total_mobilisation` Trigger**: Removed the Day-1 Barbarossa auto-trigger (`SOV` + `ENG/USA`); now activates only under genuine war strain (`surrender_progress > 0.05`, 3-front war with `enemies_strength_ratio > 0.90`, or `SOV` war with low manpower `< 700k` / enemy ratio `> 1.10`).
- **Eastern Front Southern Operational Sequencing**: Required `Case_Blue_South_Spearhead` to secure Smolensk (`242`), Kharkov (`221`), and Stalino (`227`) before shifting south with `balanced` execution, and reinforced Soviet Don–Volga–Kuban defense priorities (`217/218/221/234/1352`), with zero calendar locks.
- **Head-of-Government GUI Badge Fix**: Replaced wrapped loc string with direct `[This.leader_title_two]` and `[This.leader_name_two]` textboxes matching base Darkest Hour `_Subideologies.gui`.
- **Historical Puppet Priority**: In historical mode, `HUN` AI yields `CRO` while fascist `GER` or `ITA` remain alive; `GER` AI keeps `MBF` instead of replacing it with `RFR`.
- **N4A Chain & Underground Guard**: Removed `1941.2.1` date gate on `DHGE_N4A_GUERRILLA_UNDERGROUND`, and stopped `N4A` advance events/decisions from firing after `N4A` or `PRC` has capitulated.
- **Script Errors, Handover Hygiene & Raid Localisation**:
  - Scoped `DHGE_v401_handover_axis_puppets` to the 8 Axis tags, non-civil-war (`D01` excluded), with existing Axis puppets + `DHGE_v403_handover_ready` AI guard; replaced visible 180-day gray cooldown with hidden 30-day flag on all 120 release decisions.
  - Guarded `remove_ideas = ENG_George_V_Deputy` in `DHGE_eng_focus.txt:930`; gated `DHGE_china_collab.27` (`VIN` Meigo admin) behind French/Vichy collapse or hostility; guarded `DHGE_gre.23` against duplicate wargoals while already at war.
  - Added all **21 missing `raid_type_dhge_raid_*`** localisation keys (EN & CN).
  - **Patch 85** (`GER_decisions.txt`): guarded all 6 `GER_Plunder_*` `add_resistance = 20` calls with `has_resistance = yes`.
  - **Patch 86** (`PRU_events.txt`): corrected 1941 Zarumilla War direction so `PRU` declares war on `ECU` (`1737`).

## [v4.0.2] - 2026-12-07 (Condition-Driven Logical AI — Removed Historical Date Handcuffs)

### Philosophy Change: Real Battlefield Logic Over Calendar Scripts
- **Removed Artificial AI Date Clamps**: Converted **45+ calendar-locked AI theater, diplomacy, mobilisation, and puppet blocks** so historical-mode AI adapts freely to strength ratios, supply lines, multi-front pressure, and captured anchor cities instead of freezing or pausing on arbitrary dates.
- **Eastern Front (`DHGE_v302_eastfront_med_ai.txt`, `DHGE_ai_theaters_europe.txt`)**: Removed forced winter/spring/Kharkov/Vistula/Balkan calendar halts and the 1941 Stalingrad hard ban; replaced with operational sequencing (Kiev/Minsk/Smolensk before deep thrusts), relative `strength_ratio` offensive/defensive switching, permanent Soviet capital-defense priority, and logical Ukrainian clearance before Balkan drives.
- **East Asia & Pacific (`DHGE_ai_theaters_east_asia.txt`, `DHGE_v301_asia_ai.txt`, `DHGE_v241_east_china_ai.txt`, `DHGE_v241_west_jap_ai.txt`)**: Removed `date > 1938.5.15` gates on Guangzhou/Wuhan, removed `1944/1945` freezes on China/PRC counterattacks and Japanese Burma/India/inland thrusts, and removed pre-Sept-1942 USA/ENG Pacific pullback handicaps. Kept the persistent continuous China theater backbone (`garrison = -95`, relaxed home-water `naval_dominance`) to prevent oscillation & homeland stacking.
- **Mediterranean, Italy & Axis Puppets (Patches 81–82, `DHGE_v401_axis_puppets_decisions.txt`)**: Removed `date` locks on `RMO/RKA/RTU/RUR/RSB` (Patch 81) and all **112** conqueror-distinct Axis puppet AI decisions; `ITA_Fall_of_Fascism.1` (Patch 82) triggers purely on real strategic defeat (Rome lost, `surrender_progress > 0.22`, or Sicily + Tripoli lost with `sp > 0.10`); post-AOI Italian East Africa restraint triggers only while Axis lacks Cairo (`446`) / Suez.
- **Diplomacy & Mobilisation (`DHGE_v302_sov_allies_gate.txt`, `DHGE_v304_on_actions.txt`, `DHGE_sov_red_focus.txt`, `DHGE_v301_europe_on_actions.txt`)**: Replaced `date < 1946.1.1` Soviet-Allied restraint with common-enemy survival (`GER` undefeated & fascist); replaced Soviet-Japanese Neutrality Pact & `August Storm` calendar locks with two-front survival logic; unlocked German `law_total_mobilisation` on real multi-front/war-pressure conditions instead of fixed dates.

## [v4.0.1] - 2026-12-07 (Live-Test Fixes & Conqueror-Distinct Axis Puppet Overhaul)

### Axis Puppet & Collaboration System Overhaul
- **Unified Top-Priority Puppet Panel (`DHGE_v401_axis_puppets_cat`)**: Added **112 direct wartime-and-postwar puppet release decisions** across 8 Axis/aligned powers (`GER` 47, `ITA` 18, `JAP` 27, `SPA` 8, `HUN` 4, `ROM` 2, `BUL` 2, `FIN` 4), plus a one-click occupied-state handover decision (`DHGE_v401_handover_axis_puppets`).
- **Unlocked Pre-Built Dormant Tags**: All previously decision-less Axis puppet tags (`RBL`, `RBR`, `RFR`, `RIB`, `RME`, `RNA`, `RNF`, `RWF`, `RZA`, `ROF`, `RSW`, `OBG`, `MBF`, `IAF`, `IDM`, `IGR`, `ILV`, `EPI`, `JAU`, `JBO`, `JMA`, `JNG`, `JPC`, `RYU`, `AHD`, `FES`, `HKG`, `YAK`, `BRY`, `HYD`, `SGP`, `LOM`, `VNC`, `TSI`, `OCC`, `SCO`, `DKB`, `MSC`, `TAT`, `VOJ`, `GAL`, `THR`, `KRL`, `NOV`, `KOM`, `CSA`, `PSA`) now appear immediately upon occupying their anchor capital, with automatic garrison spawns and mutual military access.
- **Conqueror-Distinct Puppets**: Defeating the same country now unlocks different puppet regimes, names, and autonomy tiers depending on whether `GER`, `ITA`, `JAP`, `SPA`, `HUN`, `ROM`, `BUL`, or `FIN` holds the territory.
- **AI Auto-Release + Game Rule (`DHGE_rule_axis_puppet_ai`)**: Smart non-zero AI weights with `AUTO_RELEASE` (default), `HISTORICAL_ONLY`, and `PLAYER_ONLY` modes. **Patch 81** also unlocks wartime release and raises AI weight for `RMO`, `RKA`, `RTU`, `RUR`, and `RSB` in `_Occupation_GER_decisions.txt`.

### `v4.0.0` Live-Test Fixes (Run 1: 1933–1943)
- **P1 Startup Errors Eliminated**: Fixed invalid `stock_ratio` in `DHGE_v320_economy_decisions.txt` and 3 corrupted `deif` typos in `DHGE_fra_focus.txt`.
- **P1 Italian Armistice & Pacific War Chain (Patches 82–83)**: Gated `ITA_Fall_of_Fascism.1` against premature 1942 single-tile defection, added `DHGE_ITA_ARMISTICE` telemetry + SE #48 firing, fixed `ETH_Exile.1` `add_to_faction` wartime error, updated `DHGE_JAP_GER_FRATRICIDE_FIXED` to use live faction checks (preventing accidental Pacific War exit), and added historical Soviet-Japanese Neutrality Pact & August Storm guards.
- **P1 Japan China Theater AI Stabilization**: Added persistent continuous `DHGE_v401_JAP_Persistent_China_Theater` backbone (permanent negative garrison, non-flipping area priorities, relaxed home-water `naval_dominance` penalties) to stop front withdrawal oscillations and homeland division stacking; paced Wuhan/Guangzhou campaigns to mid-1938.
- **P1 Eastern Front & Italian East Africa Balance**: Added 1941 Don-Volga / Stalingrad stop-line, Rasputitsa overextension brake, Soviet 1941 Moscow defense priority, and 1942–43 winter Operation Uranus counteroffensive; restrained post-AOI Italian expansion against Kenya (`BEA`) / Tanganyika (`TZN`); added monthly `DHGE_TELEMETRY_MED` logging.
- **P2/P3 Polish (Patch 84)**: Fixed unresolved `[This.DHGE_GetHogBadgeLine]` via `DHGE_HOG_BADGE_WRAP` (`[Root.*]`), guarded retired `ENG_Stanley_Baldwin`, `VIN_Pierre_Pasquier`, and `ENG_George_V_Deputy`, gated SE #111 to `< 1937.6.1` and SE #47 to Allied counter-offensive, added garrison divisions to `PHC`/`BRC` and behind-lines guard for `N4A`, shifted `law_total_mobilisation` to Feb 1943, synced frontend strings (`120` Super-Events / `100` Achievements), and clarified `DHGE_POSTPEACE_TRUCE` / `MEN` logs.

## [v4.0.0] - 2026-12-07 (Grand Overhaul Offline Release Candidate)

### Highlights (`v3.0.4` → `v4.0.0`)
- **v3.0.4 Runtime Balance & Polish**: East Front blitz/typhoon mutex, Mediterranean/Torch balance, removal of forced white peace (`PBM/DEN/NYO`), Japan Outer Mongolia/Wuhan tuning, Germany post-Soviet naval pivot, Act-II Scenarios D & E, orphan tag cleanup, 1080p topbar layout fix, and Patch 71.
- **v3.1.0 Wave-0 Foundation**: Modularized `tools/base_patches/`, unfroze `GER_focus.txt` under strict 53-ID contract verification, added `[focus-id-xref-guard]` and `[advisor-slot-guard]`, Patches 72–78 (including daily unemployment throttle & revived 36-focus UN shared tree), mounted `FORMEPI` & `MINMIL`, wired all 8 Tier-2A rules + `DHGE_MASTER_PRESET`, guarded 158 `deactivate_advisor` calls, and piloted term-limited deputy focuses.
- **v3.2.0 Economy 2.0 & Cabinet 2.0**: 16 real-money sink and Great Depression prescriptions, central bank gold capture, 5 strategic basins, 16 double-edged traits, +36 historical `slot=Minister` advisors across 9 majors, +42 Wave-1 term focuses, Axis/Asia puppets, 8 DLC-agnostic historical raids, and 6 multi-choice Treaty Conferences (Patches 79–80).
- **v3.3.0 Soviet SSR Dashboard & Spheres**: Hybrid Option-C 16-SSR federal dashboard + `DHGE_rule_sov_ssr_mode`, Allied/Soviet post-war sphere chains, coalition collapse / purge engine, War Room v2 directives, and partisan railway sabotage.
- **v3.4.0 Playable Act-II Cold War**: Korean War, First Indochina War, Berlin Airlift, 3-stage Cuban Missile Crisis, proxy hotspot menu, Space Race AI, Cold War Economy 2.0, Pillar 6 `Auto-Fiscal`, and +96 Act-II Yalta focuses.
- **v3.5.0 Germany `GER_focus.txt` Direct Rewrite**: Expanded unfrozen `GER_focus.txt` (`134 → 224` focuses, preserving `id = GER_fascist` and `53/53` contract IDs): 7 Inner Circle chieftains, 1938 Oster Conspiracy, 1944 Valkyrie Coup, 1945 Götterdämmerung, Berlin-Moscow Axis+, Anglo-German Accommodation, Dönitz Flensburg Act-2C; fixed `GER_Totaler_Krieg` AI plan delay; +48 German alt-tree focuses.
- **v3.6.0 Four-Major Unified Overhaul (`+120` focuses)**: `USA` (Business Plot, Huey Long, Lindbergh, MacArthur, Technocracy, Thomas/Browder, multi-party 2ACW via `CSA/PSA/NEN`), `SOV` (Kirov, Bukharin, Trotsky, Tukhachevsky, 1953 Troika, White Eurasianist/NTS/Romanov), `ENG` (Edward VIII, Mosley, Churchill 1936, Imperial Federation, Operation Fish Canada Royal Exile), `FRA` (Feb 6 1934, Napoleon VI, Legitimist/Orleanist, Doriot, New Paris Commune, De Gaulle vs Giraud).
- **v3.7.0 Axis, Asia & New Fourth Army (`+144` focuses)**: `ITA/JAP/CHI/PRC/POL/ETH` expansion (`+112f`, incl. 1935 Zunyi 3-way split, Falkenhausen Sino-German Axis, 2-26 Kodoha, Yamamoto Naval Shogunate) plus a new dedicated **32-focus `N4A` New Fourth Army focus tree** (`DHGE_n4a_tree`).
- **v3.8.0 Global Content Pack**: 26 regional alternate-history real wargoal/multi-choice event chains, 12 linked AI Butterfly World Scenario Presets (`DHGE_BUTTERFLY_SCENARIO`), Super-Events `#81–#120` (zero binary bloat), 12 DLC-agnostic special projects, World Chronicle/Olympics/SE Jukebox/endgame reviews, and +40 native HOI4 `1.20` achievements (`60 → 100` total).
- **v4.0.0 Documentary Trials, UI Polish & Tooling**: Toggleable `DHGE_rule_historical_archives` objective documentary & Nuremberg/Tokyo war-crimes trials chain (strictly zero positive gameplay buffs), 100% `pdx_tooltip` coverage across all `DHGE_*.gui` buttons (`+34` tooltips), `tools/check_121_drift.py` compatibility detector, and full offline verification.

## v3.0.3 — Stronger Axis, Vichy colonial contest, new collaborator and resistance countries (HOI4 `1.20.*`)

#### 本版要点（自上一公开版 v2.0.0 以来）
- **轴心国全面加强（v3.0.3）**：
  - 德国师数上限提高，征兵法与总动员按史实时间推进，另有有限的补充军征召；
  - 德国空军不再被压制；意大利空军设软/硬上限，多出的产能转向陆军装备；
  - 法国战前陆军压回史实规模；
  - 加强“黄色方案”突破、巴巴罗萨、台风行动与 1942 年“蓝色方案”；
  - 意大利 1940-06 参战、9 月进攻埃及、10-28 进攻希腊，1941-04 巴尔干战役，东非守备加强；
  - 日本 1937–38 对华攻势与 1942 年上半年南进加快；
  - 1941-12-11 德意按三国同盟对美宣战。
- **法国陷落之后**：
  - 停战时法属殖民地转为中立；
  - 1940–42 年维希与自由法国争夺殖民地的事件链：法属赤道非洲、达喀尔、加蓬、叙利亚-黎巴嫩、马达加斯加、火炬行动；
  - 新增驻法军事管理当局（`MBF`，巴黎）；阿尔萨斯、摩泽尔并入德国；
  - 比利时-北法 1940–44 年为军事管理，1944 年后才改为帝国专员辖区。
- **新国家与伪政权**：新四军（`N4A`，皖南→苏北）、菲律宾行政委员会（`PHC`，1943 年改第二共和国）、缅甸行政府（`BRC`，1943 年改缅甸国）成为真正上图的国家；各伪政权的建立加上史实日期门禁。
- **AI 编制**：德国以外的主要国与轴心小国也有 1941–45 年的编制迭代；AI 编制全部显示历史名称。
- **修复**：
  - 日本接收法属印度支那后与德意互相开战（v3.0.2 实测问题）；
  - 丹麦保护国 1940 年被再次宣战；
  - 地图相邻规则 2,990 行报错；
  - 芬兰继续战争改为单独对苏作战；保加利亚、斯洛伐克等国不再被提前卷入战争；
  - 重复的“召回志愿军”外交动作。
- **v2.2–v3.0.2 期间加入的内容**：
  - 1933 年殖民地拆分为独立国家，吞并与附庸引擎；
  - 十二大国全部重做，德国新增 4 条替代路线；更多可创立国家；
  - 科技树扩充并接入自动科研；特殊项目与科学家、情报机构与行动、军工组织；
  - 多瑙河与东线、北海与英联邦、中东/非洲/南美、中国与南洋区域内容；
  - 冷战与核力量、雅尔塔终局、成就与新超级事件；
  - 殖民地总督头像与殖民地变体国旗。

#### 测试状态（请先读）
- v3.0.0、v3.0.1、v3.0.2 都实机跑过史实观察局（分别到 1943-11、1945-04、1942-08），**全部零崩溃**。
- **v3.0.3 修后未实机复测**：上面的轴心加强与修复只通过了离线检查（`check_mod` 0 错误、本地化缺失 0、打包校验 8,715 个文件、单元测试 142/142），游戏内效果尚未验证。
- v3.0.2 实测里轴心国整体偏弱：法国 1940-09 才投降，东线 1941 年冬后停滞，日本到 1942-08 仍未拿下东南亚任何国家。v3.0.3 针对这些做了调整，效果待复测。
- 其他已知问题：
  - 1942 年后游戏速度下降；
  - 观察者模式下决议、作战室、成就窗口不可用；
  - error.log 仍有 `create_division_template_command` 报错（引擎与底包固有，不影响运行）；
  - v2.0.0 及更早版本的存档不兼容，请新开局。

#### Highlights (since the last public release, v2.0.0)
- **Stronger Axis across the board (v3.0.3)**:
  - higher German division caps, conscription and total mobilisation on the historical schedule, plus limited replacement-army drafts;
  - the Luftwaffe is no longer held back; Italian air force growth has soft/hard caps and the spare industry goes to army equipment;
  - pre-war France is cut back to its historical army size;
  - stronger Fall Gelb breakthrough, Barbarossa, Typhoon and the 1942 Case Blue;
  - Italy enters in June 1940, attacks Egypt in September and Greece on 28 October, joins the Balkan campaign in April 1941, and holds East Africa longer;
  - Japan's 1937–38 China offensives and its early-1942 southern advance are faster;
  - Germany and Italy declare war on the USA on 11 December 1941 under the Tripartite Pact.
- **After the Fall of France**:
  - French colonies turn neutral at the armistice;
  - a 1940–42 Vichy vs Free French event chain: French Equatorial Africa, Dakar, Gabon, Syria–Lebanon, Madagascar, Torch;
  - new Military Administration in France (`MBF`, Paris); Alsace and Moselle go to Germany;
  - Belgium–Northern France is a military administration from 1940 to 1944 and only then becomes a Reichskommissariat.
- **New countries and collaborator regimes**: the New Fourth Army (`N4A`, southern Anhui → northern Jiangsu), the Philippine Executive Commission (`PHC`, Second Republic from 1943) and the Burmese Executive Administration (`BRC`, State of Burma from 1943) are real countries on the map; collaborator regimes now have historical date gates.
- **AI templates**: majors other than Germany and the Axis minors get 1941–45 template updates; every AI template shows a historical name.
- **Fixes**:
  - Japan going to war with Germany and Italy after taking French Indochina (found in the v3.0.2 test);
  - Germany re-declaring war on the Danish protectorate in 1940;
  - 2,990 adjacency-rule error lines;
  - Finland fights a separate Continuation War against the USSR only; Bulgaria, Slovakia and others are no longer dragged into wars early;
  - the duplicate "recall volunteers" diplomatic action.
- **Added during v2.2–v3.0.2**:
  - 1933 colonies split into their own countries, plus an annexation and subject engine;
  - all twelve majors reworked, four German alternate paths, more formable nations;
  - an expanded tech tree with auto-research; special projects and scientists, intelligence agencies and operations, military-industrial organisations;
  - Danube and Eastern Front, North Sea and Commonwealth, Middle East/Africa/South America and China/Southeast Asia content;
  - Cold War and nuclear systems, a Yalta endgame, achievements and new super-events;
  - colonial governor portraits and colonial flag variants.

#### Testing status (please read)
- v3.0.0, v3.0.1 and v3.0.2 were each live-tested with historical observe runs (to 1943-11, 1945-04 and 1942-08), **all with zero crashes**.
- **v3.0.3 has not been re-tested in-game after these fixes**: the Axis changes and fixes above have only passed offline checks (`check_mod` 0 errors, 0 missing localisation keys, 8,715 package files verified, 142/142 unit tests).
- In the v3.0.2 test the Axis was weak overall: France only fell in September 1940, the Eastern Front stalled after winter 1941, and Japan had not taken any Southeast Asian country by August 1942. v3.0.3 targets these; results still need a re-test.
- Other known issues:
  - the game slows down after 1942;
  - decisions, the War Room and achievement windows cannot be used in observer mode;
  - error.log still shows `create_division_template_command` lines (engine/base-game behaviour; harmless);
  - saves from v2.0.0 or earlier are not compatible; start a new game.

## v2.0.0 — Art overhaul, Act II Cold War, East Asia content and historical pacing fixes (HOI4 `1.20.*`)

#### 本版要点
- **全 MOD 美术重做（黑曜石·古铜风格）**：6,082 项贴图重新制作或调色，覆盖国策与民族精神图标、决议图标与横幅、科技图、超级事件与新闻配图、载入画、领袖与将领头像、法案图标、顶栏与政治面板 UI，以及大地图海面、国界、配色和地图中文字体。历史照片只做调色，不用 AI 改脸。
- **独立包瘦身**：从 3.66 GB 降到约 1.87 GB，玩法、音乐、3D 模型和地标全部保留，音效统一为 44.1 kHz 16-bit PCM。
- **第二幕冷战剧本**：新增三极、两极两种直接开局。
- **东亚新内容**：兰州「甘肃省政府」（GSU）、第十七路军（NWB）、东北抗联（NAJ，1933 年先称“东北人民革命军”，1936 年改名）、满洲国三幕五线重写树、全局非军事区（DMZ）引擎、国共三幕内战。
- **史实进程修复**：
  - 中日全面战争不再提前（实测 1937-07 开战）；
  - 意大利 1943 年政变、希腊“说不日”、泰法战争、福建事变等一批无门禁的宣战来源已加日期门禁；
  - 意大利、捷克与奥地利的担保链已修，德奥合并应和平完成；
  - 修正底包西班牙内战精神的 `cancel` 逻辑错误，西班牙内战双方不再加入阵营，英法也不会卷入；
  - 一批会提前弹出的纪年新闻已补上年份门禁。
- **AI 与运行稳定性**：日本等锁定编制的主要国恢复征兵（rc3 实测日本 8 套 AI 编制、179/237 个师在役）；清零 18 个飞机模型挂点缺失、MiG-3 `root` 报错与一批 DH 底座启动报错；修复 1,157 组被坏行截断的本地化词条。
- **本地化**：西班牙内战民族精神、法属印度支那 / 英属马来亚 / 埃及王国等国名改为中文和当时的称呼；满洲国元首头衔恢复为溥仪「执政」。

#### 测试状态（请先读）
- v2.0.0 基于内部候选版 rc4 构建。上一候选版 rc3 已实机跑过 1933-01 → 1939-01 的史实观察局和第二幕两种开局，**零崩溃**。中日开战日期、日本编制、苏联与菲律宾报错清零都已在实机中确认。
- rc4 针对 rc3 发现的问题做了修复：1938 年德奥开战导致二战提前、西班牙共和国加入同盟国、飞机挂点报错、保加利亚 1934 年政变新闻提前弹出。**这些修复尚未实机复测**，1939 年 9 月以后的二战进程也还没有跑过。
- 已知问题：
  - error.log 里仍会出现 `create_division_template_command` 报错（引擎与底包固有，不影响运行）；
  - 夏季北海海面偏灰；
  - 观察局里出现过中共 1939 年向日本投降，与史实不符；
  - v1.0.0 的存档不保证能继续，建议新开局。

#### Highlights
- **Full art overhaul (obsidian & bronze style)**: 6,082 textures redrawn or regraded, covering focus and spirit icons, decision icons and banners, tech pictures, super-event and news pictures, loading screens, leader and general portraits, law icons, the top bar and politics UI, plus the map sea, borders, country colours and the Chinese map font. Historical photos are colour-graded only; no AI face edits.
- **Smaller package**: from 3.66 GB down to about 1.87 GB with all gameplay, music, 3D models and landmarks kept; sound effects normalised to 44.1 kHz 16-bit PCM.
- **Act II Cold War scenario**: two new direct starts, tripolar and bipolar.
- **New East Asia content**: Lanzhou Gansu Provincial Government (GSU), the 17th Route Army (NWB), the Northeast Anti-Japanese United Army (NAJ, named Northeast People's Revolutionary Army until 1936), a rewritten three-act Manchukuo tree, a global demilitarised-zone engine, and a three-act KMT–CCP civil war.
- **Historical pacing fixes**:
  - the full Sino-Japanese War no longer starts early (live test: July 1937);
  - ungated war sources such as the 1943 Italian coup, Greek Oxi Day, the Franco-Thai war and the Fujian Incident are now date-gated;
  - the Italian/Czech guarantee chain around Austria is fixed, so the Anschluss should stay peaceful;
  - a base-game logic bug in the Spanish Civil War spirit's `cancel` block is fixed, so neither Spanish side joins a faction and Britain/France are not dragged in;
  - dated news that fired too early now has year gates.
- **AI and stability**: locked-template majors such as Japan recruit again (rc3 live test: 8 AI templates, 179 of 237 divisions active); 18 aircraft models with missing attachment nodes, the MiG-3 `root` error and a batch of base-game startup errors are cleared; 1,157 localisation keys lost to malformed lines are restored.
- **Localisation**: Spanish Civil War spirits translated; period names for French Indochina, British Malaya and the Kingdom of Egypt; Manchukuo's head of state is again Puyi as Chief Executive (执政).

#### Testing status (please read)
- v2.0.0 is built from internal candidate rc4. The previous candidate rc3 was live-tested with a historical observe run from 1933-01 to 1939-01 plus both Act II starts, with **zero crashes**. The Sino-Japanese War date, Japanese templates and the Soviet/Philippine error fixes were confirmed in-game.
- rc4 fixes the rc3 findings (a 1938 German–Austrian war that started WWII early, the Spanish Republic joining the Allies, aircraft attachment errors, the Bulgarian 1934 coup news firing early). **These fixes have not been re-tested in-game**, and WWII after September 1939 has not been run yet.
- Known issues:
  - `create_division_template_command` lines still appear in error.log (engine/base-game behaviour; harmless);
  - the summer North Sea looks greyish;
  - one observe run saw the CCP capitulate to Japan in 1939, which is not historical;
  - v1.0.0 saves are not guaranteed to load; start a new game.

## v1.0.0 — Darkest Hour: Shattered Dawn Official Standalone Release (HOI4 `1.20.*`)
- **Testing status**: built from RC3. RC2 was live-tested on HOI4 `1.20.1.0` (German player run 1933-01 → 1934-06 and historical observe run 1933-01 → 1942-06, zero crashes in both). RC3's fixes for the RC2 findings (auto-construction/dockyards/research slots, DHGE startup errors, country-selection labels, Path Guide glyphs, China surrender and collapse pacing, Japanese industry and landings, Eastern Front, air force sizes, `ftr=` telemetry) **have not been re-tested in-game**. 测试状态：RC2 已实机测试零崩溃；RC3 修复修后未实机复测。
- **Credits**: Darkest Hour (base framework and map), Darkest Hour CN (base Chinese localization and fonts); The New Order: Last Days of Europe inspired some mechanics such as subject autonomy levels — none of its files were copied.
- **Zero-Dependency Standalone Release & Brand/Frontend Overhaul**:
  - Single-subscription standalone package (`Darkest Hour: Shattered Dawn` / `至暗时刻：破碎黎明`) built for HOI4 `1.20.*`, with bespoke 1930s oil-painted main menu, scenario banner, Steam cover art, unified single 1933 bookmark (8 Core Majors + `"---"` World Atlas card + 8 Featured Powers with full name labels), custom dark-slate/gold lobby chrome, suppressed legacy top-right HUD version overlay, 160+ hand-painted transparent spirit silhouettes (deduplicated across automation dynamic modifiers), 40 audio-wired Super-Events, and live `dirty`-refreshed 16-Page Path Guides & 12-Major Trajectory Ledger.
- **Native-Panel-Visible 5-Way Player Automation (`DHGE_auto_*`)**:
  - **Auto-Construction**: Migrated from hidden instant builds to native HOI4 Construction Panel queues (`add_building_construction` with `instant_build = no`), replenishing continuously whenever civilian factories are free.
  - **Auto-Production**: Added immediate & weekly idle-factory and naval-dockyard sweeps guaranteeing full military factory (`x = y`) and dockyard (`x = y`) utilization across land equipment, convoys, submarines, destroyers, and light cruisers.
  - **Auto-Research**: Upgraded to 4-slot full takeover with zero idle vanilla slots, strict peacetime Industry/Electronics (`b1/b2`) priority ahead of carrier/marine/auxiliary branches, a topbar live Auto-Research HUD showing active techs & `%` progress, and non-blocking completion toasts.
- **Runtime Stability, CTD Prevention & Zero-Error AI Hygiene**:
  - Eliminated theater merge/breakdown recursion vectors in `DHGE_ai_defines.lua`, trimmed `>5`-support and duplicate-recon blocks in `DH_Armor.txt`/`DH_Infantry.txt`/`DH_Motorized_Mechanized.txt` while preserving 100% of original country whitelists, removed excessive `strategic_air_importance` & conflicting sea-zone-75 naval dominance commands, fixed the `NEA` TAG collision (Northeastern Army China vs. Dominions), and added permanent `[tag-collision-guard]` offline validation.
- **China 1945 Endurance, Static East Asia TAGs, DMZ & Historical NRA Templates**:
  - Added 8 collision-free static TAGs (`WJW`, `NCG`, `NRG`, `NWB`, `SCQ`, `TWG`, `AHD`, `FES`), kept Yulin (`YUL`) alive under Gao Shuangcheng, protected `NEA` and `NWB` (Yang Hucheng's 17th Route Army) until the Xi'an Incident, modeled historical 1932–1937 DMZ states (`868/608/1559/609/611/612/614`) with unified 1937 lift, added 5 extra pre-war Chinese structural debuffs and 8 protracted wartime resistance spirits (`DHGE_CHI_trading_space_for_time`), gated total Chinese collapse strictly past 1945 in Historical Mode, replaced dynamic collaborator `D02` with fixed static `WJW`/`NCG`/`NRG` on occupied states only, and replaced over-equipped Chinese AI templates with authentic 6–8 infantry NRA/warlord templates.
- **Japan Industry, Sequential Amphibious Landings, Post-China Pivot & Multi-Tier Subject System**:
  - Strengthened Japanese home-island military industry (arsenal expansion decisions, Manchurian heavy industry, National Mobilization Law, Home Island `arms_factory` build priorities) alongside a soft pre-1941 division ceiling (`110–150` divisions), streamlined sequential Shanghai/Qingdao/Guangdong amphibious doctrines with 5 AI-only historical fallback landing operations (`Shanghai`, `Hangzhou Bay`, `Qingdao`, `Guangzhou`, `Hainan`) and a post-China Naval/Air/Armor pivot (`South` / `North`).
  - Added 4 original multi-tier subject autonomy levels (`Colonial Government-General`, `Collaborator Administration`, `Military Government Zone`, `Aligned Client State`, all with `units_deployed_to_overlord = yes`), global Occupied-Territory Handover decisions for `JAP`, `GER`, `ITA`, and `SOV`, Mengjiang (`MEN`) historical Inner Mongolia claims, and `KOR_GOVGEN` / `TWG_GOVGEN` with 4 rotating historical Japanese Governors-General of Korea and automatic restoration of Korean leaders upon liberation.
- **Eastern Front, France, Weserübung (Norway) & Permanent Annual Telemetry**:
  - Lifted pre-war Soviet division/air/construction brakes automatically upon war with Germany while adding `DHGE_AI_SOV_Great_Patriotic_Mobilization` and Moscow/Leningrad defense buffers; moderated German late-war MIL runaway and boosted Luftwaffe fighter share (`>=55%`); added AI France pre-war conscription escalation; added Operation Weserübung Norway amphibious AI + AI fallback landing event and major-power coastal port buffers; and pinned permanent annual (`DHGE_TELEMETRY_ANNUAL`), quarterly (`DHGE_CHI_SURRENDER`), and `on_capitulation` (`DHGE_CAPITULATION`) telemetry onto `GER`.

---

## Pre-Release Internal Milestones (Historical Archive)

> *Note: The 9 sections below record early internal pre-release milestones archived prior to public `v1.0.0`. Their legacy version headings have been prefixed with `Internal Pre-Release` to avoid colliding with public GitHub / Steam Workshop releases (`v1.0.0`, `v2.0.0`, `v3.0.3`, and upcoming `v3.0.4`).*

### Internal Pre-Release [legacy label: v3.0.4] — Global Surrender Calibration, Eastern Front & Sino-Japanese Balance, Zero-Error AI Templates & 100% Spirit Icon Closure (HOI4 `1.20.*`)
- **Surrender Limit & European Capitulation Calibration (`DHGE_war_balance_ideas.txt`, `DHGE_war_balance_on_actions.txt`)**:
  - Removed runaway surrender-limit stacking (`33` focus grants + `3` decision grants on France; `28` focus grants on Poland), initialized realistic Third Republic (`DHGE_dyn_FRA_surr = -0.35`) and encircled Poland (`DHGE_dyn_POL_deter_surr = -0.18`) baselines, added instant capital-fall collapse spirits (`DHGE_POL_encircled_collapse`, `DHGE_FRA_fall_of_paris_collapse`, `DHGE_euro_capital_fallen_shock`), and clamped all dynamic modifier variables monthly while throttling repeatable Balance-of-Power AI buffs (`days_re_enable = 300`, pre-1942.6 AI pause).
- **German Manpower Preservation, Luftwaffe Fighter Ratio & Authentic Soviet Rebalance**:
  - Calibrated `DHGE_ai_defines.lua` combat thresholds (`ATTACK_HEAVILY_DEFENDED_LIMIT = 0.78`, `ORG_UNIT_NORMAL = 0.50`, `STR_UNIT_NORMAL = 0.55`, `PLAN_FACTION_WEAK_TO_ABORT = 0.45`, clamped `AI_THEATRE_DISTRIBUTION_SAME_THEATRE_SCORE_MODIFIER = 1.0`, restored DH CAS/screen ratios) to eliminate suicidal 35%-strength meatgrinders and reduce `strategic_air_enable` / `naval_mission_move` churn.
  - Added time-bounded historical Eastern Front balance spirits (`DHGE_SOV_great_purge_aftermath`, `DHGE_SOV_barbarossa_opening_shock`, `DHGE_GER_westfeldzug_initiative`, `DHGE_GER_barbarossa_blitz_initiative`), flipped USSR's 1933 dynamic modifiers to realistic collectivization/command deficits, trimmed ~50% of excess free factory handouts on `SOV`/`FRA`/`POL`/`ENG`/`USA`/`CHI`, removed pre-1941 Soviet construction boost, enforced two-stage Soviet air (`>2,200` / `>3,600`) & pre-1943 division (`>235` / `>275`) caps alongside Allied air moderation, rebalanced `DHGE_AI_GER_Luftwaffe_Floor` toward 60%+ Fighters (`fighter_equipment = 190`, `Attacker_equipment = 30`), added AI Germany wartime conscription escalation (`<550k` MP), and locked USSR into defense-in-depth through spring 1942 before enabling strategic counteroffensives.
- **Sino-Japanese Balance & Reliable Two-Phase East China Landings (`DH_AI_Constants.txt`, `DHGE_ai_theaters_east_asia.txt`, `DHGE_sino_jap_balance_*`)**:
  - Removed the `building_target = industrial_complex 150` snowball bug in `DHGE_ai_construction.txt` (curbing China's 228-MIL/219-CIV explosion with `-500` mil/civ ratio at `>42` MILs), overrode `DH_AI_Constants.txt` target manpower curves (`CHI` `3.25M -> 1.65M`, `SOV` `4.0M -> 2.85M`, `JAP` `1.8M -> 2.45M`), tightened China's 6 structural debuffs & slowed AI cure timings, and strengthened Japan's escalation industrial/amphibious edge plus rifle/artillery/support floors so Japan never stalls on infantry equipment or freezes fighter production.
  - Hardened Phase 1 Shanghai/Qingdao landings with `naval_avoid_region` on Taiwan Strait (`409`) and South China Sea (`75`), blocked Fujian (`595`) until Shanghai & Nanjing fall, and added missing Inland Sea (`246`) & Sea of Japan (`79`) naval dominance.
- **Zero-Error AI Templates & 100% National Spirit Icons (`tools/check_mod.py`, `tools/test_tools.py` `25/25 OK`)**:
  - Overrode all 8 base `common/ai_templates/*.txt` files to remove all 4 illegal `mot_recon + recon` duplicate support pairs, cap every template at `<=5` supports, isolate all 45 locked TAGs (9 majors incl. `FIN`, 20 map-simplification LatAm tags, 16 Reichskommissariats), and strictly tech-gate every equipment/special-forces subunit.
  - Fixed all **`249`** broken/missing national spirit icons across all 19 idea files (`148` double-prefixed `GFX_idea_*` + `101` missing `picture` fields) and added permanent `[idea-icon-guard]`, `[ai-tpl-dup-recon]`, and `[ai-tpl-sup-cap]` regression guards.
- **Automation Hub & UI Fixes**:
  - Fixed Auto-Production Window B duplicate-line bug (zero duplicate Support Equipment lines), fixed `Auto Hub` tab highlight freeze (`dirty = DHGE_auto_ui_dirty`), improved Auto-Trade oil/fuel procurement (`fuel_ratio < 0.65`) & `25%` total-Civ cap, boosted early-peacetime Industry/Electronics Auto-Research priority, fixed `DHGE_AC_DONE` state name logging, and hid `DHGE_FORM_FEDERAL_CHINA` for historical 1933 China.

### Internal Pre-Release [legacy label: v3.0.3] — AI Theater & Command-Chain Overhaul, Two-Phase Japan Landings, High-Punch Templates & Full 5-Pillar Automation Effectiveness (HOI4 `1.20.*`)
- **AI Theater Consolidation, Command Chain & Offensive/Invasion Will (`DHGE_ai_defines.lua`)**: Rewrote verified HOI4 `1.20.1.0` `NMilitary`, `NAI`, `NAITheatre`, and `NNavy` defines to eliminate 40+ tiny fragmented armies (`CORPS_COMMANDER_DIVISIONS_CAP = 24`, `FIELD_MARSHAL_DIVISIONS_CAP = 24`, `AI_THEATRE_GENERATION_MINIMUM_STATE_COUNT = 8`, `MAX_DISTANCE_TO_MERGE = 450`, `MAX_UNITS_FACTOR_FRONT_ORDER = 1.4`, `AREA_DEFENSE_BASE_IMPORTANCE = 15`, `GARRISON_FRACTION = 0.0`, `AIFC_MAX_NR_FRONTS = 1`), significantly raised AI offensive & micro-attack aggression (`PLAN_VALUE_TO_EXECUTE = -0.45`, `PLAN_ACTIVATION_SUPERIORITY_AGGRO = 1.60`, `MAX_MICRO_ATTACKS_PER_ORDER = 8`), and doubled naval invasion punch (`BASE_NAVAL_INVASION_DIVISION_CAP = 10`, `NAVAL_INVASION_PLAN_CAP = 6`, `NAVAL_INVASION_PREPARE_DAYS = 35`, `MIN_INVASION_PLAN_VALUE_TO_EXECUTE = -0.10`, `MAX_INVASION_SIZE = 16`, `FAILED_INVASION_AVOID_DURATION = 90`).
- **Two-Phase Japanese Amphibious Landings, Active Barbarossa & Macro Air/Land Rebalance**:
  - Split Japan's amphibious AI (`DHGE_ai_theaters_east_asia.txt`) into **Phase 1 (Shanghai `868` / Suzhong `1621` / Subei `598` / Qingdao `743`)** with missing East China Sea (`76`), Yellow Sea (`77`), Bohai Sea (`210`), and Coast of Japan (`90`) `naval_dominance` + `front_control priority = 1200 ordertype = invasion execute_order = yes` while strictly blocking premature Guangdong/Fujian/Guangxi landings until Shanghai, Nanjing, and Qingdao fall, followed by **Phase 2 (Hainan `591` / Chaoshan `593` / Guangzhou `592`)** with naval & air umbrellas.
  - Added `DHGE_AI_GER_Barbarossa_Active_Push` (`priority = 1250`) overriding DH's fuel-hoarding Eastern Front consolidation freeze, fixed Vichy `Fall_of_France` checks in Barbarossa safety launch and Allied Overlord (`18/16/42` naval dominance + invasion execute orders), restored Luftwaffe fighter/CAS production floor (`DHGE_AI_GER_Luftwaffe_Floor`), capped runaway Soviet air inflation (`DHGE_AI_SOV_Air_Cap`), strengthened Japan air/marine/army expansion (`DHGE_AI_JAP_Army_Expansion`), and tightened AI China military-factory/division caps (`-240` / `-1500`).
- **Combat-Optimized AI Templates & Zero-Error Lock/Tech Isolation**:
  - Blocked all **41** DH `country_lock_all_division_template = yes` TAGs (9 majors + 20 Latin American map-simplification tags + 12 Reichskommissariats) in Track A (`DHGE_ai_templates.txt`, enforced by new `[ai-tpl-lock]` guard in `tools/check_mod.py` & `tools/test_tools.py` `23/23 OK`), upgraded Track B templates (`DHGE_ai_templates_on_actions.txt`) to full combat punch (`25.5w` full-artillery European Inf / `24w -> 27.5w` JAP Inf / `26w` Marines / `24w` Mountaineers / `25.5w` Mot-Arty / `36w` Major Medium Armor / `40w` Panzer Spearhead with `signal_company`, `field_hospital`, and `anti_tank_battery`), split out monthly `light_armor -> medium_armor` migration (Stage 2B), and tech-gated all 7 focus-spawned armored guard effects to eliminate weekly `memfile:31` errors.
- **Full 5-Pillar Automation Hub Effectiveness Fix**:
  - **Auto-Trade**: Lowered `law_free_trade -> law_export_focus` emergency shift to `50 PP`, added live `modifier@min_export` retention compensation so 1 Civ ALWAYS delivers `+8` true net domestic units, and enforced a hard **30% available Civ cap** so Auto-Trade never starves Auto-Construction.
  - **Auto-Research**: Added **Tier 0** priority in `tools/gen_auto_research.py` putting research speed, `Concentrated_Industry` / `Dispersed_Industry`, `Mass_Production`, construction, and core weapon techs ahead of power-grid techs; one-click Enable All now automatically leases 2 slots on 4-slot majors (`DHGE_ar_target_slots = 2`) with Slot 2 diversifying into `Top-2 -> Top-3` buckets and full start/completion logging.
  - **Auto-Construction & Auto-Production**: Raised default construction batch from `5 -> 10` Civs with same-tick double-booking prevention and `DHGE_AC_START` logs; added steady-state `DHGE_dyn_auto_economy` coordination (`+8%` efficiency growth, `+5%` max efficiency, `+5%` retention/start) while Auto-Production is enabled, dropped the 8-week post-spawn cooldown, and lowered Window B absorption to `delta_mils >= 1`.
- **Clean Day-1 UI & Pause Menu**: Suppressed legacy DH v1.1 `_Features_Window_scripted_gui.txt` and `_Welcome_Screen_scripted_gui.txt` popups (eliminating residual legacy banners and Day-1 `Esc` focus capture) and hid `menu_playthrough_stats_button` (`游玩概览`) cleanly in `ingamemenu.gui`.
- **Global Focus-Tree Historical Fidelity, Special-Branch Entry Gates & Companion Decisions (`37` Trees + `58` Decisions)**:
  - Locked Historical Mode (`is_historical_focus_on = yes`) cleanly across all 37 focus trees, all 24 AI strategy plans, Day-1 split events (`DHGE_v3_split.1..6`), `GER_The_Final_Struggle` (`tools/focus_patches.json`), and alt-history decisions (`DHGE_med_world_decisions`, `DHGE_phase6_decisions`, `DHGE_phase3_warlords_decisions`, `DHGE_sd_diplomacy_decisions`, `DHGE_phase_c_decisions`, `DHGE_pd.34`): fixed 1933 Republican Spain (`SPA`) staying democratic until the 1936 Civil War while Nationalist Spain (`SPN`) shares `DHGE_SPA_tree` on Franco's path; fixed `DHGE_CHI_chiang_plan` on `DEFAULT`/`HISTORICAL`; fixed `RAJ` to historical Dominion; locked all 11 secondary powers and all 9 multi-TAG regional/warlord/commissariat/universal trees (~290 TAGs) to their historical 1933 government/alignment.
  - Added rich **special-branch entry prerequisites (`available = { ... }` with localized tooltips, BoP/crisis/popularity gates, and 58 companion Political Crossroads preparation decisions in `DHGE_path_triggers_decisions.txt`)** plus realistic chronological & world-tension gates on ~65 previously ungated war, faction, and annexation focuses.
- **Focus-Tree De-Bloat, Duration Fix, 100% Hand-Painted Native Icon Overhaul, China Structural Debuffs & German Vassal Cooperation Branch**:
  - Fixed all **`1,021`** broken 7-day (`cost <= 14`, due to DH `FOCUS_POINT_DAYS = 1`) focuses across 15 major trees to realistic `28/35/42`-day durations, stripped `897` hollow stat-padding enrichment blocks, pruned `81` duplicate/filler focuses from China (`240 -> 159`, re-wiring all events & ideas cleanly) and `40` empty tail focuses from Red China (`210 -> 170`), and cut non-industrial factory-drip inflation across `SPA`, `POL`, `MAN`, `ITA`, `CHI`, and `PRC`.
  - Replaced all **`3,317`** procedural flat placeholder (`GFX_DHGE_goal_*`) and broken/cross-country icons across all 39 focus files with **100% verified hand-painted Darkest Hour 1.1.1.6 native icons** (zero duplicates per tree, zero flat placeholders, zero foreign-country icons).
  - Strengthened China's 1933–1942 challenge curve with **6 authentic structural debuffs** (harsher 5-tier Antiquated Army, heavier Warlord Disobedience, new `DHGE_CHI_unequal_treaties`, new 3-stage `DHGE_CHI_agrarian_backwardness_1..3`, new `DHGE_CHI_bureaucratic_corruption`, and escalating 3-stage wartime Fabi hyperinflation), flipped China's Day-1 dynamic modifiers to realistic 1933 deficits, and wired progressive debuff cures into China's core focuses and reform decisions.
  - Added a **16-focus Berlin New Order & Reich Protectorate Cooperation shared branch (`DHGE_ger_vassal_shared_focus.txt`, mounted on 9 European/RK/universal trees via `allow_branch = { is_subject_of = GER ... }`)**, 9 cooperation national spirits, and 4 companion vassal decisions (`DHGE_ger_vassal_decisions.txt`) tailored for Reichskommissariats (`RUK/RMO/ROS/RKA/RKS/RTU/RUR/RSB/GGP/PBM/RND/RNR/RBF/RHI/RHD/RWA/RCG`), Denmark (`DEN`), Austria (`AUS`), Norway (`NOR`), Low Countries, Slovakia, Croatia, Ukraine, Belarus, and all released German puppets.
  - Added 3 permanent regression guards (`[focus-cost-guard]`, `[focus-icon-art]`, `[hist-path-guard]`) in `tools/check_mod.py` with matching unit test in `tools/test_tools.py` (`24/24 OK`).

### Internal Pre-Release [legacy label: v3.0.2] — Crash-Free Dynamic Auto-Trade, Barbarossa Tempo Restoration & AI/UI Closure (HOI4 `1.20.*`)
- **Crash-Free Pillar 5 Auto-Trade (`DHGE_dyn_auto_trade`)**: Eliminated the `CCreateImportEffect::Execute` NULL-pointer CTD (`create_import`) by rebuilding Layer 2 strategic resource procurement onto HOI4 `1.20` verified dynamic modifier variables (`country_resource_<res>` + `civilian_factory_use`, 1 Civ = 8 resource units), strictly gated on live non-hostile/non-embargoed exporters and convoy availability, with automatic surplus contract trimming that refunds Civs to construction, explicit `swap_ideas` trade-law transitions, and entry-point diagnostic logs (`DHGE_ATR_TICK_START`, `DHGE_ATR_LAW_SHIFT`, `DHGE_ATR_IMPORT`, `DHGE_ATR_TRIM`, `DHGE_ATR_BLOCKADE`).
- **Historical AI Germany 1940–1941 War Tempo (`GER.txt` + War-Room Assist)**: Relocated 13 `DHGE_hist_*` focuses out of Germany's 1940 focus queue to post-`GER_Eye_to_The_East` (1942+) via `tools/build_ai_plan_override.py`, restoring DH's historical Weserübung (1940) and Barbarossa (1941) timeline, plus added a historical AI Germany Command Power & Summer 1941 Barbarossa safety launch assist.
- **Dual-Track AI Template Isolation & Early Armor Unlock**: Blocked all 9 `country_lock_all_division_template = yes` majors (`GER/ENG/FRA/POL/JAP/ITA/USA/SOV/FIN`) from Track A (`DHGE_ai_templates.txt`), capped Track A support companies at `<=5`, strictly tech-gated `Artillery_1910`, `Anti_Aircraft_Gun_1914`, `Motorized_1916`, and `Anti_Tank_Gun_1935` across Track A & Track B, kept `is_locked = yes` + `force_allow_recruiting = yes` on Track B major templates, and decoupled Stage 1A Light Armor (`1935.1+`) and Stage 2 Medium Armor (`1936.6+`) from `Motorized_1932` so AI majors field armored divisions years earlier while eliminating rejected `create_division_template_command` and `memfile:31` archetype errors.
- **Air/Land Balance & Invalid AI Command Cleanup**: Added dedicated minimum air-factory floors (`fighter_equipment`, `Attacker_equipment`, `nav_bomber_equipment`) for Italy and Japan, added a mid-war AI China military-factory & division cap (preventing runaway 582-division / 194-MIL inflation), removed orphaned `DHGE_ai_fleets.txt` / `DHGE_ai_taskforces.txt` (clearing `merge_navies`), restored DH-safe invasion/air defines (`MIN_INVASION_PLAN_VALUE_TO_EXECUTE = 0.10`, `ESTIMATED_CONVOYS_PER_DIVISION = 12`, `LAND_COMBAT_ANTI_LOGISTICS_PER_ENEMY_ARMY = 0.0`, `STR_BOMB_MIN_EXCORT_PLANES = 800`), and guarded `add_resistance` in `DHGE_v3_core_decisions.txt` with `has_resistance = yes`.
- **UI Focus & Pause-Menu Branding Closure**: Removed the final `click_to_front = yes` trap from `DHGE_startup_ui.gui`, added `dirty` refresh triggers to all top-level scripted GUIs (`Auto Hub`, `Startup Wizard`, `Super-Events`, `Dashboard`, `Path Guides`), overrode `_How_To_Play_Window_scripted_gui.txt` to clear residual legacy version text & patch-notes icon from the pause menu, and added a CJK-safe Shattered Dawn version badge inside `ingamemenu.gui`.
- **Offline Regression Guards**: Added `[create-import-ctd]` and `[click-to-front]` permanent guards to `tools/check_mod.py` with unit tests in `tools/test_tools.py` (`22/22 OK`).

### Internal Pre-Release [legacy label: v3.0.1] — 5-Way Automation (Auto-Trade), Live Runtime Stability Fixes & UI/Narrative Polish (HOI4 `1.20.*`)
- **Pillar 5 Auto-Trade & Upgraded 6-Tab Automation Hub (`DHGE_auto_trade_effects.txt`)**: Upgraded player automation from 4-way to **5-way closed-loop** (Research / Templates / Production / Construction / Trade) with a new Tab 6 in `DHGE_auto_hub.gui`. Layer 1 automatically tightens trade laws (`law_free_trade` → `law_export_focus` → `law_limited_exports` → `law_closed_economy`, respecting cooldowns and autarky locks); Layer 2 executes native HOI4 `1.20` `create_import` across all 7 strategic resources (`steel`, `coal`, `aluminium`, `tungsten`, `rubber`, `chromium`, `oil`) with friendly/neighbor scoring, convoy checks, civilian reserve floors, and blockade signaling to Auto-Construction.
- **Adaptive Auto-Construction & Completion Counters**: Added adaptive `15 / 10 / 5` civilian-factory batch sizing (eliminating idle `5–9` factory dead-zones), real completed-building counters (`Civ / Mil / Infra-Other`) displayed in Tab 5, and `DHGE_AC_DONE` diagnostic logs.
- **Live Runtime & AI Stability Fixes**:
  - Fixed `AI tried to post an invalid command: create_division_template_command` by strictly tech-gating every inactive/equipment-gated support and line battalion in Track A (`DHGE_ai_templates.txt`), adding a zero-tech minor fallback, and unlocking Track B armor/motorized templates (`DHGE_ai_templates_on_actions.txt`) so AI actively spawns and expands armored divisions.
  - Fixed `memfile:31: add_equipment_to_stockpile: adding an archetype equipment` by deferring `anti_tank_company` in AI templates until `Anti_Tank_Gun_1935` is researched and replacing bare `infantry_equipment` in `CHI`/`JAP` starting histories with `Small_Arms_equipment_1916`.
  - Eliminated hourly `Dropped command: order_delete_command` battleplan thrash in `DHGE_ai_defines.lua`, eliminated all 9 duplicate `ai_navy/goals` errors by migrating naval priorities cleanly into `common/ai_strategy/DHGE_ai_naval_strategy.txt`, and guarded historical AI Italy's Latin Axis decision flag to suppress broken Spanish-scope log spam.
  - Eliminated `on_startup` `root: Invalid Scope` / `has_wargoal_against` errors in `DHGE_auto_sense_effects.txt`, fixed `army_experience` → `has_army_experience` triggers in `DHGE_chi_focus.txt` and `DHGE_sov_red_focus.txt`, and replaced all 10 invalid dynamic equipment tokens (`fighter_equipment`, `Attacker_equipment`, `medium_tank_aa_equipment`).
- **UI Branding, Regime-Gated Boards & Narrative Polish**:
  - Fixed garbled Chinese characters (`??????????`) on the main menu version badge by switching `dh_version_label` from Latin-only `Bebas_Neue_20` to CJK-capable `hoi_20b`.
  - Replaced the in-game pause menu header artwork (`pause_menu_bg.png`) with the `Darkest Hour: Shattered Dawn` emblem and hid external legacy social links in `ingamemenu.gui`.
  - Restricted the Parliament board strictly to parliamentary/electoral states (excluding one-party regimes), gated the Global Flashpoints board to major powers/faction leaders/industrial powers, gated the China board button in the Dashboard to Chinese-sphere tags, and rebuilt all 32 board action buttons onto native clickable HOI4 button sprites with `dirty` UI refresh.
  - Cleaned all 6 Day-1 startup split events (`DHGE_v3_split.1..6`, EN/CN) and 417 Western-major focus descriptions into pure historical prose free of internal design jargon or stray line breaks.
- **Offline Regression Guards**: Added 4 automated guards to `tools/check_mod.py` (with unit tests in `tools/test_tools.py`) covering bare experience triggers, invalid dynamic equipment tokens, duplicate `ai_navy/goals` objective types, and Latin-only fonts on `dh_version_label`.

### Internal Pre-Release [legacy label: v3.0.0] — Flagship 12-Major Deep Overhaul, 4-Way Closed-Loop Automation & Complete AI Redesign (HOI4 `1.20.*`)
- **12 High-Density Major Powers (`2,990` Core Focuses, `1,058` New Chained Events)**: Rebuilt `GER`, `SOV`, `CHI`, `PRC`, `JAP`, `USA`, `ENG`, `FRA`, `ITA`, `SPA`, `POL` (full 180-focus rewrite), and `MAN` with 4-act `allow_branch` unfolding, `8.27–11.95` average completion-reward depth, 12 extreme-event Balance of Power systems (84 ranges), 29 multi-variable Dynamic Modifiers, 7 embedded decision-category councils, 1933.1.1 Day-1 clean branch splitting, and anti-exploit cooldowns on all interactive boards.
- **4-Way Closed-Loop Player Automation (`DHGE_auto_*`)**: Upgraded to a 4-phase `on_weekly` engine (`is_ai = no`, zero `on_daily`) uniting:
  - **Smart Research v2**: DAG cycle-safe 8-domain dynamic scoring + 18 XOR industrial strategies (compressed `-68.5%` from 1.19 MB to 376 KB, `<=45` checks/pick).
  - **5-Layer Hybrid Production Automation**: Per-archetype 4-week stock+fielded velocity sensors, idempotent Window A/B line spawning (discrete `1..5` factory dispatch), automatic XP variant design (`mark_older_equipment_obsolete = yes`), `DHGE_dyn_auto_economy` smoothing, and wartime civ-to-mil conversion.
  - **Combat-Optimal DH Templates v2**: 7 roles tuned to DH terrain widths (`18w/22.5w/23w/24w->30w->42w/23w Mtn/24w Mar/16w Air-Droppable Para`) guarded by 3 anti-deficit hard gates feeding reverse pull signals to Research and Production.
  - **Maximized Construction v2 & 5-Tab Hub**: Exact DH powered-speed & per-building formulas, dynamic civ-to-mil inflection, deterministic Top-1 state scoring, energy/resource keystone guards, railway/supply-hub construction, and an upgraded 5-Tab Esc-safe `DHGE_auto_hub.gui`.
- **Comprehensive AI Combat, Production & Naval Overhaul (`DHGE_ai_*`)**: Added 63 verified HOI4 `1.20.1.0` defines (`DHGE_ai_defines.lua`), dual-track AI division templates (Track A `DHGE_ai_templates.txt` + Track B 9-major `DHGE_ai_templates_on_actions.txt` clearing `AI_Using_Premade_Templates`), fixed 3-hangar CV / legal-slot DD/CL / radar BB designs, 3.5:1–4:1 screened naval taskforces + pure submarine wolfpacks, and 5 dynamic economy & theater strategy modules (fixing Barbarossa `A && !A` deadlock, North Africa 7-AND starvation, 22 dead `mechanized` roles, East China amphibious landings, and full integration with 18 `DHGE_ai_stance_*` route flags and 5-tier Sino-Japanese rebalance).
- **Scale & Gate Summary**: `1,297` mod files, `4,688` new focuses, `1,637` total events, `21,854` EN/CN localisation pairs, `0` errors / `0` warnings across all offline verification gates.

### Internal Pre-Release [legacy label: v2.0.0] — Deep Systems, UI Overhaul & 12 Dedicated Mid-Power Focus Trees (HOI4 `1.20.*`)
- **UI & Visual Overhaul**: Added **240** bespoke heraldic focus icons (with matching `_shine` animations), **160** bespoke national spirit icons, **16** Balance of Power medallions, **4** custom focus titlebar styles (`DHGE_style_*`), **12** bespoke archival `488×82` decision-category banners, dark-slate/burnished-gold UI frame upgrades, active-tab gold highlight overlays on the 16-Page Path Guides, and verified engine sound hooks on Super-Events.
- **Deep Gameplay Mechanics**: Added **8** Balance of Power systems (`GER`, `CHI`, `SOV`, `JAP`, `USA`, `FRA`, `ITA`, `MAN`), **8** live variable-backed Dynamic Modifiers, **36** timed crisis countdown missions (`days_mission_timeout` + defuse decisions + escalation events), **42** map-targeted interactive diplomatic/military decisions, and **30** three-choice strategic dilemma summits (90 distinct trade-off options).
- **3 Bespoke Interactive Gameplay Panels (Esc-Safe)**: China Warlord Loyalty & Unification Board (`SHX/SCP/GND/GXC/YUN/XIJ/QIH/NXA`), National Parliament & Congress Legislation Tracker, and Global Flashpoint Conference Board — accessible directly from `DHSD Hub` or Decisions.
- **12 Dedicated Mid-Power Focus Trees (+1,008 Focuses)** & **4 Core Chinese Warlord Branches (+16 Focuses)**: Full 84-focus, 4-path bespoke trees for `POL`, `TUR`, `HUN`, `ROM`, `CZE`, `FIN`, `RAJ`, `CAN`, `BRA`, `MEX`, `PER`, and `EGY` (`add = 22`), plus exclusive `allow_branch` content for Shanxi (`SHX`), Guangxi (`GXC`), Xinjiang (`XIJ`), and Ma Cliques (`QIH`/`NXA`). Total mod scale: **37 focus trees, `3,616` new focuses, `14,436` EN/CN localisation pairs**.

### Internal Pre-Release [legacy label: v1.0.6] — Live-Test Hardening, Historical Pacing & Standalone Polish (HOI4 `1.20.*`)
- **Universal Sovereign Tree Activated (`default = no, factor = 10`)**: Eliminated the `1,078`-line `Only one national focus tree should be default` engine conflict while cleanly giving every remaining minor/releasable/civil-war TAG our 70-focus sovereign tree.
- **30 Formable Nations & Warlord Unification Hardened**: Added `is_subject = no`, `date > 1936.1.1`, multi-nation capital conquest requirements (verified `0/30` satisfiable on Day 1 across all 359 TAGs), historical-AI suppression, clean 5-ideology CN cosmetic naming, and gated `DHGE_cwl.7` behind controlling Nanjing (`613`) + Beijing (`608`) + a global one-shot flag.
- **Restored 1937 Sino-Japanese War Historical Pacing**: Gated Day-1 `CHI` (`DHGE_CHI_reclaim_manchuria`) and `PRC` (`DHGE_PRC_war_of_resistance`) wargoals on `JAP`/`MAN` behind war status or `date > 1937.7.1`, and gated `on_monthly_JAP` Marco Polo Super-Event (`#19`) & Stage 1 Escalation behind `date > 1936.6.1`.
- **Fixed Super-Event `Esc` Focus Lock**: Removed `click_to_front = yes` from `DHGE_super_event_window`, added `shortcut = "ESCAPE"` to dismiss/close buttons across all custom UI panels, and cleared `DHGE_se_id` on close.
- **Eliminated Runtime `_small` & Equipment Archetype Errors**: Patched all 39 character portrait sub-blocks missing `small`, converted all 84 `add_equipment_to_stockpile` calls across 34 files to verified concrete DH equipment variants (`Small_Arms_equipment_1916`, `Artillery_equipment_1916`, `Anti_Aircraft_Gun_equipment_1914`, `Support_equipment_1`, `Motorized_equipment_1916`, `convoy_1`), and added permanent `[focus-default]`, `[char-block-small]`, and `[equip-archetype]` checks to `tools/check_mod.py`.
- **Visual, Art & Attribution Polish**: Re-rendered Super-Events `#31–#40` using authentic archival loading-screen photography; added bespoke Manchukuo decision banner (`GFX_DHGE_hdr_man` with Manchukuo flag); populated `MAN` and `SPA` bookmark card spirits; updated all remaining `30` poster counts to `40`; fixed Germany & Tab 16 guide line wraps; generalized Latin American focus titles; added `CREDITS_AND_ATTRIBUTION.md` crediting Darkest Hour & Darkest Hour CN inside the standalone package.

### Internal Pre-Release [legacy label: v1.0.5] — Global 359-TAG Expansion & Standalone Single-Subscription Release (HOI4 `1.20.*`)

### Standalone Architecture & Brand Independence
- **Zero-Dependency Standalone Packaging (`tools/build_standalone_release.py`)**: Players now subscribe to **one single mod** (`Darkest Hour: Shattered Dawn` / `至暗时刻：破碎黎明`) with zero external Steam Workshop dependencies and complete `replace_path` isolation.
- **Complete Brand Independence**: Purged all legacy third-party mod strings from all files, comments, UI, and public docs, backed by a permanent check in `tools/check_mod.py`.

### Live Bug Fixes (from v1.0 Real-Machine Run on HOI4 `1.20.1.0`)
- Replaced 6 deprecated/invalid HOI4 `1.20` modifiers (`air_carrier_present_factor`, `air_interception_attack_factor`, `air_paradrop_attack_factor`, `air_naval_strike_attack_factor`) and fixed `cat_anti_air` -> `anti_air`.
- Deduplicated 3 case-insensitive National Spirit ID collisions and added permanent case-insensitive duplicate checking to `tools/check_mod.py`.
- Guarded all 10 `GER_Kurt_von_Schleicher_Deputy` checks with `has_character = GER_Kurt_von_Schleicher` to prevent post-1934 retirement log errors.
- Rebuilt `DHGE_1933_expanded.txt` to match the exact 7-major card artwork slot order (`FRA, USA, ENG, GER, ITA, JAP, SOV`) + `"---"` (`Other Countries`) + 4 minor cards (`CHI, PRC, SPA, MAN`) with 100% verified ideas and focuses.
- Re-anchored German historical pre-war AI strategy focuses after `GER_Kriegswirtschaft` so historical AI Germany initiates the Poland campaign on schedule in September 1939.
- Fixed Germany Path Guide line wrapping and re-rendered Super-Event `#18` with paired Spanish/Italian flags.

### Massive Content Expansion (359 / 359 TAGs Covered)
- **Republic of China (`CHI`)**: Activated `DHGE_CHI_tree` automatically on Day 1 and expanded by +25 focuses (`139 -> 164`), 6 spirits, and 6 interactive events.
- **Manchukuo (`MAN`)**: Brand-new 120-focus Day-1 overhaul with 5 major paths (Kangde Qing Restoration, Kwantung-Mangyo Five-Year Plan, Northeast Patriotic Revolt, Harbin White Eurasia, Northeast Red Liberation), 18 spirits, 12 events, 6 decisions, 4 custom flags, Game Rule `DHGE_MAN_PATH`, and 5 AI strategy plans.
- **All 18 Chinese Warlords & Frontier Cliques**: 96-focus Day-1 tree (Federalist China, Nationalist Orthodoxy, Iron Regional Hegemon, Frontier People's Revolution), 14 spirits, 8 events, 6 decisions, and 2 unification flags.
- **Asia-Pacific (27 TAGs) & Commonwealth Dominions (20 TAGs)**: 84 + 88 Day-1 focuses, 24 spirits, 16 events, and 10 decisions.
- **Central-Eastern Europe & Balkans (35 TAGs + optional POL) & Western/Nordic Europe (33 TAGs)**: 100 + 88 Day-1 focuses, 26 spirits, 16 events, and 11 decisions.
- **Latin America (25 TAGs), Middle East & Africa (68 TAGs + optional ETH), Occupation Commissariats (21 TAGs), & Universal Sovereign Tree (all remaining TAGs)**: 84 + 84 + 64 + 70 Day-1 focuses, 36 spirits, 22 events, and 12 decisions—guaranteeing **359/359 TAGs** have full playable focus trees with zero blank screens.
- **30 Formable Nations System**: 30 unification decisions across every continent with 30 custom 3-size TGA flags, 5-ideology dynamic bilingual names, 6 formable-tier spirits, and 30 celebration events.
- **40 Super-Events & 16-Page Path Guides**: Added 10 archival Super-Event posters (`#31–#40`) and expanded the in-game Path Guides panel from 10 to 16 tabs in a clean `4×4` layout.

### Internal Pre-Release [legacy label: v1.0.0] — Initial Public Release Candidate
- First full HOI4 `1.20.*` adaptation, 10-Major overhauls (`1,546` new focuses), Sino-Japanese War 5-Tier Rebalance, 30 Super-Events, 10-Tab Path Guides, 12 HD loading screens, and full bilingual readability overhaul.
