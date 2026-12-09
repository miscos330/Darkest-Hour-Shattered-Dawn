-- Darkest Hour: Shattered Dawn (v4.4.0) — Historical Combat Lethality & Casualty Calibration
-- Lowers raw strength/manpower bleed while accelerating org retreat so battles resolve
-- via maneuver, supply, and encirclement instead of 10M-40M frontal meatgrinders.

NDefines.NMilitary.LAND_COMBAT_STR_DAMAGE_MODIFIER = 0.034              -- VAN: 0.060 | ~43% lower raw strength bleed (midpoint pace for East Front & China)
NDefines.NMilitary.LAND_COMBAT_ORG_DAMAGE_MODIFIER = 0.068              -- VAN: 0.053 | +28% org damage (decisive breakthroughs without rapid CHI/Leningrad collapse)
NDefines.NMilitary.LAND_AIR_COMBAT_STR_DAMAGE_MODIFIER = 0.018          -- VAN: 0.035 | Curb raw CAS manpower wipe
NDefines.NMilitary.EQUIPMENT_COMBAT_LOSS_FACTOR = 0.58                  -- VAN: 0.70  | Higher battlefield equipment salvage/recovery
NDefines.NMilitary.ENCIRCLED_DISBAND_MANPOWER_FACTOR = 0.15             -- VAN: 0.20  | Curb encircled disband cheese
NDefines.NResistance.GARRISON_MANPOWER_LOST_BY_ATTACK = 0.010           -- VAN: 0.016 | Realistic occupation garrison bleed

-- Uncap 1945-1964 jets & missiles (vanilla defaults clamped speed at 800 & bombing at 100)
NDefines.NAir.AIR_WING_MAX_STATS_ATTACK = 250                           -- VAN: 100
NDefines.NAir.AIR_WING_MAX_STATS_DEFENCE = 250                          -- VAN: 100
NDefines.NAir.AIR_WING_MAX_STATS_AGILITY = 250                          -- VAN: 100
NDefines.NAir.AIR_WING_MAX_STATS_SPEED = 3000                           -- VAN: 800
NDefines.NAir.AIR_WING_MAX_STATS_BOMBING = 1200                         -- VAN: 100

-- v4.5.0 Tier-2 Land Combat: 8-step piercing curve, anti-space-marine weights & stacking
NDefines.NMilitary.PIERCING_THRESHOLDS = { 1.00, 0.90, 0.80, 0.70, 0.60, 0.50, 0.35, 0.00 }
NDefines.NMilitary.PIERCING_THRESHOLD_DAMAGE_VALUES = { 1.00, 0.93, 0.86, 0.78, 0.70, 0.60, 0.48, 0.38 }
NDefines.NMilitary.ARMOR_VS_AVERAGE = 0.28
NDefines.NMilitary.PEN_VS_AVERAGE = 0.35
NDefines.NMilitary.RECON_SKILL_IMPACT = 8
NDefines.NMilitary.DAMAGE_SPLIT_ON_FIRST_TARGET = 0.50
NDefines.NMilitary.COMBAT_STACKING_START = 8
NDefines.NMilitary.COMBAT_STACKING_EXTRA = 4
NDefines.NMilitary.COMBAT_STACKING_PENALTY = -0.05
NDefines.NMilitary.BASE_FORT_PENALTY = -0.18
NDefines.NMilitary.BASE_CAPTURE_EQUIPMENT_RATIO = 0.04

-- v4.6.0 Air Combat Recalibration & NDoctrines 32-Year Curve
NDefines.NMilitary.LAND_AIR_COMBAT_MAX_PLANES_PER_ENEMY_WIDTH = 2
NDefines.NMilitary.LAND_AIR_COMBAT_ORG_DAMAGE_MODIFIER = 0.026
NDefines.NMilitary.ENEMY_AIR_SUPERIORITY_IMPACT = -0.25
NDefines.NAir.DISRUPTION_FACTOR = 6.5
NDefines.NAir.ESCORT_FACTOR = 3.0
NDefines.NAir.ANTI_AIR_PLANE_DAMAGE_CHANCE = 0.06
NDefines.NAir.AA_INDUSTRY_AIR_DAMAGE_FACTOR = -0.08
NDefines.NAir.DETECT_CHANCE_FROM_NIGHT = -0.40
NDefines.NAir.CAS_NIGHT_ATTACK_FACTOR = 0.15
NDefines.NCountry.AIR_SUPPLY_CONVERSION_SCALE = 0.05
NDefines.NDoctrines.MAX_MONTHLY_MASTERY_GAIN = 28.0
NDefines.NDoctrines.TRAINING_MASTERY_GAIN_FACTOR = 0.06
NDefines.NDoctrines.MASTERY_BANK_MAX = 300.0

-- v4.7.0 Naval 2.0 Recalibration (verified against HOI4 1.20 00_defines.lua; no duplicates vs 01_DH.lua)
NDefines.NNavy.SUBMARINE_BASE_TORPEDO_REVEAL_CHANCE = 0.08              -- VAN: 0.035 (00_defines.lua L2183)
NDefines.NNavy.CONVOY_DEFENSE_MAX_CONVOY_TO_SHIP_RATIO = 8.0            -- VAN: 12.0  (00_defines.lua L2153)
NDefines.NNavy.SHORE_BOMBARDMENT_CAP = 0.40                             -- VAN: 0.33  (00_defines.lua L1697)
NDefines.NAir.NAVAL_STRIKE_CARRIER_MULTIPLIER = 9.5                     -- VAN: 12.0  (00_defines.lua L1345)
NDefines.NNavy.FUEL_COST_MULT = 0.14                                    -- VAN: 0.10  (00_defines.lua L1768)

-- v5.0.0 Scorched Earth & Total War Calibration
NDefines.NMilitary.SCORCHED_EARTH_STATE_COST = 10                       -- VAN: 5 | Doubles PP cost to deter scorched-earth spam

-- v5.1.0 Warfare 3.0 Naval & Air Logistics Calibration (pairs with native repair_ship & support_ship)
NDefines.NNavy.ATTRITION_WHILE_MOVING_FACTOR = 1.45                     -- VAN: 1.20 | Blue-water patrol wear drives fleet logistics ships
NDefines.NNavy.ATTRITION_DAMAGE_ORG = 0.015                             -- VAN: 0.010 | Sustained out-of-port org wear
NDefines.NNavy.OUT_OF_FUEL_RANGE_FACTOR = -0.35                         -- VAN: 0.00 | Fuel-starved fleets lose operational reach
NDefines.NAir.ACCIDENT_CHANCE_RELIABILITY_MULT = 2.6                    -- VAN: 2.00 | Rewards BBA reliability & air-refuel modules
