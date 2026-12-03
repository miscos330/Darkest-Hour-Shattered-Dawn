# Darkest Hour: Shattered Dawn — v1.0.0 Release Notes / 发布说明

> **Testing status / 测试状态（请先读）**
> - v1.0.0 is built from RC3. RC2 was live-tested on HOI4 `1.20.1.0` as a single mod: a German player run (1933-01 → 1934-06) and a historical observe run (1933-01 → 1942-06), **both with zero crashes**.
> - RC3 contains targeted fixes for every issue found in RC2 (see below). **These fixes have not been re-tested in-game yet** (修后未实机复测). Please report anything that still looks wrong.
> - v1.0.0 基于 RC3 构建。RC2 已在 HOI4 `1.20.1.0` 单模组环境实机测试：德国玩家局（1933-01 → 1934-06）与历史观察局（1933-01 → 1942-06）**均零崩溃**。RC3 针对 RC2 发现的问题做了定向修复，**修后未实机复测**，效果以实际游戏为准，欢迎反馈。

---

## 中文简介

**《至暗时刻：破碎黎明》（Darkest Hour: Shattered Dawn）v1.0.0** 是面向《钢铁雄心 IV》`1.20.*`（Operation Postern）的**零依赖独立单订阅** 1933 历史与架空历史总转化模组。只需在启动器中单独勾选本模组，即可游玩完整的简体中文 / 英文内容。

### 主要内容
- **1930s Art Deco 前端与单剧本选国**：原创油画主菜单封面、统一的 `1933.1.1` 剧本（`至暗时刻：破碎黎明`）、16 国精选选国界面（顶排 8 大核心国 + 中排 8 个特色国家）。
- **美术资源**：160 枚二战手绘剪影国家精神图标、20 枚青铜权力平衡徽章、12 张档案摄影决议横幅、全角色头像去重、12 张 1920×1080 载入图。
- **16 页路线指南、12 大核心国总览与 40 张超级事件**：顶栏「破碎黎明」按钮可随时翻阅双语路线指南、回放超级事件海报。
- **十二大核心国重做与 359 个 TAG 全覆盖**：37 棵专属/区域国策树 + 16 国策德国附庸协同分支，共 `4,583` 条国策、`1,637` 条事件、12 套权力平衡、30 套动态修正、30 个可创立国家、58 项政治分支筹备决议。
- **玩家自动化中枢（Auto Hub）与 AI 调整**：自动科研 / 编制 / 生产 / 建设 / 贸易；欧洲投降度、东线、中日战争节奏与日军登陆 AI 均做了校准。

### RC3 相对 RC2 的修复（修后未实机复测）
- 自动建设第 1 槽停工（`include_construction` 写法错误）、船坞闲置、开局重复火炮线、自动科研槽位空置与停摆。
- 启动时的 DHGE 脚本报错（建设、不存在的装甲科技名、东亚战区 `area`、角色引用）。
- 选国界面中排国名缺失、「其他国家」卡片空白、失效的「返回」按钮；路线指南 `?` 乱码、数字断行与错字。
- 中国过早亡国、投降度过高导致「死战到最后一块地」；汪伪辖区过大。
- 日本产能过高、多点登陆与南进太平洋；苏德东线崩溃过快、保底二次宣战；德国 / 苏联空军规模；`ftr=` 遥测恒为 0。

### 已知问题
- AI 编制、空军任务、舰队合并类指令仍可能在 `error.log` 里大量出现（RC2 中不影响运行）。
- 中国、日本与苏德战局的节奏可能仍偏离史实；Auto Hub 个别数字可能与原生面板不一致。

---

## English Overview

**Darkest Hour: Shattered Dawn v1.0.0** is a **zero-dependency, single-subscription** 1933 historical and alternate-history total conversion for **Hearts of Iron IV `1.20.*` (Operation Postern)**, with full English and Simplified Chinese localization.

### Highlights
- **1930s Art Deco frontend**: original oil-painting main menu, a single `1933.1.1` bookmark, and a 16-nation selection screen (8 core majors + 8 featured powers).
- **Art**: 160 painterly WWII national spirit icons, 20 bronze Balance of Power medallions, 12 archival decision banners, deduplicated portraits, 12 loading screens at 1920×1080.
- **16-page Path Guides, 12-major Trajectory Ledger and 40 Super-Events**, all reachable from the topbar **Shattered Dawn** button.
- **12 major overhauls and full 359-TAG coverage**: 37 dedicated/regional trees plus a 16-focus German vassal cooperation branch — `4,583` focuses, `1,637` events, 12 BoPs, 30 dynamic modifiers, 30 formables, 58 branch-preparation decisions.
- **Player Auto Hub and AI tuning**: automated research, templates, production, construction and trade; recalibrated capitulation, Eastern Front, Sino-Japanese War pacing and Japanese landing AI.

### Fixed in RC3 since RC2 (not re-tested in-game)
- Auto-construction slot 1 stalling, idle dockyards, a duplicate artillery line at start, idle and stalled auto-research slots.
- DHGE script errors at startup (construction, non-existent armor tech names, an East Asia strategy `area`, a character reference).
- Missing featured-nation names, the blank "Other countries" card and the dead Back button on country selection; `?` glyphs, broken number wrapping and a typo in the Path Guides.
- China collapsing too early and fighting to the last province; the Wang Jingwei regime's area being too large.
- Japan's runaway industry, multi-point landings and the Pacific pivot; the Eastern Front collapsing too fast and a duplicate fallback war declaration; German/Soviet air force sizes; `ftr=` telemetry always reading 0.

### Known issues
- AI template, air mission and navy merge commands may still flood `error.log` (harmless in RC2).
- Chinese, Japanese and Eastern Front pacing may still drift from history; some Auto Hub figures may differ from the native panels.

---

## Verification / 验证

- Offline: `check_mod.py` PASS (`1,192` mod files, `22,593` / `22,593` EN/CN pairs, `0` errors / `0` warnings) · `ci_public_lint.py` PASS.
- Standalone build: `23,226` files, `3,661.5 MB`, `dependencies = 0`, `replace_path = 95`; overlay checked file by file with SHA-256.
- Live: RC2 tested in-game (zero crashes in both runs); RC3 fixes not re-tested in-game.

## Download / 获取

- Steam Workshop: subscribe to [**Darkest Hour: Shattered Dawn**](https://steamcommunity.com/sharedfiles/filedetails/?id=3849924516) (the standalone package is 3.66 GB, too large for a GitHub Release asset).
- The `mod/` folder in this repository is the Shattered Dawn content layer only; it needs the Darkest Hour base and Darkest Hour CN to run.

## Credits / 致谢

- **Darkest Hour** team — the 1933 base framework and map (DH v1.1.1.6).
- **Darkest Hour CN** — base Simplified Chinese localization and fonts (DH CN v1.1).
- **The New Order: Last Days of Europe** — inspiration for some mechanics, such as subject autonomy levels. None of its files were copied.
- Full attribution: `CREDITS_AND_ATTRIBUTION.md` inside the package.
