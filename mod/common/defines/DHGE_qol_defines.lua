-- Darkest Hour: Shattered Dawn (v2.2.0) - Quality-of-Life & Save/Memory Pruning Defines
-- Loads after DH common/defines/01_DH.lua (ASCII 'D' > '0').
-- Every namespace and key verified verbatim against HOI4 1.20 common/defines/00_defines.lua.

-- =========================================================
-- 1. Automatic Division Medals & AI History Pruning
-- =========================================================
NDefines.NMilitary.MAX_NUM_AUTOMEDALS = 12                               -- VAN: 6    (00_defines.lua L824)
NDefines.NMilitary.GENERATE_AI_DIV_COMMAND_HISTORY_ENTRIES = false       -- VAN: true (00_defines.lua L822)

-- =========================================================
-- 2. Combat, Convoy, Naval & Garrison Log Retention Pruning
-- Prevents multi-decade (1933-1962+) RAM & savegame bloat.
-- =========================================================
NDefines.NGame.COMBAT_LOG_MAX_MONTHS = 3                                 -- VAN: 12 | DH: 18 (00_defines.lua L15)
NDefines.NNavy.CONVOY_LOSS_HISTORY_TIMEOUT_MONTHS = 3                    -- VAN: 24   (00_defines.lua L1680)
NDefines.NNavy.NAVAL_COMBAT_RESULT_TIMEOUT_YEARS = 0.25                  -- VAN: 2    (00_defines.lua L1679)
NDefines.NResistance.GARRISON_LOG_MAX_MONTHS = 3                         -- VAN: 12   (00_defines.lua L581)
NDefines.NGame.MESSAGE_TIMEOUT_DAYS = 14                                 -- VAN: 60   (00_defines.lua L16)

-- =========================================================
-- 3. Frontline Interpolation Optimization
-- =========================================================
NDefines.NCountry.INTERPOLATED_FRONT_STEPS_SHORT = 1                     -- VAN: 2    (00_defines.lua L376)
