-- Phase 16E + Phase 17 RC1 Lane 1 (H-UI-01): Curb Global AAT Market Access AI Spam
-- Loads alphabetically after 01_DH.lua & DHGE_diplomacy_defines.lua.
-- Player toggle defaults + tightened AI acceptance thresholds prevent 150+ unrelated AI tags
-- from flooding neutral minors (e.g., FIN) with market_access_rights while preserving genuine
-- faction/high-opinion bilateral trade.

NDefines.NMarket.REQUEST_AUTOMATION_AUTO_SEND_MARKET_ACCESS_DEFAULT = false
NDefines.NMarket.REQUEST_AUTOMATION_AUTO_ACCEPT_MARKET_ACCESS_DEFAULT = false

NDefines.NDiplomacy.MARKET_ACCESS_ACCEPTANCE_OPINION = 0.25
NDefines.NDiplomacy.MARKET_ACCESS_ACCEPTANCE_SAME_IDEOLOGY = -20
NDefines.NDiplomacy.MARKET_ACCESS_ACCEPTANCE_TRADE_INFLUENCE = 0.20
NDefines.NDiplomacy.MARKET_ACCESS_ACCEPTANCE_COMPETING_FACTIONS = -150
NDefines.NDiplomacy.MARKET_ACCESS_ACCEPTANCE_NON_AGGRESSION_PACT = 5
