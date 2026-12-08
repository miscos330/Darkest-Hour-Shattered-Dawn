# Darkest Hour: Shattered Dawn v4.3.1 / 至暗时刻：破碎黎明 v4.3.1

> **Target Game Version**: Hearts of Iron IV `1.20.*` (`Operation Postern`)  
> **Architecture**: Standalone Single-Subscription Mod (`0` external dependencies, `96` `replace_path` entries, built-in Simplified Chinese & English localisation + CJK fonts)

## 中文说明（`v4.3.1` 实测热修包）

- **阻断史实线德国占领荷属东印度（4 层防线）**：移除 `DHGE_HOL_v260_continue_war_in_batavia` 的 `has_war = yes` 提前解锁；锁定史实 AI 荷兰选择保留 `DEI` 自治；在 `HOL` 欧洲投降时与月度清刷中复原/剥离德国对荷属东印度地块控制权；封锁 `ostindien` AI 决策并加入 `invade = -500`。
- **西线与巴尔干轴心推进（P1-2）**：延长 `Fall Gelb` 与巴尔干入轴 `date > 1941.3.1` 兜底窗口，解除法国迟滞导致的巴尔干外交卡死。
- **意大利停战与日德防误战（P1-3）**：升级 **Patch 82b/c**，要求法国已沦陷（或 `1942.6` 后）且出现实质失地/崩溃，并在 `ITA_Fall_of_Fascism.3` 增加回撤重验；修正停战后同盟方意大利触发 `JAP–GER` 误战日志循环的问题。
- **东线莫斯科防线约束（P1-4）**：将 `DHGE_v430_sov_moscow_bulwark` 限制在 `1941.10.15` 之后且苏联出现危机/丢失明斯克或斯摩棱斯克方才激活。
- **P2/P3 与美术资源**：修复 `HUN` 抢建 `VOJ`/`SER`、`VIN` 早切明号外观、`NYO`/`BRC` 太平洋与缅甸防务、秘厄战争 45 天白和、`LBA` 自治度钳制、`ENG` 战前拉史实中立国入盟、HoG 政府首脑宽框布局与 `DHGE_jap_focus.txt` Model-B 分期折叠；合入 25 张历史肖像（含 Patches 97–98）与 5 套开局殖民旗帜。
- **校验状态**：已通过全套离线门禁与增量包逐文件 SHA-256 校验；**本版未经实机测试**（`v431_live` 待复测）。`v4.3.0` 实测（1933-01 → 1942-05-11）零崩溃，但法国撑到 1941-07、意大利 1941-10 提前停战、东线停滞、日本国策树折叠未生效（实机约 170 项可见）；本版针对这些做了修复，效果尚未实机确认。旧版本存档不兼容，请新开局。

## English Release Notes (`v4.3.1` Hotfix Pack)

- **Prevent Historical Germany from Occupying Dutch East Indies (4 Layers)**: Removed `has_war = yes` from `DHGE_HOL_v260_continue_war_in_batavia`, locked historical AI Holland to preserve autonomous `DEI`, added European `HOL` `on_capitulation` restoration + monthly Axis East Indies controller scrubber, blocked `DHGE_v401_rel_GER_ostindien` AI execution, and added `DHGE_v431_GER_no_east_indies`.
- **Western Front & Balkan Axis Pacing (P1-2)**: Extended `Fall Gelb` / Sedan shock windows (auto-cleared on French capitulation) and added a `date > 1941.3.1` active-Axis fallback for Balkan Axis entry.
- **Italian Armistice & JAP–GER Fratricide Guard (P1-3)**: Upgraded **Patch 82b/c** (`ITA_Fall_of_Fascism.1/.3`) and restricted `DHGE_v301_asia_on_actions.txt` fratricide cleanup strictly to Axis Italy.
- **Eastern Front Moscow Bulwark Gate (P1-4)**: Gated `DHGE_v430_sov_moscow_bulwark` to `date > 1941.10.15` plus Moscow crisis (`surrender_progress > 0.25` or loss of Minsk `206` / Smolensk `242`).
- **P2/P3 & Visual Overhaul**: Fixed `HUN` `VOJ`/`SER` snatching, early `VIN` Minghao switch, `NYO`/`BRC` Pacific & Burma defense, 45-day Zarumilla peace, `LBA` autonomy clamping, pre-war Allied neutral invites, wide HoG badge wrapping, and Model-B Japanese focus collapsing; integrated 25 additional Art-Batch C portraits (`Patches 97–98`) and 5 colonial opening flag sets.
- **Verification**: Offline lint, 1.20 drift check, `check_mod.py`, full unittest suite, and delta archive SHA-256 parity passed; **not yet tested in-game** (`v431_live` pending). The `v4.3.0` run (1933-01 → 1942-05-11) was crash-free but showed France holding until 1941-07, an early Italian armistice in 1941-10, a stalled Eastern Front and the Japan focus folding not taking effect (about 170 visible in the v430_live run); this release targets those issues, but the fixes are unconfirmed in-game. Old saves are not compatible—please start a new campaign.
