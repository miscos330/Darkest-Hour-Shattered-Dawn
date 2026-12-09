# Darkest Hour: Shattered Dawn v4.9.0

Hearts of Iron IV 1.20.* · standalone single subscription · Steam Workshop [3849924516](https://steamcommunity.com/sharedfiles/filedetails/?id=3849924516)

## 中文说明

**v4.9.0 未经实机测试。** 下列全部改动只通过了离线门禁（`check_mod`、公开文本检查、1.20 漂移、基线校验、单元测试、独立包校验），尚未在 `hoi4.exe` 中跑局验收。

- **第二幕冷战 2.0 引擎与安理会五常议事厅**：冷战格局扩展至 5 轨道矩阵（含 Track D 盟军对阵共产国际）；代理人热点升级为三极影响力追踪（西方 / 东方 / 第三极）与六大国积分、零 `meta_effect` 按目标志愿军上限（`DHGE_vol_cap_@FROM`）以及获胜后实打实的地图结算（结盟好感、互不侵犯、军通与势力圈精神）；新增主战支持 / 厌战度 / 国际威望三条国内舆论条及反战滞回区间（`>65` 触发、`<45` 消退）；在冷战面板 Tab 2 实装联合国安理会五常提案、投票、一票否决（60 政点）与 180 天抵制缺席机制，Tab 1 新增点击采样的七海投射与三位一体核战备度。
- **8 组历史冷战危机事件包与北约/华约联合聚焦**：新增 20 条冷战触发事件，完整覆盖希腊内战与杜鲁门主义、巴勒斯坦分治与 1967 六日危机、马来亚紧急状态与印尼独立、阿尔及利亚战争与法兰西第五共和国、1956 匈牙利与苏伊士双风暴、刚果与加丹加危机、1961 柏林墙与 1968 布拉格之春、1952 斯大林照会/东方政策/1953 阿巴丹石油与 1964 第二次印支升级；新增北约/马歇尔计划（18f）与华约/经互会（18f）共 36 项联合作战国策并挂载至 8 棵雅尔塔大国树；同时将 `v340` 战后扩充树剩余 10 个纯数值节点全部充实（0% 纯数值空心）。
- **1946–1968 科技与实体装备闭环**：补齐 14 档战后与 1967–1968 线性实体装备（1948/1958 榴弹炮、1945/1952 高炮、1948/1958 火箭炮、1958 自行火炮、1961 导弹护卫舰 FFG、1961 两栖直升机母舰 LPH 及 1967/1968 复合主战坦克/突击步枪/二代武装直升机/变后掠翼战机/二代静音核潜艇，零新增原型，全量注册 `script_enums`）；统一 1950–1956 主战坦克线接入三代线；新增 1967–1968 顶格科技行（+12 项科技，全科技总计 792 项并配套科技树 UI 年份行与自动科研同步）；新增 3 套子条令（夜间防空截击、狼群破交作战、多兵种合成攻坚）；为 4 项冷战设计器特别计划补齐常驻成品国家精神；新建铁道炮命名池并扩充冷战海空命名池。
- **美术（Art-Batch F2 + F3 全量接线）**：新增 181 枚独立定制图标（24 枚特别计划 + 157 枚军工组织图标），全模组特别计划（44/44）与军工组织（172/172）实现 100% 专属图标覆盖，并彻底修复此前 43 处缺失的空白军工组织图标（`TD-05` 49 枚子意识形态图标仍暂存未合入）。

旧版本存档不兼容，请新开局。

## English

**v4.9.0 has not been tested in-game.** All changes below have passed the full offline verification gates (`check_mod`, public-text lint, 1.20 drift check, baseline verification, unit tests, standalone package verification) and await live `hoi4.exe` soak testing.

- **Cold War Act II 2.0 Engine & UNSC P5 Chamber**: Expanded Cold War polarity to a 5-track matrix (adding Track D: Allies vs. Comintern); upgraded proxy flashpoints with 3-pole influence tracking (West / East / Third Pole), 6-major proxy scoring, zero-`meta_effect` per-target volunteer caps (`DHGE_vol_cap_@FROM`), and real map settlement on proxy victory (aligned opinion, non-aggression pact, military access, sphere spirits); added 3 domestic opinion meters (Hawk Support, War Weariness, International Prestige) with anti-war hysteresis (`>65` trigger, `<45` clear); added the UN Security Council P5 Chamber (propose, yes/no vote, 60 PP veto, 180-day boycott bypass) inside Cold War Tab 2 plus click-sampled 7-Sea Projection and Nuclear Triad Readiness % in Tab 1.
- **8 Cold War Historical Crisis Packs & NATO/Warsaw Pact Joint Trees**: Added 20 triggered Cold War events covering the Greek Civil War & Truman Doctrine, Palestine 1948 & 1967 Levant escalation, Malayan Emergency & Indonesian Independence, Algerian War & French Fifth Republic, the 1956 Hungary + Suez Twin Storm, the Congo/Katanga Crisis, the 1961 Berlin Wall & 1968 Prague Spring, and the 1952 Stalin Note / Ostpolitik / 1953 Abadan Oil / 1964 Second Indochina escalation; added 36 Cold War `joint_focus` nodes (NATO/SHAEF & Marshall Plan 18f + Warsaw Pact/Cominform & Comecon 18f) mounted across 8 Yalta trees; enriched all 10 remaining numeric-only nodes in `DHGE_v340_yalta_expansion_focus.txt` (0% stat-only remaining).
- **1946–1968 Tech & Equipment Closure**: Added 14 linear postwar and 1967–1968 physical equipment tiers (1948/1958 field artillery, 1945/1952 AA guns, 1948/1958 rocket artillery, 1958 SPG, 1961 guided-missile FFG, 1961 amphibious LPH, plus 1967/1968 composite MBT, assault rifle, Gen-2 attack helicopter, variable-sweep fighter, and Gen-2 SSN; zero new archetypes, registered in `script_enums.txt`); unified the 1950–1956 MBT line into the Gen-3 spine; added the 1967–1968 Capstone Row (+12 technologies, 792 total, with matching tech tree UI year rows and auto-research sync); added 3 subdoctrines (Night Air Defense, Wolfpack Raiding, Combined-Arms Siege); added 4 permanent completion spirits for the Cold War designer Special Projects; added clean-room railway gun names and expanded Cold War naval/air wing name pools.
- **Art (Art-Batch F2 + F3 Full Wiring)**: Integrated 181 bespoke icons (24 Special Project + 157 MIO icons), bringing coverage to 44/44 Special Projects and 172/172 MIOs and fixing all 43 previously blank MIO icon references (`TD-05` 49 sub-ideology icons remain staged outside `mod/` pending sign-off).

Saves from older versions are not compatible. Start a new campaign.

The standalone package is about 1.9 GB, so it is distributed through the Steam Workshop rather than as a release asset.
