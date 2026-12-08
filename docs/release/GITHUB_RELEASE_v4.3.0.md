# Darkest Hour: Shattered Dawn v4.3.0 / 至暗时刻：破碎黎明 v4.3.0

HOI4 `1.20.*` (`Operation Postern`) · standalone, single subscription · English & Simplified Chinese  
Steam Workshop: https://steamcommunity.com/sharedfiles/filedetails/?id=3849924516

> The standalone package (approx. `1.9 GB`) exceeds GitHub's release asset size limit. Subscribe on the Steam Workshop, or assemble it locally with `python -X utf8 tools/build_standalone_release.py`.  
> 独立单订阅包约 `1.9 GB`，超过 GitHub Release 附件上限。请在 Steam 创意工坊订阅，或运行 `python -X utf8 tools/build_standalone_release.py` 在本地构建。

---

## 中文

### 本版亮点（自上一公开版 `v3.0.3` 以来全面大改）

#### 1. `v4.3.0` 美术批注 D-1 实装与 `v420_live` 实测问题全修
- **美术批注 D-1（`196` 张 `53×65` 内阁小头像 + `6` 套 `45` 个 SGUI 边框条带）**：
  - 实装 **`196`** 张保留 Darkest Hour 原生斜面底框的历史内阁头像（含 `111` 名模组角色、`19` 名 Batch A/B 角色、`36` 条精灵复用、**Patch 95** 覆盖的 `107` 处底座 DH 角色，并经 **Patch 93b** 校准 `KOR_Song_Jin_woo` 小头像；未决角色 `LOK_Konstantin_Voskoboinik`、缺失贴图 `Sharaf_bin_Rajeh.png` 与 8 处跨人借脸条目保持隔离不入库）。
  - 实装 **`6` 套 `45` 枚黑曜石·黄铜 SGUI 条带**（`DHGE_v430_batch_d_sgui.gfx`，`<= 28 px` 条带保留安全 `6×6` `borderSize`）。
- **修复全部 `v420_live` 阻塞级（P1）实测问题**：
  - **日本国策树分期动态折叠与防重叠布局（P1-1）**：为 `DHGE_jap_focus.txt` 海军（`1935`）、满洲计划（`1935.6`）、二二六四派系（`1936`）、Act 2/3/4（`1936.6 / 1941 / 1944`）、后期军工及 `v290` 派系分支加入年代与前置双门控 `allow_branch` 与无重叠 `offset`，并在 `on_monthly` 注入 `8` 个年代切换刷新标记，使 `1933-01-01` 开局可见国策收束至 `47` 项（宽度 `x = 0..28`），AST 全阶段零重叠校验通过。
  - **日苏战前护栏与八月风暴门槛（P1-2）**：收紧苏联 `DHGE_SOV_operation_august_storm`（须已对日/满交战或 `date > 1945.5.1` 且德军战败/临近败局），并堵住 `DHGE_v301_asia_on_actions.txt` 免除早战核查的绕过漏洞。
  - **巴尔干入轴与战区克制（P1-3）**：收紧保加利亚与匈牙利历史入轴时间窗（`BUL < 1941.2.28` / `HUN < 1940.11.15`），根除历史模式反复拉入又踢出的死循环，并新增 `DHGE_v430_BUL_Balkan_Only_Restraint` 限定保军专注巴尔干战区。
  - **东线 1942 莫斯科保卫战与蓝色方案再平衡（P1-4）**：新增苏联 `DHGE_v430_sov_moscow_bulwark`（1943 年 7 月前守住莫斯科）与 `180` 天冷却预备队/装备/6 个 `Strelkovaya Diviziya Reserve` 动员；遏制德军及轴心仆从在蓝色方案期间北冲莫斯科/列宁格勒与罗马尼亚过度越界；补充东线双方可用人力遥测（`sov_mp_k` / `ger_mp_k`）。
- **战区 AI、维希北非、殖民地与底座防错全修（P2–P3，含 Patches 95–96）**：
  - **P2-1 / P2-8 / P2-2 / P2-3**：阻止 `Second_Sino_Japanese_War.9` 拉拢日属傀儡入抗日阵营；`SSJW` 与东南亚协作政权（`PHC / BRC / VIN`）对齐投降/历史节点、`PHC/BRC` 增配 `5` 个守备旅及装备、修正缅甸判断嵌套、补齐 `GZ_PMC` 移交判重；`WJW` 改为实控南京（`613`）且攻克武汉（`620`）/国民政府溃败的逻辑门控、`HKG` 严格限定香港（`326`，不再割 1036）。
  - **P2-4**：匈牙利加利西亚/伏伊伏丁那及罗马尼亚克里米亚/保匈塞尔维亚在历史模式下优先让位给德国（`HIST_YIELD_TO_GER`）。
  - **P2-5 / P2-6 / P2-7（维希北非驻军、安东安全附庸与火炬登陆）**：1940 年停战后为北/西非维希驻军一次性部署「非洲军团」（`ALG/MOR/TUN/AOF`，另加魏刚 `DHGE_FRA_weygand_camouflaged_armistice_army` 加防），同时限制维希本土常备兵力；**Patch 96** 为底座 `GER_Fall_Anton` 附庸维希补加 `end_wars = yes`、脱离敌对阵营、白和及 `Garde Mobile` 卫戍；火炬起义追加 `DHGE_v430_torch_supply_surge` 与美英实质登陆部队。
  - **P2-9 / P2-10 / P2-11 / P3**：收紧通用目标外交决议 `target_trigger` 消除 265 项超长列表 UTF-8 截断；1941 秘厄战争限定双边 `45` 天自动白和且AI第三方自动隔离；清除 `DHGE_v420_LEB_Henri_Ponsot` 重复 `social_liberalism` 身份、为 `DEI_AT_van_Starkenborgh_Stachouwer` 包裹 `has_character`、`RMO` 增设 `242` 控制门槛、百团大战限制为单次触发、德国总动员滞后至 `date > 1942.11.1`、强化 `MEN` 无条件防暴兵上限并移除合并继承师数。

#### 2. `v4.2.0` 实测基线与全球傀儡统一体系（`v4.1.0 – v4.2.0`）
- `v4.2.0` 实机长跑观察局已完成 `1933-01 → 1943-07-15` 推进（`0 CTD`），验证了 `835` 个统一 `cosmetic_tag` 三尺寸旗帜、`315` 项历史模式 `AUTO_RELEASE` 傀儡释放、`728` 项大国/地区/德国细分傀儡与全 `436` 静态 TAG 通用兜底（含三级治安部队/装备/人力转交与 Patches 87–94）。

### 测试状态与已知问题（请先读）
- **`v4.2.0` 实机观察局验证了 `1933-01 → 1943-07-15` 零崩溃运行（`0 CTD`）**，并精确定位了以上全部 P1–P3 修复项。
- **`v4.3.0` 当前为离线/本地预发布候选版，尚未在 `hoi4.exe` 内完成终测**：已通过全部 7 项离线门禁，待 `v430_live` 实机终测通过后再正式推送/上传。
- **`v3.0.3` 及更早版本存档不兼容，请务必新开局。**

---

## English

### Highlights (Major Overhaul Since Public Release `v3.0.3`)

#### 1. `v4.3.0` Art-Batch D-1 Integration & Full Resolution of `v420_live` Findings
- **Art-Batch D-1 (`196` `53×65` Cabinet Portraits + `45` SGUI Obsidian/Brass Strips Across `6` Kits)**:
  - Integrated **`196`** bevel-framed historical cabinet portraits (`111` mod characters, `19` Batch A/B characters, `36` sprite reuses, **`107`** base Darkest Hour character assignments via **Patch 95**, plus `KOR_Song_Jin_woo` repointed via **Patch 93b**; `LOK_Konstantin_Voskoboinik`, missing `Sharaf_bin_Rajeh.png`, and `8` borrowed-face entries excluded).
  - Registered **`45`** bespoke obsidian/brass SGUI strips (`DHGE_v430_batch_d_sgui.gfx`) preserving safe `6×6` `borderSize` on `<= 28 px` strips.
- **Resolved All 4 `v420_live` P1 Blockers**:
  - **Japan Focus Tree Dynamic Era/Condition Collapsing (P1-1)**: Added era & prerequisite `allow_branch` gates plus zero-collision `offset` shifts across Navy (`1935`), Manchuria (`1935.6`), 2.26 Factions (`1936`), Act 2/3/4, late tech leaves, and `v290` sub-trees, backed by 8 monthly `mark_focus_tree_layout_dirty = yes` era triggers (`1933-01-01` visible count tightened to `47`, width `x = 0..28`, verified across 10 AST states with 0 overlaps).
  - **JAP–SOV Early War Guard & August Storm Gate (P1-2)**: Locked `DHGE_SOV_operation_august_storm` behind active JAP/MAN war or `date > 1945.5.1` + German defeat/collapse, closing the `DHGE_v301_asia_on_actions.txt` safety-net bypass.
  - **Balkan Axis Entry Window & Restraint (P1-3)**: Narrowed historical Axis join gates (`BUL < 1941.2.28`, `HUN < 1940.11.15`) to eliminate join/kick loops and added `DHGE_v430_BUL_Balkan_Only_Restraint`.
  - **Eastern Front 1942 Moscow Defense & Case Blue Balance (P1-4)**: Added `DHGE_v430_sov_moscow_bulwark` + 180-day SOV emergency reserve/equipment/`Strelkovaya Diviziya Reserve` mobilization, redirected `GER`/`ROM`/`HUN`/`ITA` Case Blue AI away from North/Central Russia, and added `sov_mp_k`/`ger_mp_k` East Front telemetry.
- **P2/P3 Theater AI, Vichy North Africa, Collabs & Base Patches 95–96**:
  - Guarded `SSJW.8/.9` & NW warlord rallies from pulling Japanese subjects; switched `WJW` AI to logical Nanjing (`613`) + Wuhan (`620`) fall gate, restricted `HKG` to state `326`, added German historical puppet priority (`GAL/VOJ/SER/CRM`), boosted `PHC`/`BRC` garrisons & gated `PHC`/`VIN`/`GZ_PMC`, deployed Vichy **Armée d'Afrique** garrisons (`ALG/MOR/TUN/AOF` + Weygand focus) alongside metropolitan army limits, made `GER_Fall_Anton` war/faction-safe via **Patch 96** (`end_wars = yes` + `Garde Mobile`), strengthened Allied Operation Torch (`DHGE_v430_torch_supply_surge` + USA/ENG landing divisions), tightened `DHGE_v20_targeted_decisions.txt` triggers to fix the 265-decision UTF-8 tooltip truncation, enforced bilateral 45-day AI white peace on the 1941 Zarumilla War, deduplicated `Henri_Ponsot`, guarded `Starkenborgh`, required state `242` for `RMO`, capped Hundred Regiments to once, delayed German total mobilisation to `date > 1942.11.1`, and locked `MEN` behind an unconditional division cap.

#### 2. `v4.2.0` Live Baseline & Global Puppet Unification (`v4.1.0 – v4.2.0`)
- Verified `1933-01 → 1943-07-15` live observe stability (`0 CTD`) on the unified `835`-tag 3-size cosmetic flag suite, `728` bespoke puppet decisions (`315` active under historical `AUTO_RELEASE`) + `436`-TAG player universal panel, 3-tier security troop handovers, and Base Patches 87–94.

### Testing Status & Known Notes
- **`v4.2.0`** completed a `1933-01 → 1943-07-15` live observe campaign (`0 CTD`), pinpointing all P1–P3 issues now resolved in `v4.3.0`.
- **`v4.3.0` is an offline pre-release candidate not yet verified in-game on `hoi4.exe`**; all 7 offline verification gates pass prior to live `v430_live` confirmation.
- **Not save-compatible with `v3.0.3` or earlier — please start a new campaign.**
