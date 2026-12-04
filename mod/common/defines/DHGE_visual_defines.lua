-- Shattered Dawn v2.1.0 — Direction A: "Archival War-Room" Visual & Performance Defines
-- Loads after 01_DH.lua ('D' > '0') to override legacy DH NDefines_Graphics cleanly.
-- All define keys verified against Vanilla HOI4 1.20.* common/defines/00_graphics.lua.

-- Map Modes --
NDefines_Graphics.NMapMode.MAP_MODE_TERRAIN_TRANSPARENCY = 0.48

-- Map Icons --
NDefines_Graphics.NMapIcons.STRATEGIC_AIR_PRIORITY_AIR_MISSION = 29

-- Graphics: Nation Palette & Relief --
NDefines_Graphics.NGraphics.COUNTRY_COLOR_SATURATION_MODIFIER = 0.65
NDefines_Graphics.NGraphics.COUNTRY_COLOR_BRIGHTNESS_MODIFIER = 0.84

-- Graphics: Borders & Gradient Borders --
NDefines_Graphics.NGraphics.BORDER_WIDTH = 1.25
NDefines_Graphics.NGraphics.PROVINCE_BORDER_FADE_NEAR = 160
NDefines_Graphics.NGraphics.PROVINCE_BORDER_FADE_FAR = 260
NDefines_Graphics.NGraphics.STATE_BORDER_FADE_NEAR = 340
NDefines_Graphics.NGraphics.STATE_BORDER_FADE_FAR = 460
NDefines_Graphics.NGraphics.GRADIENT_BORDERS_THICKNESS_COUNTRY_LOW = 5.0
NDefines_Graphics.NGraphics.GRADIENT_BORDERS_COUNTRY_CENTER_THICKNESS = 1.5
NDefines_Graphics.NGraphics.GRADIENT_BORDERS_THICKNESS_COUNTRY_HIGH = 18.0

-- Graphics: HOI4 1.20.* Victory Point & Capital Cutoffs --
NDefines_Graphics.NGraphics.VICTORY_POINT_MAP_ICON_AFTER = { 0, 9, 20 }
NDefines_Graphics.NGraphics.VICTORY_POINT_MAP_ICON_CAPITAL_CUTOFF_MAX = 1100.0
NDefines_Graphics.NGraphics.VICTORY_POINT_MAP_ICON_TEXT_CUTOFF = { 150, 280, 550 }
NDefines_Graphics.NGraphics.VICTORY_POINT_MAP_ICON_TEXT_CUTOFF_MIN = 100.0
NDefines_Graphics.NGraphics.VICTORY_POINT_MAP_ICON_TEXT_CUTOFF_MAX = 650.0
NDefines_Graphics.NGraphics.VICTORY_POINT_MAP_ICON_DOT_CUTOFF_MIN = 100.0
NDefines_Graphics.NGraphics.VICTORY_POINT_MAP_ICON_DOT_CUTOFF_MAX = 850.0
NDefines_Graphics.NGraphics.CAPITAL_ICON_CUTOFF = 1100

-- Graphics: Strategic-Zoom Performance & Weather Cutoffs --
NDefines_Graphics.NGraphics.WEATHER_DISTANCE_CUTOFF = 700
NDefines_Graphics.NGraphics.WEATHER_DISTANCE_FADE_LENGTH = 200
NDefines_Graphics.NGraphics.WEATHER_ZOOM_IN_CUTOFF = 280
NDefines_Graphics.NGraphics.WEATHER_PLAYBACK_RATE = 0.12
NDefines_Graphics.NGraphics.DRAW_SHADOWS_CUTOFF = 320
NDefines_Graphics.NGraphics.DRAW_FOW_CUTOFF = 350
NDefines_Graphics.NGraphics.TREE_FADE_NEAR = 200.0
NDefines_Graphics.NGraphics.TREE_FADE_FAR = 300.0
NDefines_Graphics.NGraphics.MAPICON_GROUP_PASSES = 15
