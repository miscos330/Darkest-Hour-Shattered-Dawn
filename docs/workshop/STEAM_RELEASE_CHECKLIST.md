# Steam Workshop 独立单模组发布清单（`v4.2.0` / 条目 ID `3849924516`）

> **当前公开基线**：`v3.0.3`（`origin/main` `9317a32`）  
> **目标版本**：`v4.2.0`（HOI4 `1.20.*` `Operation Postern`，0 依赖，96 项 `replace_path`）  
> **红线**：在实机终测通过且获得明确发版确认前，**不得执行 `git push` 或上传 Steam 创意工坊**。

## 1. 离线构建与单订阅打包闸门
- [x] `python -X utf8 tools/hash_baseline.py --verify` 退出码 `0`
- [x] `python -X utf8 -m unittest tools/test_tools.py` 全部单元测试通过（含 `TestV403ReleasePrepGates`）
- [x] `python -X utf8 tools/ci_public_lint.py` 退出码 `0`（括号平衡、UTF-8 BOM、EN/CN 键对齐、公开文本 0 禁忌词）
- [x] `python -X utf8 tools/check_mod.py` 退出码 `0`（`errors=0, warnings=0`）
- [x] `python -X utf8 tools/check_121_drift.py` 退出码 `0`（`ger_contracts=53/53, issues=0`）
- [x] `apply_all_base_patches(release_standalone/ShatteredDawn)` 幂等复核返回 `0`（含 Patches 81–86 及 `GER_Fall_Weserubung.2` 丹麦附庸补丁）
- [x] `python -X utf8 tools/build_standalone_release.py --preserve-base` 打包并逐文件 SHA-256 校验通过（回执见 `docs/receipts/DHGE_v403_Standalone_打包回执.md`）
- [x] `mod/thumbnail.png` 核验通过（`< 1 MB`，已同步至 `release_standalone/ShatteredDawn/thumbnail.png`）

## 2. 实机终测验收闸门（HOI4 `1.20.*` — 待 `v420_live` 回执通过后勾选）
- [ ] 同步 `Documents\Paradox Interactive\Hearts of Iron IV\mod\dhge_standalone.mod` 至 `version="4.2.0"`（保留旧版备份）
- [ ] 冷启动：`logs_startup/error.log` 维持 `<= 88` 行基线，无新增启动脚本错；主菜单左下显示 `v4.2.0`，前端显示 `120 超级事件 / 100 成就`
- [ ] UI 快检：`GER` 政治面板政府首脑栏正常显示标题与姓名（无裸 key）；袭击地图模式无 `raid_type_dhge_raid_*` 裸 key；释放傀儡后决议立即消失（无 180 天灰色占位）
- [ ] 傀儡系统抽测与 AI 观察局（`1933 → 1943+`，0 CTD）：
  - [ ] `JAP` 征服中国/南洋/孟加拉后真正释放 `WJW / NCG / SCP / YUN / GXC / GSU / XIJ / JMA / JBO / INS / AHD`（`DHGE_AXIS_PUPPET_CREATED` & `DHGE_AXIS_PUPPET_DIAG` 有实证，不再大片直吞）
  - [ ] `CHI` 不得成为日本附庸或对盟军作战
  - [ ] `GER` 宣战丹麦后 `DEN` 成为真正德国附庸（`DHGE_DEN_VASSALIZED`、`丹麦模范保护国`）
  - [ ] `LBA` 保持意大利附庸、`DHGE_TELEMETRY_MED` 自 `1933-01` 起每月输出、`AOI` 未占开罗前不再吞并 `BEA / TZN`
  - [ ] 德国 `law_total_mobilisation` 不在 `1941-07-01` 首日触发；`DHGE_AXIS_PUPPET_HANDOVER` 不再空跑刷日志
  - [ ] 运行期无 `ENG_George_V_Deputy`、`add_resistance`、`DHGE_gre.23` 重复宣战报错；1941 秘厄战争由 `PRU` 发起

## 3. 工坊更新与 GitHub Release（第 2 节全部勾选且获准发版后执行）
1. **更新测试状态段落**：将 `docs/release/GITHUB_RELEASE_v4.2.0.md`、`docs/workshop/STEAM_WORKSHOP_CN.bbcode`、`docs/workshop/STEAM_WORKSHOP_EN.bbcode` 的“预发布待终测”替换为实际 `v420_live` 实测日期与结论。
2. **推送代码与标签**：`git push origin main`、`git tag -a v4.2.0 -m "Darkest Hour: Shattered Dawn v4.2.0"`、`git push origin v4.2.0`。
3. **发布 GitHub Release**：`gh release create v4.2.0 --title "Darkest Hour: Shattered Dawn v4.2.0" --notes-file docs/release/GITHUB_RELEASE_v4.2.0.md`。
4. **同步 Steam 创意工坊条目 `3849924516`**：使用 SteamCMD（参考 `tests/runs/release_v303/steamcmd_update_v303.ps1` / `.vdf` 模板）或 HOI4 启动器更新独立包，同步粘贴中/英文 BBCode 简介与更新日志。
5. **发布后自检**：核实工坊条目版本号、封面图、更新日志、0 依赖提示与 GitHub Release / Wiki 链接无误。
