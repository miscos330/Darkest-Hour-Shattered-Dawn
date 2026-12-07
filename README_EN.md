# Darkest Hour: Shattered Dawn

> **A standalone, single-subscription 1933 Historical & Alternate-History Total Conversion for Hearts of Iron IV `1.20.*` (Operation Postern), featuring native English & Simplified Chinese localization, a bespoke 1930s Art Deco frontend & 16-nation selection experience, 12 flagship major-power overhauls, a 5-way closed-loop player automation suite, and a comprehensive AI overhaul out of the box.**

[简体中文说明](./README.md) · [Changelog](./CHANGELOG.md) · [Documentation Wiki](./docs/wiki/Home.md) · [Steam Workshop Copy (EN)](./docs/workshop/STEAM_WORKSHOP_EN.bbcode) · [v4.2.0 Release Notes](./docs/release/GITHUB_RELEASE_v4.2.0.md) · [Steam Workshop](https://steamcommunity.com/sharedfiles/filedetails/?id=3849924516)

---

## What's New in v4.2.0 (since public release v3.0.3)

- **`v4.2.0` Live-Test Blocker Fixes, Unified Cosmetic Flags, Art Batches & JAP Dynamic Branch Pilot**: Resolved all 5 P1 findings from `v410_live` (7 JAP warlord war/peace closure, `835` active `cosmetic_tag` 3-size flag coverage + 10 1933 opening colonial flags + `[cosmetic-flag-guard]`, Vichy Tunisia / Axis armistice / `JAP–SOV` war safeguards, `315` `AUTO_RELEASE` decisions incl. 34 historical colonies + 1933 homeland handover guards + numeric diagnostics), refined Balkan Axis / East Front AI + Patches 92–94, integrated **`20`** Public Domain portraits & **`26`** flag sets, and enabled native `allow_branch` dynamic collapsing on Japan's focus tree.
- **Global Puppet Unification & Conflict Cleanup (`v4.1.0`)**: Single-source-of-truth `tools/puppet_registry.json` covers all **`436`** real static TAGs (`119` live in 1933 + `317` dormant) with **0 new TAGs**: **`728`** conqueror-distinct bespoke decisions (`120` preserved `v4.0.1` + `+143` German granular/East Front tier-2/1914 Schutzgebiete/overseas bases + `+285` across 9 majors with Red/White dynamic Soviet skinning + `+180` across 27 regional powers), plus a player-only zero-AI-lag **`436`**-TAG universal fallback panel (auto-hiding bespoke duplicates). Eliminates base-mod and internal release conflicts via **Patches 87–91**, disables `78` duplicate legacy release decisions, removes every `create_dynamic_country` from `mod/`, and adds the `GRANULAR_BALKANIZE` lobby rule option (AI defaults to macro-balanced `AUTO_RELEASE`).
- **3-Tier Security Force, Weapons & Manpower Handover (`v4.1.0`)**: Every released puppet receives tiered `Sicherungs-Division` (6-inf) and `Landesschutz-Garnison` (4-inf) units, verified Darkest Hour `1.20` rifles, artillery, support kit, trucks, trains, coastal convoys, and manpower (surplus-gated small cadre/stockpile deduction from the overlord).
- **Focus Rewrites & Condition-Driven Logical AI (`v3.5.0–v4.0.3`)**: Directly rewritten German focus tree (`134 → 224` focuses), expanded USA/SOV/ENG/FRA/ITA/JAP/CHI/PRC/POL/ETH, standalone 32-focus New Fourth Army (`N4A`) tree, 64 AI strategy blocks & 102 puppet AI date waits unshackled from fixed dates, **120 voiced Super-Events**, **100 native 1.20 achievements**, 6-pillar automation (incl. Auto-Fiscal), and playable 1946–1965+ Act-II Cold War.
- **Testing status**: `v4.0.0` (`1933 → 1943-02`), `v4.0.2` (`1933 → 1942-10`), and `v4.1.0` (`1933 → 1943-09-11`) live observe runs had zero crashes (`0 CTD`, 88-line startup `error.log` baseline); **`v4.2.0` is an offline pre-release candidate not yet verified in-game on `hoi4.exe`**. See the [v4.2.0 release notes](./docs/release/GITHUB_RELEASE_v4.2.0.md).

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
