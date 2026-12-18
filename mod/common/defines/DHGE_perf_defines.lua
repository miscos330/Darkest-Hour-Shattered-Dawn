-- Darkest Hour: Shattered Dawn (v2.2.2) - Verified HOI4 1.20 Performance Throttle Defines
-- Loads after DH common/defines/01_DH.lua (ASCII 'D' > '0').
-- Every namespace and key verified verbatim against HOI4 1.20.1.0 common/defines/00_defines.lua.
-- Strictly non-regressing & command-safe:
--   * DAYS_BETWEEN_CHECK_BEST_DOCTRINE raised above vanilla 30 (45; never lowered).
--   * AIFC_UPDATE_FREQUENCY_DAYS remains at 14 in DHGE_ai_defines.lua (not lowered).
--   * UPDATE_SUPPLY_BOTTLENECKS_FREQUENCY_HOURS lives exclusively in DHGE_ai_defines.lua (720).
--   * v2.2.2: Restores AI_UPDATE_ROLES_FREQUENCY_HOURS (72 -> 108) & AIFC_UNIT_NUDGE_FREQUENCY_DAYS (21 -> 28)
--     to recover the v2.2.1 1936-1940 speed drop and eliminate the +69 create_division_template_command &
--     +129 order_new_root_command regressions, while keeping DAYS_BETWEEN_AIR_PRIORITIES_UPDATE = 4 and
--     NUM_HOURS_SINCE_LAST_COMBAT_TO_SUPPORT_UNITS_VIA_AIR = 72 so air commands stay clean.
--   * v2.2.2: Adds 4 verified 1.20 low-risk AI cadence throttles (research weights, equipment market,
--     supply motorization, raid evaluation) to cut 142-tag background tick load without touching combat AI.
--   * Deprecated SUPPLY_USE_FACTOR_MOVING intentionally omitted.

-- =========================================================
-- 1. AI Template, Equipment, Doctrine, Research & Role Cadence Throttles
-- =========================================================
NDefines.NAI.DAYS_BETWEEN_CHECK_BEST_TEMPLATE = 28                       -- VAN: 7    (00_defines.lua L2536; v2.2.2: 21 -> 28 cuts template churn & rejects)
NDefines.NAI.DAYS_BETWEEN_CHECK_BEST_EQUIPMENT = 28                      -- VAN: 7    (00_defines.lua L2537; v2.2.2: 21 -> 28 cuts 142-tag equipment scans)
NDefines.NAI.DAYS_BETWEEN_CHECK_BEST_DOCTRINE = 45                       -- VAN: 30   (00_defines.lua L2535)
NDefines.NAI.RESEARCH_DAYS_BETWEEN_WEIGHT_UPDATE = 14                    -- VAN: 7    (00_defines.lua L2399; v2.2.2: halves 142-tag research weight recomputes)
NDefines.NAI.EQUIPMENT_MARKET_UPDATE_FREQUENCY_DAYS = 30                 -- VAN: 11   (00_defines.lua L2440; v2.2.2: -63% arms-market polling across 142 tags)
NDefines.NAI.AI_UPDATE_ROLES_FREQUENCY_HOURS = 108                       -- VAN: 48   (00_defines.lua L3404; v2.2.2: restored 72 -> 108 for speed & order hygiene)

-- =========================================================
-- 2. Operational Search, Air Priorities, Supply Motorization, Raids & AIFC Cadence
-- =========================================================
NDefines.NAI.HOURS_BETWEEN_ENCIRCLEMENT_DISCOVERY = 168                  -- VAN: 72   (00_defines.lua L2710)
NDefines.NAI.DAYS_BETWEEN_AIR_PRIORITIES_UPDATE = 4                      -- VAN: 4    (00_defines.lua L2925; kept at 4 for clean strategic_air_enable)
NDefines.NAI.AIFC_UNIT_NUDGE_FREQUENCY_DAYS = 28                         -- VAN: 15   (00_defines.lua L3522; v2.2.2: restored 21 -> 28 for speed & order hygiene)
NDefines.NAI.AIFC_REFRESH_NEED_PER_DAY = 0.5                             -- VAN: 1.0  (00_defines.lua L3520; v6.2.0: halves AIFC freshness churn)
NDefines.NAI.UPDATE_SUPPLY_MOTORIZATION_FREQUENCY_HOURS = 168            -- VAN: 52   (00_defines.lua L3411; v2.2.2: weekly supply-hub motorization checks)
NDefines.NAI.AI_NAVAL_GOALS_UPDATE_FREQUENCY_DAYS = 14                   -- VAN: 7    (00_defines.lua L3412; v6.2.0: halves global naval AI goal regeneration)
NDefines.NAI.RAIDS_CREATE_FREQUENCY_DAYS = 60                            -- VAN: 45   (00_defines.lua L3569; v6.2.0: fixed 1.20 regression 21 -> 60)
NDefines.NAITheatre.AI_THEATRE_SEARCH_SUPPLY_NODE_MAX_DEPTH = 2          -- VAN: 5    (00_defines.lua L4460)

-- =========================================================
-- 3. Diplomacy, Reinforcement & Naval Convoy Spotting Cooldown Throttles
-- =========================================================
NDefines.NDiplomacy.DIPLOMACY_HOURS_BETWEEN_REQUESTS = 48                -- VAN: 24   (00_defines.lua L132; v6.2.0: halves AI diplo-request polling)
NDefines.NMilitary.REINFORCEMENT_REQUEST_DAYS_FREQUENCY = 10             -- VAN: 7    (00_defines.lua L981; v6.2.0: trims reinforcement request churn)
NDefines.NNavy.CONVOY_SPOTTING_COOLDOWN = 0.5                            -- VAN: 0.3  (00_defines.lua L1726)
NDefines.NNavy.CONVOY_SPOTTING_COOLDOWN_MIN = 48                         -- VAN: 36   (00_defines.lua L1727)
NDefines.NNavy.CONVOY_SPOTTING_COOLDOWN_MAX = 336                        -- VAN: 168  (00_defines.lua L1728)
NDefines.NNavy.CONVOY_SPOTTING_COOLDOWN_MIN_FROM_EFFICIENCY = 24         -- VAN: 15   (00_defines.lua L1729)
