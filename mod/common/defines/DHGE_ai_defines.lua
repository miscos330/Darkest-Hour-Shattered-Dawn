-- Darkest Hour: Shattered Dawn (v3.0.3) - AI Theater, Command Chain & Warfare Defines
-- Loads after DH common/defines/01_DH.lua (ASCII 'D' > '0').
-- Every define key verified verbatim against HOI4 1.20.1.0 common/defines/00_defines.lua & DH 01_DH.lua.

-- =========================================================
-- 1. Command Chain & Army Group Consolidation (Anti-Fragmentation)
-- Restores 24-div Corps / 120-div Army Group caps and locks Field Marshals to Army Groups
-- so AI stops splintering into 30+ 1-division unassigned armies & single-army Field Marshals.
-- =========================================================
NDefines.NMilitary.CORPS_COMMANDER_DIVISIONS_CAP = 24                    -- VAN: 24   | DH: 16 (forced 1.5x army bloat)
NDefines.NMilitary.FIELD_MARSHAL_DIVISIONS_CAP = 24                      -- VAN: 24   | DH: 16
NDefines.NMilitary.FIELD_MARSHAL_ARMIES_CAP = 5                          -- VAN: 5    | DH: 5
NDefines.NAI.ARMY_LEADER_ASSIGN_KEEP_CURRENT_LEADER_FACTOR = 1.6         -- VAN: 1.2  | Reduce leader shuffling
NDefines.NAI.ARMY_LEADER_ASSIGN_DONT_STEAL_OTHER_FACTOR = 0.50           -- VAN: 0.75 | Stop stealing generals across armies
NDefines.NAI.ARMY_LEADER_ASSIGN_FIELD_MARSHAL_TO_ARMY = -1000            -- VAN: -500 | Reserve Field Marshals for Army Groups
NDefines.NAI.ARMY_LEADER_ASSIGN_EMPTYNESS_MALUS = 0.65                   -- VAN: 0.20 | Prefer filling full armies over 1-div crumbs
NDefines.NAI.NEW_LEADER_EXTRA_CP_FACTOR = 1.2                            -- VAN: 2.0  | Recruit generals promptly
NDefines.NAI.ORDER_ASSIGNMENT_DISTANCE_FACTOR = 150.0                    -- VAN: 100  | Keep geographically coherent armies
NDefines.NAI.REASSIGN_TO_ANOTHER_FRONT_FACTOR = 0.25                     -- VAN: 0.5  | DH: 0.8 (eliminates front ping-pong)
NDefines.NAI.REASSIGN_TO_ANOTHER_FRONT_IF_IN_COMBAT_FACTOR = 0.05        -- VAN: 0.2  | Never yank engaged units off combat

-- =========================================================
-- 2. AI Theater Architecture & Front/Area Demand Hygiene
-- Merges micro-theaters into cohesive regional theaters and curbs DH's 3.0x front / 2.0x area inflation
-- that starved armies and spammed order_new_root_command.
-- =========================================================
NDefines.NAITheatre.AI_THEATRE_GENERATION_BORDER_SIZE_RESTRICTION = 16   -- VAN: 7    | DH: 20
NDefines.NAITheatre.AI_THEATRE_GENERATION_MINIMUM_STATE_COUNT = 4        -- VAN: 3    | Safe merge without 2-7 state recursion
NDefines.NAITheatre.AI_THEATRE_GENERATION_MAX_DISTANCE_TO_MERGE = 280    -- VAN: 200  | Safe theater merge distance
NDefines.NAITheatre.AI_THEATRE_GENERATION_MAX_DISTANCE_TO_FILL = 380     -- VAN: 350  | Fewer, cleaner theaters
NDefines.NAITheatre.AI_THEATRE_STATE_UPDATE_MAX_STATE_COUNT_TO_EXPAND = 60 -- VAN: 25 | DH: 100
NDefines.NAITheatre.AI_THEATRE_BREAKDOWN_MIN_STATE_COUNT = 3             -- VAN: 3    | Prevents merge/breakdown loop CTD
NDefines.NAITheatre.AI_THEATRE_BREAKDOWN_MAX_DISTANCE_TO_MERGE = 280     -- VAN: 200
NDefines.NAITheatre.AI_THEATRE_DISTRIBUTION_SAME_THEATRE_SCORE_MODIFIER = 1.0 -- VAN: 1.0 (engine max 1.0; avoids clamp warning)
NDefines.NAITheatre.AI_THEATRE_DISTRIBUTION_MAX_PERCENT_UNMET_DEMAND_PER_FRONT = 0.20 -- VAN: 0.5 | Cut order churn
NDefines.NAITheatre.AI_THEATRE_AI_FRONT_MIN_DESIRED_RATIO = 0.28         -- VAN: 0.18 | Concentrate weight on decisive fronts

NDefines.NAI.MAX_UNITS_FACTOR_FRONT_ORDER = 1.4                          -- VAN: 1.0  | DH: 3.0 (was starving other fronts)
NDefines.NAI.DESIRED_UNITS_FACTOR_FRONT_ORDER = 1.3                      -- VAN: 1.1  | DH: 3.0
NDefines.NAI.MIN_UNITS_FACTOR_FRONT_ORDER = 1.0                          -- VAN: 1.0  | DH: 2.0
NDefines.NAI.FRONT_UNITS_CAP_FACTOR = 12.0                               -- VAN: 15.0 | DH: 13.0
NDefines.NAI.MAX_UNITS_FACTOR_AREA_ORDER = 0.85                          -- VAN: 0.75 | DH: 2.0 (curbs rear-garrison spam)
NDefines.NAI.DESIRED_UNITS_FACTOR_AREA_ORDER = 0.75                      -- VAN: 0.70 | DH: 1.5
NDefines.NAI.MIN_UNITS_FACTOR_AREA_ORDER = 0.70                          -- VAN: 1.0  | DH: 1.0
NDefines.NAI.AREA_DEFENSE_BASE_IMPORTANCE = 15                           -- VAN: 30   | Fronts outrank rear garrisons
NDefines.NAI.GARRISON_FRACTION = 0.0                                     -- VAN: 0.0  | DH: 0.1 (no split holding sub-armies)
NDefines.NAI.MIN_AI_UNITS_PER_TILE_FOR_STANDARD_COHESION = 1.0           -- VAN: 1.5
NDefines.NAI.MIN_FRONT_SIZE_TO_CONSIDER_STANDARD_COHESION = 10           -- VAN: 12
NDefines.NAI.FALLBACK_LOSING_FACTOR = 0.0                                -- DH anti-thrash guard (prevents hourly order_delete)
NDefines.NAI.PLAN_MIN_SIZE_FOR_FALLBACK = 5000                           -- DH anti-thrash guard

-- =========================================================
-- 3. Offensive Initiative, Battleplan Execution & Manpower-Preserving Breakthroughs
-- Keeps AI decisive on favorable fronts while preventing suicidal 35%-strength meatgrinders
-- into fortified tiles (fixes GER 3.66M & JAP 4.59M casualty bleed in v3.0.3).
-- =========================================================
NDefines.NAI.PLAN_VALUE_TO_EXECUTE = -0.25                               -- VAN: -0.5 | DH: -0.35 (balanced offensive trigger)
NDefines.NAI.PLAN_AVG_PREPARATION_TO_EXECUTE = 0.40                      -- VAN: 0.5  | Build brief planning bonus before push
NDefines.NAI.PLAN_ACTIVATION_SUPERIORITY_AGGRO = 1.45                    -- VAN: 1.0  | DH: 2.0
NDefines.NAI.ATTACK_HEAVILY_DEFENDED_LIMIT = 0.78                        -- VAN: 0.5  | DH: 0.9 (stop bashing Maginot/rivers/mountains)
NDefines.NAI.CANCEL_COMBAT_MIN_DURATION_HOURS = 48                       -- VAN: 48   | DH: 60
NDefines.NAI.ORG_UNIT_NORMAL = 0.50                                      -- VAN: 0.35 | DH: 0.60 (preserve division cohesion)
NDefines.NAI.STR_UNIT_NORMAL = 0.55                                      -- VAN: 0.40 | DH: 0.60 (stop hollowing manpower/rifles)
NDefines.NAI.ORG_UNIT_WEAK = 0.32                                        -- VAN: 0.25 | DH: 0.45
NDefines.NAI.STR_UNIT_WEAK = 0.38                                        -- VAN: 0.30 | DH: 0.45
NDefines.NAI.PLAN_FACTION_STRONG_TO_EXECUTE = 0.48                       -- VAN: 0.50 | DH: 0.50
NDefines.NAI.PLAN_FACTION_NORMAL_TO_EXECUTE = 0.60                       -- VAN: 0.65 | DH: 0.65
NDefines.NAI.PLAN_FACTION_WEAK_TO_ABORT = 0.45                           -- VAN: 0.65 | DH: 0.45 (abort stalled meatgrinders)
NDefines.NAI.PLAN_ATTACK_MIN_ORG_FACTOR_LOW = 0.75                       -- VAN: 0.85
NDefines.NAI.PLAN_ATTACK_MIN_ORG_FACTOR_MED = 0.60                       -- VAN: 0.70
NDefines.NAI.PLAN_ATTACK_MIN_ORG_FACTOR_HIGH = 0.40                      -- VAN: 0.45
NDefines.NAI.PLAN_ATTACK_MIN_STRENGTH_FACTOR_LOW = 0.75                  -- DH: 0.85
NDefines.NAI.PLAN_ATTACK_MIN_STRENGTH_FACTOR_MED = 0.62                  -- DH: 0.65
NDefines.NAI.PLAN_ATTACK_MIN_STRENGTH_FACTOR_HIGH = 0.48                 -- DH: 0.50
NDefines.NAI.AGGRESSIVENESS_CHECK_BASE = 1.35                            -- VAN: 1.50
NDefines.NAI.AGGRESSIVENESS_CHECK_CAREFUL = 0.55                         -- VAN: 0.60
NDefines.NAI.AGGRESSIVENESS_CHECK_PARTLY_FORTIFIED = 1.85                -- VAN: 2.00

NDefines.NAI.MAX_MICRO_ATTACKS_PER_ORDER = 8                             -- VAN: 3    | DH: 12
NDefines.NAI.MICRO_POCKET_SIZE = 6                                       -- VAN: 4    | DH: 5
NDefines.NAI.MIN_PLAN_VALUE_TO_MICRO_INACTIVE = 0.10                     -- VAN: 0.25 | Exploit weak spots proactively
NDefines.NMilitary.PLAN_SPREAD_ATTACK_WEIGHT = 24.0                      -- VAN: 12.0 | DH: 200
NDefines.NMilitary.FRONTLINE_EXPANSION_FACTOR = 0.0                      -- DH anti-thrash guard
NDefines.NMilitary.PLAN_MIN_AUTOMATED_EMPTY_POCKET_SIZE = 15             -- DH anti-thrash guard
NDefines.NMilitary.PLAN_EXECUTE_CAREFUL_LIMIT = 12.0                     -- VAN: 25   | DH: 6.0

-- =========================================================
-- 4. AI Force Concentration (AIFC) - Single Focused Spearhead
-- Concentrates armor into 1 decisive spearhead instead of splintering into multiple micro-orders.
-- =========================================================
NDefines.NAI.AIFC_MAX_NR_FRONTS = 2                                      -- VAN: 4    | Focused spearheads without order thrash
NDefines.NAI.AIFC_UPDATE_FREQUENCY_DAYS = 14                             -- VAN: 5    | Stops order_new_root_command churn
NDefines.NAI.AIFC_UNIT_RATIO_BASE = 0.22                                 -- VAN: 0.15 | Full-corps breakthrough mass
NDefines.NAI.AIFC_CA_DIVISIONS_PER_PROVINCE = 4                          -- VAN: 3
NDefines.NAI.AIFC_ACTIVATE_AVG_ORG_RATIO_THRESHOLD = 0.30                -- VAN: 0.20 (was 0.55, blocked activation)
NDefines.NAI.AIFC_ACTIVATE_IN_POSITION_RATIO_THRESHOLD = 0.35            -- VAN: 0.30 (was 0.55, blocked activation)
NDefines.NAI.AIFC_TARGET_SUPPLY_HUB_BASE_SCORE = 35.0                    -- VAN: 20.0

-- =========================================================
-- 5. Naval Invasions & Supply Logistics
-- Larger, faster, decisively executed amphibious corps; rapid pivot away from failed ports.
-- =========================================================
NDefines.NNavy.BASE_NAVAL_INVASION_DIVISION_CAP = 10                     -- VAN: 4    | DH: 5 (5-div landings got crushed)
NDefines.NNavy.NAVAL_INVASION_PLAN_CAP = 4                               -- VAN: 1    | DH: 4 (curbs order_set_invasion_source spam)
NDefines.NNavy.NAVAL_INVASION_PREPARE_DAYS = 35                          -- VAN: 60   | Faster amphibious tempo
NDefines.NAI.MIN_INVASION_PLAN_VALUE_TO_EXECUTE = 0.05                   -- VAN: 0.3  | DH: 0.1 (launch without invalid-source rejects)
NDefines.NAI.MIN_INVASION_ORG_FACTOR_TO_EXECUTE = 0.38                   -- VAN: 0.4  | DH: 0.5
NDefines.NAI.INVASION_UNITS_READY_AT_MIN_PLAN = 0.65                     -- VAN: 0.75 | Launch with cohesive wave ready
NDefines.NAI.MAX_UNITS_FACTOR_INVASION_ORDER = 1.6                       -- VAN: 1.0  | DH: 1.3
NDefines.NAI.DESIRED_UNITS_FACTOR_INVASION_ORDER = 1.5                   -- VAN: 1.0  | DH: 1.3
NDefines.NAI.MIN_UNITS_FACTOR_INVASION_ORDER = 1.0                       -- VAN: 1.0  | DH: 1.0
NDefines.NAI.MAX_UNIT_RATIO_FOR_INVASIONS = 0.35                         -- VAN: 0.4  | DH: 0.35
NDefines.NAI.MAX_INVASION_SIZE = 16                                      -- VAN: 24   | Cohesive corps-sized wave
NDefines.NAI.INVASION_COASTAL_PROVS_PER_ORDER = 36                       -- VAN: 24   | Fewer, heavier landings (less churn)
NDefines.NAI.FAILED_INVASION_AVOID_DURATION = 90                         -- VAN: 60   | Avoid repeating failed beachheads
NDefines.NAI.FAILED_INVASION_AREA_PRIO_FACTOR = 0.25                     -- VAN: 0.50 | Strongly pivot after failure
NDefines.NAI.FAILED_INVASION_PORT_PRIO_FACTOR = 0.35                     -- VAN: 0.66
NDefines.NAI.ESTIMATED_CONVOYS_PER_DIVISION = 12                         -- Matches DH 12 (prevents invalid invasion source)

NDefines.NAI.MAX_SUPPLY_DIVISOR = 1.6                                    -- VAN: 1.75 | DH: 2
NDefines.NAI.DEFAULT_SUPPLY_TRUCK_BUFFER_RATIO = 1.5                     -- VAN: 1.5  | DH: 2.0
NDefines.NAI.UPDATE_SUPPLY_BOTTLENECKS_FREQUENCY_HOURS = 120             -- VAN: 168
NDefines.NAI.FIX_SUPPLY_BOTTLENECK_SATURATION_THRESHOLD = 0.75           -- VAN: 0.85
NDefines.NAI.DIVISION_SUPPLY_RATIO_TO_MOTORIZE = 0.85                    -- VAN: 0.80

-- =========================================================
-- 6. Construction Tempo, Templates, Deployment & XP Upgrades
-- =========================================================
NDefines.NAI.MAX_THREAT_FOR_FIRST_YEAR_CIVILIAN_MODE = 45                -- VAN: 60    | DH: 999
NDefines.NAI.WAIT_YEARS_BEFORE_FREER_BUILDING = 3                        -- VAN: 3     | DH: 6
NDefines.NAI.BUILD_REFINERY_LACK_OF_RESOURCE_MODIFIER = 0.005            -- VAN: 0.003 | DH: 0.0
NDefines.NAI.CONSTRUCTION_PRIO_CIV_FACTORY = 0.75                        -- VAN: 0.80  | DH: 0.80
NDefines.NAI.CONSTRUCTION_PRIO_MIL_FACTORY = 0.85                        -- VAN: 0.70  | DH: 0.70
NDefines.NAI.PRODUCTION_EQUIPMENT_SURPLUS_FACTOR = 0.85                  -- VAN: 0.8   | DH: 1
NDefines.NAI.UPGRADE_DIVISION_RELUCTANCE = 5.0                           -- VAN: 7     | DH: 7.0
NDefines.NAI.UPGRADES_DEFICIT_LIMIT_DAYS = 75                            -- VAN: 60    | DH: 30
NDefines.NAI.DEPLOY_MIN_TRAINING_WAR_FACTOR = 0.85                       -- VAN: 0.95  | DH: 0.7
NDefines.NAI.DEPLOY_MIN_EQUIPMENT_WAR_FACTOR = 0.85                      -- VAN: 0.95  | DH: 0.7
NDefines.NAI.DEFAULT_LEGACY_VARIANT_CREATION_XP_CUTOFF_LAND = 25         -- VAN: 35
NDefines.NAI.DEFAULT_LEGACY_VARIANT_CREATION_XP_CUTOFF_AIR = 20          -- VAN: 25
NDefines.NAI.DESIRE_USE_XP_TO_UPGRADE_LAND_EQUIPMENT = 2.5               -- VAN: 1.0
NDefines.NAI.DESIRE_USE_XP_TO_UPGRADE_AIR_EQUIPMENT = 3.0                -- VAN: 1.0

-- =========================================================
-- 7. Air & Naval Coordination (Curbs strategic_air & naval_mission_move spam)
-- =========================================================
NDefines.NAI.AIR_SUPERIORITY_FOR_FRIENDLY_CAS_RATIO = 0.75               -- Matches VAN 0.75 (curbs strategic_air_enable rejects)
NDefines.NAI.LAND_COMBAT_CAS_PER_ENEMY_ARMY = 20                         -- Matches DH 20 (reduces strategic_air_enable rejects)
NDefines.NAI.LAND_COMBAT_ANTI_LOGISTICS_PER_ENEMY_ARMY = 0.0             -- Matches DH 0 (prevents strategic_air_enable)
NDefines.NAI.LAND_DEFENSE_AIR_SUPERIORITY_IMPORTANCE = 1.2               -- VAN: 1.5   | DH: 0.8
NDefines.NAI.STR_BOMB_MIN_EXCORT_PLANES = 800                            -- Matches DH 800
NDefines.NAI.MAX_SCREEN_TASKFORCES_FOR_CONVOY_DEFENSE_MAX = 0.40         -- Matches DH 0.40 (curbs naval_mission_move & merge_navies)
