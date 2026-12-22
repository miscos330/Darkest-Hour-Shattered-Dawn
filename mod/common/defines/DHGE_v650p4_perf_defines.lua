-- Darkest Hour: Shattered Dawn (P4 Batch 5) - Zero-Content-Loss Engine & Wartime Tick Throttles
-- Loads after 01_DH.lua, DHGE_ai_defines.lua & DHGE_perf_defines.lua without duplicating keys.
-- Every key verified verbatim against HOI4 1.20.1.0 common/defines/00_defines.lua.
-- Zero countries, wars, divisions, or historical events removed.

-- =========================================================
-- 1. Hourly Tick & Frame Evaluation Throttles (Highest Wartime CPU Impact)
-- =========================================================
NDefines.NRaids.MAX_STATE_TARGETS_TO_EVALUATE_PER_HOUR = 15              -- VAN: 50  (-70% hourly raid state target scans)
NDefines.NRaids.MAX_TARGETS_TO_UPDATE_PER_FRAME = 30                     -- VAN: 100 (-70% per-frame raid UI target updates)
NDefines.NCountry.EVENT_PROCESS_OFFSET = 10                              -- VAN: 20  | DH: 7 (polled dated events arrive at most 10 days late; shortest date window in mod is 16 days, USA.3)
NDefines.NAI.AI_CONVOY_COUNT_CACHE_REBUILD_INTERVAL_HOURS = 96           -- VAN: 20  (4.8x fewer global convoy cache rebuilds during WWII)

-- =========================================================
-- 2. Wartime AIFC Path, Naval Target, Trade & Airwing Recalculation Cadence
-- =========================================================
NDefines.NAI.AIFC_PATH_MAX_COST = 5.0                                    -- VAN: 7.0 (prunes deep Dijkstra AIFC path searches)
NDefines.NAI.STRIKE_FORCE_TARGET_RECALC_DAYS = 14                        -- VAN: 5   (-64% naval strike force target scans)
NDefines.NAI.AI_OBJECTIVE_DEFAULT_TARGET_RECALC_DAYS = 14                -- VAN: 5   (-64% generic naval/objective target scans)
NDefines.NAI.CONVOY_RAIDING_TARGET_RECALC_DAYS = 30                      -- VAN: 15  (-50% global convoy raiding sea-zone recalculations)
NDefines.NGame.TRADE_ROUTE_RECALCULATE_FREQUENCY_DAYS = 90               -- VAN: 45  (-50% global wartime trade route pathfinding)
NDefines.NMilitary.ATTACHED_WINGS_ORDER_UPDATE_DAYS = 5                  -- VAN: 5   (also applies to human players, keep at vanilla)
