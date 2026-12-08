-- Darkest Hour: Shattered Dawn (v4.4.0) — Historical Combat Lethality & Casualty Calibration
-- Lowers raw strength/manpower bleed while accelerating org retreat so battles resolve
-- via maneuver, supply, and encirclement instead of 10M-40M frontal meatgrinders.

NDefines.NMilitary.LAND_COMBAT_STR_DAMAGE_MODIFIER = 0.032              -- VAN: 0.060 | ~47% lower raw strength bleed
NDefines.NMilitary.LAND_COMBAT_ORG_DAMAGE_MODIFIER = 0.064              -- VAN: 0.053 | +21% org damage (retreat before annihilation)
NDefines.NMilitary.LAND_AIR_COMBAT_STR_DAMAGE_MODIFIER = 0.018          -- VAN: 0.035 | Curb raw CAS manpower wipe
NDefines.NMilitary.EQUIPMENT_COMBAT_LOSS_FACTOR = 0.58                  -- VAN: 0.70  | Higher battlefield equipment salvage/recovery
NDefines.NMilitary.ENCIRCLED_DISBAND_MANPOWER_FACTOR = 0.15             -- VAN: 0.20  | Curb encircled disband cheese
NDefines.NResistance.GARRISON_MANPOWER_LOST_BY_ATTACK = 0.010           -- VAN: 0.016 | Realistic occupation garrison bleed
