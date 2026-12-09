-- Darkest Hour: Shattered Dawn (v2.1.0) - Economy, Energy, Supply & Tech Pacing Defines
-- Loads after DH common/defines/01_DH.lua (ASCII 'D' > '0') to preserve 01_DH.lua hash baseline.
-- Every namespace and key verified verbatim against HOI4 1.20.* common/defines/00_defines.lua & DH 01_DH.lua.

-- =========================================================
-- 1. Production, Factory Speeds & Energy Curve
-- Calibrates coal-to-energy supply (2.0 -> 4.5) and quadratic factory scaling (0.0225 -> 0.011)
-- while keeping DH powered speeds intact (2.0 / 4.5 / 2.5) and softening unpowered penalties.
-- =========================================================
NDefines.NProduction.RESOURCE_TO_ENERGY_COEFFICIENT = 4.5               -- VAN: 9.0    | DH: 2.0
NDefines.NProduction.BASE_ENERGY_COST = 0.08                            -- VAN: 0.25   | DH: 0.05
NDefines.NProduction.ENERGY_SCALING_COST_BY_FACTORY_COUNT = 0.011       -- VAN: 0.0225 | DH: 0.0225

NDefines.NProduction.BASE_FACTORY_SPEED = 1.2                           -- VAN: 4.0    | DH: 0.8 (powered stays 2.0)
NDefines.NProduction.BASE_FACTORY_SPEED_MIL = 2.8                       -- VAN: 3.5    | DH: 2.0 (powered stays 4.5)
NDefines.NProduction.BASE_FACTORY_SPEED_NAV = 1.5                       -- VAN: 2.0    | DH: 1.0 (powered stays 2.5)
NDefines.NProduction.BASE_FACTORY_MAX_EFFICIENCY_FACTOR = 25            -- VAN: 50     | DH: 10

-- =========================================================
-- 2. Supply Motorization
-- Reduces DH's 5.83x truck cost (350) to 2.0x vanilla (120) so motorized supply hubs remain viable.
-- =========================================================
NDefines.NSupply.SUPPLY_HUB_FULL_MOTORIZATION_TRUCK_COST = 120          -- VAN: 60.0   | DH: 350

-- =========================================================
-- 3. Technology Pacing
-- Compresses base tech cost (110 -> 90) for the 1933-1956+ DH tech tree density.
-- =========================================================
NDefines.NTechnology.BASE_TECH_COST = 90                                -- VAN: 110    | DH: unset

-- =========================================================
-- 4. Occupation & Non-Core Manpower Realism (v3.1.0)
-- Verified verbatim against HOI4 1.20.* common/defines/00_defines.lua.
-- Preserves 01_DH.lua byte hash while tightening colonial/occupied conscription.
-- =========================================================
NDefines.NCountry.LOCAL_MANPOWER_ACCESSIBLE_NON_CORE_FACTOR = 0.01      -- VAN: 0.02   | DH: unset
NDefines.NCountry.MAX_NON_CORE_MANPOWER_FACTOR = 0.25                   -- VAN: 1.00   | DH: unset
NDefines.NResistance.INITIAL_HISTORY_COMPLIANCE = 70.0                  -- VAN: 70.0   | DH: 100.0

-- =========================================================
-- 5. Logistics & Production Line Stability (v4.8.0-s5)
-- Verified verbatim against HOI4 1.20.1 common/defines/00_defines.lua (zero duplicates vs 01_DH.lua).
-- Note: PRODUCTION_RESOURCE_LACK_PENALTY kept at vanilla -0.05 (v4.8.1: avoids mid-war resource-shortage production slowdown and preserves AI pace).
-- =========================================================
NDefines.NProduction.MILITARY_FACTORY_COHERENCY_BONUS = 500             -- VAN: 250   (stops AI production line flapping)
NDefines.NProduction.PRODUCTION_RESOURCE_LACK_PENALTY = -0.05           -- VAN: -0.05 (restored in v4.8.1 after v480_live perf & pace review)
NDefines.NSupply.RAILWAY_CONVERSION_COOLDOWN = 13                       -- VAN: 10    (authentic post-capture rail gauge delay)
