# Steam Workshop 独立单模组发布清单（`v4.9.0` / 条目 ID `3849924516`）

> **当前公开基线**：`v4.8.1`（`origin/main` `1fbfc90`，ManifestID `1228628047936471757`）  
> **目标版本**：`v4.9.0`（HOI4 `1.20.*` `Operation Postern`，0 依赖，独立单订阅包）  
> **红线**：在用户明确下达发版确认前，**不得执行 `git push`、推送标签或上传 Steam 创意工坊**。

## 1. 离线构建与单订阅打包闸门
- [x] `python -X utf8 tools/hash_baseline.py --verify` 退出码 `0`
- [x] `python -X utf8 -m unittest tools/test_tools.py` 全部单元测试通过（含 `test_v490_coldwar2_tech_and_art_f2_f3`）
- [x] `python -X utf8 tools/ci_public_lint.py` 退出码 `0`（括号平衡、UTF-8 BOM、EN/CN 键对齐、公开文本 0 禁忌词）
- [x] `python -X utf8 tools/check_mod.py` 退出码 `0`（`errors=0, warnings=0`）
- [x] `python -X utf8 tools/check_121_drift.py` 退出码 `0`（`ger_contracts=53/53, issues=0`）
- [x] `python -X utf8 tools/build_standalone_release.py --preserve-base` 与 `--verify-only --version 4.9.0` 校验通过
- [x] `STEAM_WORKSHOP_CN.bbcode` / `STEAM_WORKSHOP_EN.bbcode` 均 `< 5.5 KB` 且不含 Markdown 反引号

## 2. 实机验收清单（HOI4 `1.20.*` — `v4.9.0` 尚未实机运行）
- [ ] 同步 `Documents\Paradox Interactive\Hearts of Iron IV\mod\dhge_standalone.mod` 至 `version="4.9.0"`
- [ ] 冷启动：确认 `0` 启动脚本/AI 模块/实体/枚举错；主菜单显示 `v4.9.0`；全部 44/44 SP 与 172/172 MIO 图标正常显示（零空白图标）
- [ ] 科技树检查：确认 `1967`/`1968` 顶格科技行与年份标记正常滚动不裁切，14 档战后线性装备及 3 套新子条令显示正常
- [ ] 观察局验证（1933 → 1945+ / Act II 冷战）：验证冷战 2.0 五常议事厅、三极代理人地图结算、8 组危机事件与北约/华约联合聚焦

## 3. 工坊更新与 GitHub Release（仅获用户明确发版指令后执行）
1. `git push origin main`、`git tag -a v4.9.0 -m "Darkest Hour: Shattered Dawn v4.9.0"`、`git push origin v4.9.0`。
2. `gh release create v4.9.0 --title "Darkest Hour: Shattered Dawn v4.9.0" --notes-file docs/release/GITHUB_RELEASE_v4.9.0.md`。
3. 同步 Steam 创意工坊 `3849924516` 独立包与中/英文 BBCode 简介。
