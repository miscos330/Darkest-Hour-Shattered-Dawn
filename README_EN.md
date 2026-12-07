# Darkest Hour: Shattered Dawn

> **A standalone, single-subscription 1933 Historical & Alternate-History Total Conversion for Hearts of Iron IV `1.20.*` (Operation Postern), featuring native English & Simplified Chinese localization, a bespoke 1930s Art Deco frontend & 16-nation selection experience, 12 flagship major-power overhauls, a 5-way closed-loop player automation suite, and a comprehensive AI overhaul out of the box.**

[简体中文说明](./README.md) · [Changelog](./CHANGELOG.md) · [Documentation Wiki](./docs/wiki/Home.md) · [Steam Workshop Copy (EN)](./docs/workshop/STEAM_WORKSHOP_EN.bbcode) · [v3.0.3 Release Notes](./docs/release/GITHUB_RELEASE_v3.0.3.md) · [Steam Workshop](https://steamcommunity.com/sharedfiles/filedetails/?id=3849924516)

---

## What's New in v3.0.3 (since v2.0.0)

- **Stronger Axis across the board**: higher German division caps, conscription and mobilisation on the historical schedule, an unrestrained Luftwaffe, and pre-war France cut back to its historical army size; Italy enters in June 1940 and attacks Greece on 28 October; Japan's early-1942 southern advance is faster; Germany and Italy declare war on the USA on 11 December 1941.
- **After the Fall of France**: French colonies turn neutral at the armistice, followed by a 1940–42 Vichy vs Free French contest; new Military Administration in France (Paris); Belgium–Northern France stays a military administration until 1944.
- **New countries**: the New Fourth Army, the Philippine Executive Commission and the Burmese Executive Administration are real countries on the map; collaborator regimes have historical date gates; majors other than Germany get 1941–45 AI template updates.
- **Added during v2.2–v3.0.2**: 1933 colonies as their own countries, all twelve majors reworked, tech and auto-research, special projects, intelligence agencies, regional content, Cold War and Yalta endgame, achievements and new super-events.
- **Testing status**: v3.0.0–v3.0.2 observe runs had zero crashes (furthest to 1945-04); **v3.0.3 has not been re-tested in-game after these fixes**. See the [v3.0.3 release notes](./docs/release/GITHUB_RELEASE_v3.0.3.md).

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
