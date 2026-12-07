# Darkest Hour: Shattered Dawn v4.2.0 / 至暗时刻：破碎黎明 v4.2.0

HOI4 `1.20.*` (`Operation Postern`) · standalone, single subscription · English & Simplified Chinese  
Steam Workshop: https://steamcommunity.com/sharedfiles/filedetails/?id=3849924516

> The standalone package (approx. `1.9 GB`) exceeds GitHub's release asset size limit. Subscribe on the Steam Workshop, or assemble it locally with `python -X utf8 tools/build_standalone_release.py`.  
> 独立单订阅包约 `1.9 GB`，超过 GitHub Release 附件上限。请在 Steam 创意工坊订阅，或运行 `python -X utf8 tools/build_standalone_release.py` 在本地构建。

---

## 中文

### 本版亮点（自上一公开版 `v3.0.3` 以来全面大改）

#### 1. `v4.2.0` 实测阻断全修、全傀儡旗帜与殖民徽记统一、历史头像批注与日本动态分支显隐试点
- **修复全部 `v410_live` 阻塞级（P1）实测问题**：
  - **日本华南/西南/西北七家军阀傀儡释放完整闭环（P1-1）**：为 `GND / GXC / SCP / YUN / GSU / XIJ / TIB` 接入投降条件与战时自动重新参战协同，并移除华南对日属南京（`WJW`）的前置封锁，确保击败常凯申后日本战后划分完整落地。
  - **全量傀儡与开局殖民地国旗统一（P1-2）**：新增 `tools/generate_puppet_flags.py` 为全部 `835` 个活跃动态国名（`cosmetic_tag`，其中 `5` 个原版重命名国名继承父国三尺寸旗帜，其余全面覆写/复用）补全三尺寸 TGA 国旗（覆盖 `mod/gfx/flags/` 下 `3,286` 枚旗帜文件）；修复 1933 年开局 `10` 个历史殖民地/托管区（`ALG_HCFA / DHGE_SYR_FRA / DHGE_TUN_FRA / DHGE_MOR_FRA / DHGE_EGY_ENG / TWG_GOVGEN / DHGE_PHI_USA / DHGE_ZNB_ENG / DHGE_QAT_ENG / DHGE_GRL_DEN`）在独立后自动卸除旧徽记，并在 `tools/check_mod.py` 新增永久 `[cosmetic-flag-guard]` 门禁。
  - **停战孤儿阵营清零与轴心停战护栏（P1-3 / P1-4）**：维希突尼斯停战与日本对华七军阀释放均强制退出敌对阵营并白和（`end_wars = yes`）；补强停战善后事件 `DHGE_v420_arm.1/.2` 与 Patch 82、修复意日停战误判定与轴心内战自清（`DHGE_AXIS_FRATRICIDE_FIXED`），新增日苏提前开战检测与自清护栏（`DHGE_JAP_SOV_EARLY_WAR_FIXED`）。
  - **历史 AI 傀儡释放分层升级与 1933 领土红线（P1-5）**：在 `tools/puppet_registry.json` 引入 `historical` 释放档位，默认 `AUTO_RELEASE` 规则下激活 `315` 项（含 `281` 项宏观傀儡与 `34` 项历史殖民保护国）；记录 1933 开局主权与开局附庸标记（`DHGE_start_owner_@` / `DHGE_v420_starting_subject`），移交占领地永不误割开局本土；改为纯数值型 `DHGE_AXIS_PUPPET_DIAG` 遥测，根除 `176+` 条无效宗主文本日志。
- **战区 AI、风味与底座兼容性修复（P2–P3，含 Patches 92–94）**：
  - 巴尔干轴心盟友（匈/罗/斯洛/保/克）改为基于法国沦陷与战局逻辑自动加入轴心，并附带本土与欧洲优先守备策略；丹麦补强 AI 狩猎行动兜底与 1945 前防早战锁；收紧德国总体战与东线 1943 防线策略（压低无谓冲锋列宁格勒权重、加强苏联高加索/库班与芬兰湾防守）；分流意属东非开局 AI 策略；为西北军阀五原/绥远反攻国策增加日本附庸与蒙疆同盟互斥护栏；更新维希法国历史 `MBF` 保护与 `RND` 辽阔区多锚点回退。
  - **Patches 92–94**：修复原版 `events/_AI_Balancing.txt` 中 `14` 处未持有 `AI Medium Tank Division` 编制导致的运行期刷错（依次回退轻坦/步兵编制）；写入历史朝鲜人物 `KOR_Song_Jin_woo` 立绘与 `LEB / DJI / ALB / BLR` 8 名历史人物开局招募脚本。
- **美术批注实装（Batch A + B）与日本国策动态分支显隐试点（P2-1）**：
  - 实装 **`20`** 张经核验的维基共享公有领域历史人物立绘（含邵力子、叶挺、巴尔加斯、柯尼希、夏恭、于品卿、拉瓦、安东内蒂、林久雄、德巴斯等及 `LEB/DJI/ALB/BLR` 8 名新角；有存疑版权/缺 TAG 的 `LOK` 暂缓未合入）及 **`26`** 套经核验旗帜与 `v4.1.0` 别名（含修正后 `PHC.tga`、`BRM_ENG` 小旗与缅甸/菲律宾二共旗）。
  - 为 `DHGE_jap_focus.txt`（23 个核心分支）与 `DHGE_v370_axis_asia_focus.txt`（6 组共享分支）试点启用 HOI4 `1.20` 原生 `allow_branch` + `obsolete_focus_branches_visibility = HIDE` + `mark_focus_tree_layout_dirty = yes` 动态分支显隐，战时选中政治线后自动折叠互斥分支、保持界面整洁。

#### 2. 全球傀儡大统一与零冲突清理（`v4.1.0`）
- **单一事实源、零新增 TAG、全 `436 / 436` 静态 TAG 覆盖**（`486` 静态 TAG 含 `50` 个 `D01..D50` 保留动态槽；`119` 开局国 + `317` 休眠国）：
  - 保留全部 **`120`** 项 `v4.0.1` 轴心傀儡决议、**`+143`** 德国细分辖区（欧洲民族拆分、东线二级辖区如哥特大区/卡尔梅克、1914 历史保护领、`OKM` 海外基地、中东与美洲）、九大国 **`+285`** 项（苏联红/白双线动态换皮）、`27` 个地区强权 **`+180`** 项，外加仅对玩家显示、零 AI 开销的 **`436`** 项通用全图兜底面板（自动屏蔽专属重复项）。
  - 释放傀儡（含 `128` 项战后和会吞并事件）自动转交**三级治安部队**（`Sicherungs-Division` / `Landesschutz-Garnison`）、经验证 `DH 1.20` 武器装备与人力，宗主国仅在盈余时象征性划拨骨干；通过 **Patches 87–91**、`78` 条重复遗留决议禁用与 `[puppet-conflict-guard]` 根除冲突。

#### 3. 全球国策重做、纯逻辑 AI 与 `v4.0.3` 修复汇总（`v3.2.0 – v4.0.3`）
- **德国国策直接重写（`134 → 224`）+ 全球大国与独立新四军树（`+264`）**：七大核心圈亲信、奥斯特/瓦尔基里/诸神黄昏/弗伦斯堡、美苏英法意日中红中波埃全面扩充、独立 `32` 国策 `N4A` 树。
- **经济 2.0 / 内阁 2.0 / 16 加盟共和国 / 可玩第二幕冷战（1946–1965+）**：六位一体自动化（含自动财政）、`120` 个有声超级事件、`100` 项原生 `1.20` 成就、`12` 套蝴蝶世界预设、历史模式去 AI 日期锁。

### 测试状态与已知问题（请先读）
- **`v4.1.0` 曾完成 `1933 → 1943-09-11` 实机观察测试（`0 CTD`，`88` 行启动基线）**，并暴露上述 `5` 项 P1 问题；本次 `v4.2.0` 已针对性完成修复并注入全套离线守卫。
- **`v4.2.0` 当前为离线/本地预发布候选版，尚未在 `hoi4.exe` 内完成终测**：已通过全部 7 项离线门禁，请待 `v420_live` 实机终测通过后再正式推送/上传。
- **`v3.0.3` 及更早版本存档不兼容，请务必新开局。**

---

## English

### Highlights (Major Overhaul Since Public Release `v3.0.3`)

#### 1. `v4.2.0` Live-Test Blocker Fixes, Global Cosmetic Flag Unification, Historical Portraits & Japan Dynamic Branch Collapsing Pilot
- **Resolved All 5 `v410_live` P1 Blockers**:
  - **Japanese China Regional Warlords Closure (P1-1)**: Upgraded all `7` regional warlord release decisions (`GND/GXC/SCP/YUN/GSU/XIJ/TIB`) with capitulation checks, `end_wars = yes` + automatic rejoin against `CHI`, and removed the artificial `WJW` blocker on South China.
  - **Unified Cosmetic Flags & Starting Colonial Identities (P1-2)**: Added `tools/generate_puppet_flags.py` to ensure all **`835`** active `cosmetic_tag` definitions carry verified 3-size TGA flags (`3,286` flag files in `mod/gfx/flags/`, alongside 5 base rename-only tags inheriting parent TAG flags). Wired `10` ideology-invariant 1933 opening colonial cosmetic tags (`ALG_HCFA`, `DHGE_SYR_FRA`, `DHGE_TUN_FRA`, `DHGE_MOR_FRA`, `DHGE_EGY_ENG`, `TWG_GOVGEN`, `DHGE_PHI_USA`, `DHGE_ZNB_ENG`, `DHGE_QAT_ENG`, `DHGE_GRL_DEN`) with clean `on_subject_free` cleanup, backed by permanent `[cosmetic-flag-guard]` in `tools/check_mod.py`.
  - **Fraction-Safe Armistice Cleanup & JAP–SOV Guard (P1-3 / P1-4)**: `DHGE_tun.bridgehead` now strips lingering Allied faction membership and ends stale wars (`end_wars = yes`); added `DHGE_v420_arm.1/.2` and upgraded Patch 82; replaced the buggy `JAP–ITA` armistice check with universal Axis fratricide cleanup (`DHGE_AXIS_FRATRICIDE_FIXED`) and `DHGE_JAP_SOV_EARLY_WAR_FIXED`.
  - **Historical AI Release Tiering & 1933 Homeland Safeguards (P1-5)**: Added the `"historical"` tier to `tools/puppet_registry.json`, promoting `315` bespoke decisions active under default `AUTO_RELEASE` (`281` macro + `34` historical colonies/protectorates). Marked 1933 starting owners (`DHGE_start_owner_@`) and starting subjects (`DHGE_v420_starting_subject`) so handover decisions never touch opening homelands, and converted `DHGE_AXIS_PUPPET_DIAG` to safe numeric telemetry (eliminating `176+` invalid `Overlord` text logs).
- **Theater AI, Content Polish & Base Patches 92–94 (P2–P3)**:
  - Condition-driven Balkan Axis Tripartite entries (`HUN/ROM/SLO/BUL/CRO`) + home defense, Denmark Operation Safari fallback + pre-1945 war guard, tightened German total mobilisation & 1943 Eastern Front hold AI, damped GER Leningrad obsession while boosting SOV Leningrad/Kuban defense, split Italian mainland vs. AOI East Africa AI, guarded `GSU` Suiyuan focus against `JAP`/`MEN` self-aggression, refined `RFR` historical `MBF` guard & `RND` multi-anchor fallback, and added `on_annex` telemetry.
  - **Patches 92–94**: Guarded `14` `AI Medium Tank Division` spawns in base `events/_AI_Balancing.txt` with Light Tank / Infantry fallbacks, wired `KOR_Song_Jin_woo`, and recruited `8` new `LEB/DJI/ALB/BLR` historical characters cleanly via `history/countries/*.txt`.
- **Verified Art Batches A + B & Japan Dynamic Focus Collapsing Pilot (P2-1)**:
  - Integrated **`20`** Public Domain historical leader portraits (`6` Batch A + `14` Batch B, incl. `12` existing characters and `8` new characters; unverified `LOK` portrait/tag cleanly deferred) and **`26`** flag sets + `v4.1.0` aliases (fixing `PHC.tga` and `small/BRM_ENG.tga`).
  - Piloted native HOI4 `1.20` `allow_branch` + `obsolete_focus_branches_visibility = HIDE` + `mark_focus_tree_layout_dirty = yes` dynamic branch collapsing on `DHGE_jap_focus.txt` (`23` branches) and `DHGE_v370_axis_asia_focus.txt` (`6` shared roots).

#### 2. Global Puppet Unification & Security Force Handover (`v4.1.0`)
- Zero new TAGs across all **`436 / 436`** real static TAGs: **`728`** bespoke decisions (`120` Axis + `+143` curated German granular/colonial + `+285` majors + `+180` regional powers) plus a zero-AI-lag player-only **`436`**-TAG universal panel, 3-tier security troops (`Sicherungs-Division` / `Landesschutz-Garnison`), DH `1.20` equipment & manpower handover, `GRANULAR_BALKANIZE` lobby rule, Patches 87–91, and `[puppet-conflict-guard]`.

#### 3. Focus Rewrites, Logical AI & `v4.0.3` Fixes (`v3.2.0 – v4.0.3` Summary)
- Rewritten German focus tree (`134 → 224`), `+264` major & `32`-focus `N4A` focuses, Economy 2.0, Cabinet 2.0, 16-SSR dashboard, playable 1946–1965+ Act-II Cold War, 6-pillar automation (incl. Auto-Fiscal), `120` voiced Super-Events, `100` native `1.20` achievements, `12` Butterfly presets, and condition-driven AI without calendar locks.

### Testing Status & Known Notes
- **`v4.1.0`** ran a live observe campaign (`1933 → 1943-09-11`) with **`0 CTD`** and an `88`-line baseline `error.log`, surfacing the 5 P1 bugs now resolved in `v4.2.0`.
- **`v4.2.0` is an offline pre-release candidate not yet verified in-game on `hoi4.exe`**; all 7 offline verification gates pass prior to live `v420_live` validation.
- **Not save-compatible with `v3.0.3` or earlier — please start a new campaign.**
