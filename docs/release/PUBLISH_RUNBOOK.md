# GitHub 与 Steam 创意工坊正式发布操作手册（`v4.9.0`）

> **本页是 v4.9.0 的历史存档，不要再照着执行。** 现在的发版步骤、检查项和字节上限以[发布清单](../workshop/STEAM_RELEASE_CHECKLIST.md)为准；下面的版本号、标签、提交号和 5.5 KB 上限都是当时的。

> **当前状态**：`v4.9.0`（第二幕冷战 2.0 + 安理会五常、8 组冷战危机、北约/华约联合聚焦、1946–1968 科技装备闭环与 `Art-Batch F2/F3` 181 枚图标）离线门禁就绪，**未经实机测试**；在用户明确下达发版指令前，**不得执行推送、打标签或工坊上传命令**。  
> **当前公开基线**：`origin/main` = `1fbfc90`（`v4.8.1`，Steam ManifestID `1228628047936471757`）｜**Steam Workshop 条目 ID**：`3849924516`

---

## 一、发布前最终核对

1. 重跑全套 7 项离线门禁（`tools/check_mod.py` 单独运行，严禁与写操作并行）：
   ```powershell
   Set-Location 'D:\Dev\DH-Germany-Expanded'
   python -X utf8 tools/build_standalone_release.py --preserve-base
   python -X utf8 tools/build_standalone_release.py --verify-only --version 4.9.0
   python -X utf8 tools/check_mod.py
   python -X utf8 -m unittest tools/test_tools.py
   python -X utf8 tools/ci_public_lint.py
   python -X utf8 tools/hash_baseline.py --verify
   python -X utf8 tools/check_121_drift.py
   ```
2. 确认公开文字与实际测试状态一致（未实测写“未经实机测试”，实测通过后更新为实测摘要），且两份 Steam 工坊 `.bbcode` 简介均 `<= 5.5 KB`、不含 Markdown 反引号。
3. 确认工作区干净（`git status --short` 不含待提交改动，且未追踪 `tests/harness/evidence_*` 或 `release_standalone/`）。

---

## 二、GitHub 推送、Release 与 Wiki 同步（仅在用户确认发版后执行）

1. **推送 `main` 并打 `v4.9.0` 附注标签**：
   ```powershell
   Set-Location 'D:\Dev\DH-Germany-Expanded'
   git status --short
   git tag -a v4.9.0 -m "Darkest Hour: Shattered Dawn v4.9.0 (HOI4 1.20.*)"
   git push origin main
   git push origin v4.9.0
   ```
2. **创建 GitHub Release**：
   ```powershell
   gh release create v4.9.0 `
     --title "Darkest Hour: Shattered Dawn v4.9.0" `
     --notes-file docs/release/GITHUB_RELEASE_v4.9.0.md
   ```
3. **同步 GitHub Wiki**（在 `D:\Work\` 临时目录操作，勿在仓库内留副本）：
   ```powershell
   git clone https://github.com/miscos330/Darkest-Hour-Shattered-Dawn.wiki.git D:\Work\dhge-wiki
   Copy-Item -Force D:\Dev\DH-Germany-Expanded\docs\wiki\*.md D:\Work\dhge-wiki\
   Set-Location D:\Work\dhge-wiki
   git add -A
   git commit -m "Sync v4.9.0 bilingual wiki"
   git push origin master
   ```

---

## 三、Steam 创意工坊增量更新（条目 `3849924516`）

1. 先核验本地独立包：`python -X utf8 tools/build_standalone_release.py --verify-only --version 4.9.0`（确认 `version="4.9.0"`、`supported_version="1.20.*"`、0 依赖、`replace_paths=106`、`thumbnail.png < 1 MB`）。
2. 使用 SteamCMD 或 HOI4 启动器上传 `release_standalone/ShatteredDawn` 至条目 `3849924516`。
3. 更新中/英文工坊简介：粘贴 [STEAM_WORKSHOP_CN.bbcode](../workshop/STEAM_WORKSHOP_CN.bbcode) 与 [STEAM_WORKSHOP_EN.bbcode](../workshop/STEAM_WORKSHOP_EN.bbcode)，并保存发版记录至 `tests/runs/release_v490/`。

---

## 四、应急回滚
- GitHub：保留 `v4.8.1` 标签（`1fbfc90`）与历史 Release，绝不强推覆盖历史。
- Steam 创意工坊：可回退简介并基于 `1fbfc90`（`v4.8.1`）重新打包上传覆盖 `3849924516`。
