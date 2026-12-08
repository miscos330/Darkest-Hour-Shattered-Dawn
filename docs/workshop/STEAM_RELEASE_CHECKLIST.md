# Steam Workshop 独立单模组发布清单（`v4.4.0` / 条目 ID `3849924516`）

> **当前公开基线**：`v3.0.3`（`origin/main` `9317a32`）  
> **目标版本**：`v4.4.0`（HOI4 `1.20.*` `Operation Postern`，0 依赖，96 项 `replace_path`）  
> **红线**：在实机终测通过且获得明确发版确认前，**不得执行 `git push` 或上传 Steam 创意工坊**。

## 1. 离线构建与单订阅打包闸门
- [x] `python -X utf8 tools/hash_baseline.py --verify` 退出码 `0`
- [x] `python -X utf8 -m unittest tools/test_tools.py` 全部单元测试通过（含 `test_v430_batch_d1_and_v420_live_fixes`）
- [x] `python -X utf8 tools/ci_public_lint.py` 退出码 `0`（括号平衡、UTF-8 BOM、EN/CN 键对齐、公开文本 0 禁忌词）
- [x] `python -X utf8 tools/check_mod.py` 退出码 `0`（`errors=0, warnings=0`）
- [x] `python -X utf8 tools/check_121_drift.py` 退出码 `0`（`ger_contracts=53/53, issues=0`）
- [x] `apply_all_base_patches(release_standalone/ShatteredDawn)` 幂等复核返回 `0`（含 Patches 81–96）
- [x] `python -X utf8 tools/build_standalone_release.py --preserve-base` 打包并逐文件 SHA-256 校验通过
- [x] `mod/thumbnail.png` 核验通过（`< 1 MB`，已同步至 `release_standalone/ShatteredDawn/thumbnail.png`）

## 2. 实机终测验收闸门（HOI4 `1.20.*` — 待 `v430_live` 回执通过后勾选）
- [ ] 同步 `Documents\Paradox Interactive\Hearts of Iron IV\mod\dhge_standalone.mod` 至 `version="4.4.0"`（保留旧版备份）
- [ ] 冷启动：无新增启动脚本错；主菜单左下显示 `v4.4.0`，内阁小头像、Batch C 肖像（含 C-3 19 张及 Patch 99）与 SGUI 框条带正常显示，无缺失贴图
- [ ] 日本 1933 开局国策树仅显示约 `47` 项（宽度 `<= 2` 屏）、1935/1936/1941 分期自动展开零重叠
- [ ] 观察局（`1933 → 1943+`，0 CTD）：
  - [ ] 日苏在完成八月风暴或 `1945.5.1` 前保持停火，无早战死循环
  - [ ] 保加利亚/匈牙利历史入轴时间窗收敛（无反复拉入踢出），保军专注巴尔干战区
  - [ ] 莫斯科 1942 坚守，苏联预备队动员日志（`DHGE_SOV_RESERVES_MOBILIZED`）与东线人力遥测正常输出
  - [ ] 维希北非「非洲军团」部署、`GER_Fall_Anton` 安全附庸与盟军火炬行动实质登陆触发
  - [ ] `PHC/BRC` 五旅守备正常成立，`HKG` 仅辖 326，`ECU–PRU` 45 天自动停战，`MEN` 师数收敛，无 265 项决议截断告警

## 3. 工坊更新与 GitHub Release（第 2 节全部勾选且获准发版后执行）
1. **更新测试状态段落**：将 `docs/release/GITHUB_RELEASE_v4.4.0.md`、`docs/workshop/STEAM_WORKSHOP_CN.bbcode`、`docs/workshop/STEAM_WORKSHOP_EN.bbcode` 的“预发布待终测”替换为实际 `v440_live` 实测日期与结论。
2. **推送代码与标签**：`git push origin main`、`git tag -a v4.4.0 -m "Darkest Hour: Shattered Dawn v4.4.0"`、`git push origin v4.4.0`。
3. **发布 GitHub Release**：`gh release create v4.4.0 --title "Darkest Hour: Shattered Dawn v4.4.0" --notes-file docs/release/GITHUB_RELEASE_v4.4.0.md`。
4. **同步 Steam 创意工坊条目 `3849924516`**：使用 SteamCMD（参考 `tests/runs/release_v303/steamcmd_update_v303.ps1` / `.vdf` 模板）或 HOI4 启动器更新独立包，同步粘贴中/英文 BBCode 简介与更新日志。
5. **发布后自检**：核实工坊条目版本号、封面图、更新日志、0 依赖提示与 GitHub Release / Wiki 链接无误。
