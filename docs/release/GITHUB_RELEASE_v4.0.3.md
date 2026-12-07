# Darkest Hour: Shattered Dawn v4.0.3 / 至暗时刻：破碎黎明 v4.0.3

HOI4 `1.20.*` (`Operation Postern`) · standalone, single subscription · English & Simplified Chinese  
Steam Workshop: https://steamcommunity.com/sharedfiles/filedetails/?id=3849924516

> The standalone package (approx. `1.89 GB`) exceeds GitHub's release asset size limit. Subscribe on the Steam Workshop, or assemble it locally with `python -X utf8 tools/build_standalone_release.py`.  
> 独立单订阅包约 `1.89 GB`，超过 GitHub Release 附件上限。请在 Steam 创意工坊订阅，或运行 `python -X utf8 tools/build_standalone_release.py` 在本地构建。

---

## 中文

### 本版亮点（自上一公开版 `v3.0.3` 以来全面大改）

#### 1. 全球国策与架空路线大重做（`v3.5.0 – v3.8.0`）
- **德国国策树直接重写（`GER_focus.txt`，134 → 224 项国策）**：新增七大核心圈（Inner Circle）亲信分支、1938 奥斯特密谋、1944 瓦尔基里政变、1945 诸神黄昏、柏林—莫斯科轴心扩展、英德妥协、邓尼茨弗伦斯堡 Act-2C 终局，以及 +48 项德国替代路线国策。
- **四大强权扩充（+120 项共享国策）**：
  - **美国（`USA`）**：华尔街政变、休伊·朗、林白、麦克阿瑟、技术官僚、多派系第二次美国内战（`CSA / PSA / NEN`）；
  - **苏联（`SOV`）**：基洛夫、布哈林、托洛茨基、图哈切夫斯基、1953 三驾马车、白俄欧亚派/NTS/罗曼诺夫；
  - **英国（`ENG`）**：爱德华八世、莫斯利、1936 丘吉尔、帝国联邦、鱼行动加拿大王室流亡；
  - **法国（`FRA`）**：1934 年 2 月 6 日危机、拿破仑六世、正统派/奥尔良派、多里奥、新巴黎公社、戴高乐与吉罗之争。
- **轴心、东亚与专属新四军国策树（+144 项国策）**：`ITA / JAP / CHI / PRC / POL / ETH` 全面扩充（1935 遵义三路分流、法肯豪森中德轴心、二二六皇道派、山本海军幕府等），并新增 **32 项国策的独立新四军（`N4A`）专属国策树**。
- **全球内容包与蝴蝶世界预设**：26 条区域架空真实宣战/多选事件链、12 套联动 AI 蝴蝶世界剧本预设（`DHGE_BUTTERFLY_SCENARIO`）、**120 个有声超级事件**（新增 `#81–#120` 零体积膨胀）、**100 项原生 `1.20` 成就**（60 → 100）、12 项跨 DLC 特殊项目、世界编年史/奥运会/超级事件点唱机，以及可开关的客观历史档案与纽伦堡/东京审判链（`DHGE_rule_historical_archives`，严格零正面数值加成）。

#### 2. 经济 2.0、内阁 2.0、苏联加盟共和国与可玩第二幕冷战（`v3.2.0 – v3.4.0`）
- **经济 2.0 与自动财政**：16 项真实货币消耗与大萧条药方、央行黄金缴获、5 大战略矿产盆地、第六大自动化支柱 **Auto-Fiscal（自动财政）**。
- **内阁 2.0**：新增 +36 名 9 大国历史 `Minister` 顾问、16 项双刃剑特质、+42 项任期制副手国策与任期轮换；8 项跨 DLC 历史突袭与 6 场多选条约会议。
- **苏联 16 个加盟共和国联邦面板（`DHGE_rule_sov_ssr_mode`）**：战后势力范围事件链、联盟崩溃/清洗引擎、作战室 v2 与敌后铁路破袭。
- **第二幕冷战（1946–1965+）**：朝鲜战争、第一次印支战争、柏林空运、三阶段古巴导弹危机、代理人热点菜单、太空竞赛 AI 与 +96 项雅尔塔国策。

#### 3. 120 项征服者差异化轴心傀儡与伪政权系统（`v4.0.1` + `v4.0.3`）
- **置顶统一释放总署（`DHGE_v401_axis_puppets_cat`，`priority = 98`）**：覆盖 8 个轴心及协战国（`GER` 47、`JAP` 34、`ITA` 19、`SPA` 8、`HUN` 4、`FIN` 4、`ROM` 2、`BUL` 2），共 **120 项战时/战后直接释放决议**与 79 套专属 `cosmetic_tag`，配套大厅规则 `DHGE_rule_axis_puppet_ai`（全自动释放 / 仅史实 / 仅玩家）。
- **同地区不同征服国呈现不同政权**：例如英国本土在德国手下为不列颠帝国专员辖区（`RBR`）、意大利为意属不列颠行省、日本为日属英伦、西班牙为阿尔比恩；美洲、法意、巴尔干、东欧、中东、印度与南洋同理。
- **多锚点动态选都与 AI 自动分封（`v4.0.3`）**：
  - 日本 8 项核心政权（`WJW / NCG / JMA / JBO / INS / JNG / AHD / HKG`）全部支持区域多锚点动态选都（例如 `WJW` 在南京 `613` 由附庸控制时也可直接建政并合并 `NAC/NRG/SDG/NSG/SCG`；`JMA` 覆盖马来亚+新加坡+苏门答腊；`JBO` 覆盖英荷婆罗洲；`INS` 解除休眠 TAG 误锁；`AHD` 进入孟加拉/阿萨姆即可建立自由印度）。
  - 新增 7 项日本中国区域伪政权（华南 `GND`、广西 `GXC`、巴蜀 `SCP`、滇黔 `YUN`、西北 `GSU`、西域 `XIJ`、西藏 `TIB`）与意大利克罗地亚王国（`DHGE_ITA_CRO`）。
  - 中国战败后由脚本自动分封内陆省份，不再大片直吞为日本本土；新增 60 天 AI 自动释放兜底（涵盖日军南洋/印度与德军 `GGP/RNR/RND/RBF/CRO`），防止 AI 因 PP 不足长期压着占领地不放；释放后立即生成 3 师 `Landesschutz-Garnison` 驻防军与双向军事通行权。

#### 4. 历史模式去 AI 日期锁 — 纯逻辑驱动战场（`v4.0.2`）
- 改写 **64 个 AI 战区/外交策略块**，移除 **102 处轴心傀儡 AI 日期等待**，并去除 Patch 81–82、苏盟克制、苏日中立条约、`August Storm` 与德国总动员的硬编码日历闸门。AI 不再死板卡年卡月冻结，而是根据兵力比、多线压力、关键锚点城市与补给走廊自由发挥且保持地缘逻辑。

#### 5. `v4.0.3` 针对 `v4.0.2` 实测回执的关键修复
- **防国民政府（`CHI`）站错队**：新增和会后与月度守卫，禁止 AI 将 `CHI` 变为日本附庸或拉入日本阵营对盟军作战。
- **丹麦（`DEN`）成为德国真正附庸**：`GER_Fall_Weserubung.2` 史实与非史实分支均通过 `set_autonomy` 将丹麦设为德国附庸（`DHGE_GER_DEN_PROT`「丹麦模范保护国」），并保留 1943 野生动物园行动清理链。
- **意大利北非/东非修复**：新增 `DHGE_SUBJECT_FREE` / `DHGE_SUBJECT_AUTONOMY` 日志与开局起每月 `DHGE_TELEMETRY_MED`（含 `lba_ovl`）；防止 `LBA / ERI / SOM` 异常脱离意大利；`DHGE_v401_ITA_East_Africa_Collapse_Restraint` 补入 **`AOI`**（只要轴心未占开罗 `446` 即保持东非守势），新增英联邦东非反攻策略与 `AOI` 投降后 `BEA / TZN` 归还逻辑。
- **德国总体战与东线南翼平衡**：取消巴巴罗萨首日即触发 `law_total_mobilisation` 的宽松条件，改为真实战局压力触发；`Case_Blue_South_Spearhead` 改为先肃清斯摩棱斯克/哈尔科夫/斯大林诺后再均衡南推，并加强苏军顿河—伏尔加—库班守备。
- **UI、脚本与本地化清理**：修复政治面板政府首脑栏裸 key（直调 `[This.leader_title_two]` / `[This.leader_name_two]`）；补全全部 **21 个 `raid_type_dhge_raid_*`** 袭击地图模式双语名称；消除已释放傀儡 180 天灰色冷却占位与空移交刷日志；守卫 `ENG_George_V_Deputy`、`DHGE_gre.23` 重复宣战、`GER_Plunder_*` 6 处 `add_resistance`（Patch 85）、`N4A` 投降后事件链；修正 1941 秘厄战争由 `PRU` 进攻 `ECU`（Patch 86）；史实模式下 `HUN` 礼让 `GER/ITA` 建立克罗地亚、`GER` 保留 `MBF` 优先于 `RFR`。

### 测试状态与已知问题（请先读）
- **`v4.0.0`**（`1933 → 1943-02`）与 **`v4.0.2`**（`1933 → 1942-10`）均已完成实机历史观察局测试，**全程零崩溃（0 CTD）**，`v4.0.2` 启动 `error.log` 稳定在 `88` 行基线（无新增启动脚本错）。
- **`v4.0.3` 当前为离线/本地预发布候选版，尚未在 `hoi4.exe` 内完成终测**：上述 `v4.0.3` 修复已通过全部离线门禁（`check_mod` 0 错 0 警、`ci_public_lint` 0 错、`test_tools.py` 全部通过、`hash_baseline` 与 `check_121_drift` 通过、补丁幂等 `0`、独立包逐文件 SHA-256 校验通过），请待终测通过后再正式推送/上传。
- 已知现象：
  - 1942 年后随全球师数增长仿真速度自然下降；
  - 观察者模式下决议、作战室、成就窗口不可交互；
  - 读档可能出现引擎动态生成角色的 `Character template none does not exist anymore` 提示及原版 AI 无效指令日志，不影响运行稳定性；
  - **`v3.0.3` 及更早版本存档不兼容，请务必新开局。**

---

## English

### Highlights (Major Overhaul Since Public Release `v3.0.3`)

#### 1. Global Focus Trees & Alternate History (`v3.5.0 – v3.8.0`)
- **Direct German Focus Tree Rewrite (`GER_focus.txt`, `134 → 224` focuses)**: 7 Inner Circle chieftains, 1938 Oster Conspiracy, 1944 Valkyrie Coup, 1945 Götterdämmerung, expanded Berlin–Moscow Axis, Anglo-German Accommodation, Dönitz Flensburg Act-2C endgame, plus +48 alternate-tree focuses.
- **Four-Major Unified Expansion (`+120` shared focuses)**: `USA` (Business Plot, Huey Long, Lindbergh, MacArthur, Technocracy, multi-faction 2ACW via `CSA/PSA/NEN`), `SOV` (Kirov, Bukharin, Trotsky, Tukhachevsky, 1953 Troika, White Eurasianist/NTS/Romanov), `ENG` (Edward VIII, Mosley, Churchill 1936, Imperial Federation, Operation Fish Canada royal exile), and `FRA` (Feb 6 1934 crisis, Napoleon VI, Legitimist/Orleanist, Doriot, New Paris Commune, De Gaulle vs. Giraud).
- **Axis, Asia & Dedicated New Fourth Army Tree (`+144` focuses)**: Expanded `ITA / JAP / CHI / PRC / POL / ETH` (1935 Zunyi 3-way split, Falkenhausen Sino-German Axis, 2-26 Kodoha, Yamamoto Naval Shogunate) plus a standalone **32-focus New Fourth Army (`N4A`) tree**.
- **Global Content Pack & Butterfly Presets**: 26 regional alt-history wargoal/event chains, 12 linked AI Butterfly World Presets (`DHGE_BUTTERFLY_SCENARIO`), **120 voiced Super-Events** (`#81–#120` zero binary bloat), **100 native `1.20` achievements** (`60 → 100`), 12 DLC-agnostic special projects, World Chronicle/Olympics/Super-Event Jukebox, and toggleable objective Nuremberg/Tokyo trial archives (`DHGE_rule_historical_archives`, strictly zero positive gameplay buffs).

#### 2. Economy 2.0, Cabinet 2.0, Soviet SSR Dashboard & Playable Act-II Cold War (`v3.2.0 – v3.4.0`)
- **Economy 2.0 & Auto-Fiscal**: 16 real-money sinks and Depression prescriptions, central bank gold capture, 5 strategic basins, and the 6th automation pillar **Auto-Fiscal**.
- **Cabinet 2.0**: +36 historical `Minister` advisors across 9 majors, 16 double-edged traits, +42 term-limited deputy focuses, 8 DLC-agnostic historical raids, and 6 multi-choice Treaty Conferences.
- **16-SSR Soviet Federal Dashboard (`DHGE_rule_sov_ssr_mode`)**: Post-war sphere chains, coalition collapse/purge engine, War Room v2 directives, and partisan railway sabotage.
- **Playable Act-II Cold War (`1946–1965+`)**: Korean War, First Indochina War, Berlin Airlift, 3-stage Cuban Missile Crisis, proxy hotspot menu, Space Race AI, and +96 Yalta focuses.

#### 3. 120 Conqueror-Distinct Axis Puppet & Collaboration Decisions (`v4.0.1` + `v4.0.3`)
- **Top-Priority Puppet Panel (`DHGE_v401_axis_puppets_cat`, `priority = 98`)**: **120 wartime-and-postwar release decisions** across 8 Axis/aligned powers (`GER` 47, `JAP` 34, `ITA` 19, `SPA` 8, `HUN` 4, `FIN` 4, `ROM` 2, `BUL` 2) with 79 bespoke `cosmetic_tag`s and lobby rule `DHGE_rule_axis_puppet_ai` (`AUTO_RELEASE` / `HISTORICAL_ONLY` / `PLAYER_ONLY`).
- **Conqueror-Distinct Regimes**: Defeating the same country yields different puppets depending on who conquers it (e.g. `RBR` vs. Italian Britain vs. Japanese Britain vs. Spanish Albion; distinct Americas, France, Balkans, India, and Pacific puppets).
- **Multi-Anchor Dynamic Capitals & AI Auto-Partition (`v4.0.3`)**:
  - 8 core Japanese decisions (`WJW / NCG / JMA / JBO / INS / JNG / AHD / HKG`) accept regional multi-anchor states with dynamic capital assignment (`WJW` works even if `613` is held by a subject and merges `NAC/NRG/SDG/NSG/SCG`; `INS` unlocked from a bogus live-tag check since `DEI` is the 1933 Dutch colonial tag; `AHD` unlocks upon entering Bengal/Assam/Bihar or Delhi).
  - Added 7 Japanese regional China collaborationist regimes (`GND`, `GXC`, `SCP`, `YUN`, `GSU`, `XIJ`, `TIB`) plus the Italian Kingdom of Croatia (`DHGE_ITA_CRO`).
  - Automatic post-peace inland China partitioning and a **60-day AI auto-release fallback** (`JAP` China/SEA/India + `GER` `GGP/RNR/RND/RBF/CRO`) ensure AI never paints whole continents as direct homeland due to PP starvation.

#### 4. Condition-Driven Logical AI — Removed Historical Calendar Clamps (`v4.0.2`)
- Rewrote **64 AI strategy blocks**, removed **102 Axis puppet AI date waits**, and replaced hardcoded calendar gates across Patches 81–82, Soviet-Allied restraint, the Soviet-Japanese Neutrality Pact, `August Storm`, and German mobilisation with genuine strength-ratio, multi-front, supply-corridor, and anchor-city conditions.

#### 5. `v4.0.3` Fixes From the `v4.0.2` Live Run
- **Anti-Collaborationist `CHI` Safeguard**: Prevents Nationalist China from being puppeted by Japan or fighting the Allies.
- **Denmark (`DEN`) as a True German Vassal**: `GER_Fall_Weserubung.2` now sets `DEN` as a German subject (`AUTONOMY_Mitstreiter`, `DHGE_GER_DEN_PROT` Model Protectorate) in both historical and alt-history modes while preserving `DHGE_den_protectorate` and 1943 Operation Safari cleanup.
- **Mediterranean & East Africa Fixes**: Added `DHGE_SUBJECT_FREE` / `DHGE_SUBJECT_AUTONOMY` logging and monthly `DHGE_TELEMETRY_MED` from `1933.01.01` (`lba_ovl=`); added recovery safeguard for accidentally detached `LBA`/`ERI`/`SOM`; added **`AOI`** to East Africa restraint whenever Axis lacks Cairo (`446`), plus Commonwealth East Africa counteroffensive AI and `BEA`/`TZN` core restoration on `AOI` capitulation.
- **German Total Mobilisation & Eastern Front Balance**: Removed Day-1 Barbarossa `law_total_mobilisation` auto-trigger; added Smolensk/Kharkov/Stalino operational sequencing before southern thrusts and reinforced Soviet Don–Volga–Kuban defense priorities (zero date clamps).
- **UI, Script & Localisation Polish**: Fixed Head-of-Government GUI raw key (direct `[This.leader_title_two]` / `[This.leader_name_two]`); added all **21 missing `raid_type_dhge_raid_*`** map-mode loc keys; eliminated gray 180-day cooldown rows and empty handover spam; guarded `ENG_George_V_Deputy`, `DHGE_gre.23` duplicate wargoal, 6 `GER_Plunder_*` `add_resistance` calls (Patch 85), and post-capitulation `N4A` events; fixed 1941 Zarumilla War direction (`PRU → ECU`, Patch 86); historical priority for `MBF` over `RFR` and `GER/ITA` over `HUN` in Croatia.

### Testing Status & Known Issues (Please Read)
- **`v4.0.0`** (`1933 → 1943-02`) and **`v4.0.2`** (`1933 → 1942-10`) both completed live historical observe runs with **zero crashes (0 CTD)**, and `v4.0.2` startup `error.log` returned to the `88`-line baseline (zero new startup script errors).
- **`v4.0.3` is currently an offline/local pre-release candidate pending final `hoi4.exe` verification**: all offline validation gates passed cleanly (`check_mod` 0 errors/warnings, `ci_public_lint` 0 errors, unit tests green, `hash_baseline` and `check_121_drift` green, base patches idempotent, standalone package verified file-by-file with SHA-256).
- Known notes:
  - simulation speed naturally decreases after 1942 as global division counts grow;
  - decisions, War Room, and achievement windows are non-interactive in observer mode;
  - save reloads may log harmless engine `Character template none does not exist anymore` messages and standard base AI invalid-command drops;
  - **not save-compatible with `v3.0.3` or earlier—please start a new campaign.**

---

## Credits / 致谢
Built on **Darkest Hour** (base 1933 framework and map) and **Darkest Hour CN** (base Simplified Chinese localisation and CJK fonts). Some mechanics such as subject autonomy tiers draw conceptual inspiration from *The New Order: Last Days of Europe* (zero files copied). Full attribution: `CREDITS_AND_ATTRIBUTION.md` inside the package.
