# Darkest Hour: Shattered Dawn v4.1.0 / 至暗时刻：破碎黎明 v4.1.0

HOI4 `1.20.*` (`Operation Postern`) · standalone, single subscription · English & Simplified Chinese  
Steam Workshop: https://steamcommunity.com/sharedfiles/filedetails/?id=3849924516

> The standalone package (approx. `1.89 GB`) exceeds GitHub's release asset size limit. Subscribe on the Steam Workshop, or assemble it locally with `python -X utf8 tools/build_standalone_release.py`.  
> 独立单订阅包约 `1.89 GB`，超过 GitHub Release 附件上限。请在 Steam 创意工坊订阅，或运行 `python -X utf8 tools/build_standalone_release.py` 在本地构建。

---

## 中文

### 本版亮点（自上一公开版 `v3.0.3` 以来全面大改）

#### 1. 全球傀儡大统一与零冲突清理（`v4.1.0` 核心）
- **单一事实源、零新增 TAG、全 `436 / 436` 静态 TAG 覆盖**（`486` 静态 TAG 含 `50` 个 `D01..D50` 保留动态槽；`119` 开局国 + `317` 休眠国）：
  - 保留全部 **`120`** 项 `v4.0.1` 轴心傀儡决议（修复 `JAP_tibet` 误锚定不可通行地块 `322 → 1339` 拉萨、修复 `GER_ostindien` 休眠 `INS` 判断、更正巴西中文译名为 `德属南美-巴西总督区`，德国 `47` 项全部接入四路线自治联动）。
  - **德国细分辖区与海外殖民地（`+143` 项，专属面板 `DHGE_v410_ger_expanded_cat`，德国四路线通用）**：
    - 欧洲民族与次级拆分 `35` 项（佛兰德斯、瓦隆、布列塔尼、奥克西塔尼亚、威尔士、康沃尔、加泰罗尼亚、巴斯克、安达卢西亚、的里雅斯特、巴纳特、加利西亚、特兰西瓦尼亚、冰岛/格陵兰等）；
    - **东线二级民族与军团辖区 `25` 项**：AI 默认维持宏观专员辖区以保前线连贯与 1942+ 帧率；玩家与 `GRANULAR_BALKANIZE` 规则可释放 **哥特大区/克里米亚（`CRM` `137`）**、**卡尔梅克骑兵保护区（`KMK` `237`）**、爱沙尼亚/拉脱维亚/立陶宛/白俄罗斯中央拉达、乌克兰盖特曼国、高加索三国+车臣/达吉斯坦/印古什、东卡累利阿/诺夫哥罗德/科米/巴什基尔、中亚五国与远东三区（`FES/YAK/BRY`）；
    - **1914 历史保护领（`Schutzgebiete`，`14` 项）**：西南非（`NAM`）、东非（`TZN`）、卢旺达/乌隆迪、喀麦隆（`CMR`）、多哥（`TOG`）、**胶澳/青岛（`SHD` `743`）**、**新几内亚/俾斯麦群岛（`PNG` `737`）**、萨摩亚、北所罗门、瑙鲁、密克罗尼西亚/帕劳（`FSM`）、马绍尔（`MHL`）与 **马里亚纳（`MRI` `646`）**；
    - 假想海外海军基地与殖民地（`17` 项，马达加斯加/达喀尔/佛得角/圣多美/中非诸领）、中东石油走廊（`17` 项）、亚太（`12` 项，含战时可放的柏林系自由印度 `AHD` `431`）及史实渊源美洲保护国（`23` 项，南巴西 `RGS`、小威尼斯/韦尔泽领 `VEN`、新日耳曼尼亚 `PAR` 等）。
  - **九大国专属傀儡（`+285` 项）**：`JAP / ITA / SPA / SOV / USA / ENG / FRA / CHI / PRC`（苏联支持红军苏维埃人民共和国 / 白俄帝国总督区动态换皮与自治切换；法国含莱茵邦联与法兰西联盟），附带非轴心一键移交占领地决议 `DHGE_v410_handover_global_puppets`。
  - **27 个地区强权专属傀儡（`+180` 项）**：含 `HUN/ROM/BUL/FIN` 补强及波兰海间联邦、土耳其、伊朗、希腊、葡/荷/比、北欧三国、巴/阿/墨、埃/南非/印/澳/加、暹罗、埃及/沙特、南斯拉夫、捷克。
  - **通用全图兜底面板（`436` 项，零 AI 性能开销）**：分类级 `visible = { is_ai = no }`，435 个 AI 国家零计算开销；自动屏蔽上方 `728` 项专属面板已覆盖组合，绝不出现重复按钮；内置 `0 PP` 战区筛选与 `12` 个西伯利亚内陆军阀折叠开关。
- **大厅规则扩充（`DHGE_rule_axis_puppet_ai`）**：新增 `GRANULAR_BALKANIZE`（允许 AI 也进行细分/殖民地拆分）；默认 `AUTO_RELEASE` 保持宏观平衡。

#### 2. 释放傀儡自动转交三级治安部队、武器与人力（`v4.1.0`）
- 每次释放傀儡（含 `128` 项战后和会吞并事件链）均自动生成本地治安编制（`Sicherungs-Division` 6 步、`Landesschutz-Garnison` 4 步）并转交经验证的 Darkest Hour `1.20` 武器装备与人力；**宗主国仅在自身人力/库存充裕时象征性划拨少量骨干与库存**，不会拖垮前线：
  - **大区级（Macro）**：`5` 支部队（`3` 治安师 + `2` 警备旅）、`+60,000` 人力、`5,700` 步枪（`3,200` 1935 型 + `2,500` 1916 型）、`350` 支援装备、`180` 火炮、`160` 卡车、`15` 列车、`20` 沿岸运输船；
  - **区域级（Regional）**：`3` 支部队（`2` 治安师 + `1` 警备旅）、`+32,000` 人力、`3,000` 步枪、`180` 支援装备、`90` 火炮、`80` 卡车、`8` 列车、`12` 沿岸运输船；
  - **微型/基地级（Minor）**：`2` 个警备旅、`+14,000` 人力、`1,300` 步枪、`80` 支援装备、`36` 火炮、`30` 卡车、`10` 沿岸运输船。

#### 3. 原版底座与旧版冲突彻底清理（Patches 87–91 + 永久门禁）
- **Patches 87–91**：禁用原版底座中与新系统撞车的重复释放决议（日本 `7` 项、德国 `12` 项 `GER_Form_RK_*` 但保留 `GER_Expand_Moskowien_to_Urals`、洛科特、意大利 `3` 项殖民王冠、美属圭亚那），为盟军非殖民化打标 `DHGE_colony_freed_by_allies`，同步德国三占领区合并标记 `DHGE_german_trizone_merged`，并守卫原版动态 TAG 释放事件（`ITA_Invasion_of_Greece.4` / `Third_Versailles.2` / `SOV_Liberation_of_Europe.2`）。
- **清零 `mod/` 动态 TAG**：将全库最后一处 `create_dynamic_country`（`DHGE_v221_greece_europe_events.txt`）改为静态 `RBL / IGR`。
- **禁用 `78` 条遗留重复 `mod/` 释放决议**（保留全部管理、移交与三区合并决议），并在 `tools/check_mod.py` 新增永久 `[puppet-conflict-guard]` 静态门禁。

#### 4. 全球国策重做、纯逻辑 AI 与 `v4.0.3` 实测修复（`v3.2.0 – v4.0.3` 汇总）
- **德国国策重写（`134 → 224`）+ 全球大国与独立新四军树（`+264`）**：七大核心圈亲信、奥斯特/瓦尔基里/诸神黄昏/弗伦斯堡、美苏英法意日中红中波埃全面扩充、独立 `32` 国策 `N4A` 树。
- **经济 2.0 / 内阁 2.0 / 16 加盟共和国 / 可玩第二幕冷战（1946–1965+）**：六位一体自动化（含自动财政）、`120` 个有声超级事件、`100` 项原生 `1.20` 成就、`12` 套蝴蝶世界预设。
- **历史模式去 AI 日期锁**：改写 `64` 个 AI 策略块、移除 `102` 处傀儡 AI 日期等待，按兵力比、多线压力与锚点城市逻辑决策。
- **`v4.0.3` 专项修复**：防 `CHI` 被 AI 变为日本附庸；丹麦战败成为德国真正附庸（`DHGE_GER_DEN_PROT`）；修复 `LBA` 异常脱离与 `AOI` 东非南下；优化德国总体战与东线南翼节奏；修复政府首脑栏裸 key、补全 `21` 项袭击地图模式双语译名与 Patches 85–86。

### 测试状态与已知问题（请先读）
- **`v4.0.0`**（`1933 → 1943-02`）与 **`v4.0.2`**（`1933 → 1942-10`）均已完成实机历史观察局测试，**全程零崩溃（0 CTD）**，`v4.0.2` 启动 `error.log` 稳定在 `88` 行基线。
- **`v4.1.0` 当前为离线/本地预发布候选版，尚未在 `hoi4.exe` 内完成终测**：已通过全部 7 项离线门禁（`check_mod` 0 错 0 警含 `[puppet-conflict-guard]`、`ci_public_lint` 0 错、`test_tools.py` 全部通过、`hash_baseline` 与 `check_121_drift` 通过、补丁幂等 `0`、独立包逐文件 SHA-256 校验通过），请待终测通过后再正式推送/上传。
- **`v3.0.3` 及更早版本存档不兼容，请务必新开局。**

---

## English

### Highlights (Major Overhaul Since Public Release `v3.0.3`)

#### 1. Global Puppet Unification & Zero-Conflict Architecture (`v4.1.0`)
- **Single Source of Truth, Zero New TAGs, Full `436 / 436` Static TAG Coverage** (`486` total static tags incl. `50` `D01..D50` reserved dynamic slots; `119` live in 1933 + `317` dormant):
  - Preserves all **`120`** `v4.0.1` Axis puppet decisions while fixing impassable capital `322 → 1339` (Lhasa) on `DHGE_v401_rel_JAP_tibet`, dormant `INS` visibility on `DHGE_v401_rel_GER_ostindien`, the Chinese Brazil label, and wiring all `47` `GER` decisions to Germany's 4-route dynamic autonomy helper.
  - **`+143` Curated German Granular & Colonial Decisions (`DHGE_v410_ger_expanded_cat`, all 4 routes)**: `35` European splits, `25` curated East Front tier-2 ethnic/legion territories (`CRM` Gotengau Crimea `137`, `KMK` Kalmykia `237`, Ostland/Ukraine/Caucasus/Northern/Volga/Turkestan/Far East sub-units), `14` real 1914 *Schutzgebiete* colonies (`NAM/TZN/RWA/BRD/CMR/TOG`, `SHD` Qingdao `743`, `PNG` Bismarck `737`, `SAM/SOL/NAU/FSM/MHL`, `MRI` Marianas `646`), `17` OKM/KPA overseas bases, `17` MENA oil corridors, `12` Asia-Pacific (`AHD` Berlin Free India `431`), and `23` historically named Americas regimes (`RGS` South Brazil, `VEN` *Klein-Venedig / Welserland*, `PAR` *Nueva Germania*, etc.).
  - **`+285` Major-Power Decisions**: `JAP / ITA / SPA / SOV` (dynamic Red People's Republic / SSR vs. White Imperial Governorate skinning) `/ USA / ENG / FRA / CHI / PRC`, plus 1-click `DHGE_v410_handover_global_puppets`.
  - **`+180` Regional-Power Decisions**: `27` regional powers (`HUN/ROM/BUL/FIN` + `23` non-Axis regional powers).
  - **`436` Universal Fallback Decisions (`is_ai = no`, zero AI CPU lag)**: Covers every real static TAG for human players, auto-hiding every `(overlord, target)` pair covered by the **`728`** bespoke decisions so duplicate buttons never appear. Includes 0-PP region filters and a toggle for the `12` inner-Siberian warlords.
- **Expanded Lobby Rule (`DHGE_rule_axis_puppet_ai`)**: Adds `GRANULAR_BALKANIZE` while keeping default `AUTO_RELEASE` macro-balanced for late-game performance and front cohesion.

#### 2. 3-Tier Security Force, Weapons & Manpower Handover (`v4.1.0`)
- Every released puppet (including all `128` post-peace annexation events) receives verified Darkest Hour `1.20` equipment and two base-infantry security templates (`Sicherungs-Division` 6×`infantry`, `Landesschutz-Garnison` 4×`infantry`) with **strictly surplus-gated small cadre/stockpile deductions from the overlord**:
  - **Macro**: `5` units (`3` Security Divs + `2` Garrison Bdes), `+60,000` MP, `5,700` rifles, `350` support, `180` artillery, `160` trucks, `15` trains, `20` coastal convoys.
  - **Regional**: `3` units (`2` Security Divs + `1` Garrison Bde), `+32,000` MP, `3,000` rifles, `180` support, `90` artillery, `80` trucks, `8` trains, `12` coastal convoys.
  - **Minor**: `2` garrison brigades, `+14,000` MP, `1,300` rifles, `80` support, `36` artillery, `30` trucks, `10` coastal convoys.

#### 3. Base Darkest Hour & Legacy Conflict Elimination (Patches 87–91)
- Disables colliding base puppet release decisions (`7` Japan, `12` duplicate German RKs keeping `GER_Expand_Moskowien_to_Urals`, Lokot, `3` Italian colonial crowns, `USA` Guyana), tags Allied decolonisation with `DHGE_colony_freed_by_allies`, syncs German trizone merge via `DHGE_german_trizone_merged`, guards base dynamic-tag events, removes the final `create_dynamic_country` in `mod/` (`RBL/IGR`), disables `78` duplicate legacy `mod/` release decisions (keeping all admin/handover buttons), and enforces a permanent `[puppet-conflict-guard]` gate in `tools/check_mod.py`.

#### 4. Focus Rewrites, Logical AI & `v4.0.3` Fixes (`v3.2.0 – v4.0.3` Summary)
- Rewritten German focus tree (`134 → 224`), `+264` major & dedicated 32-focus `N4A` focuses, Economy 2.0, Cabinet 2.0, 16-SSR dashboard, playable 1946–1965+ Act-II Cold War, 6-pillar automation (incl. Auto-Fiscal), `120` voiced Super-Events, `100` native `1.20` achievements, `12` Butterfly presets, `64` AI strategy blocks & `102` puppet waits freed from fixed calendar locks, plus all `v4.0.3` live-test fixes (`CHI` anti-collab guard, `DEN` true vassal, `LBA`/`AOI` safeguards, `21` raid loc types, Patches 85–86).

### Testing Status & Known Notes
- **`v4.0.0`** (`1933 → 1943-02`) and **`v4.0.2`** (`1933 → 1942-10`) completed live observe runs with **`0 CTD`** and an `88`-line startup `error.log` baseline.
- **`v4.1.0` is an offline pre-release candidate not yet verified in-game on `hoi4.exe`**; all 7 offline verification gates pass.
- **Not save-compatible with `v3.0.3` or earlier — please start a new campaign.**
