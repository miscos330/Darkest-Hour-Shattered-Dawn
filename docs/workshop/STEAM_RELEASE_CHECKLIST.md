# Steam Workshop 独立单模组发布清单（条目 ID `3849924516`）

> **适用范围**：每个版本发布前逐项核对；下文 `<版本>` 换成本次版本号（例如 `6.0.0`）。HOI4 `1.20.*`，0 依赖，独立单订阅包。
> **红线**：在用户明确下达发版确认前，**不得执行 `git push`、推送标签或上传 Steam 创意工坊**。

## 1. 离线构建与单订阅打包闸门
- [ ] `python -X utf8 tools/hash_baseline.py --verify` 退出码 `0`
- [ ] `python -X utf8 -m unittest tools/test_tools.py` 全部单元测试通过
- [ ] `python -X utf8 tools/ci_public_lint.py` 退出码 `0`（括号平衡、UTF-8 BOM、EN/CN 键对齐、公开文本 0 禁忌词）；升版本号之后、构建之前，这里只允许报 `[credits-figures]` 标题版本一条，构建后必须为 `0`
- [ ] `python -X utf8 tools/check_mod.py` 退出码 `0`（`errors=0, warnings=0`）
- [ ] `python -X utf8 tools/check_121_drift.py` 退出码 `0`
- [ ] `python -X utf8 tools/build_standalone_release.py --preserve-base` 与 `--verify-only --version <版本>` 校验通过
- [ ] 构建会按新版本号重写根目录的 `CREDITS_AND_ATTRIBUTION.md`：构建后重跑 `python -X utf8 -m unittest tools.test_v630_infra_tools` 和 `ci_public_lint.py`，并在推送和打标签前提交这个文件
- [ ] `STEAM_WORKSHOP_CN.bbcode` / `STEAM_WORKSHOP_EN.bbcode` 换行按 CRLF 计各不超过 7,500 字节，且不含 Markdown 反引号（`tools/ci_public_lint.py` 的 `WORKSHOP_TEXT_MAX_BYTES`，公开文本检查会自动量；创意工坊拒收过 9,400 字节以上的介绍）

## 2. 实机验收清单（HOI4 `1.20.*`）
- [ ] 将重新构建的 `release_standalone/dhge_standalone.mod`（名称为 `Darkest Hour: Shattered Dawn (local build)`）复制到 `Documents\Paradox Interactive\Hearts of Iron IV\mod\`，覆盖旧文件；不要手改旧文件的 `version=`：旧文件与创意工坊条目同名，游戏只会加载其中一个
- [ ] 冷启动：确认 `0` 启动脚本/AI 模块/实体/枚举错；主菜单显示 `v<版本>`；全部特别项目与 MIO 图标正常显示（零空白图标）
- [ ] 科技树检查：最新年份的科技行与年份标记正常滚动、不裁切，新增装备和子学说显示正常
- [ ] 观察局验证（1933 开局与 1946 开局 / 冷战各幕）：核对本版新增系统、事件与界面
- [ ] 存档：若本版声明旧存档不兼容，在公开文本中写明

## 3. 工坊更新与 GitHub Release（仅获用户明确发版指令后执行）
1. `git push origin main`、`git tag -a v<版本> -m "Darkest Hour: Shattered Dawn v<版本>"`、`git push origin v<版本>`。
2. `gh release create v<版本> --title "Darkest Hour: Shattered Dawn v<版本>" --notes-file docs/release/GITHUB_RELEASE_v<版本>.md`。
3. 同步 Steam 创意工坊 `3849924516` 独立包与中/英文 BBCode 简介。
