# Darkest Hour: Shattered Dawn

> **A standalone, single-subscription 1933 Historical & Alternate-History Total Conversion for Hearts of Iron IV `1.20.*` (Operation Postern), featuring native English & Simplified Chinese localization, a bespoke 1930s Art Deco frontend & 16-nation selection experience, 12 flagship major-power overhauls, a 5-way closed-loop player automation suite, and a comprehensive AI overhaul out of the box.**

[简体中文说明](./README.md) · [Changelog](./CHANGELOG.md) · [Documentation Wiki](./docs/wiki/Home.md) · [Steam Workshop Copy (EN)](./docs/workshop/STEAM_WORKSHOP_EN.bbcode) · [v4.4.0 Release Notes](./docs/release/GITHUB_RELEASE_v4.4.0.md) · [Steam Workshop](https://steamcommunity.com/sharedfiles/filedetails/?id=3849924516)

---

## What's New in v4.5.0 (Zero Global MTTH, Wave-1 Decoupling, DXT1 -87.09 MB & `v441_live` Fixes)

- **Zero Global MTTH & Latent Crash Cleanup**: Promoted `13` core base event files in two waves and retired all `63` remaining base MTTH blocks into `DHGE_v450_base_mtth_on_actions.txt` and `DHGE_v450_major_mtth_on_actions.txt`, achieving **`0` uncommented `mean_time_to_happen`** across all `mod/events/*.txt` and non-overridden standalone events; removed CTD-prone `create_import` in `GER_events.txt`, fixed `party_popularity@fascist` in `_UN_events.txt`, guarded bare `deactivate_advisor` blocks, and retired `10` additional base patches (`64 -> 54`).
- **Wave-1 Decoupling, 65-File Focus Folding & `v441_live` Stabilization**: Shipped Wave-1 standalone base decoupling (Army HQ, generic & regional MIOs, unit modifiers), `65`-file Model-B focus folding (`1,385` nodes), `113` `v340–v370` root gates, `45/45` obsidian/brass SGUI kits, Almanac casualties tab, observer HUD silencer, `95/95` Super-Event WAV remap, and `v441_live` P0–P3 fixes across `CHI/WJW`, Mideast/`TUR`, `AOI/ETH`, manpower, Vichy, and fuel balance.
- **CI Gates, `DXT1` Loadingscreens & 11 Distinct RK Flags**: Activated `14/14` static CI guards in `tools/check_mod.py` alongside `tools/historical_milestones.json` (`100`-pt P0–P2 rubric) and `tools/parse_live_telemetry.py --scorecard`; compressed all `12` loadingscreens to single-mip `DXT1` (`99.53 MB -> 12.44 MB`, saving **`87.09 MB`**); added **`11`** distinct 3-size TGA flag sets (`33` files) for German Reichskommissariats (`RBF/RKA/RKS/RMO/RND/RNR/ROS/RSB/RTU/RUK/RUR`); deferred external `Art-Batch C-4b` portraits until verified on disk.
- **Testing Status**: `v4.5.0` has completed all offline checks and standalone build; **not yet verified in-game on `hoi4.exe`** (incorporates fixes from `v441_live`).

## What's New in v4.4.1 (Hotfix Pack & Manpower / Economic Law Overhaul)

- **P0 `1941-11-03` CTD Fix & BUL/ITA War-Entry Isolation**: Deferred `BUL` + subject `white_peace` vs `SOV/MON/TAN` out of `on_war_relation_added` into 2h event `DHGE_v301_eu.8` (eliminating the `MAC` war-attach CTD), added `eu.9`/`eu.10` + `DHGE_v441_Axis_Dont_Call_BUL_Vs_West`, extended historical `1940.6` war-entry gates and `-600` autonomy clamping to `ITA` & `LBA/AOI/ERI/SOM/ALB`, and exempted `GER/ITA/JAP` overlords from Axis-puppet scrubbing while verifying post-AOI `ETH` cleanup.
- **Conscription, Economic, Domestic & Labor Law Tightening**: Reduced recruitable population across `_Recruitment_Laws.txt` by ~`22–30%` with stronger industrial/political/org costs; added conscription/stability/money/energy tradeoffs to `_Economic_Policy.txt`, `_Domestic_Policy.txt`, and `DHGE_law_labor_total_conscription`; moved `DHGE_v440_chi_protracted_defense` threshold to `sp > 0.08` (`SHD/GND/FUJ/HCP` added), gated mid-war `GND` + `NCG`/`WJW` pacing, blocked Romania Transnistria (`DHGE_ROM_TRANSNISTRIA`) from taking Kiev (`202`), removed duplicate HoG badge, and shipped `HF-05..HF-18` (reaching `100` achievements & `uno` 3-size flags).
- **Testing Status**: `v4.4.1` has completed offline verification and standalone build; **not yet verified in-game on `hoi4.exe`** (addresses issues observed through `1941-11-03` in `v440_live`).

## What's New in v4.4.0 (Combat/Casualty, Support & Manpower Overhaul + `v431_live` Fixes + Art-Batch C-3)

- **Historical WWII Combat & Casualty Overhaul**: Added `DHGE_combat_defines.lua` (`LAND_COMBAT_STR_DAMAGE_MODIFIER = 0.032`, `LAND_COMBAT_ORG_DAMAGE_MODIFIER = 0.064`, `LAND_AIR_COMBAT_STR_DAMAGE_MODIFIER = 0.018`, `EQUIPMENT_COMBAT_LOSS_FACTOR = 0.58`), raised `Small_Arms_equipment_1900..1952` defense (`10.5 → 37.0`), tightened `DHGE_ai_defines.lua` retreat/cancel thresholds, and recalibrated manpower across **104 subunits** (`infantry = 750`, etc.) while keeping every `max_strength` HP unchanged.
- **Support Companies & AI Template Priorities**: Fixed `engineer` negative casualty trickleback (`-0.01 → 0.0`, `manpower = 260`), upgraded `field_hospital` (`0.34` trickleback, `-0.18` exp loss), `logistics_company` (`-0.14` supply / `-0.08` fuel), `signal_company` (`0.15` initiative), and `maintenance_company`; updated `174/185` `support` blocks across all 14 AI templates (`engineer` `179`, `logistics` `176`, `hospital` `171`, `signal` `171`, `maintenance` `87`) and added `DHGE_v440_support_ai.txt`.
- **`v431_live` Full P0–P3 Fixes & `Art-Batch C-3` (`19/19`)**: Strengthened `CHI`/`PRC`/warlord endurance without nerfing JAP offense and gated historical `WJW`; added Phoney War Maginot hold + Low Countries `Fall Gelb` gate and `Case Blue` `1942.5` + Don–Volga gate; reduced wartime neutral-border AI stacking; scrubbed liberated Axis puppet tags (`ETH` / `ETH_Haile_Selassie`); fixed HoG badge (`[This.leader_*]`, `y = 402`), `GRE` Pindus defense, `BUL` call-allies guard, Zarumilla `on_monthly_PRU` peace, `USA-MRI`, `BUL-THR`, and `SE #16/#21/#26`; integrated 19 Public Domain portraits (fixing 8 wrong faces across 10 blocks + 10 reserves + **Patch 99**).
- **`v4.3.1` Live-Test Hotfix Pack (`v430_live` 1933-01 → 1942-05-11, `0 CTD`) & GER–East Indies Fix**: Added 4-layer protection preventing historical German AI from annexing or holding Dutch East Indies states; extended `Fall Gelb` window and Balkan Axis fallback; upgraded **Patch 82b/c** to prevent 1941 Italian armistice and false-positive `JAP–GER` fratricide warnings; gated `DHGE_v430_sov_moscow_bulwark` to `date > 1941.10.15` plus Moscow crisis (`sp > 0.25` or loss of Minsk/Smolensk); resolved `HUN` `VOJ`/`SER` snatching, early `VIN` Minghao switch, `NYO`/`BRC` Pacific & Burma defense, 45-day Zarumilla peace, `LBA` autonomy clamping, pre-war Allies neutral invites, wide HoG badge layout, and Model-B Japanese focus collapsing (`37` nodes in `1933-01`); plus all `25` Art-Batch C portraits (`Patches 97–98`) and `5` colonial flag upgrades.
- **`v4.3.0` Art-Batch D-1 Integration & All `v420_live` Fixes**: Integrated **`196`** bevel-framed `53×65` historical cabinet portraits (`130` mod/Batch A/B + `36` sprite reuses + **`107`** base Darkest Hour characters via **Patch 95** + `KOR_Song_Jin_woo` via **Patch 93b**; `LOK`, missing `Sharaf_bin_Rajeh.png`, and `8` borrowed-face mismatches excluded) and **`45`** obsidian/brass SGUI strips across **`6` kits** (`6×6` `borderSize` preserved on `<= 28 px` strips). Resolved all 4 P1s from `v420_live` (`1933-01 → 1943-07-15`, `0 CTD`): chronological/conditional Japan focus tree collapsing (`47` visible in `1933-01` in the offline simulator, but about 170 visible in the v430_live run — it did not take effect; `v4.3.1` switches to Model-B folding), airtight JAP–SOV August Storm war gate, tightened Balkan Axis entry & restraint, Eastern Front Moscow Bulwark & 180-day SOV reserve mobilization + Case Blue south redirection, plus 17 P2/P3 improvements (Vichy **Armée d'Afrique** NA garrisons + **Patch 96** `GER_Fall_Anton` safe vassal + Allied Torch landings, tightened `DHGE_v20_targeted_decisions.txt` eliminating 265-row UTF-8 truncation, `HKG`/`WJW`/`GAL`/`SER`/`CRM`/`PHC`/`BRC`/`VIN`, 45-day bilateral Zarumilla white peace, `Henri_Ponsot` dedup, `Starkenborgh` guard, `RMO` `242` prereq, single-shot Hundred Regiments, delayed German total mobilisation, and unconditional `MEN` cap).
- **`v4.2.0` Live Baseline & Unified Cosmetic Flags**: Resolved all 5 `v410_live` P1 blockers (7 JAP warlord war/peace closure, `835` active `cosmetic_tag` 3-size flag coverage + 10 opening colonial tags + `[cosmetic-flag-guard]`, Vichy/Axis/JAP–SOV armistice & war guards, `315` `AUTO_RELEASE` decisions + 1933 homeland guards) plus Base Patches 92–94.
- **Global Puppet Unification & Conflict Cleanup (`v4.1.0`)**: Single-source-of-truth `tools/puppet_registry.json` covers all **`436`** real static TAGs (`119` live in 1933 + `317` dormant) with **0 new TAGs**: **`728`** conqueror-distinct bespoke decisions (`120` preserved `v4.0.1` + `+143` German granular/East Front tier-2/1914 Schutzgebiete/overseas bases + `+285` across 9 majors with Red/White dynamic Soviet skinning + `+180` across 27 regional powers), plus a player-only zero-AI-lag **`436`**-TAG universal fallback panel (auto-hiding bespoke duplicates). Eliminates base-mod and internal release conflicts via **Patches 87–91**, disables `78` duplicate legacy release decisions, removes every `create_dynamic_country` from `mod/`, and adds the `GRANULAR_BALKANIZE` lobby rule option (AI defaults to macro-balanced `AUTO_RELEASE`).
- **3-Tier Security Force, Weapons & Manpower Handover (`v4.1.0`)**: Every released puppet receives tiered `Sicherungs-Division` (6-inf) and `Landesschutz-Garnison` (4-inf) units, verified Darkest Hour `1.20` rifles, artillery, support kit, trucks, trains, coastal convoys, and manpower (surplus-gated small cadre/stockpile deduction from the overlord).
- **Focus Rewrites & Condition-Driven Logical AI (`v3.5.0–v4.0.3`)**: Directly rewritten German focus tree (`134 → 224` focuses), expanded USA/SOV/ENG/FRA/ITA/JAP/CHI/PRC/POL/ETH, standalone 32-focus New Fourth Army (`N4A`) tree, 64 AI strategy blocks & 102 puppet AI date waits unshackled from fixed dates, **120 voiced Super-Events**, **100 native 1.20 achievements**, 6-pillar automation (incl. Auto-Fiscal), and playable 1946–1965+ Act-II Cold War.
- **`v440_live` checkpoint notes (`1933-01 → 1941-11-03`)**: Confirmed `CHI` resistance (`1941` holding, unlike `1938` fall in `v431`), `Fall Gelb` through Benelux, and Stalingrad holding; `1941-11-03` sync-white-peace CTD, early `ITA`/subject entry, and lenient conscription/economic laws are resolved in `v4.4.1`. See the [v4.4.0 release notes](./docs/release/GITHUB_RELEASE_v4.4.0.md).

---

## Key Highlights (counted at v1.0.0)

| Feature | Verified Scale & Specification |
| :--- | :--- |
| **Standalone Single-Subscription** | **Zero external mod dependencies**—subscribe to this one mod and play in English or Simplified Chinese with a unified single 1933 bookmark, custom **1930s Art Deco Main Menu / Scenario / 16-Nation Selection / Lobby / Pause Menu UI**, DXT1-compressed loading screens, and all **95 `replace_path`** rules built in |
| **359 / 359 TAG Focus Coverage** | **37 dedicated national & regional focus trees + Berlin Vassal/Protectorate Shared Branch** (**`4,583`** streamlined, high-impact focuses using 100% hand-painted native framework icons & authentic durations) plus a 70-focus Universal Sovereign Tree—zero blank focus trees anywhere on the map |
| **12 Major Overhauls & Historical Fidelity** | Germany (`460`), USSR/Russia (`340`), USA (`280`), Japan (`250`), Britain (`220`), France (`220`), Spain/Nationalists (`210`, faithful 1933 Republic → 1936 Civil War transition), Italy (`200`), Poland (`180`), Manchukuo (`180`), Red China (`170`), and Republic of China (`159` de-bloated overhaul)—with airtight Historical Mode AI locks across all 37 trees, **58 Political Crossroads branch-preparation decisions**, strict era/crisis gates, and a **16-focus Berlin Vassal/Protectorate/RK/DEN/AUS cooperation branch** |
| **Deep Mechanics & Narrative Web** | **`1,637`** events (`69` news events), **12 Balance of Power systems (84 ranges with 3D bronze medallions)**, **30 Dynamic Modifiers**, **7 Embedded Decision Councils** + **3 Regime-Gated Interactive Boards**, **75 Timed Crisis Missions**, and **92 Map-Targeted Decisions** |
| **Global Secondary Powers & Minors** | **11 bespoke 84-focus regional power trees** (`TUR`, `HUN`, `ROM`, `CZE`, `FIN`, `RAJ`, `CAN`, `BRA`, `MEX`, `PER`, `EGY`), all **18 Chinese Warlords (`112` focuses)**, macro-regional trees across all continents, and Occupation Commissariats (with Great Partisan Uprising) |
| **5-Way Closed-Loop Automation** | Player-only 6-Tab Esc-safe `Auto Hub` (instant tab highlighting): **Smart Research** (peacetime Industry/Electronics priority + carrier/marine gating + Tier-0 + dual-slot diversification + 18 XOR strategies), **Combat-Optimal Templates**, **5-Layer Hybrid Production** (steady coordination bonus + zero duplicate starting lines), **Adaptive Construction** (10-Civ default batches + named start/completion logs), and **Auto-Trade** (50 PP Free-Trade relief + export-compensated net delivery + proactive oil/fuel procurement + 25% total-Civ cap) |
| **Surrender, Eastern Front & AI Warfare Balance** | **Calibrated European surrender limits** (Poland, France, and European minors capitulate on historical cadence without draining German manpower), **authentic Soviet Purge & 1941 Barbarossa shock** (curbing 10k-plane Soviet air bloat & restoring Luftwaffe fighter ratios), **two-phase Japanese East China landings** (blocking Taiwan Strait / South China Sea staging until Shanghai & Qingdao fall), and **intact 8-major AI template whitelists with zero template errors** |
| **30 Formables + 40 Super-Events** | Great Qing, Federal China, Greater Mongolia, Free India, Danubian Federation, Intermarium, Kalmar Union, Byzantium, Neo-Ottoman, Pan-Arab, Pan-African Union, and more (`68` custom 3-size flag trios & `66` dynamic regime names); queued **40 Archival Super-Events with thematic historical audio**, **16-Page Side-Nav Path Guides**, and **12-Major Live World Trajectory Ledger** |
| **Painterly Art Overhaul & Bilingual Polish** | **160 painterly WWII transparent-silhouette national spirit icons** (zero flat placeholder shields), bespoke 1930s oil-painting main menu & scenario art, **12 archival decision banners**, deduplicated character portraits, **`22,593`** paired EN/CN localization entries, and 100% hand-painted native focus icons |

---

## Installation (One Mod Only)

1. Subscribe to **`Darkest Hour: Shattered Dawn`** on [Steam Workshop](https://steamcommunity.com/sharedfiles/filedetails/?id=3849924516).
2. Open the Hearts of Iron IV Launcher (**`1.20.*`**) and enable **only this mod** in a clean playset—no secondary base mods or translation patches required.
3. Choose English or Simplified Chinese in the launcher and start a 1933 campaign.

> **Maintainer Note**: The repository's `mod/` directory keeps a clean diffable source overlay; running `python -X utf8 tools/build_standalone_release.py` assembles the zero-dependency standalone release package under `release_standalone/ShatteredDawn/` with per-file SHA-256 verification.

---

## Offline Validation Commands

```powershell
# Standalone CI checks (no local Workshop files required)
python -X utf8 tools/test_tools.py
python -X utf8 tools/ci_public_lint.py

# Full local verification & standalone release build
python -X utf8 tools/hash_baseline.py --verify
python -X utf8 tools/check_mod.py
python -X utf8 tools/build_standalone_release.py
```

---

## Credits & Attribution

- Special thanks to the **Darkest Hour** development team for the foundational 1933 scenario, map, technologies, and core architecture (`v1.1.1.6`), and to the **Darkest Hour CN** translation project for the foundational Simplified Chinese localization and fonts (`v1.1`). See `CREDITS_AND_ATTRIBUTION.md` inside the release package for full details.
