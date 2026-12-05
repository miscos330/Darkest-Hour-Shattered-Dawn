-- Shattered Dawn v2.1.0 Foundation C: Diplomacy Defines
-- Loads alphabetically after 01_DH.lua without altering DH base define files.
-- All namespaces and keys verified against 01_DH.lua and HOI4 1.20 00_defines.lua.

-- Lower embargo threat threshold from 100 (01_DH.lua) to 25 so interwar sanctions
-- (e.g., League sanctions on Italy, pre-war oil/arms embargoes) are functional.
NDefines.NDiplomacy.EMBARGO_THREAT_THRESHOLD = 25

-- Lower minimum divisions required to send volunteers from 30 (01_DH.lua) to 15
-- so medium and minor powers can participate in proxy conflicts (SCW, Winter War, Act-II).
NDefines.NDiplomacy.VOLUNTEERS_DIVISIONS_REQUIRED = 15

-- Tighten ideology alignment floor for joining factions from 0.40 (01_DH.lua) to 0.50.
NDefines.NDiplomacy.IDEOLOGY_JOIN_FACTION_MIN_LEVEL = 0.50

-- Double AI wrong-ideology faction penalty from 60 (01_DH.lua) to 120 to curb cross-ideology faction hopping.
NDefines.NAI.DIPLOMACY_FACTION_WRONG_IDEOLOGY_PENALTY = 120
